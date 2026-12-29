#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""sitemap生成 (= SEO②。週次蒸留のbuild後・r2-sync前に実行し out/ へ書く)

66k URL > 1ファイル上限(5万) → sitemapインデックス + 分割(4万URL/file)。
URL源 = data/manga-list-index.json(本番索引=掲載中の全slug) + 主要固定頁。
"""
import json, re, os, sys, math
sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://mangal-db.com"
OUT = os.path.join(ROOT, "out")
CHUNK = 40000

idx = json.load(open(os.path.join(ROOT, "data", "manga-list-index.json"), encoding="utf-8"))
f = idx["f"]; si = f.index("slug")
slugs = [r[si] for r in idx["d"]]
fixed = ["", "list", "browse", "about", "guide", "terms", "privacy", "contact",
         "column-ai-league", "sansedai-archive", "art-books",
         "tokushu", "rankings", "anime",  # ★2026-08-04 見直しで追加(日替わり特集ほか)
         "authors", "titles",  # ★2026-08-31 SEO(索引ハブ2本=クロール導線)
         "shinkan", "shinkan/this-week", "shinkan/next-month",  # ★2026-09-01 SEO(発売日の着地面)
         "color-manga", "gappon", "aizouban", "tokusouban",  # ★2026-09-06 版もの3面(color-mangaは従来から漏れていた)
         "genre"]  # ★2026-09-24 ジャンル目次頁(新設。/magazine /publisher /year と同格)
# ★動的ランディング面(2026-08-04 見直しで追加: canonical持ちの索引対象なのにsitemap漏れだった)
import yaml
dyn = []
# ★月別の新刊発売日ページ(2026-09-01 SEO): public/shinkan/{ym}.json が実在する月だけ(app/shinkan/[ym] と同じ源)
sk_dir = os.path.join(ROOT, "public", "shinkan")
if os.path.isdir(sk_dir):
    dyn += [f"shinkan/{fn[:-5]}" for fn in sorted(os.listdir(sk_dir)) if re.fullmatch(r"\d{4}-\d{2}\.json", fn)]
gy = yaml.safe_load(open(os.path.join(ROOT, "data", "genres.yml"), encoding="utf-8")) or {}
dyn += [f"genre/{k}" for k in gy]  # ジャンル32面
try:
    zv = json.load(open(os.path.join(ROOT, "data", "zenshuu-view.json"), encoding="utf-8"))
    dyn += [f"zenshuu/{c['key']}" for c in zv.get("collections", []) if c.get("key")]
except OSError:
    pass
ab_dir = os.path.join(ROOT, "data", "art-books")
if os.path.isdir(ab_dir):
    for fn in sorted(os.listdir(ab_dir)):
        if fn.endswith(".yml"):
            d = yaml.safe_load(open(os.path.join(ab_dir, fn), encoding="utf-8")) or {}
            if d.get("slug"):
                dyn.append(f"art-books/{d['slug']}")
try:
    ai = yaml.safe_load(open(os.path.join(ROOT, "data", "seeds", "ai-reviews.yml"), encoding="utf-8")) or []
    secs = ai.get("sections", ai) if isinstance(ai, dict) else ai
    dyn += [f"column-ai-league/{s['setsu']}" for s in secs if isinstance(s, dict) and s.get("setsu")]
except OSError:
    pass
# ★著者頁(≈40k 2026-08-31 SEO): build成果物 out/author/*.html の実在一覧が正
#   (lib/authors.ts のキー計算をPythonで再実装しない=ドリフトでsitemapが404を撒く型の根絶。
#    sitemap生成は build後・sync前の工程なので out/ は必ず在る)。
auth_dir = os.path.join(OUT, "author")
n_auth = 0
if os.path.isdir(auth_dir):
    for fn in sorted(os.listdir(auth_dir)):
        if fn.endswith(".html") and fn != "_empty.html":
            dyn.append(f"author/{fn[:-5]}")
            n_auth += 1
if n_auth == 0:
    print("★WARN: out/author が空 → 著者頁をsitemapに載せられない(build後に実行しているか?)")
# ★題名索引ハブ(2026-08-31 SEO): 頁割りは titles-pages.json が単一ソース(app/titles と共有)
try:
    tp = json.load(open(os.path.join(ROOT, "data", "titles-pages.json"), encoding="utf-8"))
    dyn += [f"titles/{k}" for k in tp.get("parts", {})]
except OSError:
    print("★WARN: data/titles-pages.json 無し → 題名索引をsitemapに載せられない")

# ★ハブ面(2026-09-04 SEO): 雑誌別/出版社別/年別(索引+各キー+分割頁) と ジャンル下位面(完結/年代)。
#   対象・閾値・頁割りは lib/hubs.ts が単一ソース → build成果物 out/ の実在HTMLから拾う(Pythonに再実装しない)。
def _walk_html(sub):
    base = os.path.join(OUT, sub)
    found = []
    if os.path.isfile(base + ".html"):
        found.append(sub)  # 索引頁 (/magazine 等)
    if os.path.isdir(base):
        for root, _dirs, files in os.walk(base):
            for fn in sorted(files):
                if fn.endswith(".html") and fn != "_empty.html":
                    rel = os.path.relpath(os.path.join(root, fn[:-5]), OUT).replace(os.sep, "/")
                    found.append(rel)
    return found
n_hub = 0
for sub in ("magazine", "publisher", "year"):
    got = _walk_html(sub)
    dyn += got
    n_hub += len(got)
# ジャンル下位面 = out/genre/<key>/<sub>.html (genre/<key>.html 自体は上で genres.yml から載せ済)
gsub = [u for u in _walk_html("genre") if u.count("/") >= 2]
dyn += gsub
n_hub += len(gsub)
if n_hub == 0:
    print("★WARN: out/ にハブ面(magazine/publisher/year/ジャンル下位)が無い → sitemapに載せられない(build後に実行しているか?)")
else:
    print(f"ハブ面 {n_hub} URL(雑誌/出版社/年/ジャンル下位)")

# ★アニメ季節頁(2026-09-18 SEO): out/anime/<season>.html 222面が sitemap 漏れだった。
#   「アニメ化」「原作漫画」の語を持つ実体のある面(最少でも作品3件)なのに Google へ渡せていなかった。
#   索引 /anime は fixed に載っているので、ここでは下位面だけ拾う(二重登録の回避 = 末尾に dedup が無いため)。
anime_sub = [u for u in _walk_html("anime") if "/" in u]
dyn += anime_sub
if anime_sub:
    print(f"アニメ季節頁 {len(anime_sub)} URL")
else:
    print("★WARN: out/anime/ に季節頁が無い → sitemapに載せられない(build後に実行しているか?)")

# ★著者索引の分割頁(2026-09-23): 旧 /authors は1枚8.6MBで GSC の登録リクエストが失敗 → /authors/<行>-<n> に分割。
#   頁割りは lib/kanaIndex.ts が単一ソース → out/authors/*.html の実在から拾う(索引 /authors は fixed に在る)。
authors_sub = [u for u in _walk_html("authors") if "/" in u]
dyn += authors_sub
if authors_sub:
    print(f"著者索引の分割頁 {len(authors_sub)} URL")
else:
    print("★WARN: out/authors/ に分割頁が無い → sitemapに載せられない(build後に実行しているか?)")

urls = [f"{SITE}/{p}" if p else SITE for p in fixed] + [f"{SITE}/{p}" for p in dyn] + \
    [f"{SITE}/manga/{s}" for s in slugs]

os.makedirs(OUT, exist_ok=True)
n_files = math.ceil(len(urls) / CHUNK)
for i in range(n_files):
    part = urls[i * CHUNK:(i + 1) * CHUNK]
    body = ['<?xml version="1.0" encoding="UTF-8"?>',
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for u in part:
        body.append(f"<url><loc>{u}</loc></url>")
    body.append("</urlset>")
    open(os.path.join(OUT, f"sitemap-{i+1}.xml"), "w", encoding="utf-8").write("\n".join(body))
index = ['<?xml version="1.0" encoding="UTF-8"?>',
         '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
for i in range(n_files):
    index.append(f"<sitemap><loc>{SITE}/sitemap-{i+1}.xml</loc></sitemap>")
index.append("</sitemapindex>")
open(os.path.join(OUT, "sitemap.xml"), "w", encoding="utf-8").write("\n".join(index))
print(f"sitemap: {len(urls):,} URL → sitemap.xml + {n_files}分割 → out/")
