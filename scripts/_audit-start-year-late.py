#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""始まりの年が、載っている最古の巻より後になっている層の検出器 (2026-12-25 新設 / 月次サニティ #41・らーめん再遊記型)。

★なぜ要るか:
  予約の巻(2026年)だけで作った予約頁に、後から前の巻(1巻=2020年 など)を足すと、始まりの年が
  作った時の年のまま残っていた(実測207頁。らーめん再遊記=2020年始まりが2026年)。
  年は「作者の年表」「年のページ」「一覧の年のしぼり込み」に使うので、作品が別の年に並ぶ。
  promote の予約頁の合流に手当てを入れた(2026-12-25)= ここが増えたら、別の経路で同じ型が出ている。

判定: year_started > 頁の全部の版の巻の最古の発売年。
  ★逆向き(始まりの年の方が早い)は、連載開始年を手で入れた頁や先頭の巻の欠けなので、ここでは見ない。

使い方:
  python scripts/_audit-start-year-late.py        # 集計 + TSV(約20秒)
"""
from __future__ import annotations

import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent.parent
V2 = ROOT / "data" / "manga.v2"
PP = ROOT / "data" / "seeds" / "preorder-pages"
OUT = ROOT / "docs" / "production-diagnostics" / "start-year-late.tsv"

RE_YS = re.compile(r"^year_started: '?(\d{4})", re.M)
RE_RD = re.compile(r"release_date: '?(\d{4})")
RE_SLUG = re.compile(r"^slug: (.+)$", re.M)
RE_TITLE = re.compile(r"^title: (.+)$", re.M)


def _get(rx, text: str) -> str:
    m = rx.search(text)
    return m.group(1).strip().strip("'\"") if m else ""


def one(name: str):
    """遅れている頁だけ (ファイル名, slug, 題, 始まりの年, 最古の巻の年) を返す。"""
    text = (V2 / name).read_text(encoding="utf-8")
    m = RE_YS.search(text)
    years = [int(x) for x in RE_RD.findall(text)]
    if not m or not years or int(m.group(1)) <= min(years):
        return None
    return name[:-4], _get(RE_SLUG, text), _get(RE_TITLE, text), int(m.group(1)), min(years)


def main():
    names = sorted(p.name for p in V2.glob("*.yml"))
    with ProcessPoolExecutor(6) as ex:
        rows = [r for r in ex.map(one, names, chunksize=800) if r]
    preorder = {p.stem for p in PP.glob("*.yml")}
    rows.sort(key=lambda r: (r[4] - r[3], r[0]))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8", newline="\n") as f:
        f.write("file\tslug\ttitle\tyear_started\tfirst_volume_year\tpreorder_page\n")
        for r in rows:
            f.write("\t".join(map(str, r)) + f"\t{'yes' if r[0] in preorder else ''}\n")
    n = sum(r[0] in preorder for r in rows)
    print(f"LATE {len(rows)}(うち予約頁 {n}) / 走査 {len(names):,}頁  → {OUT.relative_to(ROOT)}")
    for r in rows[:20]:
        print("  " + "\t".join(map(str, r)))


if __name__ == "__main__":
    main()
