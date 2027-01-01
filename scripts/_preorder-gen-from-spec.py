#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""途中の巻で見つかった「頁の無い作品」を、確かめ終わった表(spec)から頁の下書きにする (= 2026-12-29 新設)

なぜ: _preorder-gen-midfill.py は予約1冊から題・よみ・著者を機械で決める。長い題・当て字・原作つきの作品は
  半分以上が作った後の手直しになり、版ちがい(新装版)も持てない。全巻・よみ・役割を先に確かめた作品は、
  決めた事を表に書いてそのまま作る方が早くて間違いが少ない(2026-12-28 の約70作で作った)。
  ★表に書いた事も鵜呑みにしない= 下の検査を通らない作品は作らずに理由を出す(捏造を入れないため)。

材料: 楽天の応答(--hits のファイル。無いISBNは楽天に1冊ずつ聞く)+ 手元の国会図書館データ(.cache/ndl-dump/all.jsonl.gz)
検査: よみ = 楽天か国会のよみの写しか / 著者 = 楽天か国会の著者欄に居るか(表紙で確かめた時は cover_ok: true)/
      漫画の担当が1人以上 / ジャンル = master32 / ISBN がどの頁にも無い / アドレスが未使用・78字以内 / 発売日が巻の順

表(YAML・作品のリスト):
  - isbns: ['978…', …]        # 1巻から順(既定の版)
    slug: boku-wa-…
    title: 題 / subtitle: 副題 / kana: 題のよみ(カタカナ・は/を は表記のまま=助詞は道具が直す)
    both: 名前                 # 話も絵も  または  artist: 名前 / writer: 名前(複数は「、」)
    credits: {名前: キャラクター原案}
    labels: {1: 上, 2: 下}     # 巻の名前(任意)
    author_kana: {名前: よみ}  # 楽天のよみが一部だけ・誤りの時に上書き(分からない時は空文字)
    cover_ok: true             # 著者が楽天・国会の欄に居ないが、表紙で名前を確かめた
    done: true                 # 完結(紹介文に完結・最終巻・(完) が在る時だけ)
    genres: [fantasy, …]       # AI付与 = genres_provisional を立てる
    demographic: seinen        # 省略 = 楽天の売り場から(その他なら空)
    label / type / imprint     # 既定の版の見出し(省略 = 通常版 / standard / 楽天の叢書名)
    editions: [{label, type, imprint, isbns, labels}]   # ほかの版

使い方:
  python scripts/_preorder-gen-from-spec.py <spec.yml> --hits ".cache/preorders/_s1228*.jsonl" [--write] [--only slug,…]
    --write 無し = 検査だけ。--write = .preview-data/manga と .cache/preorders/drafts に下書き+よみ照合簿+作った一覧
  このあと: _preorder-review.py → _preorder-productionize.py --keep-preview(日次蒸留の手順どおり)
