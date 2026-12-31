#!/usr/bin/env python3
"""Kindle の見直しが残っている巻の一覧を作る(読むだけ・seed に書かない・API を呼ばない)。
使い方: python scripts/_kindle-review-list.py <日付YYYYMMDD>  → docs/kindle-review-list-<日付>.tsv と .cache/kindle-review-list-<日付>.csv(Excel用・同じ中身)
入力 = rejudge の candidates-v2.jsonl。1行 = 1つの版。"""
import collections as C, csv, json, sys
sys.stdout.reconfigure(encoding="utf-8")
D = sys.argv[1]
assert D.isdigit() and len(D) == 8, "日付は YYYYMMDD"
rd = lambda p: [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]
S = {r["isbn13"]: r for r in rd("data/seeds/kindle-asin.jsonl")}
used = {r["kindle_asin"] for r in S.values()}
done = {r["isbn"] for r in rd("data/seeds/kindle-asin-review.jsonl")}
T = {r[0]: r[1] for r in json.load(open("data/manga-list-index.json", encoding="utf-8"))["d"]}
WHY = {"ambiguous": "同じ巻に合う商品が複数(上下・特典つき・別の版など)", "infix": "題の一部だけが合う", "author": "作者名が合わない",
       "loose": "題の書き方が違う・日付も違う", "": "題は合うが日付が違う", "prefix": "題の前に言葉が付く", "asin_dup_edition": "同じ頁の2つの版に同じ商品が当たる",
       "edition": "版が違う(文庫版の巻に普通の単行本など)", "reissue": "Kindleは新装版・完全版", "color": "Kindleはカラー版", "older_source": "もっと古い版が元の電子",
       "other_ed_date": "日付が別の版に合う", "date_edition_other": "日付が別の版に合う", "kindle_more": "Kindleの方が巻が多い(1話売りの疑い)", "episode": "1話売り・短編",
       "author_alt_b": "小説など別の本の疑い", "not_manga": "漫画の売り場に無い(小説・文庫の疑い)", "cross_page_asin": "別の頁の本の疑い"}
G = {"1": "1 先に見る(発売日が合っている)", "2": "2 1件ずつ見る(発売日が合わない)", "3": "3 方針しだい(Kindleが別の版だけ)", "4": "4 違う本の疑いが濃い"}
def grp(r):
    w = r.get("why") or ""
    if w in ("episode", "kindle_more", "author_alt_b", "not_manga", "cross_page_asin"): return "4"
    if w in ("reissue", "color", "edition", "older_source", "other_ed_date", "date_edition_other"): return "3"
    return "1" if r["grade"][0] == "A" else "2"
allv, linked, P, skip = C.Counter(), C.Counter(), C.defaultdict(list), 0
for r in rd(".cache/kindle-asin/harvest/candidates-v2.jsonl"):
    k = (r["src"], r["edition"]); allv[k] += 1
    if r["isbn13"] in S: linked[k] += 1; linked[r["src"]] += 1; continue
    if r["verdict"] != "review" or r["isbn13"] in done: continue
    if r["kindle_asin"] in used: skip += 1; continue
    P[(grp(r),) + k].append(r)
H = ["区分", "題", "版", "残っている巻", "巻数", "版の全巻", "頁にKindleが", "見直しになった理由", "紙の発売日(最初の巻)", "Kindleの発売日", "Kindleの題", "Kindleの頁", "頁(slug)", "ISBNとASIN"]
rows = []
for (g, s, e), l in P.items():
    l.sort(key=lambda r: r["number"] or 0); a = l[0]
    rows.append([G[g], T.get(a["slug"], a["slug"]), e, ",".join(str(r["number"]) for r in l), len(l), allv[s, e], "在る" if linked[s] else "1つも無い",
                 " / ".join(WHY.get(w, w) for w, _ in C.Counter(r.get("why") or "" for r in l).most_common(2)), a["our_date"], (a["kindle_date"] or "")[:10], a["kindle_title"],
                 "https://www.amazon.co.jp/dp/" + a["kindle_asin"], a["slug"], " ".join(f"{r['isbn13']}={r['kindle_asin']}" for r in l)])
rows.sort(key=lambda r: (r[0], r[6] != "1つも無い", r[1]))   # 人気順にはしない
gap = [r for r in csv.DictReader(open("docs/kindle-partial-gap-20261230.tsv", encoding="utf-8-sig"), delimiter="\t") if r["ISBN"] not in S]
have = {i.split("=")[0] for r in rows for i in r[-1].split()}   # 上の区分に出た巻は二度書かない
Q = C.defaultdict(list)
for r in gap:
    if r["ISBN"] not in have: Q[r["頁(slug)"], r["題"], r["版"], r["結果"]].append(r)
G["5"] = "5 途中の巻だけ見つからない"
rows += sorted([G["5"], t, e, ",".join(r["巻"] for r in l), len(l), "", "在る", z, l[0]["紙の発売日"], "", "", "", s, " ".join(r["ISBN"] for r in l)] for (s, t, e, z), l in Q.items())
for p, enc, d in ((f"docs/kindle-review-list-{D}.tsv", "utf-8", "\t"), (f".cache/kindle-review-list-{D}.csv", "utf-8-sig", ",")):
    with open(p, "w", encoding=enc, newline="") as f:
        w = csv.writer(f, delimiter=d, lineterminator="\n"); w.writerow(H); w.writerows(rows)
for g in G.values():
    l = [r for r in rows if r[0] == g]; print(g, "版", len(l), "巻", sum(r[4] for r in l), "頁にKindleが1つも無い版", sum(r[6] == "1つも無い" for r in l))
    print("   ", C.Counter(x for r in l for x in r[7].split(" / ")).most_common(4))
print("ほかの版・頁で使用中の商品=表から除いた巻", skip)
