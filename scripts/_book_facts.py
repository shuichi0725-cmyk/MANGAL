#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""手元の資料(楽天・国会図書館・元の書誌)を、1冊ずつすぐ引ける形にまとめる共通の道具(2026-12-28)。読むだけ・外へは聞かない。

元の資料は大きく(楽天1.2GB・国会33万件・元の書誌490MB)、点検のたびに頭から読むと1本で何分もかかる。
ここで1回だけ縮めて .cache/book-facts/ に置き、元が新しくなった時だけ作り直す(3つ合わせて約40秒・2回目からは数秒)。

  import _book_facts as BF
  RK = BF.rakuten()   # isbn -> (題, 題よみ, 副題, レーベル, 内容, 著者, 著者よみ, 出版社, 判型, 発売日, ジャンル番号, 紹介文500字)
  ND = BF.ndl()       # isbn -> (題, 題よみ, [巻], [巻の題], [レーベル], [(著者見出し, よみ)], [責任表示], [出版社], 日付, 版, [分類], [対象], 大きさ, [種別], [別題], why)
  MD = BF.madb()      # 元の書誌の番号(M…) -> (出版社, レーベル, 日付, 著者, 題, 巻, isbn, 大きさ, 種別, 価格, 年齢)

  python scripts/_book_facts.py       # 作り直して所要を出す
