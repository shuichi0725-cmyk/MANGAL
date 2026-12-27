"""対象読者(demographic)の調査一覧を作る(2026-11-27 ユーザ裁定「表を作って後から調査して変更する仕組み」)。

読み取り専用。本番 data/manga.v2 の各頁について
  - 今の値と、その値の出どころ(種3=5月AI一括 / 対応表で充填 / realign / edition-overrides / 出どころ不明)
  - 根拠: レーベル(imprint-demographic.yml labels) / 連載誌(magazines.yml) / 出版社(publishers_without_imprint)
を突き合わせ、調べるべき頁だけを TSV に出す。

出力:
  docs/production-diagnostics/demographic-worklist.tsv   (調査対象の頁)
  docs/production-diagnostics/demographic-worklist-summary.json (件数)

kind(調査の種類):
  empty     = 値が空
  conflict  = 今の値と根拠が食い違う(realign / overrides で確定済みの頁は除く)
  unsourced = 値は在るが、種3にも根拠にも出どころが無い(旧 promote の shounen 既定の名残)
案(proposal):
  根拠が1つの値に揃えば その値 / 割れたら「割れ」 / 何も無ければ「根拠なし」
確かさ(grade) — 2026-11-27 ユーザ了承の方針:
  A = 裏付けのある根拠(レーベル / 出版社 / 根拠台帳で裏付けのある連載誌)だけで案が決まり、食い違う根拠が無い
  B = 案の根拠が「裏付けの無い連載誌」だけ(種3のAI一括で連載誌も埋めた頁がある=鵜呑みにしない)→ 1件ずつ確かめる
  - = 割れ / 根拠なし(無理に埋めない)
  連載誌の裏付け = docs/production-diagnostics/magazine-ledger.tsv(scripts/_magazine-ledger.py build)の状態が
    一致(根拠1つ) / 一致(根拠2つ以上) / 人が裁定 で、かつ台帳の「今の連載誌」が頁の連載誌と同じ。
    ★NDL は連載誌を持たない(magazine-evidence/README)= 裏付けに使わない。

使い方: python scripts/_demographic-worklist.py            (一覧を作るだけ。週次 step1 が毎週回す)
      python scripts/_demographic-worklist.py --seed-a   (確かさAを seed realign へ追記・上限なし)
      python scripts/_demographic-worklist.py --seed-a --auto (★週次 step1 が毎週これを回す=自動適用・300頁超は書かない)
  ★人が裁定した頁(例: 少年誌連載なので少年のまま)は realign に値を書いておく = 一覧に二度と出ない(②・2026-12-15)
結果を seed へ書くのは別工程(imprint-demographic.yml の realign へ、ユーザ裁定の後)。
"""
import glob
import json
import os
import pickle
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

import yaml

try:
    from yaml import CSafeLoader as _L
except ImportError:
    from yaml import SafeLoader as _L

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent.parent
OUT_TSV = ROOT / "docs" / "production-diagnostics" / "demographic-worklist.tsv"
OUT_SUM = ROOT / "docs" / "production-diagnostics" / "demographic-worklist-summary.json"
LABEL_JA = {"shounen": "少年", "shoujo": "少女", "seinen": "青年", "josei": "女性", "kodomo": "子ども"}


def norm_label(x):
    """_promote-bulk-v2.py の _norm_label_for_demo と同じ式。"""
    x = unicodedata.normalize("NFKC", str(x or "")).strip().strip("'\"")
    x = re.sub(r"\s+", " ", x)
    x = re.sub(r"[\s]*[\d]+$", "", x)
    w = x.split(" ")
    if len(w) >= 2 and w[0] == w[1]:
        x = w[0]
    x = re.sub(r" (CM|CMK|C)$", "", x)
    return x.strip()


def lab_key(x):
    """表を引く鍵 = 大文字小文字・空白のちがいを見ない(promote と同じ・2026-12-27)。"""
    return re.sub(r"\s", "", norm_label(x)).casefold()


def yl(p):
    with open(p, encoding="utf-8") as f:
        return yaml.load(f, Loader=_L)


def load_seed3_demo():
    pk = ROOT / ".cache" / "seed3-promote.pkl"
    if pk.exists():
        with pk.open("rb") as f:
            d = pickle.load(f)
        return {k: (v or {}).get("demographic") for k, v in d.items()}
    d = yl(ROOT / "data" / "seeds" / "series-supplement-v2.yml")
    return {e["key"]: e.get("demographic") for e in d["series"]}


