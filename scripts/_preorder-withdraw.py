#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""楽天から消えた予約を下げる / 復活したら戻す (2026-12-27 ユーザ裁定「消えたのであれば消して。復活したらまた出して」)。

  python scripts/_preorder-withdraw.py              # 下げる候補を確かめて表示(書かない)
  python scripts/_preorder-withdraw.py --apply      # 下げる → 出力の _reflect-targeted コマンドを打つ
  python scripts/_preorder-withdraw.py --revive     # 戻す(収穫の直後・increment の前に毎回)。無ければ何もしない

候補 = preorder-date-drift.tsv の NOT_LISTED(手順10.6の監査の後に回す)。下げる条件は全部満たすこと:
  ①直近の収穫に無く、収穫に取りこぼし警告が無い ②楽天のISBN照会(品切れ込み)が0件 ③題で引いても同じ巻の別ISBNが無い
  (③に当たる=ISBNの付け替え。下げずに報告する)。照会が失敗した時は「消えた」と扱わない。
下げる先: 予約頁(PREORDER)=巻を外し、巻が無くなれば頁ごと / 続巻(SEED4=volumes-supplement-auto.yml)=その1件。他の層は報告だけ。
外した中身は data/seeds/preorder-withdrawn.jsonl に丸ごと残し、--revive がそこから戻す(発売日は楽天の新しい値)。
"""
import argparse, datetime, glob, io, json, os, re, shutil, sys, time
sys.stdout.reconfigure(encoding="utf-8")
import yaml
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
P = lambda *x: os.path.join(ROOT, *x)
LEDGER = P("data", "seeds", "preorder-withdrawn.jsonl")
SEED4 = P("data", "seeds", "volumes-supplement-auto.yml")
PRE = P(".cache", "preorders")
TODAY = datetime.date.today().isoformat()


def jl(p):
    return [json.loads(l) for l in io.open(p, encoding="utf-8") if l.strip()] if os.path.exists(p) else []


def harvest():
    out = {}
    for n in ("preorders-latest-full.jsonl", "preorders-latest.jsonl"):
        for r in jl(os.path.join(PRE, n)):
            out[str(r["isbn"])] = r
    return out


def dump(p, d):
    with io.open(p, "w", encoding="utf-8") as f:
        yaml.dump(d, f, allow_unicode=True, sort_keys=False, width=200)


def save_ledger(rows):
    with io.open(LEDGER, "w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def iso(s):
    m = re.match(r"(\d{4})年(\d{1,2})月(?:(\d{1,2})日)?", str(s or ""))
    return None if not m else f"{m[1]}-{int(m[2]):02d}" + (f"-{int(m[3]):02d}" if m[3] else "")


def seed4_blocks():
    s = io.open(SEED4, encoding="utf-8", newline="").read()
    parts = re.split(r"(?m)^(?=- series_keys:)", s)
    return parts


def report(only, drop):
    if only or drop:
        c = "python scripts/_reflect-targeted.py"
        if only: c += " --only " + ",".join(only)
        if drop: c += " --drop " + ",".join(drop)
        print("→ 反映:", c, '--commit-only -m "予約の取り下げ・復活"')


def withdraw(apply):
    from _lookup import rakuten_live_retry, _env
    from _preorder_title_lib import split_title
    st = json.load(io.open(os.path.join(PRE, "harvest-status.json"), encoding="utf-8"))
    if any(g.get("truncated") or g.get("unresolved") for g in st["genres"].values()):
        print("★収穫に取りこぼしがある=「消えた」と言えない。中止。"); return 1
    H, env = harvest(), _env()
    L = io.open(P("docs", "production-diagnostics", "preorder-date-drift.tsv"), encoding="utf-8").read().splitlines()
    hd = L[0].split("\t"); rows = [dict(zip(hd, l.split("\t"))) for l in L[1:]]
    led, only, drop = jl(LEDGER), [], []
    for r in [x for x in rows if x["class"] == "NOT_LISTED" and x["ours"] >= TODAY]:
        i, stem, layer = r["isbn13"], r["stem"], r["fix_layer"]
        tag = f"{i} {r['page_title']} {r['vol']}巻 [{layer}]"
        if i in H:
            print("  残す(収穫に在る)", tag); continue
        try:
            by = rakuten_live_retry(env, isbn=i); time.sleep(1.3)
            bt = rakuten_live_retry(env, title=r["page_title"]); time.sleep(1.3)
        except Exception as e:
            print("  ★照会失敗=触らない", tag, repr(e)[:80]); continue
        if by:
            print("  残す(楽天に在る)", tag); continue
        same = []
        for x in bt:
            v = split_title(x["title"])
            v = v.get("vol") if isinstance(v, dict) else None
            if (iso(x.get("salesDate")) or "") >= TODAY[:7] and (v is None or str(v) == r["vol"]):
                same.append((x["isbn"], x["title"], x.get("salesDate")))
        if same:
            print("  ★同じ題の別ISBNが在る=付け替え疑い・人が見る", tag, same); continue
        rec = {"isbn13": i, "stem": stem, "vol": r["vol"], "title": r["page_title"], "layer": layer,
               "release_date": r["ours"], "status": "withdrawn", "withdrawn_at": TODAY}
        if layer == "PREORDER":
            p = P("data", "seeds", "preorder-pages", stem + ".yml")
            d = yaml.safe_load(io.open(p, encoding="utf-8")); rec["page"] = json.loads(json.dumps(d, default=str))
            for e in d["editions"]:
                e["volumes"] = [v for v in e["volumes"] if str(v.get("isbn13")) != i]
            d["editions"] = [e for e in d["editions"] if e["volumes"]]
            print("  下げる" + ("" if d["editions"] else "(頁ごと)"), tag)
            if apply:
                if d["editions"]:
                    dump(p, d); only.append(stem)
                else:
                    os.remove(p); drop.append(stem)
                    # 過去ドラフト(drafts*)に残ると、別ISBNで出直した時に「既出」として除外される
                    os.makedirs(os.path.join(PRE, "withdrawn"), exist_ok=True)
                    for q in glob.glob(os.path.join(PRE, "drafts*", stem + ".yml")):
                        shutil.move(q, os.path.join(PRE, "withdrawn", os.path.basename(os.path.dirname(q)) + "__" + stem + ".yml"))
        elif layer == "SEED4":
            B = seed4_blocks(); hit = [b for b in B if re.search(r"isbn13: '?" + i, b)]
            if len(hit) != 1:
                print("  ★続巻の種が1件に決まらない=人が見る", tag, len(hit)); continue
            print("  下げる", tag); rec["block"] = hit[0]
            if apply:
                io.open(SEED4, "w", encoding="utf-8", newline="").write("".join(b for b in B if b is not hit[0])); only.append(stem)
                print("    (種が減る: _check-seeds.py --allow-shrink volumes-supplement-auto.yml → 種を commit → 反映)")
        else:
            print("  ★この層は手で", tag); continue
        led.append(rec)
    if apply:
        save_ledger(led); report(only, drop)
    else:
        print("(確認のみ。--apply で下げる)")


def revive():
    H, led, only = harvest(), jl(LEDGER), []
    back = [r for r in led if r["status"] == "withdrawn" and r["isbn13"] in H]
    print(f"取り下げ中 {sum(r['status'] == 'withdrawn' for r in led)} / 復活 {len(back)}")
    for r in back:
        h = H[r["isbn13"]]; date = iso(h.get("salesDate")) or r["release_date"]
        if r["layer"] == "PREORDER":
            p = P("data", "seeds", "preorder-pages", r["stem"] + ".yml")
            old = r["page"]
            d = yaml.safe_load(io.open(p, encoding="utf-8")) if os.path.exists(p) else None
            vol = next(v for e in old["editions"] for v in e["volumes"] if str(v["isbn13"]) == r["isbn13"])
            vol["release_date"] = date
            if h.get("cover"):
                vol["cover_url"] = h["cover"].split("?")[0] + "?_ex=300x300"
            if d is None:
                # 頁ごと下げた時の中身は、その1冊だけ残して戻す(同時に下げた他の巻は、それぞれの記録が戻す)
                d = old
                for e in d["editions"]:
                    e["volumes"] = [v for v in e["volumes"] if str(v["isbn13"]) == r["isbn13"]]
                d["editions"] = [e for e in d["editions"] if e["volumes"]]
            elif not any(str(v.get("isbn13")) == r["isbn13"] for e in d["editions"] for v in e["volumes"]):
                et = next(e for e in old["editions"] if vol in e["volumes"])
                tgt = next((e for e in d["editions"] if (e["type"], e.get("label")) == (et["type"], et.get("label"))), None)
                if tgt is None:
                    tgt = {**et, "volumes": []}; d["editions"].append(tgt)
                tgt["volumes"] = sorted(tgt["volumes"] + [vol], key=lambda v: v["number"])
            dump(p, d)
        else:
            s = io.open(SEED4, encoding="utf-8", newline="").read()
            if r["isbn13"] not in s:
                b = re.sub(r"release_date: .*", f"release_date: '{date}'", r["block"], count=1)
                nl = "\r\n" if "\r\n" in s else "\n"
                io.open(SEED4, "w", encoding="utf-8", newline="").write(s.rstrip("\r\n") + nl + b.rstrip("\r\n") + nl)
        # 本番から消す予定(prune待ち)に残っていると、戻した頁がまた消される
        pp = P("data", "seeds", "pending-r2-prune.jsonl")
        if os.path.exists(pp):
            ls = io.open(pp, encoding="utf-8").read().splitlines()
            slug = (r.get("page") or {}).get("slug")
            keep = [l for l in ls if not (slug and l.startswith("{") and json.loads(l).get("slug") == slug)]
            if len(keep) != len(ls):
                io.open(pp, "w", encoding="utf-8", newline="\n").write("\n".join(keep) + "\n")
        r["status"] = "revived"; r["revived_at"] = TODAY; only.append(r["stem"])
        print("  戻す", r["isbn13"], r["title"], date)
    if back:
        save_ledger(led); report(sorted(set(only)), []); print("→ 反映の後に python scripts/_exists.py --build")


ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--apply", action="store_true"); ap.add_argument("--revive", action="store_true")
a = ap.parse_args()
sys.exit((revive() if a.revive else withdraw(a.apply)) or 0)
