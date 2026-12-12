# 成年すり抜け測定(MADB本単位の成年指定 × 本番頁)。2026-12-12 新設(ユーザ「1」=案A)。読み取りのみ。
# 使い方: python scripts/_audit-adult-madb-slipthrough.py  → docs/production-diagnostics/adult-madb-slipthrough.tsv
# ★新しい MADB raw を取り込んだら RAW を差し替えて再実行し、「全巻成年」の新規だけ裁定に回す(一括drop禁止・1件ずつ)。
# ★「全巻成年」でも頁の名義が別作品のことがある(sakura-2020=題一致で成年本が混入)。頁の _skey の series と巻の series が違う時は drop でなく巻だけ外す。
import re, sys, json, glob, os, collections, yaml
sys.stdout.reconfigure(encoding="utf-8")
RAW = ".cache/madb/metadata101-1.2.21.json"
def to13(s):
    s = re.sub(r"[^0-9Xx]", "", s)
    if len(s) == 13: return s
    if len(s) != 10: return None
    b = "978" + s[:9]; t = sum((1 if i % 2 == 0 else 3) * int(c) for i, c in enumerate(b))
    return b + str((10 - t % 10) % 10)
data = open(RAW, "rb").read()
adult, known = set(), set()
# 全レコードの ISBN(既知) と 成年の ISBN
for m in re.finditer(rb'"schema:isbn":\s*"([0-9Xx-]{10,17})"', data):
    i = to13(m.group(1).decode()); 
    if i: known.add(i)
for m in re.finditer("成年コミック".encode(), data):
    st = data.rfind(b"\n    {", 0, m.start()); en = data.find(b"\n    }", m.start())
    rec = data[st:en]
    for im in re.finditer(rb'"schema:isbn":\s*"([0-9Xx-]{10,17})"', rec):
        i = to13(im.group(1).decode())
        if i: adult.add(i)
print(f"MADB 既知ISBN {len(known):,} / 成年 {len(adult):,}", flush=True)
ov = yaml.safe_load(open("data/seeds/adult-overrides.yml", encoding="utf-8"))["overrides"]
ov_keep = {o["series_key"] for o in ov if o.get("force_adult") is False}
rows = []; C = collections.Counter()
for p in glob.glob("data/manga.v2/*.yml"):
    y = yaml.load(open(p, encoding="utf-8"), Loader=yaml.CSafeLoader)
    isb, imps = set(), set()
    for e in y.get("editions") or []:
        imps.add(e.get("imprint") or "")
        for vs in [e.get("volumes") or []] + [x.get("volumes") or [] for x in e.get("versions") or []]:
            for v in vs:
                if v.get("isbn13"): isb.add(str(v["isbn13"]))
    a = isb & adult
    if not a: continue
    k = isb & known
    stem = os.path.basename(p)[:-4]
    src = f"data/manga/{stem}.yml"
    skey = (yaml.load(open(src, encoding="utf-8"), Loader=yaml.CSafeLoader) or {}).get("_skey") if os.path.exists(src) else ""
    kind = "全巻成年" if len(a) == len(k) else ("過半成年" if len(a) * 2 > len(k) else "一部成年")
    kept = "非成年裁定済(force_adult:false)" if skey in ov_keep else ""
    C[kind + ("/" + kept if kept else "")] += 1
    rows.append((kind, kept, stem, y.get("slug"), y.get("title"), y.get("publisher"), "|".join(sorted(x for x in imps if x))[:60], len(a), len(k), len(isb), "adult_us" if y.get("adult_us") else ""))
for k, v in sorted(C.items()): print(v, k)
rows.sort()
out = "docs/production-diagnostics/adult-madb-slipthrough.tsv"
with open(out, "w", encoding="utf-8") as f:
    f.write("区分\t裁定\tstem\tslug\t題\t出版社\tレーベル\t成年巻\tMADB既知巻\t頁の巻\tadult_us\n")
    for r in rows: f.write("\t".join(map(str, r)) + "\n")
print("→", out, len(rows))
