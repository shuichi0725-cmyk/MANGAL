#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""題の言葉の規則だけで外れている作品の洗い出し(2026-12-25 ユーザ「洗い出して」)。読むだけ・本番には書かない。

背景: `_promote-bulk-v2.py` は、題に決まった言葉が入っているだけで外す(DROP_TITLE_CONTAINS_PATTERNS「の秘密」「大百科」「画集」ほか・
  DROP_TITLE_PREFIX_PATTERNS「映画」「劇場版」ほか)。 ふつうの漫画の題にも使う言葉なので、『キテレツ大百科』『宝石商リチャード氏の謎鑑定』
  『映画大好きポンポさん』のような本当の漫画まで外れていた(「漫画集」「怪画集」は「画集」に部分一致して外れる)。

  python scripts/_audit-title-word-drops.py            # 証拠を集めて .cache/title-word-drops.json と TSV を作る(約20秒)
  python scripts/_gen-title-word-review.py             # その結果から、ユーザに見せる表(HTML)を作る

★副題(種2の subtitle)で外す規則 DROP_SUBTITLE_PATTERNS も同じ型なので一緒に見る(2026-12-25: 田邊剛が小説を漫画にした『インスマスの影』が
  シリーズ名「ラヴクラフト傑作集」で外れていた)。

★数える相手は「元ページ(data/manga)が在る作品」だけ。 元ページの無い作品は、この規則が無くても出ない
  (1巻だけの本で、まだ頁を作っていない物 = 種2全体で約7万冊ある別の話。 割合を比べて確かめた: 2026-12-25)。
証拠(どれも手元の控え = 外部へは出ない):
  種2(作者・巻・レーベル・成年の点) / 国会図書館の全件データ(NDLC Y84・NDC 726.1 = 漫画、KC486・726.101 = 漫画の研究本) /
  楽天の控え(ジャンル 001001=漫画・叢書名・紹介文) / 今のISBN索引と一覧(もう載っていないか) / コンビニ版の見分け表
判定: data/seeds/title-word-rulings.tsv(元ページの名前 → 載せる/外したまま/迷う + 種類・そろえた後の巻数・理由)。 表に無い物 = 「未判定」
  = 月次で見るのはこの数(★0 を保つ。 新しい漫画が黙って外れていないかの番人)。
  同じ表の下の方、src が「-」で始まる行 = 元ページの無い作品(新しくページを作る候補)。 この道具は読み飛ばす(表を作る道具だけが使う)。
