"""NDL 全件データ(.cache/ndl-dump/all.jsonl.gz)に、その後の追加・更新分だけを OAI-PMH で足す(2026-12-08 新設)。

なぜ: 全件ファイル(月1更新・約26,400本)を毎月取り直すと約23時間かかる。新しく納本・更新された書誌だけなら
  OAI-PMH の from/until+set で取れる(2026-12-08 実測: 11/06〜12/08 で 全国書誌19,009件+整理中3,943件。
  ★set を付けないと論文・記事・デジコレ込みで 223万件/月=取れない。iss-ndl-opac 全体でも15.3万件[大半は旧書誌の更新])。
  抜き出し条件と読み方は全件版(_ndl-dump-extract.py の parse_record / _keep)をそのまま使う=同じ形の行になる。

流れ:
  1. 開始時刻 = all.jsonl.gz の最大 datestamp(--from で上書き可)/ 終了 = 今
  2. ListRecords(metadataPrefix=dcndl・set=全国書誌 iss-ndl-opac-national + 整理中 iss-ndl-opac-inprocess)を resumptionToken で最後までたどる(NDL間隔鍵 "ndl" 1.3秒・単発429は3→10→30→90秒で吸収・4回続けば中断)
  3. 残す行 → .cache/ndl-dump/delta/oai-<from>.jsonl.gz / 削除通知の id も控える
  4. --merge: all.jsonl.gz を作り直す(同じ id は新しい方で置き換え・削除通知の id は外す)。元は all.jsonl.gz.bak-<日時> に残す
置き場は C:(リポジトリの .cache)だけ。D: は使わない。

使い方:
  python scripts/_ndl-oai-delta.py            # 取得だけ(all.jsonl.gz は触らない)
  python scripts/_ndl-oai-delta.py --merge    # 取得してから all.jsonl.gz に合流
  python scripts/_ndl-oai-delta.py --merge-only <delta.jsonl.gz>
利用条件: NDLサーチAPIの利用条件に従う。並走させない(_rate_gate で他のNDL道具と間隔を共有)。
"""
import argparse
import datetime
import gzip
import importlib.util
import json
import os
import re
import shutil
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import _rate_gate  # noqa: E402

_spec = importlib.util.spec_from_file_location("_ndlx", os.path.join(ROOT, "scripts", "_ndl-dump-extract.py"))
X = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(X)

CACHE = os.path.join(ROOT, ".cache", "ndl-dump")
ALL = os.path.join(CACHE, "all.jsonl.gz")
DELTA = os.path.join(CACHE, "delta")
BASE = "https://ndlsearch.ndl.go.jp/api/oaipmh"
UA = "MANGAL-ndl-dump/1.0"


def _assert_c(p):
    if os.path.splitdrive(os.path.abspath(p))[0].upper().startswith("D"):
        raise SystemExit(f"★置き場が D: になっている({p})= D: は使わない")


def max_datestamp():
    m = ""
    with gzip.open(ALL, "rt", encoding="utf-8") as f:
        for line in f:
            d = json.loads(line).get("datestamp", "")
            if d > m:
                m = d
    return m


def fetch(params):
    url = BASE + "?" + urllib.parse.urlencode(params)
    for i, w in enumerate([0, 3, 10, 30, 90]):
        if w:
            print(f"  429/失敗 → {w}秒待って再試行 ({i}/4)", flush=True)
            time.sleep(w)
        _rate_gate.wait("ndl", 1.3)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=180) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code != 429 and e.code < 500:
                raise
        except (urllib.error.URLError, TimeoutError):
            pass
    raise SystemExit("★NDL が4回続けて 429/失敗 = 中断(時間を置いて同じコマンドで最初から)")


