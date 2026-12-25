#!/usr/bin/env python3
"""Kindle の人手見直し(data/seeds/kindle-asin-review.jsonl)を seed へ当てる。 既定は確認だけ、--apply で書く。
approved=true の 替える/外す/足す だけを当てる。seed の今の ASIN が見直した時の物(old)と違う巻は当てずに報告する。
★収穫(harvest)が動いている間は --apply しない。 適用後 = _reflect-targeted.py --only-file .cache/kindle-review-stems.txt"""
import json, os, shutil, sys, time
sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEED = os.path.join(ROOT, "data", "seeds", "kindle-asin.jsonl")
rd = lambda p: [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]
rows = rd(SEED)
by = {r["isbn13"]: r for r in rows}
done, skip, drop, n = 0, [], set(), {"替える": 0, "外す": 0, "足す": 0}
for p in rd(os.path.join(ROOT, "data", "seeds", "kindle-asin-review.jsonl")):
    if not p.get("approved"):
        continue
    i, act, cur = p["isbn"], p["act"], by.get(p["isbn"])
    now = (cur or {}).get("kindle_asin", "")
    if (act == "外す" and not cur) or (p["new"] and now == p["new"]):
        done += 1
        continue
    if now != p["old"]:
        skip.append((p["slug"], p["number"], p["old"], now))
        continue
    n[act] += 1
    if act == "外す":
        drop.add(i)
    elif cur:
        cur.update(kindle_asin=p["new"], grade="A", source="review-20261222", at=p["reviewed_at"])
    else:
        rows.append({"isbn13": i, "kindle_asin": p["new"], "slug": p["slug"], "number": p["number"], "grade": "A",
                     "source": "review-20261222", "at": p["reviewed_at"]})
rows = [r for r in rows if r["isbn13"] not in drop]
seen, dup = {}, []
for r in rows:
    if r["isbn13"] in seen:
        dup.append(r["isbn13"])
    seen[r["isbn13"]] = 1
print("当てる", n, "/ 済み", done, "/ 今の値が違うので当てない", skip, "/ seed", len(by), "→", len(rows), "/ ISBN重複", dup)
if "--apply" in sys.argv:
    if dup:
        sys.exit("ISBN重複があるので書かない")
    shutil.copy2(SEED, os.path.join(ROOT, ".cache", f"kindle-asin-bak-{time.strftime('%Y%m%d-%H%M%S')}.jsonl"))
    with open(SEED + ".tmp", "w", encoding="utf-8", newline="\n") as f:
        f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    os.replace(SEED + ".tmp", SEED)
    print("書いた")