def main():
    seed = yl(ROOT / "data" / "seeds" / "imprint-demographic.yml")
    labels = {lab_key(k): v for k, v in (seed.get("labels") or {}).items()}
    pubs = seed.get("publishers_without_imprint") or {}
    realign = seed.get("realign") or {}
    _mm = yl(ROOT / "data" / "magazines.yml") or {}
    mags = {k: (v or {}).get("demographic") for k, v in _mm.items()}
    mag_name = {k: (v or {}).get("name") or k for k, v in _mm.items()}  # 根拠台帳の「今の連載誌」は誌名
    eov = json.load(open(ROOT / "data" / "seeds" / "edition-overrides.json", encoding="utf-8"))
    eov_demo = {k for k, v in eov.items() if isinstance(v, dict) and v.get("demographic")}
    s3 = load_seed3_demo()
    # 連載誌の根拠台帳(公開slug → (今の連載誌, 状態))
    led = {}
    lp = ROOT / "docs" / "production-diagnostics" / "magazine-ledger.tsv"
    if lp.exists():
        with lp.open(encoding="utf-8") as f:
            hdr = f.readline().rstrip("\n").split("\t")
            i_s, i_m, i_st = hdr.index("slug"), hdr.index("今の連載誌"), hdr.index("状態")
            for line in f:
                c = line.rstrip("\n").split("\t")
                if len(c) > i_st:
                    led[c[i_s]] = (c[i_m], c[i_st])
    else:
        print("! magazine-ledger.tsv が無い = 連載誌は全部「裏付けなし」扱い", file=sys.stderr)
    TRUSTED = {"一致(根拠1つ)", "一致(根拠2つ以上)", "人が裁定"}
    grades = Counter()

    rows, kinds, origins, cur_c = [], Counter(), Counter(), Counter()
    skey_re = re.compile(r"^_skey:\s*(.+)$", re.M)
    files = sorted(glob.glob(str(ROOT / "data" / "manga.v2" / "*.yml")))
    for i, fp in enumerate(files):
        if i and i % 10000 == 0:
            print(f"  {i}/{len(files)}", file=sys.stderr)
        stem = os.path.basename(fp)[:-4]
        d = yl(fp) or {}
        slug = d.get("slug") or stem
        cur = d.get("demographic") or ""
        if cur == "other":
            cur = ""
        cur_c[cur or "(空)"] += 1

        # 種3の値(SRC の _skey で引く)
        s3v = None
        sp = ROOT / "data" / "manga" / f"{stem}.yml"
        if sp.exists():
            m = skey_re.search(sp.read_text(encoding="utf-8", errors="ignore")[:4000])
            if m:
                s3v = s3.get(m.group(1).strip().strip("'\""))
        if s3v == "other":
            s3v = None

        # 根拠
        imps = sorted({x for x in (norm_label(e.get("imprint")) for e in (d.get("editions") or [])
                                   if isinstance(e, dict)) if x})
        lab_vals = {labels[lab_key(x)] for x in imps if lab_key(x) in labels}
        ev = {}
        if len(lab_vals) == 1:
            ev["レーベル"] = next(iter(lab_vals))
        elif len(lab_vals) > 1:
            ev["レーベル"] = "割れ"
        mag = d.get("magazine")
        mag_ok = False
        if isinstance(mag, str) and mags.get(mag) and mags[mag] != "other":
            lm, lst = led.get(slug, ("", ""))
            mag_ok = (lm in (mag, mag_name.get(mag)) and lst in TRUSTED)
            ev["連載誌" if mag_ok else "連載誌(裏付けなし)"] = mags[mag]
        if not imps and pubs.get(d.get("publisher") or ""):
            ev["出版社"] = pubs[d["publisher"]]
        vals = set(ev.values())
        if "割れ" in vals or len(vals) > 1:
            prop = "割れ"
        elif vals:
            prop = next(iter(vals))
        else:
            prop = "根拠なし"
        if prop in ("割れ", "根拠なし"):
            grade = "-"
        elif any(k != "連載誌(裏付けなし)" for k in ev):
            grade = "A"
        else:
            grade = "B"

        # 出どころ
        if slug in eov_demo or stem in eov_demo:
            origin = "overrides"
        elif stem in realign or slug in realign:
            origin = "realign"
        elif not cur:
            origin = "-"
        elif s3v and s3v == cur:
            origin = "種3(AI一括)"
        elif ev.get("レーベル") == cur or ev.get("出版社") == cur:
            origin = "対応表"
        else:
            origin = "不明"
        origins[origin] += 1

        if not cur:
            kind = "empty"
        elif origin in ("overrides", "realign"):
            kind = None
        elif prop not in ("割れ", "根拠なし") and prop != cur:
            kind = "conflict"
        elif origin == "不明":
            kind = "unsourced"
        else:
            kind = None
        if not kind:
            continue
        kinds[kind] += 1
        grades[(kind, grade)] += 1
        rows.append([kind, grade, stem, str(d.get("title") or ""), LABEL_JA.get(cur, cur), origin,
                     LABEL_JA.get(prop, prop),
                     " / ".join(f"{k}={LABEL_JA.get(v, v)}" for k, v in ev.items()),
                     ",".join(imps)[:80], str(mag or ""), str(d.get("publisher") or ""),
                     ",".join(d.get("genres") or [])])

    order = {"conflict": 0, "unsourced": 1, "empty": 2}
    rows.sort(key=lambda r: (order[r[0]], r[1], r[2]))
    OUT_TSV.parent.mkdir(parents=True, exist_ok=True)
    with OUT_TSV.open("w", encoding="utf-8", newline="\n") as f:
        f.write("\t".join(["種類", "確かさ", "stem", "題", "今の値", "出どころ", "案", "根拠", "レーベル",
                           "連載誌", "出版社", "ジャンル"]) + "\n")
        for r in rows:
            f.write("\t".join(x.replace("\t", " ") for x in r) + "\n")
    prop_c = Counter((r[0], r[6]) for r in rows)
    summ = {"pages": len(files), "current": dict(cur_c), "origin": dict(origins),
            "worklist": dict(kinds),
            "worklist_by_grade": {f"{k}:{g}": n for (k, g), n in sorted(grades.items())},
            "worklist_by_proposal": {f"{k}:{p}": n for (k, p), n in sorted(prop_c.items())}}
    OUT_SUM.write_text(json.dumps(summ, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(summ, ensure_ascii=False, indent=1))
    print(f"→ {OUT_TSV.relative_to(ROOT)} ({len(rows)} 行)")
    a_new = [r for r in rows if r[1] == "A" and r[0] in ("conflict", "empty") and r[6] in JA_KEY]
    print(f"確かさA(食い違い+空)= {len(a_new)} 頁" + ("  → 週次は --seed-a --auto で自動適用(手動なら --seed-a → 反映して)" if a_new else ""))
    return a_new


JA_KEY = {v: k for k, v in LABEL_JA.items()}
AUTO_MAX = 300  # 週次の自動適用の上限(11/27以降の実績 24/7/11頁。超えたら根拠側の異常を疑い人が見る)


def seed_a(a_rows, auto=False):
    """確かさA の頁を imprint-demographic.yml の realign へ追記(+changelog)。
    ★2026-12-15 ユーザ裁定「①お願い」: 週次 step1 が --seed-a --auto で毎週自動適用する(GO待ちをやめた)。
      --auto は AUTO_MAX 頁を超えたら書かない(安全弁)。手動の --seed-a は上限なし。
    追記した stem を .cache/demographic-seed-a.txt に書く(= _reflect-targeted.py --only に渡す)。"""
    import shutil
    from datetime import date
    out = ROOT / ".cache" / "demographic-seed-a.txt"
    out.write_text("", encoding="utf-8")  # ★毎回空にしてから書く(前回分を週次が再生成しないように)
    if not a_rows:
        print("確かさA の新規なし = 何もしない")
        return
    if auto and len(a_rows) > AUTO_MAX:
        # ★安全弁: 一度に大量のAは根拠側(連載誌の台帳・レーベル表)の変化か異常。自動では書かず人に見せる
        print(f"★確かさA {len(a_rows)} 頁 > 自動の上限 {AUTO_MAX} = 自動適用しない。"
              f"中身を見て python scripts/_demographic-worklist.py --seed-a(上限なし)→ 反映して")
        return
    seed = ROOT / "data" / "seeds" / "imprint-demographic.yml"
    today = date.today().isoformat()
    shutil.copy(seed, ROOT / ".cache" / f"imprint-demographic.yml.bak-{today}-seed-a")
    with seed.open("a", encoding="utf-8", newline="\n") as f:
        f.write(f"# ★{today} 確かさA(_demographic-worklist.py --seed-a): 裏付けのある根拠だけで決まり食い違いなし\n")
        for r in a_rows:
            f.write(f"  {r[2]}: {JA_KEY[r[6]]}  # 旧 {JA_KEY.get(r[4], '空')} 根拠 {r[7]}\n")
    with (ROOT / "data" / "seeds" / "imprint-demographic-changelog.jsonl").open("a", encoding="utf-8", newline="\n") as f:
        for r in a_rows:
            f.write(json.dumps({"op": "demographic-realign", "slug": r[2], "stem": r[2],
                                "before": JA_KEY.get(r[4]), "after": JA_KEY[r[6]], "at": today, "grade": "A",
                                "evidence": r[7], "revert": "imprint-demographic.yml の realign から外して反映"},
                               ensure_ascii=False) + "\n")
    out = ROOT / ".cache" / "demographic-seed-a.txt"
    out.write_text("\n".join(r[2] for r in a_rows) + "\n", encoding="utf-8", newline="\n")  # ★CRLFだと stem に \r が付く
    print(f"realign へ {len(a_rows)} 頁追記 → 反映対象 {out.relative_to(ROOT)}"
          f"(多い時は400頁ずつ _reflect-targeted.py --only)")


if __name__ == "__main__":
    a = main()
    if "--seed-a" in sys.argv[1:]:
        seed_a(a, auto="--auto" in sys.argv[1:])
