#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""頁の巻がすべて別の1頁にも入っている層の検出器 (2026-12-06 新設 / 月次サニティ #38)。

★なぜ要るか (= カムイ外伝型の横展開 docs/production-diagnostics/split-mix-2026-12-06/):
  1つの作品が「第1部 / 第2部 / 全集だけ」の頁に割れていた(カムイ外伝)。調べると同じ形が2つの型で出た。
  ・FRAGMENT … 同じ作者 = 同じ作品の断片頁・二重頁(統合候補)。
      廃止したのに page-dedup.yml へ登録しなかった頁は、次のフル promote で**黙って復活**する
      (ワイルド7年別4頁 = 8/8 廃止→復活、U12 = 9/21 復活)。これもここに出る。
  ・FOREIGN  … 作者が重ならない = 同じ題の**別作品**の巻が大きい頁に混入している(光る風・姫・春日局 等)。
      ★統合してはいけない。混入巻を外す(別作品の頁へ移す)。
  #19(年サフィックス二重頁)/#33(同一slugファイル)は名前で見るので、名前の違う断片頁は見えない。

判定: ISBN 索引(.cache/isbn-page-index.json)で、頁 P の ISBN(2冊以上)がすべて別の頁 Q にも在る。
  作者の重なりで FRAGMENT / FOREIGN を分ける(対象の頁だけ manga.v2 を読む)。
  ★分類は目安: 混入で大きい頁の著者欄まで汚れていると FOREIGN が FRAGMENT に化ける(戦国自衛隊=森秀樹が田辺節雄頁の著者に入っていた)。
  ★索引が manga.v2 より古ければ先に `_exists.py --build` を回す(自動)。

使い方:
  python scripts/_audit-subset-pages.py        # 集計 + TSV
"""
from __future__ import annotations

import collections
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
IDX = ROOT / ".cache" / "isbn-page-index.json"
V2 = ROOT / "data" / "manga.v2"
OUT = ROOT / "docs" / "production-diagnostics" / "subset-pages.tsv"


def _load(slug):
    p = V2 / f"{slug}.yml"
    if not p.exists():
        return None
    try:
        return yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    except Exception:  # noqa: BLE001
        return None


def _names(d):
    out = set()
    for k in ("authors", "original_authors"):
        for a in (d.get(k) or []):
            n = re.sub(r"[\s　・.,＆&]|ダイナミック(・)?プロ|とダイナミックプロ", "", str(a.get("name") or ""))
            if n and n != "(unknown)":
                out.add(n)
    return out


def main():
    # ★頁ファイルの上書きではフォルダの更新時刻が動かない → ファイルごとの最新時刻で比べる(stat のみ・中身は読まない)
    newest = max((e.stat().st_mtime for e in os.scandir(V2) if e.name.endswith(".yml")), default=0)
    if not IDX.exists() or IDX.stat().st_mtime < newest:
        print("ISBN索引が manga.v2 より古い → 作り直す")
        subprocess.run([sys.executable, str(ROOT / "scripts" / "_exists.py"), "--build"], check=True)
    idx = json.loads(IDX.read_text(encoding="utf-8"))
    page = collections.defaultdict(set)
    for i, ps in idx.items():
        for p in ps:
            page[p].add(i)
    dd = {e["drop"] for e in ((yaml.safe_load((ROOT / "data" / "seeds" / "page-dedup.yml").read_text(encoding="utf-8")) or {}).get("dedup") or []) if e.get("drop")}
    rows = []
    for p, s in page.items():
        if len(s) < 2:
            continue
        cand = collections.Counter(q for i in s for q in idx[i] if q != p)
        for q, n in cand.items():
            if n != len(s):
                continue
            a, b = _load(p), _load(q)
            if a is None or b is None:
                continue
            na, nb = _names(a), _names(b)
            same = bool(na & nb) or any(x in y or y in x for x in na for y in nb)
            cls = "FRAGMENT" if same else "FOREIGN"
            if p in dd:
                cls = "RESURRECTED"   # page-dedup で落としたはずの頁が出ている
            rows.append((cls, p, q, len(s), len(page[q]), a.get("title") or "", "・".join(sorted(na))[:40],
                         b.get("title") or "", "・".join(sorted(nb))[:40]))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8", newline="") as f:
        f.write("class\tpage\tcontained_in\tpage_isbns\tother_isbns\tpage_title\tpage_authors\tother_title\tother_authors\n")
        for r in sorted(rows):
            f.write("\t".join(map(str, r)) + "\n")
    c = collections.Counter(r[0] for r in rows)
    print(f"RESURRECTED {c['RESURRECTED']} / FRAGMENT {c['FRAGMENT']} / FOREIGN {c['FOREIGN']}  → {OUT.relative_to(ROOT)}")
    for r in sorted(rows):
        print("  " + "\t".join(map(str, r[:6])))


if __name__ == "__main__":
    main()
