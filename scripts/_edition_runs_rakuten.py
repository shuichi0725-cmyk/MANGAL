#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""元の記録(種2)に無く、どの頁にも出ていない版を、楽天の手元データから集める(2026-12-28)。読むだけ・外へは聞かない・約20秒。

版の割り当て表(edition-runs.tsv)は元の記録に在る本だけを見る。元の記録そのものに無い版(サユリ 全2巻・魔太郎がくる!! 全13巻 など)は
表からは見つからないので、「同じ題・同じ作者・どの頁にも無い」本を楽天の手元データから拾う。

  python scripts/_edition_runs_rakuten.py      # → docs/production-diagnostics/edition-runs/rakuten-only.tsv

種類: 元の版 = 頁のいちばん古い巻より3か月以上前に出た本 / 後の版・続き = それ以外(文庫の出し直し・抜けている巻など)。
★候補の一覧。同じ題の別の作品・続編が混ざるので、足す前に1件ずつ楽天の内容を見る。コンビニ版・特装版・謝恩価格本は外してある。
見て決めた本は data/seeds/outside-books.tsv に「足す」「足さない」で書く(どちらも、この一覧には二度と出ない)。
"""
import collections
import io
import os
import re
import sqlite3
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _book_facts as BF  # noqa: E402
import _edition_runs as E  # noqa: E402
import _outside_books as OB  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs", "production-diagnostics", "edition-runs", "rakuten-only.tsv")
BAD = re.compile(E.SPX.pattern + "|" + E.MOOKT.pattern + "|セット|全巻|BOX|ボックス|電子|アンソロジ|ガイド|画集|小説|ノベル|謝恩|remix|リミックス|"
                 "お買い?得|パック|傑作選|総集編", re.I)


def nf(t):
    return unicodedata.normalize("NFKC", t or "")


def base(t):
    """題から版の言葉と、最後の巻の番号だけを落とす(「6」「2」の付く続編を元の作品に混ぜない)"""
    t = E.EDW.sub("", nf(t)).strip()
    t = re.sub(r"\s*[（(]\s*(第|vol\.?|v\.)?\s*(\d+|[上中下])\s*(巻|集|部)?\s*[)）]\s*$", "", t)
    return E.nz(re.sub(r"\s+(第?\d+巻?|[上中下]巻?)$", "", t))


def num(t):
    m = re.search(r"[（(\s]\s*(?:第|vol\.?|v\.)?\s*(\d+|[上中下])\s*(?:巻|集|部)?\s*[)）]?\s*$", nf(t).strip())
    return ({"上": 1, "中": 2, "下": 3}.get(m[1]) or int(m[1])) if m else None


def month(d):
    m = re.match(r"(\d{4})-(\d\d)", d or "")
    return int(m[1]) * 12 + int(m[2]) if m else None


def main():
    RK, ND, env = BF.rakuten(), BF.ndl(), E.environment()
    kb = E._load("_kb3", os.path.join(ROOT, "scripts", "_audit-konbini-editions.py"))
    vols, title, by = collections.defaultdict(list), {}, collections.defaultdict(list)
    for n, ln in enumerate(io.open(os.path.join(ROOT, ".cache", "volume-flat.tsv"), encoding="utf-8")):
        if n:
            c = ln.rstrip("\n").split("\t")
            title[c[0]] = c[1]
            vols[c[0]].append((c[12], c[14], c[15][:7]))
    for s, t in title.items():
        by[base(t)].append(s)
    on = {v[1] for L in vols.values() for v in L if v[1]}
    con = sqlite3.connect(os.path.join(ROOT, ".cache", "db-v2.sqlite"))
    known = {r[0] for r in con.execute("select isbn13 from volumes where isbn13 is not null")}

    def names(i):
        return (BF.rakuten_names(RK[i]) if i in RK else set()) | (BF.ndl_names(ND[i]) if i in ND else set())

    D = OB.load()                                           # もう1冊ずつ見て決めた本(足す・足さない)は、その頁の候補に出さない(data/seeds/outside-books.tsv)
    done = {(s, b["ISBN"]) for s, L in D["add"].items() for b in L} | {(s, i) for s, N in D["no"].items() for i in N}
    who, G = {}, collections.defaultdict(list)
    for i, r in RK.items():
        if i in on or i in known or i in env["ex"] or not i.startswith("9784") or "001001" not in r[10]:
            continue
        P = by.get(base(r[0]))
        m = re.match(r"(\d{4})年(\d{1,2})?", r[9])
        if not P or not m or BAD.search(nf(" ".join((r[0], r[2], r[3])))) or kb.is_konbini(nf(f"{r[3]} {r[7]} {r[0]}")):
            continue
        a, d = names(i), f"{m[1]}-{int(m[2] or 12):02d}"       # 月の分からない本は、その年の終わりと見る(1月と見ると、後の巻を元の版と取り違える)
        for s in P:
            if (s, i) in done:
                continue
            if s not in who:
                who[s] = set().union(*[names(v[1]) for v in vols[s][:12] if v[1]] or [set()])
            near = [v for v in vols[s] if v[0] == str(num(r[0]) or 1) and month(v[2]) and (abs(month(v[2]) - month(d)) <= 3 if m[2] else v[2][:4] == m[1])]
            if a & who[s] and not near:                     # 同じ番号・3か月以内の本が在れば「同じ本の別の番号」
                G[(s, i[:7] if i[4] in "012345" else i[:9], E.nz(E.cut(nf(r[3]))))].append((num(r[0]), d, i, r))
    rows = []
    for (s, _, _), L in G.items():
        L.sort(key=lambda x: (x[0] or 0, x[1]))
        d0 = min([month(v[2]) for v in vols[s] if month(v[2])] or [10 ** 6])
        kind = "元の版" if min(month(x[1]) for x in L) < d0 - 2 else "後の版・続き"
        r = L[0][3]
        rows.append((kind, s, title[s], min([v[2] for v in vols[s] if v[2]] or [""]), str(len(vols[s])), nf(r[3]), nf(r[7]), str(len(L)),
                     " ".join(f"{x[0] or '-'}:{x[1]}:{x[2]}" for x in L)))
    rows.sort(key=lambda r: (r[0] != "元の版", -int(r[7]), r[1]))
    with io.open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write("種類\t頁\t題\t頁の始まり\t頁の巻数\tレーベル\t出版社\t冊数\t本(番号:日付:ISBN)\n")
        for r in rows:
            f.write("\t".join(r) + "\n")
    for k in ("元の版", "後の版・続き"):
        X = [r for r in rows if r[0] == k]
        print(f"{k}: {len({r[1] for r in X})}頁 {sum(int(r[7]) for r in X)}冊")
    print("→", os.path.relpath(OUT, ROOT))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
