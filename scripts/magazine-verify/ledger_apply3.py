#!/usr/bin/env python3
"""連載誌の空欄埋め / 食い違いの是正を、根拠台帳(magazine-evidence)から同じ規則で(2026-12-13 新設・ledger_apply2 の後継)。
使い方: python scripts/magazine-verify/ledger_apply3.py blank|conflict [--apply]
  blank = 連載誌が空欄で強い根拠がある頁を埋める / conflict = 表示と強い根拠が違う頁を直す。
  候補表 = docs/production-diagnostics/magazine-ledger-apply3-<mode>.tsv。 反映は書いた頁を _reflect-targeted.py --only-file で
  (★--push を使わず手で add = public/data/anniversaries.json を巻き込まない)。 書いた件数と索引で変わった頁数を必ず照合。
規則: 強い根拠が1誌にそろう / 誌の出版社=頁の出版社 / 注記(出張・移籍・読み切り・再掲載 等)なし /
  根拠1つの時: wiki-list だけ・MADB目次1回だけ は使わない、 wiki-author / wiki-magazine だけ は誌ごとの当たり率が90%以上(10件以上)。
当たり率 = ①MADB/作品記事/人の裁定と比べた率(10件以上) または ②作者記事と雑誌の記事の相互一致率(10件以上) のどちらかが90%以上。
 人の訂正(source が ledger3 以外の magazine-corrections)がある頁は触らない。"""
import importlib.util, json, os, re, sys, shutil, datetime
from collections import Counter, defaultdict
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); SP = os.path.join(ROOT, "docs", "production-diagnostics")
sys.stdout.reconfigure(encoding="utf-8"); os.chdir(ROOT)
spec = importlib.util.spec_from_file_location("ml", os.path.join(ROOT, "scripts", "_magazine-ledger.py"))
ml = importlib.util.module_from_spec(spec); spec.loader.exec_module(ml)
import yaml
MODE = sys.argv[1]  # blank / conflict
pages = ml.load_pages()
src = {k: ml.read_source(k) for k, _, _ in ml.SOURCES}
corr = (yaml.safe_load(open("data/seeds/magazine-corrections.yml", encoding="utf-8")) or {}).get("corrections") or {}
REF = ("madb-shoshutsu", "madb-mokuji", "wiki-article", "manual")
def main_hits(k, slug):
    rec = src[k][0].get(slug)
    if not rec: return []
    hs = ml.clean_hits(rec[1])
    if not hs: return []
    use = [h for h in hs if h.get("main")] if k == "madb-mokuji" else [h for h in hs if not h.get("sub")]
    if k == "madb-shoshutsu":
        use = hs[:1] if len(hs) == 1 or hs[0]["n"] > hs[1]["n"] else [h for h in hs if h["n"] == hs[0]["n"]]
    return use
def one(k, s):
    mm = {h["mag"] for h in main_hits(k, s) if not h["mag"].startswith("?")}
    return next(iter(mm)) if len(mm) == 1 else None
prec_ref = {k: defaultdict(Counter) for k in ("wiki-author", "wiki-magazine")}
prec_x = {k: defaultdict(Counter) for k in ("wiki-author", "wiki-magazine")}
for k in prec_ref:
    o = "wiki-magazine" if k == "wiki-author" else "wiki-author"
    for s in src[k][0]:
        m = one(k, s)
        if not m: continue
        st = set()
        for r in REF: st |= {h["mag"] for h in main_hits(r, s) if not h["mag"].startswith("?")}
        if len(st) == 1: prec_ref[k][m]["ok" if m in st else "ng"] += 1
        m2 = one(o, s)
        if m2: prec_x[k][m]["ok" if m2 == m else "ng"] += 1
def good(k, m):
    for P in (prec_ref, prec_x):
        c = P[k].get(m, Counter()); n = c["ok"] + c["ng"]
        if n >= 10 and c["ok"] / n >= 0.9: return True, f"{'照合' if P is prec_ref else '相互'}{c['ok']}/{n}"
    c1 = prec_ref[k].get(m, Counter()); c2 = prec_x[k].get(m, Counter())
    return False, f"照合{c1['ok']}/{c1['ok']+c1['ng']} 相互{c2['ok']}/{c2['ok']+c2['ng']}"