"""
import gzip
import io
import json
import os
import pickle
import re
import sys
import time
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
C = os.path.join(ROOT, ".cache")
D = os.path.join(C, "book-facts")
RK_SRC = [os.path.join(C, "rakuten-isbn.jsonl"), os.path.join(C, "rakuten-isbn-delta.jsonl"),
          os.path.join(C, "preorders", "harvest-history.jsonl"), os.path.join(C, "preorders", "preorders-latest-full.jsonl")]
ND_SRC = [os.path.join(C, "ndl-dump", "all.jsonl.gz")]
MD_SRC = [os.path.join(C, "madb", "metadata101-clean.json")]
_RKK = ("title", "titleKana", "subTitle", "seriesName", "contents", "author", "authorKana", "publisherName", "size", "salesDate",
        "booksGenreId", "itemCaption")


def _build_rakuten():
    d = {}
    for p in RK_SRC:
        if not os.path.exists(p):
            continue
        with open(p, "rb") as f:
            for ln in f:
                try:
                    o = json.loads(ln)
                except Exception:
                    continue
                it = o.get("item") if "item" in o else o
                if not isinstance(it, dict) or not it.get("title"):
                    continue
                x = [str(it.get(k) or "") for k in _RKK]
                x[9] = x[9] or str(it.get("release_date") or "")
                x[7] = x[7] or str(it.get("publisher") or "")
                x[3] = x[3] or str(it.get("series") or "")
                x[11] = x[11][:500]
                i = str(o.get("isbn") or it.get("isbn") or "")
                if len(i) == 13 and (i not in d or "item" in o):
                    d[i] = tuple(x)
    return d


def _build_ndl():
    d = {}
    with gzip.open(ND_SRC[0], "rt", encoding="utf-8") as f:
        for ln in f:
            o = json.loads(ln)

            def v(k):
                return [x.get("value", "") for x in o.get(k) or []]
            t = (o["title"][0]["value"] if o.get("title") else "", o["title"][0].get("kana", "") if o.get("title") else "", v("volume"),
                 v("volume_title"), v("series"), [(x.get("name", ""), x.get("kana", "")) for x in o.get("creators") or []],
                 o.get("dc_creator") or [], o.get("publisher") or [], o.get("date") or o.get("issued") or "", o.get("edition") or "",
                 o.get("class") or [], o.get("audience") or [], o.get("extent") or "", o.get("genre") or [], v("alternative"), o.get("why"))
            for i in o.get("isbn") or []:
                i = re.sub(r"\D", "", i)
                if len(i) == 13 and (i not in d or len(t[6]) > len(d[i][6])):
                    d[i] = t
    return d


def _build_madb():
    def s(x):
        if x is None:
            return ""
        if isinstance(x, list):
            return " / ".join(y for y in x if isinstance(y, str))
        if isinstance(x, dict):
            return x.get("@value", "")
        return str(x)
    out = {}
    with io.open(MD_SRC[0], encoding="utf-8") as f:
        g = json.load(f)["@graph"]
    for o in g:
        i = o.get("schema:identifier") or o["@id"].rsplit("/", 1)[-1]
        out[i] = tuple(s(o.get("schema:" + k)) for k in ("publisher", "brand", "datePublished", "creator", "name", "volumeNumber", "isbn",
                                                          "size", "genre", "price", "contentRating"))
    return out


_MEM = {}


def _get(name, src, build):
    if name in _MEM:
        return _MEM[name]
    p = os.path.join(D, name + ".pkl")
    sig = [(os.path.basename(x), os.path.getsize(x), int(os.path.getmtime(x))) for x in src if os.path.exists(x)]
    try:
        with open(p, "rb") as f:
            old, d = pickle.load(f)
        if old == sig:
            _MEM[name] = d
            return d
    except Exception:
        pass
    d = build()
    os.makedirs(D, exist_ok=True)
    tmp = f"{p}.{os.getpid()}.tmp"
    with open(tmp, "wb") as f:
        pickle.dump((sig, d), f, protocol=5)
    try:
        os.replace(tmp, p)
    except OSError:
        os.remove(tmp)
    _MEM[name] = d
    return d


def rakuten():
    return _get("rakuten", RK_SRC, _build_rakuten)


def ndl():
    return _get("ndl", ND_SRC, _build_ndl)


def madb():
    return _get("madb", MD_SRC, _build_madb)


# ---------------------------------------------------------------- 比べるための形にそろえる
_OLD = str.maketrans("澤邊邉齋齊斎髙﨑嶋嶌廣濱櫻龍瀧眞國學會惠榮實圓藝壽將彌淺澁黑德增冨峯嵜舘桒槇凛渕",
                     "沢辺辺斉斉斉高崎島島広浜桜竜滝真国学会恵栄実円芸寿将弥浅渋黒徳増富峰崎館桑槙凜淵")
_K2H = {i: i - 0x60 for i in range(0x30A1, 0x30F7)}
_SYM = re.compile(r"[\s\u3000・･\-ー‐－―—~〜～!！?？,，.．。、'’\"“”‘「」『』【】\[\]()（）<>＜＞《》〈〉:：;；/／&＆+＋=＝*＊★☆♥♡♪#＃@＠|｜_…‥´`^\\]")
_ROLE = (r"(原作|作画|漫画|まんが|マンガ|著|作|画|絵|脚本|構成|編|監修|原案|キャラクター原案|キャラクターデザイン|文|訳|協力|企画|シナリオ|ストーリー|"
         r"共著|ほか|他|イラスト|編集|原著|コミカライズ|漫|劇画)")


def nz(s):
    """題・人名・社名を比べる形に: 全角半角・新旧字・かな・記号の違いを消す"""
    return _SYM.sub("", unicodedata.normalize("NFKC", str(s or "")).lower().translate(_OLD).translate(_K2H))


def person(s):
    s = unicodedata.normalize("NFKC", s or "").replace(",", "").replace("，", "")
    return nz(re.sub(r"(漫画家|マンガ家|作家|19\d\d-.*$|\d{4}-)", "", s))


def ndl_names(n):
    out = set()
    for x, _ in n[5]:
        p = [q.strip() for q in x.split(",")]
        p = [q for q in p if q and not re.match(r"^(漫画家|マンガ家|作家|\d{4}.*|イラストレーター|小説家|脚本家|原作者)", q)]
        out.add(person("".join(p[:2])))
    for x in n[6]:
        y = re.sub(r"\s*" + _ROLE + r"+\s*$", "", re.sub(r"[\[\]\(\)（）]", " ", x).strip())
        for z in re.split(r"[,，/／;；]|\s・\s", y):
            if z.strip():
                out.add(person(z))
    return {o for o in out if o}


def rakuten_names(r):
    return {person(x) for x in re.split(r"[/／,、]", r[5]) if person(x)}


def _warm(k):
    t = time.time()
    return k, len(globals()[k]()), round(time.time() - t)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    from concurrent.futures import ProcessPoolExecutor
    t0 = time.time()
    with ProcessPoolExecutor(3) as ex:
        for k, n, s in ex.map(_warm, ("rakuten", "ndl", "madb")):
            print(f"{k}: {n}冊 {s}秒", flush=True)
    print(f"合計 {time.time() - t0:.0f}秒")
