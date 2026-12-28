#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""新装版・完全版・愛蔵版などが元作品と「別の頁」に割れている候補 (= 月次サニティ #39・2026-12-11 新設)。

★なぜ要るか(7人のシェイクスピア型):
  新装版などは種2で**別 series**(題に「第一部」「1972」「リアルガール」等が付く)・予約頁(preorder-pages)・
  源なし復元頁(source-pages)として入ってきやすく、それぞれが頁を作るので、元作品の頁とは**別の頁**になる。
  既存の検出器は頁の中(#7/#25/#26/#30)か ISBN の重なり(#38)しか見ないので、巻の重ならない別頁は見えない。
  2026-12-11 ユーザ報告「七人のシェイクスピア新装版が分裂してる。同型もありそう」→ 走査で17頁を是正
  (頭文字D新装版24巻 / ハヤテ完全版27巻 / テニス完全版Season2・3 / 女神さまっ新装版 ほか)。

判定(機械・保守的):
  頁 P の巻の楽天題(.cache/isbn-title-map.json)の**過半が「新装版/完全版/愛蔵版/復刻版/決定版/ワイド版/リマスター版/年度版…」**を名乗り、
  同じ筆頭著者の頁 Q(巻の過半が○○版でない)の題が、P の巻題から版の語と巻番号を除いたものと一致(EXACT)/前方一致(PREFIX)。
  ★取りこぼし: 英字題と和題の違い(DUEL MASTERS ⇔ デュエル・マスターズ愛蔵版)は拾えない。
  ★誤検出: 続編・外伝・別作(PREFIX に多い。仮面ライダーアマゾン=すがやみつる版 ⇔ 石ノ森1974完全版は別作)。
  確認済みの「別頁のままでよい」組は data/seeds/reissue-split-ack.tsv(reissue_slug<TAB>orig_slug<TAB>理由)で黙らせる。

是正(自動適用は禁止・1件ずつ楽天 caption 等で同じ作品と確かめる):
  - 元頁に版タブを足す = data/seeds/extra-editions.yml(既定。元頁のタブは変えない)
    / 元頁が edition-overrides で固定なら overrides の editions に足す(テニス型)
  - 別頁は page-dedup.yml へ drop(予約頁は preorder-pages から退役)+ slug-aliases.yml に 旧→元
  ★series-merge の separate_editions は元頁の他の sid まで割る(一騎当千で幽霊タブ)・ラベルが imprint になる=使わない。

出力: docs/production-diagnostics/reissue-split-pages.tsv
  python scripts/_audit-reissue-split-pages.py
"""
from __future__ import annotations

import io
import json
import os
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "production-diagnostics" / "reissue-split-pages.tsv"
ACK = ROOT / "data" / "seeds" / "reissue-split-ack.tsv"
MARK = re.compile(r"(新装改訂版|新装版|愛蔵版|完全版|復刻版|決定版|豪華版|ワイド版|リマスター版|年度版)")   # 後ろの2つ = 2026-12-28(俺節・青春鉄道)
MARKQ = re.compile(MARK.pattern.replace("|年度版", ""))   # 元の頁を外す時は年度版を数えない(青春鉄道の本編の頁は、並ぶ本の大半が年度版)


def nk(s: str) -> str:
    s = unicodedata.normalize("NFKC", s or "")
    s = re.sub(r"[\s・:：!！?？~〜\-ー―‐「」『』()（）\[\]【】<>〈〉.,、。]", "", s)
    return s.upper()


def first_author(v) -> str:
    if not v:
        return ""
    a = v[0]
    return nk(a.split("\t")[0] if isinstance(a, str) else a.get("name", ""))


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    pi_p = ROOT / ".cache" / "isbn-page-index.json"
    tm_p = ROOT / ".cache" / "isbn-title-map.json"
    if not pi_p.exists() or not tm_p.exists():
        print("★ISBN索引か題マップが無い → python scripts/_exists.py --build を先に")
        return 1
    pi = json.load(io.open(pi_p, encoding="utf-8"))
    tm = json.load(io.open(tm_p, encoding="utf-8"))
    idx = json.load(io.open(ROOT / "data" / "manga-list-index.json", encoding="utf-8"))
    f = idx["f"]
    si, ti, ai, pbi, yi, tvi = (f.index(k) for k in ("slug", "title", "authors", "publisher", "year_started", "total_volumes"))
    ack = set()
    if ACK.exists():
        for ln in io.open(ACK, encoding="utf-8"):
            p = ln.rstrip("\n").split("\t")
            if len(p) >= 2 and not ln.startswith("#"):
                ack.add((p[0], p[1]))

    page = {r[si]: (r[ti], first_author(r[ai]), r[pbi], r[yi], r[tvi]) for r in idx["d"]}
    isbns = defaultdict(list)
    for i, sl in pi.items():
        for s in sl:
            if s in page:
                isbns[s].append(i)
    by_au = defaultdict(list)
    for s, v in page.items():
        if v[1]:
            by_au[v[1]].append(s)

    def vol_titles(s):
        return [tm[i] for i in isbns.get(s, []) if tm.get(i)]

    rows = []
    for s, (t, a, pub, y, tv) in page.items():
        tl = vol_titles(s)
        if not tl or not a:
            continue
        marked = [x for x in tl if MARK.search(x)]
        if len(marked) * 2 < len(tl):
            continue
        mk = Counter(MARK.search(x).group(1) for x in marked).most_common(1)[0][0]
        base = nk(re.sub(r"[（(]\s*\d+\s*[)）].*$", "", MARK.sub("", marked[0])))
        base = re.sub(r"\d+$", "", base)
        st = nk(MARK.sub("", t))
        for q in by_au[a]:
            if q == s or (s, q) in ack:
                continue
            qt = nk(page[q][0])
            if len(qt) < 2:   # 2文字の題(俺節)は、題がぴったり同じ時だけ見る(前方一致は4文字から)
                continue
            qtl = vol_titles(q)
            if qtl and sum(1 for x in qtl if MARKQ.search(x)) * 2 >= len(qtl):
                continue
            exact = qt in (base, st)
            if exact or (len(qt) >= 4 and (base.startswith(qt) or st.startswith(qt))):
                rows.append(("EXACT" if exact else "PREFIX", mk, s, t, tv, pub, y, q, page[q][0], page[q][4], page[q][2], page[q][3], marked[0]))

    rows.sort(key=lambda r: (r[0], r[1], r[2]))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with io.open(OUT, "w", encoding="utf-8", newline="\n") as fo:
        fo.write("class\tmark\treissue_slug\treissue_title\tvols\tpub\tyear\torig_slug\torig_title\tvols\tpub\tyear\tsample_vol_title\n")
        for r in rows:
            fo.write("\t".join("" if x is None else str(x) for x in r) + "\n")
    c = Counter(r[0] for r in rows)
    print(f"新装版/完全版の別頁候補: EXACT {c.get('EXACT', 0)} / PREFIX {c.get('PREFIX', 0)}(確認済み除外 {len(ack)}組)")
    print(f"→ {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