NOTE = re.compile(r"出張|移籍|読み切り|読切|番外|増刊|特別編|ゲスト|試し読み|先行|再掲|再録")
c = Counter(); out = []
for slug, pg in pages.items():
    cur = pg["mag"]
    if MODE == "blank" and cur: continue
    if MODE == "conflict" and not cur: continue
    E = ml.evidence_of(slug, src); st = E["strong"]
    if not st: continue
    if MODE == "conflict" and cur in st: continue
    c["対象"] += 1
    cc = corr.get(slug)
    if cc and not str(cc.get("source", "")).startswith("ledger3"): c["対象外:人の訂正あり"] += 1; out.append(("対象外:人の訂正", slug, pg["title"], cur, "/".join(st), str(cc.get("source")), "")); continue
    if cc: c["保留:台帳由来の訂正が既にある"] += 1; out.append(("保留:台帳由来の訂正あり", slug, pg["title"], cur, "/".join(st), str(cc.get("source")), "")); continue
    keys = list(st)
    if any(k.startswith("?") for k in keys): c["保留:マスタに無い誌を含む"] += 1; continue
    if len(keys) != 1: c["保留:根拠が割れる"] += 1; continue
    m = keys[0]; srcs = sorted(set(E["by_src"][m]))
    refs = []
    for k in srcs: refs += [f"{k}: {h.get('ref') or h.get('raw')}" for h in main_hits(k, slug) if h["mag"] == m]
    why, pinfo = "", ""
    if ml.MAG.get(m, {}).get("publisher") != pg["pub"]: why = "出版社不一致"
    elif len(srcs) == 1:
        k = srcs[0]
        if k == "wiki-list": why = "一覧だけ"
        elif k == "madb-mokuji" and all((h.get("n") or 0) <= 1 for h in main_hits(k, slug) if h["mag"] == m): why = "目次1回だけ"
        elif k in prec_ref:
            ok, pinfo = good(k, m)
            if not ok: why = "当たり率"
        if not why and any(NOTE.search(x) for x in refs): why = "注記"
    k2 = "直す" if not why else "保留:" + why
    c[k2] += 1
    out.append((k2, slug, pg["title"], cur or "", m, "+".join(srcs) + (f"[{pinfo}]" if pinfo else ""), " | ".join(refs)[:220]))
print(MODE, dict(c))
fix = [o for o in out if o[0] == "直す"]
print("直す 根拠:", Counter(re.sub(r"\[.*", "", o[5]) for o in fix).most_common(6))
if MODE == "conflict": print("誌の組:", [(ml.magname(a), ml.magname(b), n) for (a, b), n in Counter((o[3], o[4]) for o in fix).most_common(15)])
else: print("誌:", [(ml.magname(m), n) for m, n in Counter(o[4] for o in fix).most_common(12)])
with open(os.path.join(SP, f"magazine-ledger-apply3-{MODE}.tsv"), "w", encoding="utf-8", newline="\n") as f:
    f.write("判定\tslug\t題\t今の表示\t根拠の誌\t根拠\t抜粋\n")
    for o in out: f.write("\t".join(o) + "\n")
if "--apply" in sys.argv:
    today = datetime.date.today().isoformat()
    bak = os.path.join(ROOT, ".cache", f"magazine-corrections-bak-{today.replace('-', '')}-{MODE}.yml")
    shutil.copy("data/seeds/magazine-corrections.yml", bak)
    with open("data/seeds/magazine-corrections.yml", "a", encoding="utf-8", newline="\n") as f, \
         open("data/seeds/magazine-fix-changelog.jsonl", "a", encoding="utf-8", newline="\n") as lg:
        for k, slug, t, cur, m, srcs, refs in fix:
            s0 = re.sub(r"\[.*", "", srcs)
            ev = f"{refs[:200]}。旧値 {cur or '空'}"
            f.write(f"  {json.dumps(slug, ensure_ascii=False)}:\n    magazine: {m}\n    source: ledger3:{s0}\n    evidence: {json.dumps(ev, ensure_ascii=False)}\n    added_at: '{today}'\n")
            lg.write(json.dumps({"op": "magazine-correct", "slug": slug, "title": t, "before": cur or None, "after": m, "evidence": ev,
                                 "source": "ledger3:" + s0, "at": today, "backup": os.path.relpath(bak, ROOT).replace("\\", "/"),
                                 "note": f"12/13 ユーザ「順番にすすめて」= {'空欄の残り(当たり率を相互一致でも測る)' if MODE == 'blank' else '表示と強い根拠の食い違い'}"}, ensure_ascii=False) + "\n")
    d = yaml.safe_load(open("data/seeds/magazine-corrections.yml", encoding="utf-8"))["corrections"]
    bad = [k for k in d if not isinstance(k, str)]
    print("書いた", len(fix), "控え", bak, "★文字列でないキー", bad)
