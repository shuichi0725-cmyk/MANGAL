#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""元の記録(種2)に無い本の表 data/seeds/outside-books.tsv を読む(2026-12-28)。

■ なぜ要るか
  頁の版(タブ)は元の記録に在る本だけから作る。元の記録そのものに無い元の版(魔太郎がくる!! の1973年の全13巻 など)は、
  版の割り当て表(edition-runs.tsv)でも出せない。そこで「足してよい」と1冊ずつ決めた本をこの表に書き、
  scripts/_edition_runs.py(どの版の本かを決める)と scripts/_promote-bulk-v2.py(頁を作る)が、元の記録の本と同じように扱う。
■ 列
  頁(源のファイル名) / ISBN / 扱い / 種別 / 番号 / 札(上・下など) / 日付 / レーベル / 出版社 / 題 / 作者 / 元の記録 / 理由 / 記入日
  扱い: 足す   = 元の記録に無い本。版の割り当て表では「R + ISBN」という番号で出てくる。
                 番号が「日付順」の本は、巻の番号の無い本が並ぶ版(あの世の社会科見学 など)に混ぜて、日付の順に数える。
                 元の記録 = 同じ本なのに番号(ISBN)の無い記録。その記録の代わりにこの本を出す。
        番号   = 元の記録に在る本の、巻の番号だけを直す(前の巻が元の記録に無く、2巻が1巻と数えられていた など)
                 札を書くと、その本の札(番外編 など)にもなる
        足さない = 見て、足さないと決めた本(理由つき)。scripts/_edition_runs_rakuten.py の候補の一覧に二度と出ない
  後から元の記録に同じ ISBN の本が入ったら、「足す」の行は自然に使われなくなる(元の記録の方を使う)。
試す時は環境変数 MANGAL_OUTSIDE_BOOKS で別の表を指せる。
"""
import collections
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEED = os.path.join(ROOT, "data", "seeds", "outside-books.tsv")
COLS = ["頁", "ISBN", "扱い", "種別", "番号", "札", "日付", "レーベル", "出版社", "題", "作者", "元の記録", "理由", "記入日"]
_D = None


def load():
    """→ dict(add={頁: [行]}, num={頁: {ISBN: 番号}}, tag={頁: {ISBN: 札}}, no={頁: {ISBN: 理由}}, pub={ISBN: 出版社})。行の「番号」は数(日付順 = 0)、「元の記録」は集まり"""
    global _D
    if _D is None:
        _D = dict(add=collections.defaultdict(list), num=collections.defaultdict(dict), tag=collections.defaultdict(dict), no=collections.defaultdict(dict), pub={})
        p = os.environ.get("MANGAL_OUTSIDE_BOOKS") or SEED
        if os.path.exists(p):
            with open(p, encoding="utf-8") as f:
                head = next(f).rstrip("\n").split("\t")
                for ln in f:
                    b = dict(zip(head, ln.rstrip("\n").split("\t")))
                    if b.get("扱い") == "足す":
                        b["番号"] = int(b["番号"]) if b["番号"].isdigit() else 0
                        b["元の記録"] = set(b["元の記録"].split())
                        _D["add"][b["頁"]].append(b)
                        if b["出版社"]:
                            _D["pub"][b["ISBN"]] = b["出版社"]
                    elif b.get("扱い") == "番号":
                        _D["num"][b["頁"]][b["ISBN"]] = int(b["番号"])
                        if b["札"]:
                            _D["tag"][b["頁"]][b["ISBN"]] = b["札"]
                    elif b.get("扱い") == "足さない":
                        _D["no"][b["頁"]][b["ISBN"]] = b["理由"]
    return _D
