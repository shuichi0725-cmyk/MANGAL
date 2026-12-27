#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""寄せ集めの本(アンソロジー)の番人(月次サニティ #43)。 読むだけ・本番には書かない・外へは聞かない。

背景: 寄せ集めの本は載せない(CLAUDE.md 掲載対象)。 題に「アンソロジー」と在る物は入り口で外れるが、題に出ない本が多く、
  2026-12-27 の総点検で 1,091頁を外した。 決め手は国会図書館の作者欄だった:
    「○○ [ほか]著」= 同じ役の人が4人以上いる本(目録の決まり)/ 4人以上の名前が並ぶ /「○○編」だけで作者の名前が無い
  新しい頁は国会図書館に本が入る前に作られるので、後から分かる。 月に1回ここで拾う。
見る物: 頁の巻のうち、国会図書館に記録の在る巻の半分以上が上の形の頁。
  残すと決めた頁(学習まんが・1人の原作を何人かで漫画にした本 など)= docs/production-diagnostics/anthology-credits-ack.tsv(stem と理由)
外し方: 中身を見て、寄せ集めなら 予約頁=data/seeds/preorder-pages から外して preorder-deny.jsonl / ほか=non-manga-drop.yml(鍵が別の作品と
  重なる時は company-nonmanga-drop.json)。 残すなら ack に1行。 ★自動では外さない(1人の選集・学習まんがが混ざる)。

  python scripts/_audit-anthology-credits.py           # 約40秒 → docs/production-diagnostics/anthology-credits.tsv
"""
import collections
import csv
import gzip
import io
import json
import os
import re
import sys
from concurrent.futures import ProcessPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
MV2 = P("data", "manga.v2")
OUT = P("docs", "production-diagnostics", "anthology-credits.tsv")
ACK = P("docs", "production-diagnostics", "anthology-credits-ack.tsv")

_DRAW = r"(共?著|漫画|まんが|マンガ|作画|画|作|絵|イラスト|執筆|\[著\]|コミック)"
_ETC = re.compile(r"(ほか|他)\s*\]?\s*[\[\]]*\s*" + _DRAW + r"|(ほか|他)共?著|ほか\]?著")
_NOT_DRAW = re.compile(r"(原作|原案|協力|監修|キャラクター|脚本|シナリオ|解説|訳|デザイン|構成|制作|企画)\]?$")
_EDIT = re.compile(r"編集?$|編集部|編\]?$")


def kinds(creators) -> set:
    roles = [x.strip() for x in creators or [] if x and not _NOT_DRAW.search(x.strip())]
    k = set()
    if any(_ETC.search(x) for x in roles):
        k.add("ほか")
    if any(len(re.split(r"[,、，]\s*", re.sub(r"\s*(共?著|漫画|まんが|作画|画|作|絵)$", "", x))) >= 4 for x in roles):
        k.add("4人以上")
    if roles and all(_EDIT.search(x) for x in roles):
        k.add("編だけ")
    return k


def page(fn):
    s = io.open(os.path.join(MV2, fn), encoding="utf-8").read()
    t = re.search(r"^title: (.*)$", s, re.M)
    a = re.search(r"^authors:\n((?:[- ].*\n)+)", s, re.M)
    return (fn[:-4], (t[1] if t else "").strip().strip("'\""), "・".join(x.strip("'\"") for x in re.findall(r"name: (.+)", a[1]))[:60] if a else "",
            re.findall(r"^\s+isbn13: '?(\d{13})'?", s, re.M))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    nd = {}
    with gzip.open(P(".cache", "ndl-dump", "all.jsonl.gz"), "rt", encoding="utf-8") as g:
        for l in g:
            r = json.loads(l)
            dc = r.get("dc_creator")
            if dc:
                for i in r.get("isbn") or []:
                    nd.setdefault(i, dc)
    ack = {r[0]: r[1] for r in csv.reader(io.open(ACK, encoding="utf-8"), delimiter="\t") if len(r) > 1} if os.path.exists(ACK) else {}
    fs = sorted(f for f in os.listdir(MV2) if f.endswith(".yml"))
    with ProcessPoolExecutor(min(12, os.cpu_count() or 4)) as ex:
        pages = list(ex.map(page, fs, chunksize=300))
    rows, n_ack = [], 0
    for stem, title, au, isbns in pages:
        known = [i for i in dict.fromkeys(isbns) if i in nd]
        hit = [(i, kinds(nd[i])) for i in known]
        hit = [(i, k) for i, k in hit if k]
        if not hit or len(hit) * 2 < len(known):
            continue
        if stem in ack:
            n_ack += 1
            continue
        ks = collections.Counter(x for _, k in hit for x in k)
        rows.append([stem, title, au, f"{len(hit)}/{len(known)}", "・".join(f"{a}{b}" for a, b in ks.most_common()), " / ".join(nd[hit[0][0]])[:120], hit[0][0]])
    old = {r[0] for r in csv.reader(io.open(OUT, encoding="utf-8"), delimiter="\t")} if os.path.exists(OUT) else set()
    with io.open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write("\t".join(["stem", "題", "頁の作者", "当たった巻/記録の在る巻", "形", "国会図書館の作者欄", "ISBN"]) + "\n")
        for r in rows:
            f.write("\t".join(x.replace("\t", " ") for x in r) + "\n")
    new = [r for r in rows if r[0] not in old]
    print(f"寄せ集めの疑い {len(rows)} 頁(残すと決めた {n_ack} 頁は除く)/ 前回に無かった {len(new)} 頁 → {os.path.relpath(OUT, ROOT)}")
    for r in new[:20]:
        print("  ", r[0][:40], "|", r[1][:30], "|", r[3], r[4], "|", r[5][:60])


if __name__ == "__main__":
    main()