def harvest(frm, until, oai_set):
    idx = X.load_index()
    os.makedirs(DELTA, exist_ok=True)
    out = os.path.join(DELTA, f"oai-{oai_set}-{frm[:10]}_{until[:10]}.jsonl.gz")
    _assert_c(out)
    tmp = out + ".tmp"
    n_all = n_opac = n_del = 0
    kept = {"isbn": 0, "manga": 0}
    deleted = []
    params = {"verb": "ListRecords", "metadataPrefix": "dcndl", "set": oai_set, "from": frm, "until": until}
    page = 0
    t0 = time.time()
    with gzip.open(tmp, "wt", encoding="utf-8") as dst:
        while True:
            body = fetch(params)
            root = ET.fromstring(body)
            err = root.find(X.q("oai:error"))
            if err is not None:
                if err.get("code") == "noRecordsMatch":
                    break
                raise SystemExit(f"★OAI エラー {err.get('code')}: {err.text}")
            for rec in root.iter(X.q("oai:record")):
                n_all += 1
                hdr = rec.find(X.q("oai:header"))
                if hdr is not None and hdr.get("status") == "deleted":
                    n_del += 1
                    deleted.append(X._txt(hdr.find(X.q("oai:identifier"))).rsplit(":", 1)[-1])
                    continue
                r = X.parse_record(rec)
                if r is None:
                    continue
                n_opac += 1
                why = X._keep(r, idx)
                if why:
                    r["why"] = why
                    kept[why] += 1
                    dst.write(json.dumps(r, ensure_ascii=False) + "\n")
            page += 1
            tok = root.find(".//" + X.q("oai:resumptionToken"))
            size = tok.get("completeListSize") if tok is not None else "?"
            print(f"  頁{page} 累計{n_all}/{size} 蔵書{n_opac} 残す isbn{kept['isbn']} 漫画{kept['manga']} 削除通知{n_del} "
                  f"({time.time() - t0:.0f}秒)", flush=True)
            if tok is None or not (tok.text or "").strip():
                break
            params = {"verb": "ListRecords", "resumptionToken": tok.text.strip()}
    os.replace(tmp, out)
    with open(out.replace(".jsonl.gz", ".deleted.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(deleted) + ("\n" if deleted else ""))
    print(f"取得: 全{n_all} / 蔵書{n_opac} / 残す isbn{kept['isbn']}+漫画{kept['manga']} / 削除通知{n_del} → {out}")
    return out


def merge(delta_path):
    _assert_c(ALL)
    new = {}
    with gzip.open(delta_path, "rt", encoding="utf-8") as f:
        for line in f:
            o = json.loads(line)
            new[o["id"]] = line if line.endswith("\n") else line + "\n"
    dp = delta_path.replace(".jsonl.gz", ".deleted.txt")
    dels = set(open(dp, encoding="utf-8").read().split()) if os.path.exists(dp) else set()
    bak = ALL + ".bak-" + datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    shutil.copy2(ALL, bak)
    tmp = ALL + ".tmp"
    n_old = n_rep = n_rm = 0
    with gzip.open(ALL, "rt", encoding="utf-8") as src, gzip.open(tmp, "wt", encoding="utf-8") as dst:
        for line in src:
            n_old += 1
            i = json.loads(line)["id"]
            if i in dels:
                n_rm += 1
                continue
            if i in new:
                n_rep += 1
                dst.write(new.pop(i))
                continue
            dst.write(line)
        for line in new.values():
            dst.write(line)
    os.replace(tmp, ALL)
    print(f"合流: 元{n_old} / 置換(更新){n_rep} / 新規{len(new)} / 削除{n_rm} → {ALL}(元は {os.path.basename(bak)})")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="frm")
    ap.add_argument("--merge", action="store_true")
    ap.add_argument("--merge-only")
    ap.add_argument("--sets", default="iss-ndl-opac-national,iss-ndl-opac-inprocess",
                    help="OAI set(既定=全国書誌+整理中)。set無しの窓は論文・記事込みで1か月220万件=使えない")
    a = ap.parse_args()
    if a.merge_only:
        merge(a.merge_only)
        return
    frm = a.frm or max_datestamp()
    until = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    print(f"OAI-PMH 差分: {frm} → {until}", flush=True)
    for s in a.sets.split(","):
        print(f"== set {s}", flush=True)
        out = harvest(frm, until, s)
        if a.merge:
            merge(out)


if __name__ == "__main__":
    main()
