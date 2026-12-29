# -*- coding: utf-8 -*-
"""廉価パック/BOXセット構成員の検出 (= 猫と竜型 2026-08-26 型化。月次サニティ級)。

型: 「スペシャルプライスパック」等の廉価再録・全巻BOXの構成員レコードが MADB に
**正規巻と同じ題・巻番号**で入り、種2クラスタに合流して本番頁の主枠を奪う
(猫と竜 1-3巻 = 2026-07パックISBNが2018原版を追い出した 1.2.19実害)。

★署名は series/edition 層に存在しない: 題も巻番号も正規と同一で、パック標識は
  (1) schema:alternativeHeadline (スペシャルプライスパック等)
  (2) schema:description 内の「ISBN(set)」
  にしか無い → metadata101.json (種1 raw) を直接走査するしかない。

★合本型 (本好きの下剋上 2026-12-29): 予約の収穫から入った頁は種1を通らない = 上の走査では見えない。
  「第一部…スペシャルプライスパック（1〜3巻）」が1巻の場所に入っていた。手元の楽天の題 (isbn-title-map.json) で
  「プライスパック・合本・合冊・巻セット・（1〜3巻）」を名乗る本が頁に在れば marker=合本の題 で並べる。
  ユーザ裁定 2026-12-29「合本は載せない方針」= 巻の代わりに入っていれば外し、ふつうの巻を入れる。
  合本 = 「合本」と**明記された本だけ**(愛蔵版・文庫版・1冊にまとめた版は漫画の側)。外した紙の合本は
  data/seeds/gappon-rulings.yml の paper に1行足す(合本コーナー /gappon に「紙の本」として出る)。
  ★元の記録の題でも見る(同日・合本 真夜中の弥次さん喜多さん): 楽天の題には「合本」が付かず、古い本は元の記録が10桁の ISBN
    なので頁とも結び付いていなかった = 1冊だけの合本の頁を見落とした。題を見て、10桁は13桁に直してから頁を引く。

出力: docs/production-diagnostics/price-pack.tsv
運用: 月次蒸留のサニティ監査で実行し、**本番頁掲載(=主枠奪取疑い)の新規増加**を見る。
      是正は volume-exclude(パックISBN) or edition-overrides(BOX幽霊)。
      ※imprint "collection box" は promote の DROP_IMPRINT_LOWER_PATTERNS で恒久drop済み。

  python scripts/_audit-price-pack.py
"""
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
META = os.path.join(ROOT, ".cache", "madb", "metadata101.json")
PAGE_IDX = os.path.join(ROOT, ".cache", "isbn-page-index.json")
OUT = os.path.join(ROOT, "docs", "production-diagnostics", "price-pack.tsv")

RE_ALT_PACK = re.compile(r"(スペシャルプライスパック|special\s*プライスパック|プライスパック|廉価版)", re.I)
RE_SET = re.compile(r"ISBN\(set\)")
TITLES = os.path.join(ROOT, ".cache", "isbn-title-map.json")
# 範囲は「巻」が付く物だけ(年の範囲「（1928〜1959）」・枝番「（2-3）」は合本ではない)
RE_OMNIBUS = re.compile(r"プライスパック|合本|合冊|巻セット|\d+\s*[〜～~\-－・,、&＆]\s*\d+\s*巻(?!目)")


def isbn13(s: str) -> str:
    """10桁の ISBN を13桁に(頁の索引は13桁)。それ以外はそのまま。"""
    if len(s) != 10:
        return s
    b = "978" + s[:9]
    return b + str((10 - sum(int(c) * (3 if k % 2 else 1) for k, c in enumerate(b)) % 10) % 10)


