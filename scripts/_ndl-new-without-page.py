#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""国会の新着のうち「ページにも除外簿にも無い本」を並べる(日次蒸留 手順12 B の後に打つ・読むだけ・2026-12-29 新設)

背景: `_distill_daily.py --plan` は「掲載可」の条件(紹介文・書影・著者よみ)がそろった本しか出さない。
予約の時に保留した新作(slug が作れない・よみが無い・仮の題)は、発売月を過ぎると楽天の収穫の窓から外れて
どこにも出なくなる。2026-12-29 に、そうして埋もれていた約80作を国会の新着から見つけた。

使い方:
  python scripts/_ndl-new-without-page.py [年] [--months 2026.11,2026.12(既定=前月から先ぜんぶ)] [--rakuten] [--all]
  python scripts/_ndl-new-without-page.py --seen "9784…,9784…" --kind "途中の巻(頁なし)"
  --rakuten を付けると、残った本を楽天に1件ずつ聞いて題・売り場・紹介文の有無を横に出す(1.1秒/件)。
  --seen = 見て決めた本に印を付ける(data/seeds/ndl-new-seen.tsv に1行ずつ)。次からは並ばない(--all で全部並ぶ)。
見方:
  特装版だけが出た本は、通常版がページに在るか確かめる(かみさまキツネとサラリーマン4 = 通常版も無かった)。
  足すと決めた新作は scripts/_preorder-gen-from-spec.py の表に書いて出す。載せない本は data/seeds/preorder-deny.jsonl へ。
"""
import datetime
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
if {"-h", "--help"} & set(sys.argv[1:]):
    print(__doc__)
    sys.exit(0)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
today = datetime.date.today()
year = next((a for a in sys.argv[1:] if re.fullmatch(r"\d{4}", a)), str(today.year))
if "--months" in sys.argv:
    months = set(sys.argv[sys.argv.index("--months") + 1].split(","))
else:   # 既定 = 前月から先ぜんぶ(国会の日付は奥付=翌月・翌年1月のこともある)
    prev = today.replace(day=1) - datetime.timedelta(days=1)
    ym = lambda t: tuple(int(x) for x in (re.findall(r"\d+", t) + ["0", "0"])[:2])
    months = {l.split("\t")[1] for l in open(P("data", "seeds", f"ndl-discovery-{year}.tsv"), encoding="utf-8") if l[:3] in ("978", "979")}
    months = {m for m in months if ym(m) >= (prev.year, prev.month)}
page = json.load(open(P(".cache", "isbn-page-index.json"), encoding="utf-8"))
out = set()
for f in ("preorder-deny.jsonl", "non-manga-drop.yml", "preorder-withdrawn.jsonl"):
    if os.path.exists(P("data", "seeds", f)):
        out |= set(re.findall(r"97[89]\d{10}", open(P("data", "seeds", f), encoding="utf-8").read()))
rows = [l.rstrip("\n").split("\t") for l in open(P("data", "seeds", f"ndl-discovery-{year}.tsv"), encoding="utf-8")]
rows = [r + [""] * (10 - len(r)) for r in rows if re.fullmatch(r"97[89]\d{10}", r[0]) and r[1] in months]
rest = [r for r in rows if r[0] not in page and r[0] not in out]
SEEN = P("data", "seeds", "ndl-new-seen.tsv")   # 見て決めた本の印(isbn13 / 見た日 / 決めた事 / 題)
seen = {l.split("\t")[0] for l in open(SEEN, encoding="utf-8")} if os.path.exists(SEEN) else set()
if "--seen" in sys.argv:
    ids = [i for i in re.split(r"[,\s]+", sys.argv[sys.argv.index("--seen") + 1]) if i]
    kind = sys.argv[sys.argv.index("--kind") + 1]
    title = {r[0]: r[5].replace("\t", " ") for r in rows}
    bad = [i for i in ids if i not in title]
    if bad:
        sys.exit(f"国会の新着に無い番号: {bad[:5]}")
    new = [i for i in ids if i not in seen]
    with open(SEEN, "a", encoding="utf-8", newline="\n") as g:
        for i in new:
            g.write(f"{i}\t{today}\t{kind}\t{title[i]}\n")
    print(f"印を付けた {len(new)}冊(前から在った {len(ids) - len(new)})")
    sys.exit(0)
known = [r for r in rest if r[0] in seen]
if "--all" not in sys.argv:
    rest = [r for r in rest if r[0] not in seen]
print(f"国会の新着 {'・'.join(sorted(months))}: {len(rows)}冊 / ページに在る {sum(r[0] in page for r in rows)} / 載せない表に在る {sum(r[0] in out and r[0] not in page for r in rows)} / 前に見て決めた {len(known)} / 残り {len(rest)}")
ask = None
if "--rakuten" in sys.argv:
    sys.path.insert(0, P("scripts"))
    from _lookup import _env, rakuten_live_retry
    env = _env()
    ask = lambda i: (rakuten_live_retry(env, isbn=i) or [{}])[0]
for r in rest:
    line = f"{r[0]} {r[1]} | {r[2]} {r[3][:24]} | {re.sub('&amp;', '&', r[5])[:60]} | {r[8][:40]}"
    if ask:
        x = ask(r[0])
        line += f" || 楽天 {x.get('title', '無し')[:50]} | {x.get('seriesName', '')[:18]} | {x.get('booksGenreId', '')} | 紹介文{'あり' if x.get('itemCaption') else '無し'}"
    print(line)
