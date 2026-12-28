#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""出荷前レビュー(_preorder-review.py)の CONTINUATION 行を種4へ転送する (= 2026-09-14 新設)

背景: レビューゲートが「既存頁の続巻を誤って新作ドラフト化した」と指摘した行は、
skill daily-distill の規定では「種4転送 or 新シリーズなので正」を人が裁定する。
転送は毎回手で yml を書いていたが、series_keys 逆引き・同巻番号ゲート・covers 追記を
取り違えやすいので _preorder-apply-zokkan.py と同じ実装を1本にまとめた。

使い方:
  python scripts/_preorder-transfer-continuation.py --stem <SRC stem> --isbn <isbn13> --vol <N> \
      [--date YYYY-MM-DD] [--publisher 社名] [--title 表示題] [--cover URL] [--label 巻の名前] [--note 根拠]
  ★--stem は manga.v2 のファイル名(公開slugではない)。公開slugを渡した場合は pub2stem で解決する。
  ★同ISBN既登録 / 同巻番号既在 は追加せず理由を出して終わる(=二重化の安全弁)。
"""
import argparse, datetime, json, os, sqlite3, sys
sys.stdout.reconfigure(encoding="utf-8")
import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUTO = os.path.join(ROOT, "data", "seeds", "volumes-supplement-auto.yml")
TODAY = datetime.date.today().isoformat()
con = sqlite3.connect(f"file:{ROOT}/.cache/db-v2.sqlite?mode=ro", uri=True)


def load_pub2stem():
    m = {}
    p = os.path.join(ROOT, "data", "seeds", "slug-overrides.yml")
    d = yaml.safe_load(open(p, encoding="utf-8")) or {}
    ov = d.pop("overrides", {}) or {}
    for stem, pub in d.items():
        if isinstance(pub, str) and pub != stem:
            m[pub] = stem
    for stem, rec in ov.items():
        pub = (rec or {}).get("slug") if isinstance(rec, dict) else None
        if pub and pub != stem:
            m[pub] = stem
    return m


def resolve_stem(slug):
    if os.path.exists(f"{ROOT}/data/manga.v2/{slug}.yml"):
        return slug
    stem = load_pub2stem().get(slug)
    return stem if stem and os.path.exists(f"{ROOT}/data/manga.v2/{stem}.yml") else None


def keys_for_stem(stem):
    d = yaml.safe_load(open(f"{ROOT}/data/manga.v2/{stem}.yml", encoding="utf-8"))
    ks = set()
    for e in d.get("editions") or []:
        for v in (e.get("volumes") or [])[:6]:
            if v.get("isbn13"):
                for r in con.execute(
                    "SELECT s.series_key FROM volumes v JOIN editions e2 ON v.edition_id=e2.id "
                    "JOIN series s ON e2.series_id=s.id WHERE v.isbn13=?", (str(v["isbn13"]),)):
                    ks.add(r[0])
        if ks:
            break
    return sorted(ks) or None


def page_numbers(stem, etype="standard"):
    d = yaml.safe_load(open(f"{ROOT}/data/manga.v2/{stem}.yml", encoding="utf-8")) or {}
    return {v["number"] for e in (d.get("editions") or []) if (e.get("type") or "standard") == etype
            for v in (e.get("volumes") or []) if isinstance(v.get("number"), int)}


ap = argparse.ArgumentParser()
ap.add_argument("--stem", required=True)
ap.add_argument("--isbn", required=True)
ap.add_argument("--vol", type=int, required=True)
ap.add_argument("--date")
ap.add_argument("--publisher")
ap.add_argument("--title")
ap.add_argument("--cover")
ap.add_argument("--note", default="")
# ★版違いの続巻(2026-10-31 文庫版 賭博黙示録カイジ 2-5 = 頁の bunkobon 版へ)。同巻番号ゲートもこの版で見る
ap.add_argument("--edition-type", default="standard")
ap.add_argument("--label", help="巻の名前(「東京編」など。巻番号の横に出る)")
a = ap.parse_args()

stem = resolve_stem(a.stem)
if not stem:
    sys.exit(f"NG: 頁が見つからない stem/slug={a.stem}")
# ★予約頁(preorder-pages)が作っている頁は、作品が後から種2に入って series_key が引けても種4を読まない(2026-12-28 是正。
#   以前は series_key が引けない時だけ seed へ回していた=引ける頁では種4に書いて「OK」と出るのに頁に出なかった)
#   → series_key より先に見て seed へ直接差し込む(_preorder-apply-zokkan.py と同じ順)。
from _preorder_page_append import is_preorder_produced, append_to_preorder_page
if is_preorder_produced(stem):
    if a.edition_type != "standard":
        sys.exit(f"NG: 予約頁の別版は seed へ手で足す stem={stem}")
    r = {"isbn": str(a.isbn), "title": a.title, "cover": a.cover,
         "ym": (a.date or "")[:7] or None, "day": int(a.date[8:10]) if a.date and len(a.date) >= 10 else None}
    why = append_to_preorder_page(stem, r, a.vol)
    if why:
        sys.exit(f"NG: 予約頁への直接追記不可 stem={stem}: {why}")
    print(f"予約頁seed直接追記 OK: stem={stem} vol={a.vol} isbn={a.isbn}")
    sys.exit(0)
# ★固定頁(edition-overrides の editions 指定)も種4を読まない=「OK」と出して黙って消さない(2026-11-25 の手順書きを機械化)
_ovr = json.load(open(os.path.join(ROOT, "data", "seeds", "edition-overrides.json"), encoding="utf-8"))
_pub = {v: k for k, v in load_pub2stem().items()}.get(stem)
for _k in (a.stem, _pub, stem):
    if _k and (_ovr.get(_k) or {}).get("editions"):
        sys.exit(f"NG: 固定頁(edition-overrides キー={_k})=種4は効かない → 巻の並びへ直接足す(classified.json の zokkan に置いて _preorder-apply-zokkan.py)")
doc = yaml.safe_load(open(AUTO, encoding="utf-8")) or {"volumes": []}
if str(a.isbn) in {str(v.get("isbn13")) for v in doc["volumes"]}:
    sys.exit(f"skip: 同ISBN既登録 {a.isbn}")
if a.vol in page_numbers(stem, a.edition_type):
    sys.exit(f"skip: 同巻番号{a.vol}が頁の{a.edition_type}版に既在 stem={stem}(版違い/二重登録を疑う)")
keys = keys_for_stem(stem)
if not keys:
    sys.exit(f"NG: series_key逆引き不可 stem={stem}")

ent = {"series_keys": keys, "number": a.vol, "isbn13": str(a.isbn),
       "release_date": a.date, "publisher": a.publisher, "edition_type": a.edition_type,
       "title_display": a.title, "volume_label": a.label, "source": "rakuten-preorder",
       "added_at": TODAY, "note": a.note or f"出荷前レビューCONTINUATION裁定で種4転送(stem={stem})"}
doc["volumes"].append({k: v for k, v in ent.items() if v not in (None, "")})
yaml.dump(doc, open(AUTO, "w", encoding="utf-8"), allow_unicode=True, sort_keys=False, width=200)

if a.cover and "noimage" not in a.cover:
    import gzip
    cp = os.path.join(ROOT, "data", "seeds", "covers.jsonl.gz")
    have = set()
    for l in gzip.open(cp, "rt", encoding="utf-8"):
        try: have.add(json.loads(l).get("isbn13"))
        except Exception: pass
    if str(a.isbn) not in have:
        with gzip.open(cp, "at", encoding="utf-8") as f:
            f.write(json.dumps({"isbn13": str(a.isbn), "cover_url": a.cover}, ensure_ascii=False) + "\n")
        print("  covers seed追記")
print(f"種4追加 OK: stem={stem} vol={a.vol} isbn={a.isbn} series_keys={keys}")