def main() -> None:
    if not os.path.exists(META):
        print(f"ABORT: {META} が無い(種1 raw)")
        sys.exit(2)
    page_idx = {}
    if os.path.exists(PAGE_IDX):
        page_idx = json.load(io.open(PAGE_IDX, encoding="utf-8"))
    else:
        print(f"WARN: {PAGE_IDX} が無い(本番掲載照合はskip。`python scripts/_exists.py --build` で作れる)")

    rows = []
    buf: list[str] = []
    in_rec = False
    n_scan = 0
    with io.open(META, encoding="utf-8") as f:
        for ln in f:
            if ln.rstrip("\n") == "    {":
                in_rec, buf = True, [ln]
                continue
            if not in_rec:
                continue
            buf.append(ln)
            if ln.rstrip("\n") in ("    },", "    }"):
                in_rec = False
                n_scan += 1
                txt = "".join(buf)
                alt_hit = RE_ALT_PACK.search(txt) and '"schema:alternativeHeadline"' in txt
                set_hit = RE_SET.search(txt)
                if not (alt_hit or set_hit or "合本" in txt or "合冊" in txt):
                    continue
                try:
                    rec = json.loads(txt.rstrip().rstrip(","))
                except Exception:
                    continue
                alt = rec.get("schema:alternativeHeadline")
                alt_s = alt if isinstance(alt, str) else json.dumps(alt, ensure_ascii=False)[:60] if alt else ""
                # alternativeHeadline 本体がパック語の時だけ alt 型 (本文descの誤ヒット除外)
                marker = []
                if alt_s and RE_ALT_PACK.search(alt_s):
                    marker.append("PACK語")
                if set_hit:
                    marker.append("ISBN(set)")
                if RE_OMNIBUS.search(str(rec.get("rdfs:label") or "")):
                    marker.append("合本の題")
                if not marker:
                    continue
                isbn = rec.get("schema:isbn") or ""
                if not isinstance(isbn, str):
                    isbn = next((x for x in isbn if isinstance(x, str)), "") if isinstance(isbn, list) else ""
                isbn = isbn13(re.sub(r"[^0-9X]", "", isbn.upper()))
                label = rec.get("rdfs:label") or ""
                mid = str(rec.get("@id") or "").rsplit("/", 1)[-1]
                date = rec.get("schema:datePublished") or ""
                pub = rec.get("schema:publisher") or ""
                if not isinstance(pub, str):
                    pub = next((x for x in pub if isinstance(x, str)), "") if isinstance(pub, list) else ""
                onpage = page_idx.get(isbn) if isbn else None
                if isinstance(onpage, list):
                    onpage = ",".join(str(x) for x in onpage)
                rows.append((mid, label, isbn, "+".join(marker), str(date), pub, str(onpage or "")))

    # ★楽天の題で合本を名乗る本 (予約の収穫から入った頁 = 種1に居ない)
    if os.path.exists(TITLES) and page_idx:
        known = {r[2] for r in rows}
        for isbn, title in json.load(io.open(TITLES, encoding="utf-8")).items():
            pages = page_idx.get(isbn)
            if pages and isbn not in known and RE_OMNIBUS.search(str(title)):
                rows.append(("楽天", re.sub(r"\s+", " ", str(title)), isbn, "合本の題", "", "",
                             ",".join(map(str, pages)) if isinstance(pages, list) else str(pages)))

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with io.open(OUT, "w", encoding="utf-8", newline="") as f:
        f.write("mid\tlabel\tisbn13\tmarker\tdate\tpublisher\t本番頁\n")
        for r in sorted(rows, key=lambda r: (r[6] == "", r[0])):
            f.write("\t".join(r) + "\n")

    n_on = sum(1 for r in rows if r[6])
    print(f"廉価パック/BOX構成員・合本: {len(rows)} 件 (走査 {n_scan:,} レコード) / ★本番頁掲載 {n_on} 件")
    print(f"→ {os.path.relpath(OUT, ROOT)}")
    if n_on:
        print("★本番掲載 = パックISBNが主枠に居る疑い(猫と竜型)。1件ずつ裁定:")
        for r in rows:
            if r[6]:
                print(f"    {r[2]}  {r[1][:40]}  [{r[3]}] → /{r[6]}")
    sys.exit(1 if n_on else 0)


if __name__ == "__main__":
    main()
