#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""月次の点検 #44: 元の記録(種2)に在るのに、頁に出ていない版・本が無いか(度胸星型・2026-12-28)。

■ 型
  頁を作る道具は、同じ種類(通常版どうし・文庫版どうし)の版を1つのタブに畳み、巻の番号1つにつき1冊だけを残す。
  負けた本は記録も残さず捨てられていたので、「元の版(2000年 小学館)が消えて出し直し(2007年 講談社)だけが出ている」頁が
  約750、ほかの版が出ていない頁が約2,700あった。目で見ても「無い物」は見えないので、機械で名指しする。
■ 見るもの
  - 「元の版が出ていない」「2つの版が混ざっている」の新しい行(出れば直す)
  - 最後の「今の頁に出ていない本 N冊」の内わけに、理由の無い本が増えていないか
■ 直し方
  python scripts/_edition_runs.py refresh --write   # 表 data/seeds/edition-runs.tsv を作り直す(試し作りで変になる頁は自動で外れる)
  → .cache/edition-runs/changed.txt の頁を _reflect-targeted.py --only-file で作り直す
  初回(3,243頁)は 2026-12-28 に済み。1頁だけちがう扱いにしたい時は data/seeds/edition-runs-rulings.tsv に1行。

出力: docs/production-diagnostics/edition-runs-missing.tsv(全候補。種類・頁・出ていない版・今出ている版・確かさ)
使い方: python scripts/_audit-edition-runs.py [--no-scan]    # 約4分(--no-scan = 元の記録の集め直しをしない・約1分)
"""
import subprocess
import sys
from pathlib import Path

R = Path(__file__).resolve().parent / "_edition_runs.py"
if __name__ == "__main__":
    for c in (["plan"] if "--no-scan" in sys.argv else ["scan", "plan"]):
        rc = subprocess.run([sys.executable, str(R), c]).returncode
        if rc:
            sys.exit(rc)