"""
import argparse, datetime, glob, gzip, json, os, re, sys, unicodedata
sys.stdout.reconfigure(encoding="utf-8")
import yaml
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from _preorder_draft_lib import clean_caption, norm_cover_ex, split_credits
from _kana_rules import pair_author_kana, fix_particles
P = lambda *a: os.path.join(ROOT, *a)
TODAY = datetime.date.today().isoformat()
L = yaml.CSafeLoader

ap = argparse.ArgumentParser()
ap.add_argument("spec")
ap.add_argument("--hits", action="append", default=[], help="楽天の応答(jsonl)。glob 可・複数可")
ap.add_argument("--write", action="store_true")
ap.add_argument("--only", help="slug(カンマ区切り)だけ")
a = ap.parse_args()

SPEC = yaml.load(open(a.spec, encoding="utf-8"), L)
if a.only:
    SPEC = [w for w in SPEC if w["slug"] in set(a.only.split(","))]
all_isbn = {i for w in SPEC for e in [w] + (w.get("editions") or []) for i in e.get("isbns") or []}

# --- 楽天の応答(手元 → 無ければ1冊ずつ照会)
H = {}
for g in a.hits:
    for f in sorted(glob.glob(g if os.path.isabs(g) else P(g))):
        for l in open(f, encoding="utf-8"):
            r = json.loads(l)
            for h in (r["hits"] if isinstance(r, dict) and "hits" in r else [r]):
                if h.get("isbn"):
                    H[h["isbn"]] = h
miss = sorted(all_isbn - set(H))
if miss:
    from _lookup import _env, rakuten_live_retry
    env = _env()
    for i in miss:
        for h in rakuten_live_retry(env, isbn=i) or []:
            H[h["isbn"]] = h
# --- 手元の国会図書館データ(1回で読む・約3秒)
N, pat = {}, re.compile(r"97[89]\d{10}")
dump = P(".cache", "ndl-dump", "all.jsonl.gz")
if os.path.exists(dump):
    for l in gzip.open(dump, "rt", encoding="utf-8"):
        k = l.find('"isbn"')
        if k < 0:
            continue
        s = set(pat.findall(l[k:k + 400])) & all_isbn
        if s:
            r = json.loads(l)
            for i in s:
                N[i] = r


def nk(s):
    """よみの比較用: 空白・記号・長音を落とし、助詞と濁音の書き方の違いをそろえる"""
    s = unicodedata.normalize("NFKC", str(s or ""))
    s = "".join(chr(ord(c) + 0x60) if "ぁ" <= c <= "ん" else c for c in s)
    s = re.sub(r"[^ァ-ヶ0-9A-Za-z]", "", s).upper()
    s = re.sub("アット(マ[ア]?ク)?コミック", "", s)   # レーベルの読み(@COMIC)は題に入れない=突き合わせの時だけ外す
    return s.translate(str.maketrans("ハヘヲヅヂ", "ワエオズジ"))


def nn(s):
    return re.sub(r"[\s　・･.．]", "", unicodedata.normalize("NFKC", str(s or ""))).lower()


def date_of(i):
    m = re.match(r"(\d{4})年(?:(\d{1,2})月(?:(\d{1,2})日)?)?", str((H.get(i) or {}).get("salesDate") or ""))
    if not m or not m[2]:
        return None
    return f"{m[1]}-{int(m[2]):02d}" + (f"-{int(m[3]):02d}" if m[3] else "")


def cover_of(i):
    u = str((H.get(i) or {}).get("largeImageUrl") or "")
    return norm_cover_ex(u) if u and "noimage" not in u else None


pubs = yaml.load(open(P("data", "publishers.yml"), encoding="utf-8"), L)
name2key = {}
for k, v in pubs.items():
    if isinstance(v, dict):
        for x in [v.get("name")] + (v.get("aliases") or []):
            if x:
                name2key[unicodedata.normalize("NFKC", x)] = k
master = set(yaml.load(open(P("data", "genres.yml"), encoding="utf-8"), L))
idx = json.load(open(P("data", "manga-list-index.json"), encoding="utf-8"))
used = {r[idx["f"].index("slug")] for r in idx["d"]}
used |= {os.path.basename(p)[:-4] for d in ("data/manga.v2", "data/seeds/preorder-pages", ".preview-data/manga") for p in os.listdir(P(d)) if p.endswith(".yml")}
al = yaml.load(open(P("data", "slug-aliases.yml"), encoding="utf-8"), L) or {}
used |= set((al.get("aliases") or al) if isinstance(al, dict) else [])
page_of = json.load(open(P(".cache", "isbn-page-index.json"), encoding="utf-8"))
DEMO = {"001001001": "shounen", "001001002": "shoujo", "001001003": "seinen", "001001004": "josei", "001029002": "josei"}
names = lambda v: [x.strip() for x in re.split("、", str(v or "")) if x.strip()]

made, ng, pend = [], [], []
for w in SPEC:
    e_all = [w] + (w.get("editions") or [])
    ib = [i for e in e_all for i in e["isbns"]]
    bad = []
    for i in ib:
        if i not in H:
            bad.append(f"楽天に無い {i}")
        if page_of.get(i):
            bad.append(f"別の頁に在る {i} {page_of[i]}")
        if not date_of(i) or not "1950" < date_of(i)[:4] < str(datetime.date.today().year + 3):
            bad.append(f"発売日が無い/おかしい {i} {date_of(i)}")
    slug = w["slug"]
    if slug in used:
        bad.append(f"アドレスが使用済み {slug}")
    if len(slug) > 78 or not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", slug) or any(len(x) > 15 for x in slug.split("-")):
        bad.append(f"アドレスの形 {len(slug)}字")
    # よみ = 楽天か国会の写し
    src = [nk((H.get(i) or {}).get("titleKana")) for i in ib] + [nk(t.get("kana")) for i in ib for t in (N.get(i, {}).get("title") or [])]
    if not re.fullmatch(r"[ァ-ヶー]+", w["kana"]):
        bad.append("よみに片仮名以外")
    if not any(nk(w["kana"]) in s for s in src):
        bad.append(f"よみが楽天にも国会にも無い {w['kana']} ⇔ {[s for s in src if s][:2]}")
    ndl_ok = any(nk(t.get("kana")).startswith(nk(w["kana"])) for i in ib for t in (N.get(i, {}).get("title") or []))
    # 著者
    who = {}
    for i in ib:
        h = H.get(i) or {}
        raw = re.sub(r"[（(](?:[^（()）]*刊|原作|原案|漫画|作画|著|作|画|絵|文|構成|脚本|監修|協力|イラスト|ネーム(?:構成)?|キャラクター(?:原案|デザイン))[)）]", "", str(h.get("author") or ""))
        rk = re.sub(r"[（(][^（()）]*[カシ]ン[)）]", "", str(h.get("authorKana") or ""))
        ns = [x if re.search("[A-Za-z]", x) else re.sub(r"[ 　]+", "", x) for x in split_credits(raw)]
        for n, k in zip(ns, pair_author_kana(ns, rk)):
            k = re.sub(r"[\s　]+", "", k or "")
            who.setdefault(nn(n), k)
            if k and not who.get(nn(n)):
                who[nn(n)] = k
    ndl_who = nn(" ".join(c for i in ib for c in (N.get(i, {}).get("dc_creator") or [])))
    art, wri, both, cre = names(w.get("artist")), names(w.get("writer")), names(w.get("both")), w.get("credits") or {}
    if not (art or both):
        bad.append("漫画の担当が居ない")
    for n in art + wri + both + list(cre):
        if nn(n) not in who and nn(n) not in ndl_who and not w.get("cover_ok"):
            bad.append(f"著者が楽天にも国会にも居ない {n}")
    kana_over = w.get("author_kana") or {}
    akana = lambda n: kana_over[n] if n in kana_over else who.get(nn(n))
    mk = lambda n, role: {k: v for k, v in (("name", n), ("kana", akana(n)), ("role", role)) if v}
    if any(g not in master for g in w.get("genres") or []):
        bad.append(f"ジャンルが master に無い {w['genres']}")
    # 版
    eds = []
    for n, e in enumerate(e_all):
        h0 = H.get(e["isbns"][0]) or {}
        pk = name2key.get(unicodedata.normalize("NFKC", str(h0.get("publisherName") or "")))
        if not pk:
            bad.append(f"出版社が未登録 {h0.get('publisherName')}")
        ds = [date_of(i) for i in e["isbns"]]
        if all(ds) and any(b[:7] < x[:7] for x, b in zip(ds, ds[1:])):
            bad.append(f"発売日が巻の順でない {ds}")
        lab = e.get("labels") or {}
        eds.append({"type": e.get("type") or ("standard" if n == 0 else "shinsoban"), "label": e.get("label") or ("通常版" if n == 0 else "新装版"),
                    "publisher": pk, "imprint": e.get("imprint") if e.get("imprint") is not None else re.sub(r"[ 　]+", " ", re.sub(r"　\d{1,3}$", "", str(h0.get("seriesName") or ""))).strip() or None,
                    "volumes": [{k: v for k, v in (("number", x), ("asin", None), ("isbn13", i), ("cover_url", cover_of(i)), ("release_date", date_of(i)), ("volume_label", lab.get(x)))
                                 if v is not None or k in ("asin", "cover_url")} for x, i in enumerate(e["isbns"], 1)]})
    if bad:
        ng.append((slug, bad)); continue
    codes = [c[:9] for i in ib for c in str(H[i].get("booksGenreId") or "").split("/")]
    demo = w.get("demographic", next((DEMO[c] for c in codes if c in DEMO), None))
    ds = [v["release_date"] for v in eds[0]["volumes"]]
    h1 = H[w["isbns"][0]]
    cap = clean_caption(next((H[i].get("itemCaption") for i in ib if H[i].get("itemCaption")), None))
    doc = {"slug": slug, "title": w["title"], "title_kana": fix_particles(w["title"], w["kana"]),
           "title_romaji": re.sub(r"-[a-z]+(?:19|20)\d{2}$", "", slug).replace("-", " ")}
    if w.get("subtitle"):
        doc["subtitle"] = w["subtitle"]
    doc["authors"] = [mk(n, "writer_artist") for n in both] + [mk(n, "artist") for n in art]
    if wri:
        doc["original_authors"] = [mk(n, "writer") for n in wri]
    if cre:
        doc["credits"] = [{"name": n, "role": r} for n, r in cre.items()]
    doc.update(publisher=eds[0]["publisher"], publishers=list(dict.fromkeys(e["publisher"] for e in eds)),
               year_started=min(int(v["release_date"][:4]) for e in eds for v in e["volumes"]), year_ended=int(ds[-1][:4]) if w.get("done") else None,
               status="completed" if w.get("done") else "ongoing", demographic=demo, genres=w.get("genres") or [], editions=eds)
    if w.get("genres"):
        doc["genres_provisional"] = True
    doc["_preorder_draft"] = {"class": "ex_mid", "added_at": TODAY, "source": "rakuten-preorder", "rakuten_genre_id": h1.get("booksGenreId"), "rakuten_caption": cap,
                              "note": f"全{len(ib)}冊・よみ・役割を楽天と国会(手元)で確かめた表から作成"}
    made.append(slug); used.add(slug)
    nd = next((t.get("kana") for i in w["isbns"] for t in (N.get(i, {}).get("title") or [])), None)
    row = {"isbn": w["isbns"][0], "slug": slug, "title": w["title"], "title_kana": doc["title_kana"], "authors": both + art + wri,
           "author_kanas": [akana(n) for n in both + art + wri], "added_at": TODAY, "status": "confirmed" if ndl_ok else "pending"}
    if ndl_ok:
        row.update(ndl_kana=nd, verified_at=TODAY, verified_by="ndl-dump")
    pend.append(row)
    print(f"OK {slug} | {w['title']}{' / ' + w['subtitle'] if w.get('subtitle') else ''} | {doc['title_kana']} | "
          f"{'・'.join(x['name'] + ('(' + x['kana'] + ')' if x.get('kana') else '(よみ無し)') + ':' + x['role'] for x in doc['authors'] + doc.get('original_authors', []))} | {cre or ''} | "
          f"{doc['status']} {demo or '-'} {'/'.join(doc['genres'])} | {' + '.join(e['label'] + str(len(e['volumes'])) + '(' + e['volumes'][0]['release_date'] + '〜' + e['volumes'][-1]['release_date'] + ')' for e in eds)}"
          f"{'' if ndl_ok else ' | よみ=楽天だけ'}{' | 書影なし ' + str([v['number'] for e in eds for v in e['volumes'] if not v.get('cover_url')]) if any(not v.get('cover_url') for e in eds for v in e['volumes']) else ''}")
    if a.write:
        for d in (P(".preview-data", "manga"), P(".cache", "preorders", "drafts")):
            os.makedirs(d, exist_ok=True)
            yaml.dump(doc, open(os.path.join(d, slug + ".yml"), "w", encoding="utf-8"), Dumper=yaml.CSafeDumper, allow_unicode=True, sort_keys=False, width=200)
if a.write and made:
    with open(P("data", "seeds", "rakuten-kana-pending.jsonl"), "a", encoding="utf-8") as f:
        for r in pend:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    mp = P(".cache", "preorders", "preview-made-exmid.json")
    old = json.load(open(mp)) if os.path.exists(mp) else []
    json.dump(old + [s for s in made if s not in old], open(mp, "w"))
for s, b in ng:
    print("NG", s, "|", " / ".join(b))
print(f"{'作成' if a.write else '検査だけ'}: OK {len(made)} / NG {len(ng)} / 全 {len(SPEC)}(よみを国会で確認 {sum(r['status'] == 'confirmed' for r in pend)})")
sys.exit(1 if ng else 0)
