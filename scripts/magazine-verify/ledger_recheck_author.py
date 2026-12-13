#!/usr/bin/env python3
# (2026-12-13 新設) 作者記事(wiki-author)を読み直した後に使う。 ★対象は added_at=2026-12-13 の訂正(別の日の分を確かめる時は条件を直す)。
"""今日(12/13)の台帳由来の訂正のうち、作者記事(wiki-author)を根拠に含むものを、読み直した台帳で確かめる。
 根拠が残らない(強い根拠にその誌が無い)訂正は取り消し候補。 --apply で訂正表から外し、台帳に記録。"""
import importlib.util, json, os, re, sys, shutil, datetime
from collections import Counter
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); SP = os.path.join(ROOT, ".cache")
sys.stdout.reconfigure(encoding="utf-8"); os.chdir(ROOT)
spec = importlib.util.spec_from_file_location("ml", os.path.join(ROOT, "scripts", "_magazine-ledger.py"))
ml = importlib.util.module_from_spec(spec); spec.loader.exec_module(ml)
import yaml
P = "data/seeds/magazine-corrections.yml"
corr = yaml.safe_load(open(P, encoding="utf-8"))["corrections"]
src = {k: ml.read_source(k) for k, _, _ in ml.SOURCES}
pages = ml.load_pages()
c = Counter(); bad = []
for slug, v in corr.items():
    s = str(v.get("source", ""))
    if not (s.startswith("ledger3") and "wiki-author" in s and str(v.get("added_at")) == "2026-12-13"): continue
    m = v.get("magazine")
    E = ml.evidence_of(str(slug), src)
    st = {k for k in E["strong"] if not k.startswith("?")}
    if m in st and len(st) == 1: c["残る(1誌)"] += 1
    elif m in st: c["残る(ほかの誌もある)"] += 1
    else:
        c["根拠が消えた"] += 1
        au = [h for h in ((src["wiki-author"][0].get(str(slug)) or ("", []))[1])]
        bad.append((str(slug), (pages.get(str(slug)) or {}).get("title"), m, "/".join(sorted(st)) or "なし", s))
print(dict(c))
for b in bad[:30]: print("  ×", b)
json.dump(bad, open(os.path.join(SP, "magazine-recheck-author-bad.json"), "w", encoding="utf-8"), ensure_ascii=False)
if "--apply" in sys.argv and bad:
    today = datetime.date.today().isoformat()
    bak = os.path.join(ROOT, ".cache", f"magazine-corrections-bak-{today.replace('-', '')}-recheck.yml")
    shutil.copy(P, bak)
    raw = open(P, encoding="utf-8").read()
    for slug, t, m, st, s in bad:
        pat = re.compile(r"(?m)^  " + "(?:" + re.escape(slug) + "|'" + re.escape(slug) + "'|\"" + re.escape(slug) + "\")" + r":\n(?:    .*\n)+")
        raw, n = pat.subn("", raw, count=0)
        if n != 1: sys.exit(f"★外せない {slug} n={n}(控えから戻す: {bak})")
    open(P, "w", encoding="utf-8", newline="\n").write(raw)
    with open("data/seeds/magazine-fix-changelog.jsonl", "a", encoding="utf-8", newline="\n") as lg:
        for slug, t, m, st, s in bad:
            lg.write(json.dumps({"op": "magazine-correct-revert", "slug": slug, "title": t, "before": m, "after": None, "source": s, "at": today,
                                 "backup": os.path.relpath(bak, ROOT).replace("\\", "/"),
                                 "note": f"作者記事の読み取りを締めた(直後30字は括弧の手前まで・空白の後に文字が続く題は別の題)→この誌の根拠が残らない。今の強い根拠={st}"}, ensure_ascii=False) + "\n")
    d = yaml.safe_load(open(P, encoding="utf-8"))["corrections"]
    print("外した", len(bad), "控え", bak, "残りキー", len(d), "文字列でないキー", [k for k in d if not isinstance(k, str)])
