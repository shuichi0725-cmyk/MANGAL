#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""全集コーナー view JSON 生成 (= 2026-07-19。A-1コーナー+C6中身ページの表示データ)

入力: .cache/enrich-material/zenshuu/manifest-{key}.jsonl (+ ishinomori: rakuten-ishinomori-full.jsonl
      + fukkan-lineups.json) + data/seeds/covers.jsonl.gz
出力: data/zenshuu-view.json (git追跡・コンポーネントがstatic import)

構造: { collections: [ {key,name,publisher,years,total,linked,complete,axis,covers[3],
        works:[{name, vols:[{n,t,i,d,c,s,nm}]}] | sets:[{name,isbn,date,cover,lineup}] } ] }
再実行=全再生成(冪等)。週次の手順1(step zenshuu-view)が毎回回す(2026-12-25〜)。マニフェスト更新後は手で回して commit。
★各巻の行き先(作品頁)は、毎回「今のISBN索引」で引き直す(2026-12-25)。マニフェストの prod_slug は7月に固めた物で、
  その後の統合・改名・非掲載化が入らず、行き先の無いリンク(ninjahattori-kun / yorinuki-sazae-san)が出ていた。
"""
import gzip
import io
import json
import os
import re
import sys
import unicodedata

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
Z = os.path.join(ROOT, ".cache", "enrich-material", "zenshuu")
OUT = os.path.join(ROOT, "data", "zenshuu-view.json")

META = {
    # key: (表示名, 出版社, 定義巻数, 軸)  年はデータから算出
    "mizuki": ("水木しげる漫画大全集", "講談社", 103, "num"),
    "tezuka": ("手塚治虫漫画全集", "講談社", 400, "num"),
    "tezuka-bunko": ("手塚治虫文庫全集", "講談社", 200, "num"),
    "kamuiden": ("カムイ伝全集", "小学館", 38, "num"),
    "tsuge-taizen": ("つげ義春大全", "講談社", 22, "num"),
    "tsuge": ("つげ義春全集", "筑摩書房", 9, "num"),
    "hasegawa": ("長谷川町子全集", "朝日新聞社", 34, "num"),
    "fujiko-f": ("藤子・F・不二雄大全集", "小学館", 115, "works"),
    "fujiko-land": ("藤子不二雄ランド", "中央公論社", 301, "works"),
    "ishinomori": ("石ノ森章太郎萬画大全集", "角川書店", 500, "sets"),
}
# ★作家名(2026-09-23 SEO): 頁titleを「<作家> 作品一覧(<全集名> 全N巻)」にするため。
#   Bing実測で「水木しげる 作品一覧」を /zenshuu/mizuki が受けていた(8.9位・クリック0)。
#   None = 作家の作品一覧と名乗れない全集(カムイ伝全集=1作品の全集)→ title は従来形。
AUTHOR = {
    "mizuki": "水木しげる", "tezuka": "手塚治虫", "tezuka-bunko": "手塚治虫",
    "kamuiden": None, "tsuge-taizen": "つげ義春", "tsuge": "つげ義春",
    "hasegawa": "長谷川町子", "fujiko-f": "藤子・F・不二雄", "fujiko-land": "藤子不二雄",
    "ishinomori": "石ノ森章太郎",
}


# ★題で探す時の作者名(1つの全集に複数の名義が在る物だけ。無い物は AUTHOR)。
#   藤子不二雄ランドは2人の合同の全集で、頁の作者名は 藤子不二雄/藤子・F・不二雄/藤子不二雄Ⓐ に分かれる。
TITLE_AUTHORS = {
    "fujiko-f": {"藤子・F・不二雄", "藤子不二雄", "藤子不二雄F"},
    "fujiko-land": {"藤子不二雄", "藤子・F・不二雄", "藤子不二雄Ⓐ", "藤子不二雄F"},
}
# ★題がサイトの題と違うが同じ作品の巻(1件ずつ確かめた物だけ・2026-12-25)。キー = ISBN か 作品グループ名
PIN = {
    "9784091434487": "seijin-dobinson-hyouryuuki",    # ドビンソン漂流記 = サイトの題は『星人ドビンソン漂流記』(藤子不二雄ランド版の題)
    "9784124101980": "daichouhen-doraemon",            # のび太の魔界大冒険 = 大長編ドラえもんの5冊目
    "大長編ドラえもん : 映画原作": "daichouhen-doraemon",
    "9784091879011": "kamui-den",                      # カムイ伝全集 第1部の15巻セット
    "9784022571007": "sazae-san",                      # 長谷川町子全集30『サザエさん 別冊』
    "9784022571021": "sazae-san-tabiaruki",            # 同32『サザエさんうちあけ話 ; サザエさん旅あるき』の合本(うちあけ話の頁は無い)
}
# ★全集の巻ではない本(題が似ていて紛れた物)
NOT_IN = {
    "tsuge": {"9784480818652"},                        # 『つげ義春が語る マンガと貧乏』(2024年の別の本。画面の年が 1993〜2024 になっていた)
}


def _link_by_title(works, names, key):
    """★結線fallback(2026-07-21): manifestの結線はISBN一致のみ(_zenshuu-manifest.py)で、
    本番頁が標準版(秋田書店等)しか持たない作品は全集ISBNで引けず未結線だった
    (ブラック・ジャック/どろろ/アドルフに告ぐ等158巻=実は全部本番に存在=ユーザ指摘で発覚)。
    作品グループ名×著者の正規化完全一致・一意の時だけ本番slugへ結線する。
    少女クラブ版/小学一年生版など題が完全一致しない別版は結線しない(正確性優先)。
    ★2026-12-25: 手塚の2つだけでなく全部の全集に掛ける。サザエさん23冊・藤子不二雄ランドのドラえもん45冊など
      92冊が「作品のページはありません」と出ていた(頁は在る)。"""
    from _idx_authors import au_names
    d = json.load(io.open(os.path.join(ROOT, "data", "manga-list-index.json"), encoding="utf-8"))
    fi = d["f"]; si = fi.index("slug"); ti = fi.index("title"); ai = fi.index("authors")

    def _n(s):
        return re.sub(r"[\s・.,、。()（）\[\]!！?？:：=＝\-]", "", unicodedata.normalize("NFKC", s or "")).lower()

    m = {}
    for r in d["d"]:
        if names & set(au_names(r[ai])):
            k = _n(r[ti])
            m[k] = None if k in m else r[si]  # 同題複数頁は結線しない(一意のみ)
    hit = 0
    for ws in works:
        k = _n(ws["name"])
        slug = m.get(k)
        if not slug:
            if k in m and any(not v.get("s") for v in ws["vols"]):
                print(f"  {key}: 同じ題の頁が複数=結べない → {ws['name']}", file=sys.stderr)
            continue
        for v in ws["vols"]:
            if not v.get("s"):
                v["s"] = slug
                hit += 1
    if hit:
        print(f"  {key}: 題と作者で結んだ巻 +{hit}", file=sys.stderr)
    return works


def _link_rest(works, live):
    """残りの巻: ①確かめ済みの表(PIN) ②同じ題のまとまりの行き先が1頁だけ ③全集まるごとの行き先が1頁だけ、の順に結ぶ。"""
    for ws in works:
        for v in ws["vols"]:
            v["s"] = v.get("s") or live.page(PIN.get(v.get("i") or "") or PIN.get(ws["name"]))
    whole = {v["s"] for ws in works for v in ws["vols"] if v["s"]}
    for ws in works:
        own = {v["s"] for v in ws["vols"] if v["s"]}
        to = own if len(own) == 1 and not ws["name"].startswith("その他") else whole
        if len(to) == 1:
            for v in ws["vols"]:
                v["s"] = v["s"] or next(iter(to))


class Live:
    """今、公開一覧に在る頁だけを行き先にする。ISBN索引 → 無ければ古い名前を転送でたどる → それも無ければ行き先なし。"""

    def __init__(self):
        import subprocess
        import yaml
        lp = os.path.join(ROOT, "data", "manga-list-index.json")
        ip = os.path.join(ROOT, ".cache", "isbn-page-index.json")
        if not os.path.exists(ip) or os.path.getmtime(ip) < os.path.getmtime(lp):
            subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "_exists.py"), "--build"], check=True)
        d = json.load(io.open(lp, encoding="utf-8"))
        si = d["f"].index("slug")
        self.pub = {r[si] for r in d["d"]}
        self.idx = json.load(io.open(ip, encoding="utf-8"))
        with io.open(os.path.join(ROOT, "data", "slug-aliases.yml"), encoding="utf-8") as f:
            self.al = {str(k): str(v) for k, v in (yaml.load(f, yaml.CSafeLoader) or {}).items()}

    def page(self, s):
        seen = set()
        while s and s not in self.pub and s in self.al and s not in seen:
            seen.add(s)
            s = self.al[s]
        return s if s in self.pub else None

    def of(self, isbn, old):
        """その巻が載っている頁。複数の頁に在る時は、前からの行き先を優先する。"""
        old = self.page(old)
        now = [x for x in (self.page(s) for s in self.idx.get(isbn or "") or []) if x]
        return old if (old in now or not now) else now[0]


def _cov(u):
    """楽天の「画像なし」プレースホルダを弾き、_ex は 300x300 に揃える。
    ★noimage_01.gif を書影として出すと「画像あり」に見えて表示が壊れる
      ([[rakuten_cover_data_asset]] noimage除外必須。 2026-07-25 石ノ森15本で発覚)。"""
    if not u or "noimage" in u:
        return None
    if u.startswith("https://thumbnail.image.rakuten.co.jp/"):
        base, _, q = u.partition("?")
        if (not q) or q.startswith("_ex="):
            return base + "?_ex=300x300"
    return u


def load_covers():
    m = {}
    p = os.path.join(ROOT, "data", "seeds", "covers.jsonl.gz")
    with gzip.open(p, "rt", encoding="utf-8") as f:
        for l in f:
            try:
                o = json.loads(l)
                m[o["isbn13"]] = o["cover_url"]
            except Exception:
                pass
    # ★cover-override.jsonl を重ねる(空値=書影なし確定=削除。promoteの_cover_forと同じ規約 2026-08-04
    #   三つ目がとおる全集6巻のnoimage緑アイコンが/zenshuuに残った実害)。
    po = os.path.join(ROOT, "data", "seeds", "cover-override.jsonl")
    if os.path.exists(po):
        for l in open(po, encoding="utf-8"):
            try:
                o = json.loads(l)
            except Exception:
                continue
            if o.get("isbn13") and "cover_url" in o:
                k = str(o["isbn13"]).replace("-", "")
                if o.get("cover_url"):
                    m[k] = o["cover_url"]
                else:
                    m.pop(k, None)
    return m


_VOLTAIL = re.compile(
    r"[\s　.。･・]*(?:第?[0-9０-９]{1,3}巻?|[（(][0-9０-９]{1,3}[)）]|上|中|下|前編|後編|別巻)"
    r"[\s　]*(?:[（(][^)）]*[)）])?$")


def work_of(title):
    """巻表記を剥がして作品グループ名に。NDL複合題(A ; B)は前半を代表に"""
    t = unicodedata.normalize("NFKC", (title or "").strip())
    t = re.sub(r"\s*\|\s*.*$", "", t)
    t = t.split(" = ")[0].strip()          # ローマ字併記尾を落とす
    t = re.sub(r"\s*:\s*全\s*$", "", t)  # 「〜 : 全」
    if " ; " in t:
        t = t.split(" ; ")[0].strip()
    prev = None
    while prev != t:
        prev = t
        t = _VOLTAIL.sub("", t).strip()
    # 複合巻題「貸本漫画集 1 ロケットマン 他」型 = 数字より前をグループ名に(水木正典題 2026-07-19)
    m = re.match(r"^(.{2,20}?)[\s　]*[0-9０-９]{1,3}[\s　].+", t)
    if m:
        t = m.group(1).strip()
    return t or "その他"


def vol_sort_key(o):
    if o.get("num"):
        return (0, o["num"], "")
    return (1, 0, (o.get("date") or "9999") + (o.get("title") or ""))


def main():
    if not os.path.isdir(Z):  # 材料(マニフェスト)はこの PC の .cache だけに在る = 別PCでは前の一覧のままにして週次を止めない
        print(f"★材料が無い({Z}) = 作り直さず前の一覧のまま")
        return
    covers = load_covers()
    live = Live()
    cols = []
    for key, (name, pub, total, axis) in META.items():
        if axis == "sets":
            sets = []
            fl = {}
            flp = os.path.join(Z, "fukkan-lineups.json")
            if os.path.exists(flp):
                fl = {int(k): v for k, v in json.load(io.open(flp, encoding="utf-8")).items()}
            rows = [json.loads(l) for l in io.open(os.path.join(Z, "rakuten-ishinomori-full.jsonl"), encoding="utf-8")]
            def ki_of(r):
                m = re.search(r"(\d+)期", r.get("title") or "")
                return int(m.group(1)) if m else 99
            for r in sorted(rows, key=ki_of):
                k = ki_of(r)
                lu = (fl.get(k) or {}).get("lineup", "")
                if lu in ("", "未定"):
                    lu = None
                sets.append({"n": k, "name": f"第{k}期", "isbn": r["isbn"],
                             "date": (r.get("salesDate") or "").replace("頃", ""),
                             # ★楽天の「画像なし」プレースホルダ(noimage_01.gif)は書影として出さない
                             #   ([[rakuten_cover_data_asset]] noimage除外必須。2026-07-25 石ノ森15本で発覚)
                             "cover": _cov(r.get("cover")), "lineup": lu})
            cols.append({"key": key, "name": name, "author": AUTHOR.get(key), "publisher": pub, "total": total,
                         "years": "2006-2008", "axis": "sets", "linked": 0, "complete": False,
                         "guinness": True, "covers": [s["cover"] for s in sets[:3] if s.get("cover")],
                         "sets": sets})
            continue
        mf = [json.loads(l) for l in io.open(os.path.join(Z, f"manifest-{key}.jsonl"), encoding="utf-8")]
        # ★日本の本(978-4)だけ。藤子F大全集に中国・台湾版(『哆啦A夢』『奇天烈大百科』等)が25行混ざっていた(2026-12-25)
        _n = len(mf)
        mf = [o for o in mf if not o.get("isbn13") or str(o["isbn13"]).startswith("9784")]
        if len(mf) < _n:
            print(f"  {key}: 日本の本でない {_n - len(mf)} 行を除外", file=sys.stderr)
        mf = [o for o in mf if o.get("isbn13") not in NOT_IN.get(key, ())]
        if key == "tezuka":
            # ★全集400巻純化(2026-07-21 ユーザ指摘「手塚は400冊では?」):
            #   manifestには別版・関連本・NDL別レコードが混ざり478行あった。
            #   ①「全集(NNN(別巻M))」型のISBN付き別レコード → 同番号の番号行(ISBN無)へISBN/日付/slugをマージ
            #   ②番号なし行(講談社豪華版・復刊長編冒険漫画版・立東舎集成・中国語版・DX版401-405等) → drop
            #   = 表は講談社手塚治虫漫画全集の400行(本編382+別巻18)だけにする
            _bynum = {o.get("num"): o for o in mf if o.get("num")}
            _bekkan = re.compile(r"全集[（(](\d+)")
            for o in mf:
                if o.get("num"):
                    continue
                _m = _bekkan.search(o.get("title") or "")
                _tgt = _bynum.get(int(_m.group(1))) if _m else None
                if _tgt is not None and not _tgt.get("isbn13"):
                    _tgt["isbn13"] = o.get("isbn13")
                    if not _tgt.get("date"):
                        _tgt["date"] = o.get("date")
                    if not _tgt.get("prod_slug"):
                        _tgt["prod_slug"] = o.get("prod_slug")
            mf = [o for o in mf if o.get("num")]
            # ★巻別是正(2026-07-21 NDL照会で確定):
            #   384/386=立東舎復刻ISBNが別巻の座を占有→講談社正本(NDL題)へ差し替え
            #   164-167=NDLレコードの題欠落(「全集(164)」)→シリーズ番号でブラック・ジャックと確定
            _fix = {
                384: ("手塚治虫小説集", "9784061759848", "1996-03"),
                386: ("手塚治虫シナリオ集", "9784061759862", "1996-07"),
                # 122=文庫全集(2011)ISBNが座を占有→全集正本へ(書影も文庫版が出ていた=ユーザ発見)
                122: ("タイガーブックス 2", "9784061087224", "1978-04"),
                164: ("ブラック・ジャック", None, None), 165: ("ブラック・ジャック", None, None),
                166: ("ブラック・ジャック", None, None), 167: ("ブラック・ジャック", None, None),
            }
            for o in mf:
                fx = _fix.get(o.get("num"))
                if fx:
                    o["title"] = fx[0]
                    if fx[1]:
                        o["isbn13"], o["date"], o["prod_slug"] = fx[1], fx[2], None
        years = sorted(int(m.group(0)) for o in mf if (m := re.search(r"(19|20)\d{2}", str(o.get("date") or ""))))
        groups = {}
        order = []
        for o in sorted(mf, key=vol_sort_key):
            w = work_of(o.get("title") or "")
            if w.startswith(name[:6]):
                w = "その他・巻題確認中"  # NDL/楽天題がシリーズ名だけの行(見た目確認用の仮グループ)
            if w not in groups:
                groups[w] = []
                order.append(w)
            slug = (o.get("prod_slug") or [None])
            slug = live.of(o.get("isbn13"), slug[0] if isinstance(slug, list) else slug)
            groups[w].append({
                "n": o.get("num"), "t": unicodedata.normalize("NFKC", (o.get("title") or "").strip())[:48],
                "i": o.get("isbn13"), "d": (o.get("date") or "")[:7],
                "c": covers.get(o.get("isbn13") or ""), "s": slug,
                **({"nm": True} if o.get("nonmanga") else {}),
            })
        works = [{"name": w, "vols": groups[w]} for w in order]
        names = TITLE_AUTHORS.get(key) or ({AUTHOR[key]} if AUTHOR.get(key) else set())
        if names:
            works = _link_by_title(works, names, key)
        if key in ("tezuka", "tezuka-bunko"):
            # ★巻番号ピン結線(2026-07-21): 題が本編と別表記の版は fallback で結線されないため明示。
            #   少女クラブ版(85/86=リボンの騎士・200=火の鳥)/小学一年生版(310=ユニコ)は
            #   同一作品の初出誌版=主頁へ(別頁を立てるほどの巻数でない・ユーザ400冊完備裁定)。
            _pin = {"tezuka": {85: "ribon-no-kishi", 86: "ribon-no-kishi", 200: "hinotori", 310: "unico",
                    # MW=表記(ムウ)付きでfallback不一致 / 奥義=「手塚治虫漫画…」始まりの題が
                    # 仮グループ(その他)送りになりグループ名照合に乗らない → 番号でピン
                    301: "mw", 302: "mw", 303: "mw", 391: "tezuka-osamu-manga-no-ougi"},
                    # 文庫全集: 少女クラブ版(121/166)=主頁へ(400巻側と同じ裁定)。
                    # 22=合本(先頭作品頁へ=400巻の合本巻慣行) / 131・152=グループ名の数字剥がれ /
                    # 134=おもしろブック版(別版→主頁=少女クラブ裁定と同型) / 200=寶/宝字体差
                    "tezuka-bunko": {121: "ribon-no-kishi", 166: "hinotori",
                                     22: "rosutowaarudo", 131: "aventure-21", 134: "lion-books",
                                     152: "dust-8", 200: "shin-takarajima"}}[key]
            for ws in works:
                for v in ws["vols"]:
                    if not v.get("s") and v.get("n") in _pin:
                        v["s"] = live.page(_pin[v["n"]])
        _link_rest(works, live)
        # 残り = サイトに頁の無い作品。新しい頁を足したら次の実行で自動でつながる
        no = [f"{ws['name']}({sum(1 for v in ws['vols'] if not v['s'])})" for ws in works if any(not v["s"] for v in ws["vols"])]
        if no:
            print(f"  {key}: 頁の無い作品 {len(no)} → {'・'.join(no)}", file=sys.stderr)
        linked = sum(1 for ws in works for v in ws["vols"] if v["s"])
        n_isbn = sum(len(ws["vols"]) for ws in works)
        complete = (key in ("mizuki", "kamuiden", "tsuge", "tsuge-taizen", "hasegawa")) or linked >= total
        # コーナー用: 別グループから書影3枚
        cvs = []
        for ws in works:
            for v in ws["vols"]:
                if v["c"]:
                    cvs.append(v["c"])
                    break
            if len(cvs) >= 3:
                break
        cols.append({"key": key, "name": name, "author": AUTHOR.get(key), "publisher": pub, "total": total,
                     "years": f"{years[0]}-{years[-1]}" if years else "",
                     "axis": axis, "linked": linked, "isbns": n_isbn,
                     "complete": complete, "covers": cvs, "works": works})
    # コーナー表示順 = 完備→大物
    orderkey = ["mizuki", "tezuka", "tezuka-bunko", "kamuiden", "tsuge-taizen", "hasegawa", "tsuge", "fujiko-f", "fujiko-land", "ishinomori"]
    cols.sort(key=lambda c: orderkey.index(c["key"]))
    # ★番人: 公開一覧に無い行き先が1つでも在れば書かずに止める
    dead = sorted({v["s"] for c in cols for w in c.get("works") or [] for v in w["vols"] if v.get("s") and v["s"] not in live.pub})
    if dead:
        sys.exit(f"★行き先の無いリンク {len(dead)} 件 = 書き出し中止: {dead[:10]}")
    json.dump({"collections": cols}, io.open(OUT, "w", encoding="utf-8"), ensure_ascii=False)
    kb = os.path.getsize(OUT) // 1024
    print(f"→ {OUT} ({kb}KB) / {len(cols)}全集 / works計{sum(len(c.get('works') or []) for c in cols)}")


if __name__ == "__main__":
    main()