出力: docs/production-diagnostics/title-word-drops.tsv(1行 = 1作品。 前回との差を最後に出す)
"""
import collections
import concurrent.futures as cf
import csv
import gzip
import importlib.util
import io
import json
import os
import re
import sqlite3
import sys
import time
import unicodedata

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
OUT_JSON = P(".cache", "title-word-drops.json")
OUT_TSV = P("docs", "production-diagnostics", "title-word-drops.tsv")
RULINGS = P("data", "seeds", "title-word-rulings.tsv")
# ふつうの漫画の題にも使う言葉(= 洗い出しの芯)。 ほかの言葉(アンソロジー・傑作選・総集編 ほか)は、過去の裁定どおり名前のとおりの本
ORDINARY = {"の秘密", "の謎", "考察", "大百科", "大事典", "大研究", "必勝法", "ナビゲーション", "うちあけ話", "解体新書", "攻略本", "完全攻略"}
ISBN = re.compile(r"97[89]\d{10}")


def norm(s):
    s = unicodedata.normalize("NFKC", str(s or "")).lower()
    return re.sub(r"[\s・･.,、。!！?？~〜～\-‐―–—「」『』()（）\[\]【】☆★♪♡❤❣:：/／=＝'’\"”“]", "", s)


def patterns(name):
    """規則の言葉は本物(promote)から読む = 写しを持たない"""
    src = io.open(P("scripts", "_promote-bulk-v2.py"), encoding="utf-8").read()
    i = src.index(name + " = [")
    return re.findall(r'"([^"]+)"', re.sub(r"#.*", "", src[i:src.index("\n]", i)]))


def konbini():
    sp = importlib.util.spec_from_file_location("kb", P("scripts", "_audit-konbini-editions.py"))
    src = io.open(sp.origin, encoding="utf-8").read()
    i = src.index("HIGH = re.compile(")
    j = src.index("re.I)", i) + 5
    ns = {"re": re}
    exec(src[i:j], ns)
    return ns["HIGH"]


def src_pages():
    """元ページ(data/manga)の題と鍵。 1枚の頭だけ読む(約7万枚・8本並べる)"""
    d = P("data", "manga")
    names = [e.name for e in os.scandir(d) if e.name.endswith(".yml")]

    def one(n):
        with open(os.path.join(d, n), "rb") as g:
            t = g.read(1500).decode("utf-8", "replace")
        o = {"src": n[:-4]}
        for k in ("title", "title_kana", "_skey"):
            m = re.search(rf"^{k}: ?(.*)$", t, re.M)
            v = m[1].strip() if m else ""
            if len(v) > 1 and v[0] == v[-1] and v[0] in "'\"":
                v = v[1:-1].replace("''", "'")
            o[k] = v
        return o

    with cf.ThreadPoolExecutor(8) as ex:
        return list(ex.map(one, names, chunksize=500))


def main():
    t0 = time.time()
    cont, pre, high = patterns("DROP_TITLE_CONTAINS_PATTERNS"), patterns("DROP_TITLE_PREFIX_PATTERNS"), konbini()
    subp = patterns("DROP_SUBTITLE_PATTERNS")
    idx = json.load(io.open(P(".cache", "isbn-page-index.json"), encoding="utf-8"))
    L = json.load(io.open(P("data", "manga-list-index.json"), encoding="utf-8"))
    f = {k: i for i, k in enumerate(L["f"])}
    site, on = collections.defaultdict(list), set()
    for r in L["d"]:
        on.add(r[f["slug"]])
        site[norm(r[f["title"]])].append(r[f["slug"]])

    def words(t):
        return [p for p in cont if p in (t or "")] + ["^" + p for p in pre if (t or "").startswith(p)][:1]

    db = sqlite3.connect("file:" + P(".cache", "db-v2.sqlite").replace("\\", "/") + "?mode=ro", uri=True)
    bykey = {key: (sid, sub, ad or 0) for sid, sub, key, ad in db.execute("select id,subtitle,series_key,adult_score from series")}
    pages = [dict(p, words=words(p["title"])) for p in src_pages()]
    n_src = len(pages)
    for p in pages:     # 題では当たらないが、副題で外れる物
        s = bykey.get(p["_skey"])
        if not p["words"] and s and s[1]:
            p["words"] = ["副題:" + w for w in subp if w in s[1]][:1]
    pages = [p for p in pages if p["words"]]
    want_sid = {}
    for p in pages:
        s = bykey.get(p["_skey"])
        p["sid"], p["sub"], p["adult"] = s if s else (None, None, 0)
        p["vols"], p["authors"], p["adsig"] = [], [], []
        if s:
            want_sid[s[0]] = p
    for sid, et, lab, imp, isbn, num, vl, dt, pr in db.execute(
            "select e.series_id,e.type,e.label,e.imprint,v.isbn13,v.number,v.volume_label,v.release_date,v.price "
            "from editions e join volumes v on v.edition_id=e.id"):
        if sid in want_sid:
            want_sid[sid]["vols"].append({"t": et, "l": lab, "imp": imp, "i": isbn, "n": num, "vl": vl, "d": dt, "p": pr})
    for sid, name, role in db.execute("select a.series_id,m.name,a.role from series_authors a join mangaka m on m.id=a.mangaka_id"):
        if sid in want_sid:
            want_sid[sid]["authors"].append([name, role])
    for sid, sg in db.execute("select series_id,signal from adult_signals"):
        if sid in want_sid:
            want_sid[sid]["adsig"].append(sg)

    # もう載っている物(別の名前の頁に ISBN が在る・同じ名前の頁が在る)は外す
    off = [p for p in pages if p["src"] not in on and not any(v["i"] and v["i"] in idx for v in p["vols"])]
    want = {v["i"] for p in off for v in p["vols"] if v["i"]}
    ndl = collections.defaultdict(list)
    with gzip.open(P(".cache", "ndl-dump", "all.jsonl.gz"), "rt", encoding="utf-8") as g:
        for ln in g:
            got = want.intersection(ISBN.findall(ln[:900]))
            if got:
                o = json.loads(ln)
                for i in got.intersection(o.get("isbn") or []):
                    ndl[i].append({"t": [x["value"] for x in o["title"]], "kana": [x["kana"] for x in o["title"]], "c": o.get("dc_creator"),
                                   "auth": [(x["name"], x["kana"]) for x in o.get("creators") or []],
                                   "s": [x["value"] for x in o["series"]], "p": o["publisher"], "d": o["date"], "cls": o["class"],
                                   "sub": o.get("subject"), "v": [x["value"] for x in o["volume"]], "ex": o.get("extent"), "pr": o.get("price")})
    rk = {}
    with open(P(".cache", "rakuten-isbn-delta.jsonl"), "rb") as g:
        for ln in g:
            i = ln[10:23].decode("ascii", "replace")
            if i in want:
                it = json.loads(ln).get("item")
                if it:
                    rk[i] = {k: it.get(k) for k in ("title", "titleKana", "author", "authorKana", "seriesName", "publisherName", "size", "itemPrice",
                                                   "salesDate", "booksGenreId", "itemCaption", "largeImageUrl", "contents", "subTitle")}
    rule = {}
    if os.path.exists(RULINGS):
        for r in csv.DictReader(io.open(RULINGS, encoding="utf-8"), delimiter="\t"):
            rule[r["src"]] = r

    rows = []
    for p in off:
        V = p["vols"]
        isb = [v["i"] for v in V if v["i"]]
        nd = [x for i in isb for x in ndl.get(i, [])]
        rr = [rk[i] for i in isb if i in rk]
        cls = collections.Counter(c.split("/", 1)[-1] if c.startswith("ndlc") else c for x in nd for c in x["cls"])
        w = p["words"]
        body = {x for x in w if not x.startswith("^")}
        grp = ("副題の言葉" if w[0].startswith("副題:") else "頭の言葉" if len(body) < len(w) and body <= ORDINARY else "ふつうの言葉" if set(w) <= ORDINARY
               else "漫画集" if w == ["画集"] and re.search(r"漫画集|怪画集|劇画集", p["title"]) else "ほか")
        rows.append({
            "src": p["src"], "title": p["title"], "kana": p["title_kana"], "sub": p["sub"], "words": w, "grp": grp, "sid": p["sid"], "key": p["_skey"],
            "authors": p["authors"], "adult": p["adult"], "adsig": p["adsig"], "vols": V, "nvol": len(V),
            "imps": dict(collections.Counter(v["imp"] or "" for v in V)), "types": dict(collections.Counter(v["t"] for v in V)),
            "konbini": sorted({v["imp"] for v in V if v["imp"] and high.match(v["imp"].strip())}),
            "dates": sorted(str(v["d"])[:7] for v in V if v["d"]), "ndl_n": len(nd),
            "y84": sum(1 for x in nd if "ndlc/Y84" in x["cls"]),
            "study": sum(1 for x in nd if any(re.search(r"KC486|/726\.101", c) for c in x["cls"])), "cls": dict(cls.most_common(6)), "ndl": nd[:3],
            "rk_n": len(rr), "rk_comic": sum(1 for r in rr if any(g.startswith("001001") for g in str(r["booksGenreId"] or "").split("/"))), "rk": rr[:3],
            "same_title": site.get(norm(p["title"]), []), "ruling": (rule.get(p["src"]) or {}).get("ruling", ""), "why": (rule.get(p["src"]) or {}).get("why", ""),
            "kind": (rule.get(p["src"]) or {}).get("kind", ""), "vols_full": (rule.get(p["src"]) or {}).get("vols", ""),
        })
    json.dump(rows, io.open(OUT_JSON, "w", encoding="utf-8"), ensure_ascii=False)

    prev = {}
    if os.path.exists(OUT_TSV):
        prev = {r["src"]: r for r in csv.DictReader(io.open(OUT_TSV, encoding="utf-8"), delimiter="\t")}
    core = [r for r in rows if r["grp"] != "ほか" or r["ruling"]]
    core.sort(key=lambda r: ({"載せる": 0, "迷う": 1, "": 2, "外したまま": 3}.get(r["ruling"], 4), -r["nvol"], r["title"]))
    os.makedirs(os.path.dirname(OUT_TSV), exist_ok=True)
    with io.open(OUT_TSV, "w", encoding="utf-8", newline="\n") as g:
        g.write("ruling\tkind\tsrc\ttitle\tauthors\tvolumes\tpublisher\timprint\tyear\tword\tndl_class\trakuten_comic\tadult\twhy\n")
        for r in core:
            pub = next((x["p"][0] for x in r["ndl"] if x.get("p")), "") or next((x["publisherName"] for x in r["rk"] if x.get("publisherName")), "")
            g.write("\t".join(str(x).replace("\t", " ").replace("\n", " ") for x in (
                r["ruling"] or "未判定", r["kind"], r["src"], r["title"], "/".join(dict.fromkeys(a[0] for a in r["authors"])), r["nvol"], pub,
                "/".join(k for k in r["imps"] if k), (r["dates"] or [""])[0][:4], "/".join(r["words"]), ",".join(r["cls"]), r["rk_comic"], r["adult"] or "", r["why"])) + "\n")
    print(f"元ページ {n_src:,} / 題の規則に当たる {len(pages):,} / 今サイトに無い {len(rows):,}  "
          f"{dict(collections.Counter(r['grp'] for r in rows))}  ({time.time() - t0:.0f}秒)")
    print(f"★芯(ふつうの言葉・漫画集・頭の言葉・副題の言葉 + 判定済み) {len(core)}  {dict(collections.Counter(r['ruling'] or '未判定' for r in core))}")
    now = {r["src"] for r in core}
    print(f"前回比: 新しく当たった {len(now - set(prev))} / 消えた {len(set(prev) - now)}" + ("" if prev else " (初回)"))
    todo = [r for r in core if not r["ruling"]]
    if todo:
        print(f"★未判定 {len(todo)} 件 = 本当の漫画が黙って外れていないか見て、{os.path.relpath(RULINGS, ROOT)} に1行ずつ足す")
        for r in todo[:12]:
            print(f"   {r['src']} | {r['title']} | {r['nvol']}巻")
    return 0


if __name__ == "__main__":
    sys.exit(main())
