# -*- coding: utf-8 -*-
"""サイトのコードがビルドの作業場所(staging)から読むファイルのうち、そこに無い物を返す(2026-12-27)。

なぜ: 読む側は無ければ黙って空を返すので、作業場所への足し忘れは頁の中身が欠けるだけで気づけない
      (題名索引・別名の索引・巻の表紙で3回起きた)。
使う所: _weekly-preflight.py(.cache/proddata)/ _deploy-feature.py(.cache/featdata)
"""
import glob
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# path.join(DATA_DIR, "…") の形で書かれていない読み方(lib/cornerData.ts の volCoverReader)
EXTRA = {"vc/00.json"}


def lacking(stage):
    """(読む名前の集まり, stage に無い名前の並び)"""
    need = set(EXTRA)
    for f in glob.glob(os.path.join(ROOT, "lib", "*.ts")):
        with open(f, encoding="utf-8") as fh:
            for m in re.findall(r'path\.join\(DATA_DIR((?:,\s*"[^"]+")+)\)', fh.read()):
                need.add("/".join(re.findall(r'"([^"]+)"', m)))
    if len(need) < 8:
        raise RuntimeError(f"読む名前を拾えていない({len(need)}種類)= lib/ の書き方が変わった。_site_inputs.py を直す")
    return need, sorted(n for n in need if not os.path.exists(os.path.join(stage, n)))
