#!/usr/bin/env python3
"""兄弟巻からの続巻掃引(2026-12-24 新設・日次蒸留 手順3の後)。読むだけ=候補表を出す。

背景: 分類器の⑥(裸数字末尾)は「頁の最大巻+1〜+3」だけを続巻と認める。1回逃すと次からは差が開いて永久に
  「裸数字末尾=続巻疑い」skip に落ちる(U149 5〜19 / After20 5〜18 / テムパル 3〜6 が 8〜12月に埋もれた)。
やること: 楽天予約の累積(harvest-history.jsonl)で、★同じ題(末尾の巻数だけ違う)+同じ出版社の本が既に1頁に載っている時、
  まだどこにも無い巻を「頁のその版の最大巻+1」から途切れず続く範囲だけ候補にする。
出力: .cache/preorders/sibling-sweep.json(--stem/--isbn/--vol を _preorder-transfer-continuation.py へ渡す材料) + 画面
"""
import collections, json, os, re, sys, unicodedata
import yaml
sys.stdout.reconfigure(encoding="utf-8")
if any(a in ("-h", "--help") for a in sys.argv[1:]):
    print(__doc__); sys.exit(0)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
L = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
NG = re.compile(r"特装|限定|小冊子|付き?[)）】]?\s*$|特典|セット|アクリル|ドラマCD|新装版|完全版|愛蔵版|文庫版|復刻|リマスター版|年度版")
TAIL = re.compile(r"[\s　]*[（(]?\s*(?:第|vol\.?\s*)?(\d{1,3})\s*(?:巻)?\s*[)）]?\s*(?:[（(]完[)）])?\s*$", re.I)


def split(t):
    t = unicodedata.normalize("NFKC", t or "").strip()
    m = TAIL.search(t)
    if not m or not t[:m.start()]:
        return None, None
    return re.sub(r"[\W_]", "", t[:m.start()]).lower(), int(m.group(1))


deny = set()
for f in ("preorder-deny.jsonl",):
    for l in open(P("data", "seeds", f), encoding="utf-8"):
        if l.strip():
            deny.add(str(json.loads(l).get("isbn13")))
_wd = P("data", "seeds", "preorder-withdrawn.jsonl")   # ★下げた予約も候補に出さない(戻すのは --revive だけ・2027-01-01 蒼く染めろ22)
if os.path.exists(_wd):
    deny |= {str(r["isbn13"]) for r in map(json.loads, filter(str.strip, open(_wd, encoding="utf-8"))) if r.get("status") == "withdrawn"}
idx = json.load(open(P(".cache", "isbn-page-index.json"), encoding="utf-8"))
rows = {}
for l in open(P(".cache", "preorders", "harvest-history.jsonl"), encoding="utf-8"):
    r = json.loads(l); rows[r["isbn"]] = r
grp = collections.defaultdict(dict)
for i, r in rows.items():
    if not i.startswith("9784"):
        continue
    b, n = split(r["title"])
    if b and len(b) >= 2:
        grp[(b, r.get("publisher"))].setdefault(n, []).append(i)
out, cache = [], {}
for (b, pub), vs in grp.items():
    pages = {s for il in vs.values() for i in il for s in idx.get(i, [])}
    if len(pages) != 1:
        continue
    slug = next(iter(pages)); p = P("data", "manga.v2", slug + ".yml")
    if not os.path.exists(p):
        continue
    y = cache.get(slug) or cache.setdefault(slug, yaml.load(open(p, encoding="utf-8"), L))
    known = {i for il in vs.values() for i in il if i in idx}
    ed = next((e for e in y["editions"] if known & {v.get("isbn13") for v in e["volumes"]}), None)
    if not ed:
        continue
    nums = [v["number"] for v in ed["volumes"] if isinstance(v.get("number"), int)]
    n = (max(nums) if nums else 0) + 1
    while n in vs:
        c = [i for i in vs[n] if i not in idx and i not in deny and not NG.search(rows[i]["title"])]
        if len(c) != 1:
            break
        r = rows[c[0]]
        out.append({"stem": slug, "isbn": c[0], "vol": n, "title": r["title"], "publisher": pub, "date": r.get("salesDate"),
                    "edition": ed.get("label"), "page_max": max(nums)})
        n += 1
json.dump(out, open(P(".cache", "preorders", "sibling-sweep.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
for o in out:
    print(o["stem"], o["edition"], f"頁max{o['page_max']}→{o['vol']}", o["isbn"], o["title"][:60], o["publisher"], o["date"], sep=" | ")
print(f"候補 {len(out)}冊 / {len({o['stem'] for o in out})}頁")
