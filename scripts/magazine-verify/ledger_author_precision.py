#!/usr/bin/env python3
"""(2026-12-13 新設) 作者記事(wiki-author)の当たり率 = MADB初出/MADB目次/作品記事/人の裁定 と比べる(作者記事自身は相手に入れない)。
使い方: python scripts/magazine-verify/ledger_author_precision.py data/seeds/magazine-evidence/wiki-author.jsonl [古い版.jsonl ...]"""
import importlib.util, json, os, sys
from collections import Counter
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout.reconfigure(encoding="utf-8"); os.chdir(ROOT)
spec = importlib.util.spec_from_file_location("ml", os.path.join(ROOT, "scripts", "_magazine-ledger.py"))
ml = importlib.util.module_from_spec(spec); spec.loader.exec_module(ml)
REF = ("madb-shoshutsu", "madb-mokuji", "wiki-article", "manual")
src = {k: ml.read_source(k) for k in REF}
def ref_of(s):
    st = set()
    for k in REF:
        rec = src[k][0].get(s)
        if not rec: continue
        hs = ml.clean_hits(rec[1])
        if not hs: continue
        use = [h for h in hs if h.get("main")] if k == "madb-mokuji" else [h for h in hs if not h.get("sub")]
        if k == "madb-shoshutsu":
            use = hs[:1] if len(hs) == 1 or hs[0]["n"] > hs[1]["n"] else [h for h in hs if h["n"] == hs[0]["n"]]
        st |= {h["mag"] for h in use if not h["mag"].startswith("?")}
    return st
for name in sys.argv[1:]:
    rows = [json.loads(l) for l in open(name, encoding="utf-8")][1:]
    c = Counter(); how = Counter()
    for r in rows:
        prim = [h for h in r["hits"] if not h.get("sub")]
        if not prim: continue
        st = ref_of(r["slug"])
        if len(st) != 1: continue
        ok = prim[0]["mag"] in st
        c["一致" if ok else "不一致"] += 1; how[(prim[0].get("how", "?"), ok)] += 1
    n = sum(c.values())
    print(os.path.basename(name), "誌あり", sum(1 for r in rows if r["hits"]), "比べられた", n, f"一致率 {c['一致']/n:.1%}", dict(how))
