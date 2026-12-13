#!/usr/bin/env python3
"""台帳の穴(holes)を git に残す(2026-12-13 新設)。 CLAUDE.md 統合台帳の決まり3「大きめ作業後 holes 取り直し → git に永続化」の後半。

★なぜ要るか: `_intake-manifest-audit.py` は .cache/manifest-audit/holes.jsonl(gitignore)にしか書かない。
  これまでは手で gzip と集計を作っていた(12/13 朝・夕)= 手順を忘れると「.cache 置きっぱで消える」事故に戻る。

使い方:
  python scripts/_intake-manifest-audit.py      # 取り直し(約1分)
  python scripts/_holes-persist.py              # data/seeds/intake-manifest/holes-snapshot.jsonl.gz + holes-summary.json を書く(前回との差を表示)
  git add data/seeds/intake-manifest/holes-snapshot.jsonl.gz data/seeds/intake-manifest/holes-summary.json && commit
gzip は mtime=0 で書く(同じ中身なら同じバイト列 = git の差分にならない)。
"""
import datetime, gzip, io, json, os, sys
from collections import Counter

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, ".cache", "manifest-audit", "holes.jsonl")
MAN = os.path.join(ROOT, "data", "seeds", "intake-manifest")
GZ, SUM = os.path.join(MAN, "holes-snapshot.jsonl.gz"), os.path.join(MAN, "holes-summary.json")

if not os.path.exists(SRC):
    sys.exit("★.cache/manifest-audit/holes.jsonl が無い = 先に python scripts/_intake-manifest-audit.py")
data = open(SRC, "rb").read()
old = json.load(open(SUM, encoding="utf-8")) if os.path.exists(SUM) else {}
by_f, by_s, t0, n, nh = Counter(), Counter(), [], 0, 0
for ln in data.decode("utf-8").splitlines():
    if not ln.strip():
        continue
    r = json.loads(ln)
    n += 1
    hs = r.get("holes") or []
    if not hs:
        nh += 1
    for h in hs:
        by_f[h["field"]] += 1
        by_s[h["sev"]] += 1
        if h["sev"] == "T0":
            t0.append({"slug": r["slug"], "field": h["field"]})
buf = io.BytesIO()
with gzip.GzipFile(filename="", mode="wb", fileobj=buf, mtime=0, compresslevel=9) as g:
    g.write(data)
open(GZ, "wb").write(buf.getvalue())
new = {"generated_for": "data/manga.v2", "generated_at": datetime.date.today().isoformat(), "pages": n, "pages_no_holes": nh,
       "by_field": dict(by_f.most_common()), "by_severity": dict(by_s), "t0_blockers": t0}
json.dump(new, open(SUM, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"頁 {old.get('pages')}→{n} / 穴なし {old.get('pages_no_holes')}→{nh}")
for k in sorted(set(old.get("by_field", {})) | set(by_f), key=lambda k: -by_f.get(k, 0)):
    a, b = old.get("by_field", {}).get(k), by_f.get(k)
    if a != b:
        print(f"  {k}: {a} → {b}")
print(f"→ {os.path.relpath(GZ, ROOT)} / {os.path.relpath(SUM, ROOT)}")
