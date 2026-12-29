"""step G: db-v2.sqlite + series-supplement-v2.yml から MANGAL yml を 生成。

v1 scope: 既存 56 yml に 対応する series のみ regenerate
  - data/manga/*.yml の slug を 起点に db-v2 で 検索
  - 新 schema (= subtitle, subtitle_kana, volume_label 等) で 出力
  - data/manga.v2/<slug>.yml に書き出し (= 旧 data/manga は 不変)
  - 後で diff で 比較

filter (= step A/B、 「本編以外は極力表示しない」):
  - step A: 同 qid series で 「親 / 子」 関係 検出
            親 = title が prefix で 親 has MORE volumes → 子 is spinoff
  - step B: 本編 series 内の edition filter
            keep: standard / bunkobon / wideban / kanzenban / shinsoban / aizoban
            drop: anime / other / renewal
            drop imprint: 'My first big%' / '%コンビニ%' / '%増刊%'
            spinoff series は max(release_date) >= CUTOFF_YEAR なら keep
"""

import csv
import datetime
import html
import json
import os
import re
import sqlite3
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _genre_rules import derive as _derive_genres  # 派生ジャンル規則(正本=scripts/_genre_rules.py)
import _other_names  # 他言語名(other_names)の組み立て(正本=scripts/_other_names.py)
import _kana_rules  # よみの決まり(正本=scripts/_kana_rules.py・題の助詞 は→ワ/を→オ・作者のよみの肩書き落とし)
import _author_keys  # 作者の頁のアドレスの台帳(正本=scripts/_author_keys.py・よみを直しても公開済みのアドレスを動かさない)
import _outside_books  # 元の記録に無い本を版に入れる表(正本=scripts/_outside_books.py・種=data/seeds/outside-books.tsv)
import _pub_role  # 出版社 = 売る会社(発売元)でなく出した会社(発行元)(正本=scripts/_pub_role.py)

# 高速 YAML loader (= libyaml の CSafeLoader、 なければ pure-python に fallback)。
# series-supplement-v2.yml (= 92万行) を pure-python で読むと数分かかるため。
# parse 結果は yaml.safe_load と完全同一。
try:
    from yaml import CSafeLoader as _YLoader
except ImportError:  # libyaml 無し環境
    from yaml import SafeLoader as _YLoader


def _yload(f):
    return yaml.load(f, Loader=_YLoader)


ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / ".cache" / "db-v2.sqlite"
SEED3 = ROOT / "data" / "seeds" / "series-supplement-v2.yml"
# ★フリガナ補正 seed (= 3ソースconsensus: NDL公式 / 種3-AI / 種2-MADB)。 種2/種3とも
# 誤り(副題/著者名/英字混入)だった key を NDL ground-truth 等で補正。 title_kana を
# ★最優先(series_row[種2]/src_yml[種3]より先)で読む。 blast radius=本file記載keyのみ。
FURIGANA_CORR = ROOT / "data" / "seeds" / "furigana-corrections.yml"
FURIGANA_FILL = ROOT / "data" / "seeds" / "title-kana-fill.yml"  # MADB由来 kana 補完(欠落埋め)
SRC_DIR = ROOT / "data" / "manga"
OUT_DIR = ROOT / "data" / "manga.v2"
MERGE_YML = ROOT / "data" / "seeds" / "series-merge.yml"
# 自動生成 merge (= 著者集合+title、 scripts/_gen-author-set-merges.py)。 JSON で持つ
# (= 約1万 group の PyYAML パースは遅い、 json.load は <1秒)。 hand yaml と両方 load し
# 同 sid は hand 版優先。 docs/series-fragmentation-analysis.md。
AUTO_MERGE_JSON = ROOT / "data" / "seeds" / "series-merge-auto.json"
ADULT_OVERRIDES = ROOT / "data" / "seeds" / "adult-overrides.yml"
# ★画集 = 漫画と別カテゴリ・別ストリーム (art-books.v2)。 設計 docs/art-book-display-design.md。
ART_BOOKS_YML = ROOT / "data" / "seeds" / "art-books.yml"
ART_BOOK_EXCLUDE_YML = ROOT / "data" / "seeds" / "art-book-exclude-isbn.yml"
ART_BOOK_SEGMENTED_YML = ROOT / "data" / "seeds" / "art-book-furigana-segmented.yml"
# ★書影を promote 内で直接貼る (= 旧 _apply-covers-stage.py の 66k 再走を廃止=毎回-50分)。
# covers.jsonl.gz (isbn13→cover_url) を lazy load し clean_vol で null cover を埋める。
COVERS_GZ = ROOT / "data" / "seeds" / "covers.jsonl.gz"

# ★レーベル→対象読者(demographic)の対応表(2026-11-27 ユーザ裁定)。 最終passで空の頁だけ埋める。
_IMPRINT_DEMO = None
def _norm_label_for_demo(x):
    """imprint を対応表のキー形にする(表を作った docs/production-diagnostics/label-demographic-review.tsv と同じ式)。"""
    import unicodedata as _ud
    x = _ud.normalize("NFKC", str(x or "")).strip().strip("'\"")
    x = re.sub(r"\s+", " ", x)
    x = re.sub(r"[\s]*[\d]+$", "", x)
    w = x.split(" ")
    if len(w) >= 2 and w[0] == w[1]:
        x = w[0]
    x = re.sub(r" (CM|CMK|C)$", "", x)
    return re.sub(r"\s", "", x).casefold()   # ★大文字小文字・空白のちがい(GUSH COMICS / Gush comics)は同じレーベル(2026-12-27)
def _imprint_demographic_map():
    global _IMPRINT_DEMO
    if _IMPRINT_DEMO is None:
        p = ROOT / "data" / "seeds" / "imprint-demographic.yml"
        d = (yaml.safe_load(p.read_text(encoding="utf-8")) or {}) if p.exists() else {}
        _IMPRINT_DEMO = {"labels": {_norm_label_for_demo(k): v for k, v in (d.get("labels") or {}).items()},
                         "publishers": dict(d.get("publishers_without_imprint") or {}),
                         "realign": dict(d.get("realign") or {})}
    return _IMPRINT_DEMO
_ORIG_LABEL: dict = {}   # 巻のISBN → その作品の元の版(頁に並べていない一番古い版)のレーベル


def _orig_label(e: dict) -> str | None:
    """版 e の作品の、元の版のレーベル(頁に並べている版と違う時だけ)。★表示には使わない
    = 連載誌・ジャンル・対象読者の手がかり専用(2026-12-28)。"""
    for v in (e.get("volumes") or []):
        if v.get("isbn13"):
            x = _ORIG_LABEL.get(_norm_isbn(v["isbn13"]))
            if x:
                return x
    return None


def _fill_demographic_from_imprint(d, stem=None):
    """demographic が空(or other)の頁だけ対応表で埋める。 埋めたら True。
    版ごとのレーベルが表で別の値に割れる頁は埋めない(混在=空のまま)。
    ★realign(seed)に在る頁だけは既存値を表の値へ上書きする(2026-11-27 ユーザ裁定「b」)。"""
    m = _imprint_demographic_map()
    rv = m["realign"].get(stem or "") or m["realign"].get(d.get("slug") or "")
    if rv:
        if d.get("demographic") == rv:
            return False
        d["demographic"] = rv
        return True
    if d.get("demographic") and d.get("demographic") != "other":
        return False
    imps = [x for x in (_norm_label_for_demo(_orig_label(e) or e.get("imprint")) for e in (d.get("editions") or []) if isinstance(e, dict)) if x]
    vals = {m["labels"][x] for x in imps if x in m["labels"]}
    if not imps:
        v = m["publishers"].get(d.get("publisher") or "")
        vals = {v} if v else set()
    if len(vals) != 1:
        return False
    d["demographic"] = vals.pop()
    return True


_MAG_DEMO = None
def _mag_demo_map():
    global _MAG_DEMO
    if _MAG_DEMO is None:
        _m = yaml.safe_load((ROOT / "data" / "magazines.yml").read_text(encoding="utf-8")) or {}
        _MAG_DEMO = {k: v.get("demographic") for k, v in _m.items() if isinstance(v, dict) and v.get("demographic")}
    return _MAG_DEMO


def _demographic_from_magazine(d, stem=None):
    """★2026-12-13 ユーザ裁定「誌に合わせる」(仕様書 6.8・12/12 の③A=対象読者は変えない を改めた):
    連載誌に強い根拠がある頁は、対象読者を誌の対象読者(data/magazines.yml)に合わせる。 変えたら True。
    強い根拠 = 根拠台帳の強い根拠にその誌が在る / magazine-corrections でその誌に直した頁。
    人の決めた値は動かさない = edition-overrides の demographic / imprint-demographic.yml の realign。"""
    mag = d.get("magazine")
    if not mag:
        return False
    md = _mag_demo_map().get(mag)
    if not md or d.get("demographic") == md:
        return False
    slug = d.get("slug") or ""
    keys = [k for k in dict.fromkeys((slug, stem or "", _slug_override(slug))) if k]
    ev = any(mag in (_MAG_STRONG.get(k) or ()) for k in keys) or \
        any((_MAG_CORR.get(k) or {}).get("magazine") == mag for k in keys)
    if not ev:
        return False
    if any((_load_edition_overrides().get(k) or {}).get("demographic") for k in keys):
        return False
    if any(k in _imprint_demographic_map()["realign"] for k in keys):
        return False
    d["demographic"] = md
    return True

# ★特装版是正 seed(案B: 通常版を主に・特装はvariants併存)。 6ファイルを順に読み後勝ち。
#   旧 _special_edition_fix_apply.py の直接パッチはフルpromoteで消えた(2026-07-03発覚)→promote内蔵で恒久化。
_SPECIAL_FIX = None
def _special_fix_map():
    global _SPECIAL_FIX
    if _SPECIAL_FIX is None:
        _SPECIAL_FIX = {}
        import yaml as _y
        for name in ("special-edition-fix.yml", "special-edition-fix-b.yml", "special-edition-fix-extra.yml",
                     "special-edition-fix-ndl.yml", "special-edition-fix-redo.yml", "special-edition-fix-redo2.yml"):
            p = ROOT / "data" / "seeds" / name
            if not p.exists():
                continue
            d = _y.safe_load(p.read_text(encoding="utf-8")) or {}
            for c in (d.get("corrections") or []):
                si = str(c.get("special_isbn") or "")
                ni = str(c.get("normal_isbn") or "")
                # ★出版社コード跨ぎペアは無視(臨場→王様ゲーム型の誤爆ガード 2026-07-03。seed側も除去済だが二重防御)
                if len(si) == 13 and len(ni) == 13 and si[4:6] != ni[4:6]:
                    continue
                if si:
                    _SPECIAL_FIX[si] = c
    return _SPECIAL_FIX

# ★特装版が通常版を押し出す型(2026-12-19 月次1.2.23 実踏6件: ちいかわ9/僕ヤバ14/花子くん26 ほか)。
#   種4に通常版が在るのに、MADB が同じ番号で特装版・限定版を登録すると、下の「同番号が種2に在れば種4を足さない」
#   ガードで通常版が退役し、頁の主巻が特装版になる。 種2(MADB)の巻には版の別を示す欄が無いので、
#   楽天の題(手元の題索引 + 予約収穫の履歴)で「特装版/限定版…」を名乗るかを見る。
#   ★手元に無い PC では題が引けない = 従来どおり(種2優先)に倒れる(誤って入れ替えない側)。
_SPECIAL_SWAPS: list = []   # (通常版ISBN, 特装版ISBN) = 今回入れ替えた巻(終了時に件数を出す)
# ★通常版ISBN → 先に出た特装版の発売日(2026-12-28)。 限定版が先・通常版が何年か後に出た本(ナイトミルクヘブン 2017→2020)で、
#   入れ替えた後も「始まりの年」を最初に本が出た年のままにする。 年の計算だけに使う(巻の発売日は通常版の日付)。
_SEF_FIRST: dict = {}
def _first_pub(v):
    d = str(v.get("release_date") or "")
    s = _SEF_FIRST.get(_norm_isbn(v.get("isbn13"))) if v.get("isbn13") else None
    return min(d, s) if d and s else d
_SPECIAL_TITLE_RE = re.compile(r"特装版|限定版|エキスパンションパス|特別版|豪華版|同梱版|特装|限定")
_RAKUTEN_TITLES = None
def _rakuten_title(isbn):
    global _RAKUTEN_TITLES
    if _RAKUTEN_TITLES is None:
        _RAKUTEN_TITLES = {}
        try:
            _p = ROOT / ".cache" / "isbn-title-map.json"
            if _p.exists():
                _RAKUTEN_TITLES.update(json.loads(_p.read_text(encoding="utf-8")))
        except Exception:
            pass
        try:
            _p = ROOT / ".cache" / "preorders" / "harvest-history.jsonl"
            if _p.exists():
                for _ln in _p.read_text(encoding="utf-8").splitlines():
                    if _ln.startswith("{"):
                        try:
                            _d = json.loads(_ln)
                        except Exception:
                            continue
                        if _d.get("isbn") and _d.get("title"):
                            _RAKUTEN_TITLES.setdefault(str(_d["isbn"]), _d["title"])
        except Exception:
            pass
    return str(_RAKUTEN_TITLES.get(str(isbn or "")) or "")


def _special_label(title):
    m = _SPECIAL_TITLE_RE.search(title or "")
    if not m:
        return None
    w = m.group(0)
    return w if w.endswith("版") else w + "版"


# ★団体名の作者が「作・画」で載る型(2026-12-19 全頁で83件: バンダイナムコ系/サンライズ/コナミ/セガ/日本放送協会/製作委員会…)。
#   MADB の既定役割 writer_artist のまま残ったもの。 団体は絵を描かない = 人の作者が別に居れば原作側(original_authors)へ回す。
#   ★団体だけの頁は触らない(誰が描いたか分からないのに作画を空にしない)。 ペンネームは名指しで除く。
_ORG_AUTHOR_RE = re.compile(
    r"株式会社|有限会社|\(株\)|（株）|㈱|製作委員会|制作委員会|^日本放送協会$|^NHK|エンタープライズ|エンターテインメント|"
    r"エンタテインメント|フィルムワークス|ピクチャーズ|アニメーション$|ゲームス$|テイルズスタジオ|^サンライズ$|^任天堂$|"
    r"^ナムコ$|^バンダイ|^セガ(?:\s*\(|$)|^コナミ|^東映|^東宝")
_ORG_AUTHOR_PENNAME = {"渡辺電機(株)", "渡辺電機（株）"}
_ORG_AUTHOR_STATS = {"pages": 0, "moved": 0}


def _org_authors_to_original(y):
    auth = y.get("authors") or []
    org = [a for a in auth if a.get("role") in ("writer_artist", "artist")
           and str(a.get("name") or "") not in _ORG_AUTHOR_PENNAME and _ORG_AUTHOR_RE.search(str(a.get("name") or ""))]
    if not org or len(org) == len(auth):
        return False
    y["authors"] = [a for a in auth if a not in org]
    have = {str(a.get("name")) for a in (y.get("original_authors") or [])}
    y["original_authors"] = list(y.get("original_authors") or []) + [
        {**a, "role": "writer"} for a in org if str(a.get("name")) not in have]
    _ORG_AUTHOR_STATS["pages"] += 1
    _ORG_AUTHOR_STATS["moved"] += len(org)
    return True


_SPECIAL_BY_NORMAL = None
# ★同じ巻に特装版が2種類在る(2026-12-26 しゅごキャラ!11: 「同番号の取り合い」(12-19)が先に特装版を1つ並べると、
#   下の _sbn の pass が「もう在る」と見て、種に在る限定版を足さず、頁から消えた)。 種に also: true を書いた行だけ、消さずに足す。
#   ★全部を自動で足さないのは、種の側に別の巻・別作品を指す行が在り得るため(citrus 6 → citrus + 6 等を同日に是正)。
_SPECIAL_ALSO = None
def _special_also():
    global _SPECIAL_ALSO
    if _SPECIAL_ALSO is None:
        _SPECIAL_ALSO = {}
        for c in _special_fix_map().values():
            if c.get("also") and c.get("variant"):
                _SPECIAL_ALSO.setdefault(str(c.get("normal_isbn") or ""), []).append(c)
    return _SPECIAL_ALSO

def _special_by_normal():
    global _SPECIAL_BY_NORMAL
    if _SPECIAL_BY_NORMAL is None:
        _SPECIAL_BY_NORMAL = {}
        for si, c in _special_fix_map().items():
            ni = str(c.get("normal_isbn") or "")
            if ni:
                _SPECIAL_BY_NORMAL[ni] = c
    return _SPECIAL_BY_NORMAL

# ★HTMLの文字参照を元の文字へ(2026-11-04 ユーザ「1から8直して」の③)。
#   楽天 itemCaption や MADB の値に `&quot;` `&amp;` `&#9825;` が入ったまま頁に焼かれ、React が
#   それを文字のまま出していた(実測12頁: 悪役貴族〜の見出しが「&quot;実力&quot;」、つつぬけ。のレーベルが「H &amp」)。
#   ★セミコロンで閉じた正式な参照だけを戻す。 html.unescape を丸ごと掛けると「&not」等の旧式参照まで
#     解釈し、題名「Rock&nothing」が「Rock¬hing」に化ける。
#   ★MADB のレーベル欄は「H &amp; C comics」を `;` で切った残骸(「H &amp」「&amp」)が種2に20版ある。
#     参照としては壊れているので戻せない → 楽天 seriesName で確かめた組だけ正しい名前に、他は空にする
#     (「大洋図書 / H &amp」と出すより出版社だけの方がよい)。
_ENTITY_RE = re.compile(r"&(?:#[0-9]{1,7}|#[xX][0-9a-fA-F]{1,6}|amp|quot|apos|lt|gt);")
_TRUNC_IMPRINT_RE = re.compile(r"&amp$")
_TRUNC_IMPRINT_FIX = {  # (版の出版社表示名, 壊れた値) → 正しいレーベル(楽天 seriesName で確認 2026-11-04)
    ("大洋図書", "H &amp"): "H&C Comics",      # 種2の16版すべて「H＆C Comics ihr HertZシリーズ」
    ("小学館", "&amp"): "フラワーコミックスα",  # 種2の2版とも「フラワーコミックス α」
}
_TEXT_FIX_STATS = {"pages": 0, "imprint_fixed": 0, "imprint_cleared": 0}


def _unescape_text(x):
    if isinstance(x, str):
        if "&" not in x:
            return x
        for _ in range(2):  # 二重エスケープ(&amp;quot;)まで戻す
            y = _ENTITY_RE.sub(lambda m: html.unescape(m.group(0)), x)
            if y == x:
                break
            x = y
        return x
    if isinstance(x, list):
        return [_unescape_text(v) for v in x]
    if isinstance(x, dict):
        return {k: _unescape_text(v) for k, v in x.items()}
    return x


def _fix_page_text(page):
    """書き出し直前の最終pass = 文字参照を戻し、`;` で切れたレーベル名を直す。 直した頁(新しい dict)を返す。"""
    fixed = _unescape_text(page)
    for e in fixed.get("editions") or []:
        if not isinstance(e, dict):
            continue
        for holder in [e] + [x for x in (e.get("versions") or []) if isinstance(x, dict)]:
            imp = holder.get("imprint")
            if isinstance(imp, str) and _TRUNC_IMPRINT_RE.search(imp):
                fix = _TRUNC_IMPRINT_FIX.get((str(holder.get("publisher") or e.get("publisher") or ""), imp))
                holder["imprint"] = fix
                _TEXT_FIX_STATS["imprint_fixed" if fix else "imprint_cleared"] += 1
    if fixed != page:
        _TEXT_FIX_STATS["pages"] += 1
    return fixed


_COVERS = None
def _cover_for(isbn13):
    global _COVERS
    if _COVERS is None:
        import gzip as _gz
        _COVERS = {}
        if COVERS_GZ.exists():
            with _gz.open(COVERS_GZ, "rt", encoding="utf-8") as _f:
                for _ln in _f:
                    try:
                        _o = json.loads(_ln); _COVERS[_o["isbn13"]] = _o["cover_url"]
                    except Exception:
                        pass
    if not isbn13:
        return None
    # ★cover-override を最優先(2026-08-04): 空値=「書影なし確定」を最終充填passでも尊重する
    #   (三つ目がとおる全集6巻: noimage除去 override が最終passのseed充填で埋め戻された実害)。
    _k = str(isbn13).replace("-", "")
    _ovr = get_cover_override()
    if _k in _ovr:
        return _norm_cover_ex(_ovr[_k]) if _ovr[_k] else None
    return _norm_cover_ex(_COVERS.get(_k))


# ★書影の _ex 正規化(2026-07-25): 楽天サムネは「1枚のマスター + _ex サイズ指定」で、
#   APIの largeImageUrl(=_ex=200x200) は最大ではない。300 にするとマスター原寸まで返り
#   (新刊 141x200 → 211x300)、マスターが小さい古書は据置き=容量も増えない。
#   seed(covers.jsonl.gz)は200x200で焼かれているので、書き出し時にここで揃える。
COVER_EX = "?_ex=300x300"


def _norm_cover_ex(url):
    if not url or not url.startswith("https://thumbnail.image.rakuten.co.jp/"):
        return url
    base, _, q = url.partition("?")
    if q and not q.startswith("_ex="):
        return url                      # 想定外クエリは触らない
    return base + COVER_EX

# ★楽天の本の絵のアドレス = 差し替えるたびに末尾の番号が上がる({ISBN}.jpg → {ISBN}_1_2.jpg → {ISBN}_1_4.jpg)。
#   古い番号の絵も消えずに残るので、古いアドレスを書いたままだと「発売前の仮の絵」が出続ける。
_RKT_BOOK_IMG = re.compile(
    r"^https://thumbnail\.image\.rakuten\.co\.jp/@0_mall/book/cabinet/\d{4}/(\d{13})(?:_(\d+)_(\d+))?\.(jpg|gif)")


def _fresher_cover(isbn13, cur):
    """cur(表や種2に書かれた書影)より手元の書影の種が新しければ、種の方を返す。 そうでなければ cur のまま。

    2026-12-27 ユーザ発見(シャニマス5巻 = 「Kadokawa Comics A」のロゴだけ): special-edition-fix 系の表が
    6月に組み立てた {ISBN}.jpg を固定で持ち、本物(_1_4.jpg)が種に在るのに負けていた。 ロゴのほか、題字の無い
    発売前の絵や「SAMPLE」も同じ型(差のあった1,518巻を絵で見比べて、見た目が変わるのは約30巻)。
    ★比べるのは同じISBNの楽天の本の絵どうしだけ。 文字だけの .gif は .jpg に勝たない。
      あえて古い絵にしたい時は cover-override.jsonl に書く(キーが在れば必ず勝つ = ここは通らない)。"""
    a = _RKT_BOOK_IMG.match(cur or "")
    if not a:
        return cur
    new = _cover_for(isbn13)
    b = _RKT_BOOK_IMG.match(new or "")
    if not b or a.group(1) != b.group(1) or b.group(4) == "gif":
        return cur
    age = lambda m: (m.group(4) == "jpg", int(m.group(2) or 0), int(m.group(3) or 0))
    return new if age(b) > age(a) else cur


# ★発売日 精密化 seed (= release-date-fill.jsonl。 2026-07-18 結線=素材ハーベスト①)。
#   楽天salesDate由来の年月日フル値。 収集時に「現在値が空 or 新値のprefix」ゲート済みだが、
#   promote時にも同条件を再チェック=純粋な精密化(年月→年月日)以外は絶対に書かない。
DATE_FILL_SEED = ROOT / "data" / "seeds" / "release-date-fill.jsonl"
_DATE_FILL = None
def _date_fill_for(isbn13):
    global _DATE_FILL
    if _DATE_FILL is None:
        _DATE_FILL = {}
        if DATE_FILL_SEED.exists():
            with DATE_FILL_SEED.open(encoding="utf-8") as _f:
                for _ln in _f:
                    try:
                        _o = json.loads(_ln)
                        if re.match(r"^\d{4}-\d{2}-\d{2}$", str(_o.get("date") or "")):
                            _DATE_FILL[str(_o["isbn"])] = _o["date"]
                    except Exception:
                        pass
    if not isbn13:
        return None
    return _DATE_FILL.get(str(isbn13).replace("-", ""))

# ★巻説明 seed (= volume-desc-ja.jsonl。 2026-07-20 結線=skill volume-desc)。
#   単行本(巻)単位の説明文。 isbn13キーで clean_vol の書込直前に充填(書影と同じ最終pass)。
#   標準版+版バージョン(versions[])の両方が clean_vol を通るので1箇所で両対応。
VOLDESC_SEED = ROOT / "data" / "seeds" / "volume-desc-ja.jsonl"
_VOLDESC = None
def _desc_for(isbn13):
    global _VOLDESC
    if _VOLDESC is None:
        _VOLDESC = {}
        if VOLDESC_SEED.exists():
            with VOLDESC_SEED.open(encoding="utf-8") as _f:
                for _ln in _f:
                    try:
                        _o = json.loads(_ln)
                        if _o.get("isbn13") and _o.get("desc"):
                            _VOLDESC[str(_o["isbn13"])] = _o["desc"]
                    except Exception:
                        pass
    if not isbn13:
        return None
    return _VOLDESC.get(str(isbn13).replace("-", ""))

# ★Kindle版ASIN(2026-11-21 新設): 紙の巻(isbn13)→ Kindle版ASIN(B0…)。 Creators API で照合した物だけ。
#   VolumeCoverflow は kindle_asin があれば Kindle ボタンを /dp/<ASIN> 直行にする(= ブラウザで開く)。
#   書影・巻説明と同じ最終passで充填(canonical 再構築で消えないように)。 既に値がある巻は上書きしない。
KINDLE_ASIN_SEED = ROOT / "data" / "seeds" / "kindle-asin.jsonl"
_KINDLE = None
def _kindle_for(isbn13):
    global _KINDLE
    if _KINDLE is None:
        _KINDLE = {}
        if KINDLE_ASIN_SEED.exists():
            with KINDLE_ASIN_SEED.open(encoding="utf-8") as _f:
                for _ln in _f:
                    try:
                        _o = json.loads(_ln)
                        if _o.get("isbn13") and _o.get("kindle_asin"):
                            _KINDLE[str(_o["isbn13"])] = str(_o["kindle_asin"])
                    except Exception:
                        pass
    if not isbn13:
        return None
    return _KINDLE.get(str(isbn13).replace("-", ""))

def _norm_date(s):
    """release_date を schema形式(YYYY / YYYY-MM / YYYY-MM-DD)へ正規化。
    NDL生形式(2014.8 / 1997-9 / 全角２００５．４)がZod検証(^\\d{4}(-\\d{2}(-\\d{2})?)?$)で
    落ちて頁が404化するのを恒久防止。 不正で解釈不能は None。"""
    if s is None:
        return None
    import unicodedata as _u
    s = _u.normalize("NFKC", str(s)).strip().replace(".", "-").replace("/", "-")
    m = re.match(r"^(\d{4})(?:-(\d{1,2}))?(?:-(\d{1,2}))?", s)
    if not m:
        return None
    y = m.group(1)
    if not m.group(2):
        return y
    if not m.group(3):
        return f"{y}-{m.group(2).zfill(2)}"
    return f"{y}-{m.group(2).zfill(2)}-{m.group(3).zfill(2)}"

_ART_BOOK_SEGMENTED: dict | None = None


def get_art_book_segmented() -> dict:
    """series_key -> 分かち書きフリガナ (= slug生成用)。 NDL spaced 由来 (純粋追加・任意)。"""
    global _ART_BOOK_SEGMENTED
    if _ART_BOOK_SEGMENTED is None:
        if ART_BOOK_SEGMENTED_YML.exists():
            d = yaml.safe_load(ART_BOOK_SEGMENTED_YML.read_text(encoding="utf-8")) or {}
            _ART_BOOK_SEGMENTED = d.get("segmented", {}) or {}
        else:
            _ART_BOOK_SEGMENTED = {}
    return _ART_BOOK_SEGMENTED


def _norm_isbn(s) -> str:
    """ISBN13 を数字のみに正規化 (= ハイフン/型ゆれ吸収、 set 突合用)。"""
    return re.sub(r"[^0-9]", "", str(s if s is not None else ""))


def _jp_pub_prefix(s) -> str:
    """日本(978-4)ISBN の ★出版者記号プレフィックスを登録グループ長ルールで正確に返す。
    publisher コードは可変長(2-7桁)のため 固定長 slice では大手(講談社06等)を誤分割する。
    978-4 群範囲: 0-1→2桁 / 2-6→3桁 / 70-84→4桁 / 85-89→5桁 / 900-949→6桁 / 950-999→7桁。
    例: 講談社=978406 / リイド社系=97847683 / 双葉社=9784575。 dedup の出版者線判定に使う。"""
    i = _norm_isbn(s)
    if len(i) < 13 or not i.startswith("9784"):
        return i[:7]
    r = i[4:]
    if r[0] in "01": ln = 2
    elif r[0] in "23456": ln = 3
    elif "70" <= r[:2] <= "84": ln = 4
    elif "85" <= r[:2] <= "89": ln = 5
    elif "900" <= r[:3] <= "949": ln = 6
    else: ln = 7
    return i[:4 + ln]


def load_art_books() -> dict[str, dict]:
    """series_key -> {artist, adult, multi_artist}。 画集 (= 漫画とは別カテゴリ)。"""
    if not ART_BOOKS_YML.exists():
        return {}
    data = yaml.safe_load(ART_BOOKS_YML.read_text(encoding="utf-8")) or {}
    out: dict[str, dict] = {}
    for e in data.get("art_books", []) or []:
        sk = e.get("series_key")
        if not sk:
            continue
        out[sk] = {
            "artist": e.get("artist") or "",
            "adult": bool(e.get("adult")),
            "multi_artist": bool(e.get("multi_artist")),
            # ★任意 override: MADB が NDL 題を誤 parse した画集の是正用 (種2/種3不変)。
            #   例: 「S : 高橋ツトム画集」→ MADB title「S」→ ここで正題に上書き。
            "title": e.get("title"),
            "title_kana": e.get("title_kana"),
        }
    return out


def load_art_book_exclude_isbn() -> set[str]:
    """漫画 series に混在した画集巻の ISBN13 集合 (= 漫画の巻列から除外)。"""
    if not ART_BOOK_EXCLUDE_YML.exists():
        return set()
    data = yaml.safe_load(ART_BOOK_EXCLUDE_YML.read_text(encoding="utf-8")) or {}
    return {_norm_isbn(e.get("isbn13")) for e in data.get("exclude_isbn", []) or [] if e.get("isbn13")}


_ART_BOOK_EXCLUDE_ISBN: set[str] | None = None


def get_art_book_exclude_isbn() -> set[str]:
    global _ART_BOOK_EXCLUDE_ISBN
    if _ART_BOOK_EXCLUDE_ISBN is None:
        _ART_BOOK_EXCLUDE_ISBN = load_art_book_exclude_isbn()
    return _ART_BOOK_EXCLUDE_ISBN


_REL_DATE_SUPP: dict | None = None
def get_release_date_supplement() -> dict:
    """ISBN13(数字) → 発売日(YYYY-MM/YYYY) の補完 map (= NDL由来、 release_date欠落巻用)。
    ★種2のrelease_dateがNone/空の時だけこの seed で上書き(dedup日付tie-break+表示の正規化)。
    data/seeds/release-date-supplement.jsonl (純粋追加・種2不変)。 date=null行はskip。"""
    global _REL_DATE_SUPP
    if _REL_DATE_SUPP is None:
        _REL_DATE_SUPP = {}
        p = ROOT / "data" / "seeds" / "release-date-supplement.jsonl"
        if p.exists():
            for line in p.open(encoding="utf-8"):
                try:
                    d = json.loads(line)
                except Exception:
                    continue
                if d.get("date") and d.get("isbn13"):
                    # ★2026-12-09 週次で実踏: NDL 由来の行に全角数字の年('１９９９')が42行あり、頁に入ると
                    #   ビルドの検証で頁ごと skip された(私立荒磯高等学校生徒会執行部)。半角に揃え、形が合わない値は使わない。
                    dv = unicodedata.normalize("NFKC", str(d["date"])).strip()
                    if re.fullmatch(r"[0-9]{4}(-[0-9]{2}(-[0-9]{2})?)?", dv):
                        _REL_DATE_SUPP[_norm_isbn(d["isbn13"])] = dv
    return _REL_DATE_SUPP


_REL_DATE_OVERRIDE = None


def get_release_date_override() -> dict:
    """ISBN13 → 発売日 の ★強制上書き map (= 発売日逆行是正、 種2に値が有っても上書く)。
    補完(get_release_date_supplement)は『種2が空の時だけ』だが、 こちらは再版日を初版日へ
    正規化する用途なので 種2値が有っても優先する。
    data/seeds/release-date-override.jsonl (純粋追加・種2不変・可逆=行削除で戻る)。"""
    global _REL_DATE_OVERRIDE
    if _REL_DATE_OVERRIDE is None:
        _REL_DATE_OVERRIDE = {}
        p = ROOT / "data" / "seeds" / "release-date-override.jsonl"
        if p.exists():
            for line in p.open(encoding="utf-8"):
                try:
                    d = json.loads(line)
                except Exception:
                    continue
                if d.get("date") and d.get("isbn13"):
                    _REL_DATE_OVERRIDE[_norm_isbn(d["isbn13"])] = d["date"]
    return _REL_DATE_OVERRIDE


_VOL0_SHOW = None


def get_vol0_show() -> set:
    """★真の0巻を出す opt-in seed (= data/seeds/vol0-show.yml の volumes[].isbn13 集合)。
    promote は number=0 を「巻号抽出失敗」として numbered 巻があれば捨てる(偽#1 dedup 弊害除去)が、
    前日譚/短編集として商業流通した本物の0巻も同じ規則で消える。列挙した ISBN だけ number=0 で出す
    (2026-09-03 ユーザ裁定。ドラえもん0巻は override 直書きで先行)。純粋追加・種2不変・可逆。"""
    global _VOL0_SHOW
    if _VOL0_SHOW is None:
        _VOL0_SHOW = set()
        p = ROOT / "data" / "seeds" / "vol0-show.yml"
        if p.exists():
            try:
                with p.open(encoding="utf-8") as f:
                    d = _yload(f) or {}
                for v in d.get("volumes") or []:
                    if v.get("isbn13"):
                        _VOL0_SHOW.add(_norm_isbn(str(v["isbn13"])))
            except Exception:
                pass
    return _VOL0_SHOW


_COVER_OVERRIDE = None
# ★紙の本が楽天に在るのに、きれいな電子版(Kobo)の書影へ替えた巻(cover-override の行に "paper": true)。
#   サイトは「書影が楽天の紙の画像か」で Amazon の紙の商品頁(/dp/)へ直行するかを決めるので、印が無いと検索に落ちる
#   (2026-12-24 うる星やつら新装版34巻)。 頁には paper_listed: true として出す。
_COVER_PAPER: set = set()


def get_cover_override() -> dict:
    """ISBN13 → cover_url の ★強制上書き map (= release-date-override と同型)。
    covers.jsonl.gz(seed)は『null の時だけ』充填だが、 こちらは種2に書影が有っても優先する
    (= 例: 頁全体をKobo装丁で統一したいのに1巻だけ種2の紙gifが勝つ、 の是正。 2026-07-12 ライ26巻)。
    data/seeds/cover-override.jsonl (純粋追加・種2不変・可逆=行削除で戻る)。"""
    global _COVER_OVERRIDE
    if _COVER_OVERRIDE is None:
        _COVER_OVERRIDE = {}
        p = ROOT / "data" / "seeds" / "cover-override.jsonl"
        if p.exists():
            for line in p.open(encoding="utf-8"):
                try:
                    d = json.loads(line)
                except Exception:
                    continue
                # ★空文字も採録=「書影なし確定」(2026-08-04 三つ目がとおる全集6巻: 楽天の実体が
                #   緑noimageアイコンで、URLは正常形式=削除でしか直せない型)。行削除で可逆。
                if d.get("isbn13") and "cover_url" in d:
                    _COVER_OVERRIDE[_norm_isbn(d["isbn13"])] = d.get("cover_url") or ""
                    (_COVER_PAPER.add if d.get("paper") else _COVER_PAPER.discard)(_norm_isbn(d["isbn13"]))
    return _COVER_OVERRIDE


_EBOOK_ONLY = None


def get_ebook_only() -> dict:
    """電子書籍のみで出た巻の seed(data/seeds/ebook-only-volumes.yml)→ {SRC slug: entry}。
    2026-10-04 ユーザ裁定「案2」= 巻の並びの続きに ebook_only の巻として足す(isbn13 は持たない)。"""
    global _EBOOK_ONLY
    if _EBOOK_ONLY is None:
        p = ROOT / "data" / "seeds" / "ebook-only-volumes.yml"
        d = yaml.safe_load(p.read_text(encoding="utf-8")) if p.exists() else None
        _EBOOK_ONLY = (d or {}).get("works") or {}
    return _EBOOK_ONLY


def _append_ebook_only(slug: str, new_yml: dict) -> int:
    """seed の電子のみの巻を、edition_type の先頭の版(刷タブが在れば各刷にも)の末尾へ足す。
    ★同じ巻番号が既に在れば足さない(紙が後から出たら自然に退く)。 戻り値 = 足した巻数。"""
    ent = _sget(get_ebook_only(), slug)
    if not ent:
        return 0
    eds = new_yml.get("editions") or []
    want = ent.get("edition_type") or "standard"
    tgt = next((e for e in eds if e.get("type") == want), eds[0] if eds else None)
    if tgt is None:
        return 0
    pools = [tgt.setdefault("volumes", [])] + [vv.setdefault("volumes", []) for vv in (tgt.get("versions") or [])]
    added = 0
    for sv in ent.get("volumes") or []:
        num = sv.get("number")
        if num is None:
            continue
        vol = {"number": num, "asin": None, "isbn13": None, "ebook_only": True,
               "cover_url": _norm_cover_ex(sv.get("cover_url")) or None,
               "release_date": str(sv["release_date"]) if sv.get("release_date") else None}
        if sv.get("kobo_url"):
            vol["kobo_url"] = sv["kobo_url"]
        if sv.get("kindle_asin"):
            vol["kindle_asin"] = str(sv["kindle_asin"])
        hit = False
        for pool in pools:
            if any(v.get("number") == num for v in pool):
                continue
            pool.append(dict(vol))
            hit = True
        added += hit
    return added


_ROLE_CREDITS = None
_ROLE_FIX_STATS = {"pages": 0, "added": 0, "fixed": 0}


def get_role_credits() -> dict:
    """MADB 巻書誌の役割付きクレジット(data/seeds/madb-role-credits.json.gz・生成 scripts/_gen-madb-role-credits.py)。
    {isbn13: {"o": [原作], "a": [作画系]} | 0(クレジットは在るが役割タグ無し)}。"""
    global _ROLE_CREDITS
    if _ROLE_CREDITS is None:
        import gzip as _gz
        p = ROOT / "data" / "seeds" / "madb-role-credits.json.gz"
        _ROLE_CREDITS = json.load(_gz.open(p, "rt", encoding="utf-8")) if p.exists() else {}
    return _ROLE_CREDITS


# 同一人物の判定用の畳み込み(空白/記号・かな種別・旧字の揺れ)。 足さない側に倒すための照合にだけ使う。
_ITAIJI = str.maketrans({"髙": "高", "﨑": "崎", "壺": "壷", "螢": "蛍", "龍": "竜", "澤": "沢", "邊": "辺", "邉": "辺",
                         "濱": "浜", "嶋": "島", "齋": "斎", "齊": "斉", "櫻": "桜", "國": "国", "廣": "広", "眞": "真",
                         "惠": "恵", "德": "徳", "藏": "蔵", "實": "実", "瀨": "瀬", "冨": "富", "槇": "槙", "峯": "峰"})


def _fold_name(s) -> str:
    import unicodedata as _ud
    t = _ud.normalize("NFKC", str(s or "")).translate(_ITAIJI).lower()
    t = re.sub(r"[\s・.,、。･\-‐－_'’\"“”!！?？「」『』()（）\[\]]", "", t)
    return "".join(chr(ord(c) + 0x60) if "ぁ" <= c <= "ゖ" else c for c in t)   # ひらがな→カタカナ


_ALIAS_GROUPS: dict | None = None


def _alias_groups() -> dict:
    """畳んだ名前 → 同一人物とされる名前(畳み済み)の集合。 DB mangaka の name+alt_names を1組として両向きに引ける形。
    ★DB の別名には別人の混入がある(原作/作画が同一人物扱い等)= ここでは「足さない」側の判定にだけ使う。"""
    global _ALIAS_GROUPS
    if _MANGAKA_ALIAS is None:      # 別名がまだ読まれていない(=空で固定しない)
        return {}
    if _ALIAS_GROUPS is None:
        _ALIAS_GROUPS = {}
        for nm, al in (_MANGAKA_ALIAS or {}).items():
            grp = {_fold_name(x) for x in ({nm} | set(al))} - {""}
            for f in grp:
                _ALIAS_GROUPS.setdefault(f, set()).update(grp)
    return _ALIAS_GROUPS


def _same_person(cand: str, existing: list[str]) -> bool:
    """cand が既存の誰かと同一人物の疑い(完全一致・部分一致・DB別名)。 疑わしきは同一扱い(=足さない)。"""
    fc = _fold_name(cand)
    if not fc:
        return True
    groups = _alias_groups()
    cg = groups.get(fc, set())
    for e in existing:
        fe = _fold_name(e)
        if not fe:
            continue
        if fc == fe or (len(fc) >= 2 and len(fe) >= 2 and (fc in fe or fe in fc)):
            return True
        if fe in cg or fc in groups.get(fe, ()):
            return True
    return False


def _role_credit_fix(o: dict, isbns: list) -> tuple[int, int]:
    """巻書誌の役割付きクレジットで ①原作者欄が空なら[原作]を足す ②作画者の役割を直す(2026-10-04 ユーザ裁定)。
    ① 原作者欄が空の頁だけ・過半数の巻(クレジットの在る巻が分母)に[原作]で載る名前・既存著者と同一人物の疑いなし・
       名前に [ / ／ 監修 ほか が無い。 会社名(製作委員会/ゲーム会社)も原作クレジットとして入れる(ユーザ裁定1)。
    ② 原作者が居る頁で、著者の writer_artist が過半数の巻で作画系タグのみ(原作タグに無い)なら artist へ。
    戻り値 = (足した原作者数, 役割を直した著者数)。"""
    rc = get_role_credits()
    # ★ISBN は並べてから数える(2026-10-20 実踏: set の反復順は実行ごとに変わり、同数の原作表記
    #   「リベルエンタテインメント / リベル・エンタテインメント」・原作の並び順が再生成のたびに入れ替わっていた=40頁)
    ents = [rc[i] for i in sorted({str(x) for x in isbns if x}) if i in rc]
    nv = len(ents)
    if not nv:
        return 0, 0
    from collections import Counter as _C
    oc, ac = _C(), _C()
    for e in ents:
        if e:
            for n in sorted(set(e.get("o") or [])):
                oc[n] += 1
            for n in sorted(set(e.get("a") or [])):
                ac[n] += 1
    need = (nv + 1) // 2
    added = 0
    # ③ 作画者の抜け(2026-12-23 ユーザ裁定・はたらく細胞BLACK型): 種2の取込は作者表に未登録の作者を黙って飛ばすため、
    #   原作者だけが著者欄(writer_artist)に残る。 著者欄が**全員[原作]の人**(作画系タグには一度も無い)で、
    #   過半数の巻に[作画]で載る人が頁に居ない → その人を作画者に、いまの著者を原作者欄へ移す。
    _au = o.get("authors") or []
    _of = {_fold_name(n) for n in oc}
    _af = {_fold_name(n) for n in ac}
    if _au and all(_fold_name(a.get("name")) in _of and _fold_name(a.get("name")) not in _af for a in _au):
        _names = [a.get("name") for a in _au + (o.get("original_authors") or [])]
        _art = []
        for n, c in sorted(ac.items(), key=lambda x: (-x[1], x[0])):
            if c < need or re.search(r"[\[／/【]|監修|ほか|協力|不詳|不明", n) or _same_person(n, _names + [x["name"] for x in _art]):
                continue
            _art.append({"name": n, "role": "artist"})
        if _art:
            _o0 = o.get("original_authors") or []
            _seen = {_fold_name(x.get("name")) for x in _o0}
            o["original_authors"] = _o0 + [{**a, "role": "writer"} for a in _au if _fold_name(a.get("name")) not in _seen]
            o["authors"] = [enrich_author(x) for x in _art]
            _ROLE_FIX_STATS["artist_missing"] = _ROLE_FIX_STATS.get("artist_missing", 0) + 1
            print(f"  作画者の抜けを補完: {o.get('slug')} ← {', '.join(x['name'] for x in _art)}", file=sys.stderr)
            added += len(_art)
    if not o.get("original_authors"):
        existing = [a.get("name") for a in (o.get("authors") or [])]
        # ★翻訳物(ハーレクイン等)は原作の小説家が著者欄に「姓名連結ローマ字」(GrahamLynne/DickensCharles)で居る
        #   = カタカナの原作(リン・グレアム)を足すと同じ人が二重になる(照合では拾えない)→ その頁はカタカナを足さない。
        latin_person = any(re.fullmatch(r"[A-Z][a-z]+[A-Z][a-z]+", str(x or "")) for x in existing)
        new = []
        for n, c in oc.most_common():
            # 名前でない物は足さない(「久住昌之協力」「作者不詳」等・2026-10-04 検算で発見)
            if c < need or re.search(r"[\[／/]|監修|ほか|協力|不詳|不明", n):
                continue
            if latin_person and re.fullmatch(r"[ァ-ヶー・＝=\s]+", n):
                continue
            if _same_person(n, existing + [x["name"] for x in new]):
                continue
            new.append({"name": n, "role": "writer"})
        if new:
            o["original_authors"] = [enrich_author(x) for x in new]
            added += len(new)
    fixed = 0
    if o.get("original_authors"):
        orig_f = {_fold_name(x) for e in ents if e for x in (e.get("o") or [])}
        art_f = _C()
        for n, c in ac.items():
            art_f[_fold_name(n)] += c
        for a in o.get("authors") or []:
            if a.get("role") != "writer_artist":
                continue
            f = _fold_name(a.get("name"))
            if f and art_f.get(f, 0) >= need and f not in orig_f:
                a["role"] = "artist"
                fixed += 1
    return added, fixed


_EDITION_CANONICAL = None


def get_edition_canonical() -> dict:
    """版分離 canonical seed (= data/seeds/edition-canonical/*.yml) → {slug: seed}。
    ★版混在シリーズ(golgo/釣りバカ等)の standard/compact 版を Wikipedia確定の
    vol→ISBN→初版日 で再構築する権威seed。 db-v2クラスタの版混在汚染を上書き是正。
    各seed: {slug, canonical_label, volumes:[{number,isbn13,release_date}],
             compact_edition?:{label, volumes:[...]}}。 cover_url は後段 cover stage が ISBN で充填。"""
    global _EDITION_CANONICAL
    if _EDITION_CANONICAL is None:
        _EDITION_CANONICAL = {}
        d = ROOT / "data" / "seeds" / "edition-canonical"
        if d.exists():
            for p in sorted(d.glob("*.yml")):
                try:
                    with p.open(encoding="utf-8") as f:
                        s = _yload(f)
                    if s and s.get("slug"):
                        _EDITION_CANONICAL[s["slug"]] = s
                except Exception:
                    continue
    return _EDITION_CANONICAL


def get_extra_editions() -> dict:
    """★版付加 seed (= data/seeds/extra-editions.yml → {slug: [edition,...]})。
    既存版に一切触れず、指定した版を頁末尾に追加する軽量機構(2026-07-21 手塚全集版の可視化)。
    canonical(全面再構築=外部権威必須)/separate_editions(全imprint分離=古典で版爆発)の
    どちらも過剰な「同type統合で沈んだ特定版を1本だけ足す」ケース用。
    ISBNが頁内の既存版と重複する巻は自動skip(冪等・ダブリ防止)。"""
    p = ROOT / "data" / "seeds" / "extra-editions.yml"
    if not p.exists():
        return {}
    with p.open(encoding="utf-8") as f:
        doc = _yload(f) or {}
    return doc.get("extra") or {}


# ★版ラベル(= タブ名)を レーベル名 として使わない番人 (2026-09-06)。
#   seed に imprint が無い時 label で代用する経路が3つ(extra-editions / canonical / compact)在り、
#   label が「通常版」「愛蔵版」等の**版ラベル**だと imprint にそれが焼かれていた。
#   実害2つ: ①頁の出版社行が「小学館 / 通常版」と出る(VolumeCoverflow は publisher と imprint を
#   " / " で連結する。 /shinkan の行にも出る) ②imprint を鍵にする検出器(canonical-imprint-split /
#   edition-run-split / shu2-unlisted の目安)が **プレースホルダを実在レーベルとして比較**する。
#   実測 160頁(通常版147 / 愛蔵版11 / 完全版3)。 レーベル名らしい label(「KCデラックス」等)の
#   代用は従来どおり効かせる = 完全一致の版ラベルだけ弾く(保守的)。
_LABEL_NOT_IMPRINT = {"通常版", "ワイド版", "文庫版", "完全版", "新装版", "愛蔵版", "デラックス版",
                      "別版", "コンパクト版", "復刻版"}


def _imprint_from_label(imprint, label, fallback=None):
    """imprint が在ればそれ。 無ければ label で代用するが、 label が版ラベルなら代用しない。"""
    if imprint:
        return imprint
    # ★「別版(1989)」「復刻版(2025)」のように年が付いていても版ラベルは版ラベル(2026-12-25)
    if label and re.sub(r"[（(]\d{4}(?:[–〜~-]\d{4})?[)）]$", "", str(label)).strip() not in _LABEL_NOT_IMPRINT:
        return label
    return fallback or None


def apply_extra_editions(slug: str, editions: list, extra: dict) -> tuple[list, bool]:
    """slug の extra-editions を editions 末尾へ追加。既存ISBNと重複する巻はskip。
    by_date: true の版は、発売の早い順の所に入れる(2026-12-28 ニーベルングの指環の1992年の版が、2025年の版の後ろに並んだ)。"""
    def _first(vs):
        return min((str(v["release_date"]) for v in vs or [] if v.get("release_date")), default="9999")
    xes = _sget(extra, slug)
    if not xes:
        return editions, False
    seen = {str(v.get("isbn13")) for e in editions
            for vs in [e.get("volumes") or []] + [vv.get("volumes") or [] for vv in (e.get("versions") or [])]
            for v in vs if v.get("isbn13")}
    added = False
    for xe in xes:
        vols = []
        for v in (xe.get("volumes") or []):
            if str(v.get("isbn13")) in seen:
                continue
            o = {"number": v["number"], "asin": None, "isbn13": v.get("isbn13"),
                 "cover_url": None, "release_date": v.get("release_date")}
            if v.get("title_display"):
                o["title_display"] = v["title_display"]
            if v.get("volume_label"):  # ★上下巻の版タブ(2026-11-11 スピリットサークル新装版 上/下)
                o["volume_label"] = v["volume_label"]
            vols.append(o)
        if vols:
            at = next((k for k, e in enumerate(editions) if xe.get("by_date") and _first(e.get("volumes")) > _first(vols)), len(editions))
            editions.insert(at, {"type": xe.get("type") or "standard", "label": xe.get("label") or "別版",
                                 "publisher": xe.get("publisher"),
                                 "imprint": _imprint_from_label(xe.get("imprint"), xe.get("label")),
                                 "volumes": vols})
            added = True
    return editions, added


def apply_edition_canonical(slug: str, editions: list, canon: dict) -> list:
    """slug の canonical seed で standard/compact 版を再構築。 他版(文庫等)は温存。
    cover_url=None で出し、 後段 _apply-covers-stage が ISBN で正書影を充填。"""
    s = _sget(canon, slug)
    if not s:
        return editions
    def mk(vols, label, publisher, imprint, etype):
        def _v(v):
            o = {"number": v["number"], "asin": None, "isbn13": v.get("isbn13"),
                 "cover_url": None, "release_date": v.get("release_date")}
            if v.get("volume_label"):  # ★上下巻対応(2026-07-04): seedのvolume_labelを搬送
                o["volume_label"] = v["volume_label"]
            if v.get("title_display"):  # ★巻の個別題(2026-09-25 ファインダーシリーズ統合): 表示+alt検索の材料
                o["title_display"] = v["title_display"]
            return o
        _vs = [_v(v) for v in (vols or [])]
        # ★上下/上中下が完全に揃うのに番号が 1..N でない版を canonical 側でも是正
        #   (2026-08-29 妄想戦士ヤマモトHDリマスターで実踏: 上=1/下=3 で2巻が欠番に見えていた)。
        #   _fix_complete_sequence_numbers は 2543行の組み立て時に走るが、canonical は
        #   その**後**に editions を丸ごと置換するため、seed に焼かれた誤番号が復活していた。
        _fix_complete_sequence_numbers(_vs)
        return {"type": etype, "label": label, "publisher": publisher, "imprint": imprint,
                "volumes": _vs}
    # 既存 standard の publisher を継承(無ければ seed/None)
    cur_std = next((e for e in editions if e.get("type") == "standard"), None)
    pub = (cur_std or {}).get("publisher") or s.get("publisher")
    # ★canonical_publisher(2026-08-07 鬼平犯科帳): canonicalが**別社の版**を主版に据える時、
    #   旧standardの社名を継いでしまうと誤表示になる(3版混在の頁を分離したら
    #   文春時代コミックス(文藝春秋)の版が「リイド社」と表示された)。
    #   ★canonical版は clean_edition を通らない(canonicalは2852行のclean後=3348行で走る)ため
    #   ISBN由来の自動解決も効かない。seedで明示された時だけ上書きする opt-in。
    if s.get("canonical_publisher"):
        pub = s["canonical_publisher"]
    out = []
    # ★canonical_imprint(2026-08-07 夢幻の如く): レーベル名が「◯◯デラックス」でも実体は唯一の単行本
    #   =通常版、という頁がある(デラックス・レーベル割れ型)。タブ名は「通常版」のまま
    #   レーベルだけ正しく出したいので、label と imprint を分けられるようにする(opt-in)。
    out.append(mk(s.get("volumes"), s.get("canonical_label") or "通常版", pub,
                  _imprint_from_label(s.get("canonical_imprint"), s.get("canonical_label"),
                                      (cur_std or {}).get("imprint")), "standard"))
    # ★刷タブ(2026-07-04 うる星復旧): 同冊数の別カバー刷(新装版等)を standard の versions[] に畳む
    #   ([[urusei_version_display_rules]]。 旧 _regroup-versions.py 直接パッチは非durableで消えた→canonical結線)
    if s.get("versions"):
        def _vv(v):
            o = {"number": v["number"], "asin": None, "isbn13": v.get("isbn13"),
                 "cover_url": None, "release_date": v.get("release_date")}
            if v.get("volume_label"):
                o["volume_label"] = v["volume_label"]
            if v.get("title_display"):
                o["title_display"] = v["title_display"]
            return o
        out[0]["versions"] = [
            {"label": vv.get("label") or "別刷", "volumes": [_vv(v) for v in (vv.get("volumes") or [])]}
            for vv in s["versions"]]
    # ★open_tail(2026-08-20 opt-in): 連載中作品のcanonicalは巻を固定するため、蒸留で
    #   種2に続巻が入っても頁に永久に出ない(鬼平/釣りバカ/ゴルゴ13ほか5頁で実踏)。
    #   seedに open_tail: true がある時だけ、頁の既存standard版(=種2由来)から
    #   「seed最大巻より後・seed最終日以降・ISBN持ち・どのcanonical/volume-excludeも
    #   主張していない」巻を自動追随で末尾に足す。既存693本は誰もこのキーを持たない
    #   = キー無しの挙動は従来と完全同一(このifに入らない)。
    if s.get("open_tail") and cur_std:
        _seed_nums = [v.get("number") for v in (s.get("volumes") or [])
                      if isinstance(v.get("number"), int)]
        _seed_dates = [str(v["release_date"]) for v in (s.get("volumes") or [])
                       if v.get("release_date")]
        if _seed_nums and _seed_dates:
            _mxn, _mxd = max(_seed_nums), max(_seed_dates)
            # 全canonical seedが主張するISBN(=帰属確定済。人狼ゲーム型の番号衝突を弾く)
            _claimed = {str(v.get("isbn13"))
                        for _sd in canon.values()
                        for _lst in ([_sd.get("volumes") or []]
                                     + [x.get("volumes") or [] for x in (_sd.get("extra_editions") or [])]
                                     + [x.get("volumes") or [] for x in (_sd.get("versions") or [])]
                                     + [(_sd.get("compact_edition") or {}).get("volumes") or []])
                        for v in _lst if v.get("isbn13")}
            _have = {str(v.get("isbn13")) for v in out[0]["volumes"] if v.get("isbn13")}
            _tail = []
            for v in (cur_std.get("volumes") or []):
                _n, _i, _d = v.get("number"), v.get("isbn13"), v.get("release_date")
                if not (isinstance(_n, int) and _n > _mxn and _i and _d):
                    continue
                if str(_i) in _have or str(_i) in _claimed or _norm_isbn(str(_i)) in _all_excluded_isbns():
                    continue
                if str(_d) < _mxd:
                    continue  # 旧run(接ぎ木)の高番号は日付で弾く
                _o = {"number": _n, "asin": None, "isbn13": _i,
                      "cover_url": None, "release_date": _d}
                if v.get("volume_label"):
                    _o["volume_label"] = v["volume_label"]
                _tail.append(_o)
            if _tail:
                out[0]["volumes"] = out[0]["volumes"] + sorted(_tail, key=lambda o: o["number"])
    if s.get("compact_edition"):
        ce = s["compact_edition"]
        out.append(mk(ce.get("volumes"), ce.get("label") or "コンパクト版", pub,
                      _imprint_from_label(ce.get("imprint"), ce.get("label")), "aizoban"))
    # ★extra_editions(2026-07-04 激マン型=完全版侵食の版分離用): 任意type/labelの追加版を並べる
    for xe in (s.get("extra_editions") or []):
        # ★imprint は seed に明示があればそれを使う(無ければ従来どおり label で代用)。
        #   label=版タブ名(「文庫版(集英社文庫コミック版)」等)と imprint=レーベル名(「集英社文庫」)は
        #   別物で、label 代用だとタブ名がそのまま奥付レーベルとして出てしまう(2026-08-08 JIN で実踏)。
        out.append(mk(xe.get("volumes"), xe.get("label") or "別版", xe.get("publisher") or pub,
                      _imprint_from_label(xe.get("imprint"), xe.get("label")),
                      xe.get("type") or "kanzenban"))
    # standard/aizoban 以外の既存版(文庫等)は温存
    # ★suppress_types(2026-07-05 009): canonicalのextraと重複する既存タブを明示除去(opt-in)
    _sup = set(s.get("suppress_types") or [])
    _have_c = {str(v.get("isbn13")) for o in out for v in (o.get("volumes") or []) if v.get("isbn13")}
    for e in editions:
        if e.get("type") not in ("standard", "aizoban") and e.get("type") not in _sup:
            # ★日本語版全集の自動タブ(2026-12-11)は、canonical が同じ巻を既に持っていれば出さない
            #   (ウメ星デンカ/新オバケのQ太郎は canonical に大全集タブを手で持つ=二重タブになる)。
            if e.get("label") in JA_COMPLETE_WORKS_IMPRINTS.values():
                _ei = {str(v.get("isbn13")) for v in (e.get("volumes") or []) if v.get("isbn13")}
                if _ei and _ei <= _have_c:
                    continue
            out.append(e)
    return out


def _load_adult_overrides() -> set[str]:
    """成人判定 手動 override (= force 非adult の series_key 集合)。
    作者signal単独の誤爆を種aで全年齢確認した分 (Phase A、 純粋追加・種2不変)。"""
    if not ADULT_OVERRIDES.exists():
        return set()
    try:
        with ADULT_OVERRIDES.open(encoding="utf-8") as f:
            data = _yload(f) or {}
    except Exception:
        return set()
    out = set()
    for o in data.get("overrides", []) or []:
        if isinstance(o, dict) and o.get("force_adult") is False and o.get("series_key"):
            out.add(str(o["series_key"]))
    return out


def _load_adult_force() -> set[str]:
    """★逆方向: force_adult: true の series_key 集合 (= scoreすり抜け成年の per-case 除外)。
    穴の型: adult_publisher signal が imprint文字列内の社名一致のみで、成年専業社の
    ブランドimprint(バベルコミックス等)が score=0 で素通りする (獣耳のリコリス 2026-07-11)。"""
    if not ADULT_OVERRIDES.exists():
        return set()
    try:
        with ADULT_OVERRIDES.open(encoding="utf-8") as f:
            data = _yload(f) or {}
    except Exception:
        return set()
    return {str(o["series_key"]) for o in (data.get("overrides") or [])
            if isinstance(o, dict) and o.get("force_adult") is True and o.get("series_key")}


ADULT_US_MAP = ROOT / ".cache" / "adult-us-map.json"


def _load_adult_us_map() -> set[str]:
    """adult_us = 種a(v14マッチ)isAdult な series_key 集合(米基準フラグ)。
    `scripts/_build-adult-us-map.py` が生成。 非日本geoで非表示にする本番ページ判定用。
    無ければ空(= adult_us フラグ無しで動作、 graceful)。"""
    if not ADULT_US_MAP.exists():
        return set()
    try:
        return set(json.loads(ADULT_US_MAP.read_text(encoding="utf-8")))
    except Exception:
        return set()


ANILIST_ENRICH_MAP = ROOT / ".cache" / "anilist-enrich-map.json"


def _load_anilist_enrich_map() -> dict:
    """AniList productionization = series_key → {anilist_id, synonyms, genres_anilist, tags}。
    `scripts/_build-anilist-enrich-map.py`(match-v14 + dump)が生成。 promote が join し
    本番 yml の箱(lib/schema.ts)を埋める。 ★種3不変。 無ければ空(graceful)。"""
    if not ANILIST_ENRICH_MAP.exists():
        return {}
    try:
        return json.loads(ANILIST_ENRICH_MAP.read_text(encoding="utf-8"))
    except Exception:
        return {}

# ★知らない引数は即abort(2026-12-05 事故): `--help` が無視されてフルモード(=開始時に manga.v2 全削除)に
#   落ち、 2分で 66k→8k 頁に減った。 引数解析が手書きなので、 未知の旗を黙って捨てるとフルに落ちる。
# ★直接実行した時だけ見る(2026-12-19): 監査道具(15本)が drop条件を読むためにこのファイルを import すると、
#   その道具自身の旗(--rebuild 等)で abort していた(月次サニティ orphan-new-series が rc=2 で黙って旧TSVのまま)。
_KNOWN_FLAGS = {"--dry-run", "--only", "--only-file"}
if __name__ == "__main__":
    _unknown = [a for a in sys.argv[1:] if a.startswith("-") and a not in _KNOWN_FLAGS]
    if _unknown or any(a in ("-h", "--help") for a in sys.argv[1:]):
        print(f"[abort] 未知の引数 {_unknown}。 使い方: 引数なし=フル(manga.v2 全削除→再生成・~110分) / "
              f"--only a,b / --only-file path / --dry-run(別dir)。 フルには落とさず終了。", file=sys.stderr)
        sys.exit(2)
    for _flag in ("--only", "--only-file"):
        if _flag in sys.argv and sys.argv.index(_flag) + 1 >= len(sys.argv):
            print(f"[abort] {_flag} に値が無い。 フルには落とさず終了。", file=sys.stderr)
            sys.exit(2)

# --dry-run = 別 dir に出力 (= 既存上書きしない、 diff 比較用)
if "--dry-run" in sys.argv:
    OUT_DIR = ROOT / "data" / "manga.dryrun"

# --only slug1,slug2 = 指定 slug だけ再生成 (= ターゲット再生成、 高速反復用)。
# 指定時は OUT_DIR 全削除をスキップし、 他ページを温存。
ONLY_SLUGS: set[str] = set()
for _i, _a in enumerate(sys.argv):
    if _a == "--only" and _i + 1 < len(sys.argv):
        ONLY_SLUGS = {s.strip() for s in sys.argv[_i + 1].split(",") if s.strip()}
        # ★安全ガード(2026-07-06 事故): --only指定なのに空(シェル変数の展開ミス等)なら
        #   フルモード(=全66k削除→再生成)に落とさず即abort。全消し誤発動の再発防止。
        if not ONLY_SLUGS:
            print("[abort] --only が空(シェル変数の展開ミス?)。フルpromoteに落とさず終了。", file=sys.stderr)
            sys.exit(2)
    if _a == "--only-file" and _i + 1 < len(sys.argv):
        # ★大量ターゲット用(2026-08-18 連載中再検査 約3,800頁): 1行1slugのファイルで受ける
        #   (= Windowsのコマンドライン長上限32kをカンマ列挙が超えるため)。空なら同様にabort。
        _pf = Path(sys.argv[_i + 1])
        ONLY_SLUGS = {s.strip() for s in _pf.read_text(encoding="utf-8").splitlines() if s.strip()}
        if not ONLY_SLUGS:
            print("[abort] --only-file が空。フルpromoteに落とさず終了。", file=sys.stderr)
            sys.exit(2)


def _entry_sids(entry: dict, key_to_sid: dict) -> list[int]:
    """★STEP6: entry の merge_keys (= series_key、 安定) を 現 sid に解決。
    legacy の merge_sids (= raw sid) も後方互換で対応。"""
    out: list[int] = []
    for sk in (entry.get("merge_keys") or []):
        sid = key_to_sid.get(sk)
        if sid is not None:
            out.append(sid)
    for s in (entry.get("merge_sids") or []):  # legacy
        out.append(int(s))
    return out


def load_merge_sids(con: sqlite3.Connection) -> dict[int, list[int]]:
    """merge group → {sid: [all_sids_in_group]} dict 構築。
    auto (JSON, merge_keys) を先に load → hand (YAML) で上書き (= 同 sid は手動版優先)。
    ★STEP6: series_key で持つので db 再build しても解決できる (sid非依存)。"""
    key_to_sid = {sk: sid for sid, sk in con.execute("SELECT id, series_key FROM series")}
    sid_to_group: dict[int, list[int]] = {}
    if AUTO_MERGE_JSON.exists():
        with AUTO_MERGE_JSON.open(encoding="utf-8") as f:
            for entry in (json.load(f).get("merges") or []):
                sids = _entry_sids(entry, key_to_sid)
                for sid in sids:
                    sid_to_group[sid] = sids
    if MERGE_YML.exists():
        with MERGE_YML.open(encoding="utf-8") as f:
            for entry in (_yload(f) or []):
                sids = _entry_sids(entry, key_to_sid)
                if not sids:
                    continue
                for sid in sids:
                    sid_to_group[sid] = sids
    return sid_to_group


_HAND_MERGE = None


def get_hand_merge_sids(con: sqlite3.Connection) -> dict[int, list[int]]:
    """★**手書き(series-merge.yml)のみ**の merge 群。 auto(series-merge-auto.json)は含めない。
    homonym guard の免除に使う = ユーザが明示した統合だけをガードより優先させるため
    (2026-09-01: auto込みで免除したら同題別作品(BOY マーガレット版)が本編頁に合流し
     ジャンプ版/文庫版のISBNが消える事故。ISBN消失ゲートが検知)。"""
    global _HAND_MERGE
    if _HAND_MERGE is None:
        m: dict[int, list[int]] = {}
        if MERGE_YML.exists():
            key_to_sid = {sk: sid for sid, sk in con.execute("SELECT id, series_key FROM series")}
            with MERGE_YML.open(encoding="utf-8") as f:
                for entry in (_yload(f) or []):
                    sids = _entry_sids(entry, key_to_sid)
                    for sid in sids:
                        m[sid] = sids
        _HAND_MERGE = m
    return _HAND_MERGE


def load_merge_edition_types(con: sqlite3.Connection) -> set[int]:
    """merge_edition_types: true の cluster の 全 sid set を 返す (= shinsoban→standard 統合対象)。
    edition-type 統合は hand 版のみ。 ★STEP6: merge_keys/merge_sids 両対応。"""
    if not MERGE_YML.exists():
        return set()
    key_to_sid = {sk: sid for sid, sk in con.execute("SELECT id, series_key FROM series")}
    sids: set[int] = set()
    with MERGE_YML.open(encoding="utf-8") as f:
        for entry in (_yload(f) or []):
            if entry.get("merge_edition_types"):
                sids.update(_entry_sids(entry, key_to_sid))
    return sids


def load_renumber_sids(con: sqlite3.Connection) -> set[int]:
    """renumber: true の cluster の 全 sid set。 ★巻割れ統合(個別題の0巻/extra本が
    1作の連番シリーズ)で、 merge した全巻を発売日順に 1..N 連番付与する対象。
    cm104凍結でシリーズ構造が無い orphan を 著者+題で merge した群に使う。"""
    if not MERGE_YML.exists():
        return set()
    key_to_sid = {sk: sid for sid, sk in con.execute("SELECT id, series_key FROM series")}
    sids: set[int] = set()
    with MERGE_YML.open(encoding="utf-8") as f:
        for entry in (_yload(f) or []):
            if entry.get("renumber"):
                sids.update(_entry_sids(entry, key_to_sid))
    return sids


def load_separate_edition_sids(con: sqlite3.Connection) -> dict[int, str]:
    """separate_editions の cluster → {sid: mode}。 ★版統合(opt-in):
    通常は 同 type editions を imprint 跨ぎで 1 つに畳む(最古正典表示)が、 この flag を
    付けた群だけ 分離 = 別版を 別セクションで並べる(うる星/シートン型)。
    ★blanket化は古典の重版(鉄腕アトム=Akita/KCDX/KPC…)を爆発させるため opt-in 限定。

    mode:
      "sid"(= `separate_editions: true`。既定・後方互換)
          source series_id 単位で分離。「各 sid = 1版(MADBの登録単位)」が前提。
      "imprint"(= `separate_editions: imprint`。2026-09-10 追加)
          (type × imprint)単位で分離。★**1つの sid の中に複数版が入っている**古典で使う。
          銀河鉄道999(sid43575)は ヒットコミックス/ビッグコミックスゴールド/小学館叢書/
          GAMANGA BOOKS/少年画報社文庫… の9版が**すべて同一 sid** にぶら下がっており、
          sid単位では group_key が同じになるため一切分離できなかった
          (= [[edition_typemerge_hides_volumes]] の核心)。
    """
    if not MERGE_YML.exists():
        return {}
    key_to_sid = {sk: sid for sid, sk in con.execute("SELECT id, series_key FROM series")}
    out: dict[int, str] = {}
    with MERGE_YML.open(encoding="utf-8") as f:
        for entry in (_yload(f) or []):
            v = entry.get("separate_editions")
            if not v:
                continue
            mode = v if isinstance(v, str) else "sid"
            for sid in _entry_sids(entry, key_to_sid):
                out[sid] = mode
    return out


SUPP_YML = ROOT / "data" / "seeds" / "volumes-supplement.yml"
# NDL 自動登録分 (= 種4 auto、 scripts/_register-seed4-ndl.py)。 手動版と両方 load。
SUPP_AUTO_YML = ROOT / "data" / "seeds" / "volumes-supplement-auto.yml"
# OFFSET低巻補完 (= vol1取りこぼし[2,3]始まりを楽天harvestで補完、scripts/_offset_harvest.py)
SUPP_OFFSET_YML = ROOT / "data" / "seeds" / "volumes-supplement-offset.yml"

# 頁から外す巻の一覧。 環境変数は scripts/_edition_runs.py の試し作りだけが使う(まだ書いていない案で頁を作ってみるため)
VEX_YML = Path(os.environ.get("MANGAL_VOLUME_EXCLUDE") or ROOT / "data" / "seeds" / "volume-exclude.yml")
_VEX_ALL: set | None = None
def _all_excluded_isbns() -> set:
    """volume-exclude.yml の全ISBN集合(slug横断)。 種4番号ガードの先読み用。"""
    global _VEX_ALL
    if _VEX_ALL is None:
        _VEX_ALL = set()
        _p = VEX_YML
        if _p.exists():
            for _e in (yaml.safe_load(_p.read_text(encoding="utf-8")) or {}).get("excludes", []):
                if _e.get("isbn13"):
                    _VEX_ALL.add(_norm_isbn(_e["isbn13"]))
    return _VEX_ALL


def load_volumes_supplement(con: sqlite3.Connection) -> dict[int, list[dict]]:
    """volumes-supplement(.yml + -auto.yml + -offset.yml) → {sid: [補完 vol dict, ...]} dict 構築。
    series_keys (= 種2 series.series_key) と qid で 該当 sid を 引く。"""
    cur = con.cursor()
    out: dict[int, list[dict]] = {}
    for path in (SUPP_YML, SUPP_AUTO_YML, SUPP_OFFSET_YML):
        if not path.exists():
            continue
        with path.open(encoding="utf-8") as f:
            data = _yload(f) or {}
        for entry in (data.get("volumes") or []):
            # 紐付き sid 解決
            sids: set[int] = set()
            for sk in (entry.get("series_keys") or []):
                for r in cur.execute("SELECT id FROM series WHERE series_key=?", (sk,)).fetchall():
                    sids.add(r[0])
            qid = entry.get("qid")
            if qid:
                # ★種2のqid=作者QID(shu2_qid_is_author)。無条件qid一致は「作者の全作品」に巻を
                #   注入する事故になる(うしおととらワイド版が藤田全15作へ滲んだ 2026-07-07)。
                #   → qid一致sidは、entryのseries_keysのname部/title_displayと題が合う時だけ採用。
                _names = {sk.split("name:")[-1] for sk in (entry.get("series_keys") or []) if "name:" in sk}
                if entry.get("title_display"):
                    _names.add(str(entry["title_display"]))
                _nnames = {re.sub(r"[\s　]+", "", n) for n in _names if n}
                for r in cur.execute("SELECT id, title FROM series WHERE qid=?", (qid,)).fetchall():
                    _t = re.sub(r"[\s　]+", "", r[1] or "")
                    if not _nnames or any(_t and (_t in n or n in _t) for n in _nnames):
                        sids.add(r[0])
            if not sids:
                continue
            vol_dict = {
                "number": entry["number"],
                # ★volume_label の搬送(2026-08-29): 上下分冊の欠け巻を種4で補う時に「上」を
                #   運べないと、_fix_complete_sequence_numbers が『上下が揃った』と判定できず
                #   下巻が number=3 のまま残って欠番に見え続ける(バロック/東京デビューで実踏)。
                "volume_label": entry.get("volume_label"),
                "isbn13": entry.get("isbn13"),
                "release_date": entry.get("release_date"),
                "cover_url": None,
                "asin": None,
                "_edition_type": entry.get("edition_type") or "standard",
                # ★_edition_label = 新設版ブロックの表示ラベル(任意。完全版/完全復刻版等。無ければ通常版)
                "_edition_label": entry.get("edition_label"),
                # ★_imprint = imprint(任意・separate_editions合流用) → 無ければ publisher fallback(後方互換)
                "_imprint": entry.get("imprint") or entry.get("publisher") or "",
                # ★_title = 種4の巻題(楽天題)。特装版が通常版を押し出す型の判定に使う(2026-12-19)
                "_title": entry.get("title_display") or "",
                # ★_run_with = 版の割り当て表(edition-runs.tsv)で分けたタブに足す巻。そのタブに在る本の「元の記録の番号」(M…)を書く
                "_run_with": entry.get("run_with"),
            }
            for sid in sids:
                out.setdefault(sid, []).append(vol_dict)
    return out


# 起動時 1 回 load
_MERGE_SIDS = None
_MERGE_EDT = None
_SUPP_VOLS = None
def get_merge_sids(con) -> dict[int, list[int]]:
    global _MERGE_SIDS
    if _MERGE_SIDS is None:
        _MERGE_SIDS = load_merge_sids(con)
    return _MERGE_SIDS

def get_merge_edition_types(con) -> set[int]:
    global _MERGE_EDT
    if _MERGE_EDT is None:
        _MERGE_EDT = load_merge_edition_types(con)
    return _MERGE_EDT

_RENUMBER_SIDS = None
def get_renumber_sids(con) -> set[int]:
    global _RENUMBER_SIDS
    if _RENUMBER_SIDS is None:
        _RENUMBER_SIDS = load_renumber_sids(con)
    return _RENUMBER_SIDS

_SEP_EDITION_SIDS = None
def get_separate_edition_sids(con) -> dict[int, str]:
    global _SEP_EDITION_SIDS
    if _SEP_EDITION_SIDS is None:
        _SEP_EDITION_SIDS = load_separate_edition_sids(con)
    return _SEP_EDITION_SIDS

def get_supplement_vols(con) -> dict[int, list[dict]]:
    global _SUPP_VOLS
    if _SUPP_VOLS is None:
        _SUPP_VOLS = load_volumes_supplement(con)
    return _SUPP_VOLS

CUTOFF_YEAR = 2015  # spinoff で この年 以降なら keep
KEEP_EDITION_TYPES = {"standard", "bunkobon", "wideban", "kanzenban", "shinsoban", "aizoban", "deluxe"}

# brand (= MADB imprint) → magazine key (= data/magazines.yml master)
# 確度高い 1対1 のみ。
BRAND_TO_MAGAZINE = {
    "ジャンプコミックス": "weekly-shonen-jump",
    "JUMPCOMICS": "weekly-shonen-jump",
    "ジャンプcomics": "weekly-shonen-jump",
    "Jumpcomics": "weekly-shonen-jump",
    "少年サンデーコミックス": "weekly-shonen-sunday",
    "SHONENSUNDAYCOMICS": "weekly-shonen-sunday",
    "少年マガジンコミックス": "weekly-shonen-magazine",
    "SHONENMAGAZINECOMICS": "weekly-shonen-magazine",
    "少年チャンピオンコミックス": "champion",
    "SHONENCHAMPIONCOMICS": "champion",
    "SHŌNENCHAMPIONCOMICS": "champion",
    "ガンガンコミックス": "gangan",
    "Gangancomics": "gangan",
    "角川コミックスエース": "shonen-ace",
    "コミックボンボン": "comic-bonbon",
    "月刊少年マガジン": "monthly-shonen-magazine",
    "別冊少年マガジン": "bessatsu-shonen-magazine",
    "ヤングジャンプコミックス": "weekly-young-jump",
    "YOUNGJUMPCOMICS": "weekly-young-jump",
    "ヤングマガジンKC": "weekly-young-magazine",
    "ヤンマガKC": "weekly-young-magazine",
    "ヤングサンデーコミックス": "weekly-young-sunday",
    "ウルトラジャンプコミックス": "ultra-jump",
    "ビッグコミックス": "big-comic",
    "BIGCOMICS": "big-comic",
    "ビッグコミックススペシャル": "big-comic",
    "BIGCOMICSSPECIAL": "big-comic",
    "モーニングKC": "morning",
    "MorningKC": "morning",
    "アフタヌーンKC": "afternoon",
    "AfternoonKC": "afternoon",
    "アクションコミックス": "manga-action",
    "ACTIONCOMICS": "manga-action",
    "マーガレットコミックス": "margaret",
    "MARGARETCOMICS": "margaret",
    "別冊マーガレットコミックス": "betsuma",
    "りぼんマスコットコミックス": "ribon",
    "なかよしコミックス": "nakayoshi",
    "ちゃおコミックス": "ciao",
    "花とゆめCOMICS": "hana-to-yume",
    "花とゆめコミックス": "hana-to-yume",
    "LaLacomics": "lala",
    "LaLaCOMICS": "lala",
    "ヤングアニマルコミックス": "young-animal",
    "YOUNGANIMALCOMICS": "young-animal",
    "BELOVE": "be-love",
    # ★「てんとう虫コミックス」→ちゃお は 2026-12-25 に消した: コロコロコミックや学年誌の単行本のレーベルで、98頁が誤って「ちゃお」と出ていた
}


# ★レーベル名だけで連載誌を言ってよい時期(2026-12-25 ユーザ「根拠の無い物は空欄に」)。
#   レーベルは何誌もの単行本を受け持つ: 強い根拠の在る頁で上の表を測ると、当たりは ビッグコミックス17%・
#   角川コミックス・エース21%・マーガレットコミックス39%・ジャンプコミックス56% = 4,089頁が根拠なしで誌名を出していた。
#   → 9割以上当たっていた(10件以上)誌×時期だけ推定を残し、ほかは強い根拠に同じ誌が在る時だけ使う。数字 = 合った頁/根拠の在る頁。
_BRAND_MAG_RELIABLE = {
    "weekly-young-sunday": [(0, 9999)],                               # 122/123
    "morning": [(0, 2009)],                                           # 213/223(2010年代 57%・2020年代 42%)
    "afternoon": [(0, 2009)],                                         # 134/139(2010年代 58%)
    "weekly-young-magazine": [(0, 1999)],                             # 25/25
    "weekly-young-jump": [(1990, 1999)],                              # 37/39
    "weekly-shonen-sunday": [(0, 1979), (2000, 2009), (2020, 9999)],  # 12/12・116/122・51/52(80〜90年代 75%・2010年代 73%)
    "champion": [(0, 1979)],                                          # 25/27
    "ribon": [(0, 1989), (2020, 9999)],                               # 72/75・32/34
    "ciao": [(2010, 2019)],                                           # 95/103
    "gangan": [(0, 1999), (2010, 9999)],                              # 48/49・86/86
}


def _normalize_brand_for_mag(brand: str) -> str:
    """brand を BRAND_TO_MAGAZINE key 形式に正規化 (= 中黒/空白 strip)。"""
    if not brand:
        return ""
    return brand.replace("・", "").replace("　", "").replace(" ", "").strip()


def infer_magazine_from_brand(editions: list[dict], valid_mags: set, ev=()) -> str | None:
    """editions の 主 brand から magazine 推定。 ev = その頁の強い根拠に在る誌。
    推定した誌が ev に在るか、頁の始まりの年が _BRAND_MAG_RELIABLE に入る時だけ返す(ほかは空欄)。
    ★見るのは元の版のレーベル(出し直しのレーベルは連載誌と関係ない)。それで決まらない時だけ、頁に並べた版の
      レーベルの誌が ev に在れば使う(2026-12-28)。"""
    for ed in editions:
        norm = _normalize_brand_for_mag(_orig_label(ed) or ed.get("imprint") or "")
        if norm in BRAND_TO_MAGAZINE:
            mag = BRAND_TO_MAGAZINE[norm]
            if not valid_mags or mag in valid_mags:
                if mag in ev:
                    return mag
                ys = [int(str(v["release_date"])[:4]) for e in editions for v in (e.get("volumes") or [])
                      if str(v.get("release_date") or "")[:4].isdigit()]
                if ys and any(a <= min(ys) <= b for a, b in _BRAND_MAG_RELIABLE.get(mag, ())):
                    return mag
                break
    for ed in editions:
        mag = BRAND_TO_MAGAZINE.get(_normalize_brand_for_mag(ed.get("imprint") or ""))
        if mag and mag in ev and (not valid_mags or mag in valid_mags):
            return mag
    return None
DROP_IMPRINT_PATTERNS = ["My first big", "コンビニ", "増刊", "同人", "ジャンプremix", "フィルムコミック",
                         "カッパ・ノベル", "カッパノベル", "カッパ・ホーム", "カッパホーム",
                         # ★コンビニ向け廉価再録レーベル(既刊の抜粋/収録 = 本編でない。 2026-06)。
                         #   KPC=講談社プラチナコミックス(頭文字D始動編 等)。 ★DX/デラックスは正規装丁で除外しない。
                         "KPC", "プラチナコミックス",
                         # ★remixカナ表記(2026-07-02: 「ジャンプremix」だけでは Shueisha jump remix 等の
                         #   latin variantを素通し=こち亀年度別コンビニ本54頁が漏れていた。latin側はlowerで捕捉)
                         "リミックス",
                         # ★略記SJR=ShueishaジャンプREMIX(2026-07-11: 'remix'文字列を含まない略記が
                         #   平成こち亀13-28年等41頁を素通し=ユーザ発見)
                         "SJR",
                         # ★アニメ物 imprint (2026-07-26 ユーザ発見「セーラームーンSはフィルムコミック」)。
                         #   既存の網は **title の「アニメコミック」prefix** と **edition_type=anime** だけを見ており、
                         #   ★title が素の作品名 + edition_type=standard で **imprint だけがアニメ物**の版を素通ししていた
                         #   (= もののけ姫/千と千尋/AKIRAアニメコミックス/セーラームーンR・SuperS 等 20頁)。
                         #   フィルムコミック(場面写)・アニメ絵本・絵コンテ集は描き下ろし漫画でない = 掲載対象外。
                         #   ★種2実測で該当 imprint 15+3+4+1+1 種は **全て**アニメ tie-in で、正規漫画レーベルの
                         #   巻き添えは0(「アニメージュコミックス」=ナウシカ等のオリジナル漫画レーベルは
                         #   この文字列に当たらない。 逆に「アニメ」1文字で切ると巻き添えるので当てない)。
                         #   ★「アニメKC」= 講談社のアニメコミックス叢書(アニメKC・アフタヌーン含む)。
                         #     ISBN単位の除外では **別刷り(2000年版→2003年版)が次々出てきて塞げない**ため
                         #     レーベル単位で封じる(2026-07-26 AKIRAで実証)。 実測9頁は全てフィルムコミック
                         #     (AKIRA/十二国記/ガンダム2・3・SEED・SEED DESTINY/さよなら999/逮捕しちゃうぞ)。
                         #   ★「絵コンテ全集」= スタジオジブリ絵コンテ全集(第2期含む)。 絵コンテ=演出設計図で
                         #     漫画でない。 種2実測で該当は同叢書のみ(ゲド戦記/ハウル/ルパン三世/名探偵ホームズ)。
                         "アニメコミック", "アニメ絵本", "テレビ絵本", "アニメアルバム", "メディアブックス",
                         "アニメKC", "絵コンテ全集",
                         # ★ノベライズレーベル(2026-07-27 ユーザ発見: CITY HUNTER SPECIAL=JUMP J BOOKS)。
                         #   既存 'novel'/'novels' の網は「Shonen sunday novels」型のみで、J BOOKSが素通り。
                         #   種2実測11series=全て小説編(るろ剣/こち亀/バスタード等の枠内novel含む)=巻き添え0。
                         "JUMP J BOOKS",
                         # ★コンビニ廉価再録レーベル(2026-07-27 凍牌竜凰位戦上下=ユーザ裁定drop)。
                         #   種2実測で「秋田トップコミックス」(WIDE含む)は当該1seriesのみ=巻き添え0。
                         #   ★Gコミックス/SPコミックス/マンサンコミックス等は**正規レーベル**なので
                         #   一括不可(コンビニ再録は「◯◯スペシャル」等のtitle単位で個別drop)。
                         #   ★パーフェクト・メモワール(リイド社廉価再録・関与74series)は候補=未裁定。
                         "秋田トップコミックス"]
# bilingual / 英訳版 imprint は drop (= 翻訳版 は 別 product)
# ★"remix" = コンビニ廉価再録レーベル全variant(Shueisha jump remix/ガンガンコミックスremix/
#   G fantasy comics remix/My first big special remix等)。種2実測で全てコンビニ再録・正規版に'remix'無し。
# ★"collection box" = 全巻BOXセットの構成員レコード(単品流通なし・ISBN無しが常。
#   多重人格探偵サイコcollection box:愛蔵版 が幽霊vol10-12の別editionとして本番に出た 2026-08-26実踏)。
DROP_IMPRINT_LOWER_PATTERNS = ["bilingual", "english", "novel", "novels", "remix", "collection box"]
# ★'novel' の網から外すレーベル(2026-12-19): ころから社「Korocolor's graphicnovel with basue」= 韓国グラフィックノベルの
#   日本語版(チング/カデギ/ブラを燃やす。恋をする/大邱の夜、ソウルの夜・全て9784907)。 manhwa の日本語版は掲載対象なのに
#   「graphicnovel」の novel で版ごと消えていた。 英語版(VIZ/CADENCE)・アメコミ翻訳(graphic novel=ベルリン)は従来どおり落とす。
_DROP_LOWER_EXEMPT = ("korocolor's graphicnovel",)


def _lower_for_drop(imp_l):
    for _x in _DROP_LOWER_EXEMPT:
        imp_l = imp_l.replace(_x, "")
    return imp_l
# 'complete works' は 英訳 全集 で 多用 (= 「TEZUKA OSAMU THE COMPLETE WORKS」、
# 「The complete works of Fujiko・F・Fujio」 等)。 但し 日本語 imprint で 「= English」
# 並列表記 cases (= 「藤子・F・不二雄大全集 = The Complete Works of Fujiko・F・Fujio」)
# は 日本語版 で keep。 「=」 含む imprint は drop 対象外。
DROP_IMPRINT_LOWER_PATTERNS_NO_EQ = ["complete works"]
# ★英字だけで書かれた**日本語版**全集レーベル(2026-12-11): 種2(MADB)は藤子・F・不二雄大全集の一部の巻を
#   「=」並列表記なしの「The complete works of Fujiko・F・Fujio」で持つ(49冊・全て小学館9784091)。
#   上の英訳全集よけに当たり41冊が非掲載だった(ドラえもん14-20・ユリシーズ等)。→ drop の対象外にし、表示名は和文へ。
#   キーは lower()。値=表示レーベル名(_norm_imprint が置き換える)。
JA_COMPLETE_WORKS_IMPRINTS = {"the complete works of fujiko・f・fujio": "藤子・F・不二雄大全集"}


def _drop_by_no_eq(imp: str) -> bool:
    """「=」並列表記の無い 'complete works' 系 = 英訳全集として落とすか(日本語版の例外は落とさない)。"""
    imp_l = (imp or "").lower()
    if "=" in (imp or "") or imp_l.strip() in JA_COMPLETE_WORKS_IMPRINTS:
        return False
    return any(pat in imp_l for pat in DROP_IMPRINT_LOWER_PATTERNS_NO_EQ)
# 漫画以外 series は MANGAL 掲載対象外 (= title prefix で detect)。
# CLAUDE.md / MEMORY.md 大原則: 「通常版/ワイド版/文庫版/愛蔵版 等 漫画 only」
# ★題の言葉で外す決まり(2026-12-25 ユーザ「表の通り」で作り直し)。 言葉を2つに分ける:
#   DROP_TITLE_*   = 名前のとおりの本にしか付かない言葉 → 今までどおり自動で外す
#   REVIEW_TITLE_* = 本当の漫画の題にも使う言葉(『キテレツ大百科』『映画大好きポンポさん』『宝石商リチャード氏の謎鑑定』)
#                    → **言葉だけでは外さない**。 判定表 data/seeds/title-word-rulings.tsv で「外したまま」とした本だけ外す
#   判定表で「載せる」とした本は、 強い言葉・副題の言葉が入っていても通す(名前を確かめた物が先)。
#   表に無い新しい題は scripts/_audit-title-word-drops.py(月次サニティ #42)が「未判定」で出す = 人が見て1行足す。
#   使う所は title_word_drop() の1か所だけ。
DROP_TITLE_PREFIX_PATTERNS = [
    "テレビアニメ版", "TVアニメ版", "アニメコミック", "OVA",
    "ノベライズ",
    "英訳・", "英訳",
]
REVIEW_TITLE_PREFIX_PATTERNS = ["TVアニメ", "劇場版", "映画", "ノベル"]
# 関連書 (= ガイドブック / 設定資料集 / 攻略本 等、 漫画作品ではない 副次出版物)。
# title 内 包含で detect。 「大全集」 は 主作品 compilation 多いので 除外しない。
DROP_TITLE_CONTAINS_PATTERNS = [
    "ガイドブック", "ファンブック", "設定資料集",
    "公式図録", "公式読本", "公式ファン", "公式コミックガイド",
    "アンソロジー",
    "キャラクター名鑑", "人物名鑑", "キャラクターブック",
    "心理分析", "心理解析", "完全解析",
    "解析書", "解体全書",
    "最終研究", "超研究", "大解剖",
    "パーフェクトガイド", "完全読本", "完全ガイド",
    "コミック大全", "コミックスペシャル",
    # 抜粋本 / 編集本 (= 本編ではない、 既刊の再編。 2026-05-26 追加、 2026-05-29 拡充):
    # 注意: 「短編集 / 作品集」 は 描き下ろし漫画 が多く keep (= drop しない)。
    #       既刊抜粋系のみ drop。
    "傑作選", "傑作集", "ベストセレクション", "特集号", "特別総集編",
    "名作集", "名作選", "自選", "総集編",
    # 画集 / 関連書 (= 漫画でない)。 「漫画集」「怪画集」「劇画集」は画集ではない(title_word_drop で除いて見る):
    "原画集", "画集", "ポケット画廊",
]
# ふつうの漫画の題にも使う言葉(= 言葉だけでは外さない・判定表で決める)
REVIEW_TITLE_CONTAINS_PATTERNS = [
    "の秘密", "の謎", "考察", "大百科", "大事典", "大研究", "必勝法",
    "ナビゲーション", "うちあけ話", "解体新書", "攻略本", "完全攻略",
]

# subtitle に隠れた 抜粋本 (= title 判定を 素通りする 「○○傑作集」 等)。
# 抜粋本系語のみ sub 適用 (= 「の秘密」 等 他の title pattern を sub に広げると
# 誤爆するため、 既刊抜粋系 に限定。 2026-05-29 追加)。
DROP_SUBTITLE_PATTERNS = [
    "傑作集", "傑作選", "ベストセレクション", "名作集", "名作選", "自選", "総集編",
]
_NOT_ARTBOOK_RE = re.compile(r"[漫怪劇]画集")   # 「画集」に部分一致するが画集でない語
_TITLE_RULINGS: dict | None = None


def title_ruling(stem) -> str:
    """判定表(title-word-rulings.tsv)の裁定 = 「載せる」/「外したまま」/「予約側」(preorder-pages の同名の頁が本体)/ ""(表に無い)。
    キー = 元ページのファイル名。"""
    global _TITLE_RULINGS
    if _TITLE_RULINGS is None:
        _TITLE_RULINGS = {}
        p = ROOT / "data" / "seeds" / "title-word-rulings.tsv"
        if p.exists():
            rows = p.read_text(encoding="utf-8").splitlines()
            head = rows[0].split("\t")
            a, b = head.index("src"), head.index("ruling")
            for ln in rows[1:]:
                c = ln.split("\t")
                if len(c) > b and c[a] and not c[a].startswith("-"):
                    _TITLE_RULINGS[c[a]] = c[b]
    return _TITLE_RULINGS.get(str(stem or ""), "")


def title_word_drop(stem, title, sub="") -> str:
    """題(と種2の副題)の言葉で外す理由を返す("" = 外さない)。 判定表 → 強い言葉 → 副題の言葉 の順。"""
    r = title_ruling(stem)
    if r == "載せる":
        return ""
    if r in ("外したまま", "予約側"):
        return "判定表 " + r
    title = str(title or "")
    for pat in DROP_TITLE_PREFIX_PATTERNS:
        if title.startswith(pat):
            return "頭の言葉 " + pat
    t2 = _NOT_ARTBOOK_RE.sub("", title)
    for pat in DROP_TITLE_CONTAINS_PATTERNS:
        if pat in t2:
            return "関連書 " + pat
    for pat in DROP_SUBTITLE_PATTERNS:
        if pat in str(sub or ""):
            return "抜粋本 sub " + pat
    return ""

# ★本番前sanitize(2026-06-04): 不可視PUA文字(❤/é等が私用領域に化けた物)を title/kana/subtitle から除去。
_PUA_RE = re.compile(r"[-�]")


def _strip_pua(s):
    return _PUA_RE.sub("", s) if s else s


# ★副題noise除去: 出版社/レーベル/形式が副題欄に漏れた物(merge sub-key encoding由来)。
#   real副題はこれらで終わらないので安全。 末尾label or 純label形のみ。
_SUBTITLE_NOISE_RE = re.compile(
    r"^(レディース|ホラー|アニメ|ヤング|プリンセス)?コミックス?$"
    r"|^コミック$|アンコール出版$"                       # 復刻imprint(: アンコール出版 suffix含む)
    r"|新聞漫画集成$|漫画集成$|特別編集コミックス$"      # 集成/形式
    r"|Nazomizu|Comics$")


SEED3_CACHE = ROOT / ".cache" / "seed3-promote.pkl"

_FURIGANA_CORR: dict | None = None


def load_furigana_corrections() -> dict:
    """series_key → {title_kana, title_kana_segmented} の補正 map。
    ★種2(MADB)も種3(AI)も誤っていた key を NDL ground-truth 等で正した小 seed。
    build_yml が title_kana を ★最優先で読む。 file 不在なら空(=従来動作)。"""
    global _FURIGANA_CORR
    if _FURIGANA_CORR is not None:
        return _FURIGANA_CORR
    _FURIGANA_CORR = {}
    if FURIGANA_CORR.exists():
        with FURIGANA_CORR.open(encoding="utf-8") as f:
            doc = yaml.safe_load(f) or {}
        for e in (doc.get("corrections") or []):
            k = e.get("key")
            if k and e.get("title_kana"):
                _FURIGANA_CORR[k] = {
                    "title_kana": e["title_kana"],
                    "title_kana_segmented": e.get("title_kana_segmented", ""),
                }
    return _FURIGANA_CORR


_FURIGANA_FILL: dict | None = None
def load_kana_fill() -> dict:
    """series_key → kana_segmented(空白区切り)。 title_kana 欠落 series の MADB由来補完。
    corr の次・db series_row の前に適用(純粋な欠落埋め、 既存値は上書きしない)。"""
    global _FURIGANA_FILL
    if _FURIGANA_FILL is not None:
        return _FURIGANA_FILL
    _FURIGANA_FILL = {}
    if FURIGANA_FILL.exists():
        with FURIGANA_FILL.open(encoding="utf-8") as f:
            doc = yaml.safe_load(f) or {}
        for e in (doc.get("fills") or []):
            k, kseg = e.get("key"), e.get("kana_segmented")
            if k and kseg:
                _FURIGANA_FILL[k] = kseg
    return _FURIGANA_FILL


# かな(ひら/カタ)→ ヘボン式ローマ字。 title_romaji 用(検索フィールド・全小文字・空白で分かち)。
_HEP = {
    "きゃ": "kya", "きゅ": "kyu", "きょ": "kyo", "しゃ": "sha", "しゅ": "shu", "しょ": "sho",
    "ちゃ": "cha", "ちゅ": "chu", "ちょ": "cho", "にゃ": "nya", "にゅ": "nyu", "にょ": "nyo",
    "ひゃ": "hya", "ひゅ": "hyu", "ひょ": "hyo", "みゃ": "mya", "みゅ": "myu", "みょ": "myo",
    "りゃ": "rya", "りゅ": "ryu", "りょ": "ryo", "ぎゃ": "gya", "ぎゅ": "gyu", "ぎょ": "gyo",
    "じゃ": "ja", "じゅ": "ju", "じょ": "jo", "びゃ": "bya", "びゅ": "byu", "びょ": "byo",
    "ぴゃ": "pya", "ぴゅ": "pyu", "ぴょ": "pyo", "ふぁ": "fa", "ふぃ": "fi", "ふぇ": "fe", "ふぉ": "fo",
    "うぃ": "wi", "うぇ": "we", "ゔぁ": "va", "ゔぃ": "vi", "ゔぇ": "ve", "ゔぉ": "vo",
    "あ": "a", "い": "i", "う": "u", "え": "e", "お": "o", "か": "ka", "き": "ki", "く": "ku", "け": "ke", "こ": "ko",
    "さ": "sa", "し": "shi", "す": "su", "せ": "se", "そ": "so", "た": "ta", "ち": "chi", "つ": "tsu", "て": "te", "と": "to",
    "な": "na", "に": "ni", "ぬ": "nu", "ね": "ne", "の": "no", "は": "ha", "ひ": "hi", "ふ": "fu", "へ": "he", "ほ": "ho",
    "ま": "ma", "み": "mi", "む": "mu", "め": "me", "も": "mo", "や": "ya", "ゆ": "yu", "よ": "yo",
    "ら": "ra", "り": "ri", "る": "ru", "れ": "re", "ろ": "ro", "わ": "wa", "を": "o", "ん": "n",
    "が": "ga", "ぎ": "gi", "ぐ": "gu", "げ": "ge", "ご": "go", "ざ": "za", "じ": "ji", "ず": "zu", "ぜ": "ze", "ぞ": "zo",
    "だ": "da", "ぢ": "ji", "づ": "zu", "で": "de", "ど": "do", "ば": "ba", "び": "bi", "ぶ": "bu", "べ": "be", "ぼ": "bo",
    "ぱ": "pa", "ぴ": "pi", "ぷ": "pu", "ぺ": "pe", "ぽ": "po", "ゔ": "vu",
    "ぁ": "a", "ぃ": "i", "ぅ": "u", "ぇ": "e", "ぉ": "o", "ゃ": "ya", "ゅ": "yu", "ょ": "yo",
}
def romanize_kana(s: str) -> str:
    """かな(空白で分かち書き)→ ヘボン式ローマ字(全小文字)。 長音ー省略・促音っ重子音。"""
    if not s:
        return ""
    # カタカナ→ひらがな
    s = "".join(chr(ord(c) - 0x60) if "ァ" <= c <= "ヴ" else c for c in s)
    s = re.sub(r"[\s　]+", " ", s).strip()
    out, i = [], 0
    while i < len(s):
        c = s[i]
        if c == " ":
            out.append(" "); i += 1; continue
        if c == "ー":  # 長音は省略
            i += 1; continue
        if c == "っ":  # 促音 = 次の子音を重ねる
            nxt = _HEP.get(s[i+1:i+3]) or _HEP.get(s[i+1:i+2], "") if i + 1 < len(s) else ""
            if nxt and nxt[0] not in "aiueo":
                out.append(nxt[0])
            i += 1; continue
        two = s[i:i+2]
        if two in _HEP:
            out.append(_HEP[two]); i += 2; continue
        r = _HEP.get(c)
        if r is not None:
            out.append(r)
        # 未知文字(漢字混じり等)は捨てる
        i += 1
    return re.sub(r"\s+", " ", "".join(out)).strip().lower()


def load_seed3() -> dict:
    """series_key → seed3 entry の dict。
    SEED3 (= 33MB/92万行) の YAML パースは CSafeLoader でも 70秒級なので、
    mtime 連動の pickle cache を使う (= 2回目以降 ~1秒)。"""
    import pickle
    if SEED3_CACHE.exists() and SEED3.exists() and SEED3_CACHE.stat().st_mtime >= SEED3.stat().st_mtime:
        try:
            with SEED3_CACHE.open("rb") as f:
                return pickle.load(f)
        except Exception:
            pass  # cache 破損時は 再生成
    with SEED3.open("r", encoding="utf-8") as f:
        d = _yload(f)
    out = {e["key"]: e for e in d["series"]}
    SEED3_CACHE.parent.mkdir(parents=True, exist_ok=True)
    try:
        with SEED3_CACHE.open("wb") as f:
            pickle.dump(out, f, protocol=pickle.HIGHEST_PROTOCOL)
    except Exception:
        pass
    return out


def normalize_title_for_prefix(t: str) -> str:
    """『〜』 strip、 「英訳・」「劇場版」「テレビアニメ版」 等 接頭辞 strip。"""
    s = t.strip()
    # 『...』 → ...
    s = re.sub(r"[『「【〔]", "", s)
    s = re.sub(r"[』」】〕]", "", s)
    # 接頭辞 strip
    for prefix in ["英訳・", "劇場版", "劇場用アニメ", "テレビアニメ版",
                   "映画 ", "映画"]:
        if s.startswith(prefix):
            s = s[len(prefix):].lstrip()
    return s


def build_parent_map(con: sqlite3.Connection) -> dict[int, int]:
    """series_id → parent_series_id (= 親検出済 only)。 公開対象 (= score<3) のみ。

    親判定:
      - 同 qid または 同 creator_name
      - 親 title が 子 title の prefix (= normalize 後)
      - 親 has MORE total ISBN volumes than 子
      - 親 自身 が 副題なし

    全 series 走査で 重い (= ~70秒) ため、 DB mtime 連動 pickle cache を使う。
    """
    import pickle
    cache = ROOT / ".cache" / "parent-map.pkl"
    if cache.exists() and DB.exists() and cache.stat().st_mtime >= DB.stat().st_mtime:
        try:
            with cache.open("rb") as f:
                return pickle.load(f)
        except Exception:
            pass
    cur = con.cursor()
    cur.row_factory = sqlite3.Row
    # 成人判定 手動 override (= adult_score>=3 でも force 非adult で本番採用)。
    #   data/seeds/adult-overrides.yml = 作者signal単独誤爆を種aで全年齢確認した分 (Phase A)。
    #   純粋追加 only / 種2 不変 / 再build耐性。
    _ovr = _load_adult_overrides()
    if _ovr:
        ph = ",".join("?" * len(_ovr))
        cur.execute(f"""
            SELECT s.id, s.qid, s.title, s.subtitle,
                   (SELECT COUNT(*) FROM volumes v JOIN editions e ON e.id=v.edition_id
                    WHERE e.series_id=s.id AND v.isbn13 IS NOT NULL) AS n_isbn
            FROM series s
            WHERE s.adult_score < 3 OR s.series_key IN ({ph})
        """, sorted(_ovr))
    else:
        cur.execute("""
            SELECT s.id, s.qid, s.title, s.subtitle,
                   (SELECT COUNT(*) FROM volumes v JOIN editions e ON e.id=v.edition_id
                    WHERE e.series_id=s.id AND v.isbn13 IS NOT NULL) AS n_isbn
            FROM series s
            WHERE s.adult_score < 3
        """)
    all_series = [dict(r) for r in cur.fetchall()]
    by_qid = defaultdict(list)
    for s in all_series:
        if s["qid"]:
            by_qid[s["qid"]].append(s)
    parent_map: dict[int, int] = {}
    for qid, sib in by_qid.items():
        # 候補 parent (= 副題なし、 n_isbn 多い順)
        parents = [s for s in sib if not s["subtitle"]]
        parents.sort(key=lambda s: -s["n_isbn"])
        for child in sib:
            child_norm = normalize_title_for_prefix(child["title"])
            for parent in parents:
                if parent["id"] == child["id"]:
                    continue
                parent_norm = normalize_title_for_prefix(parent["title"])
                if not parent_norm:
                    continue
                # parent_norm が child_norm の prefix
                if child_norm.startswith(parent_norm) and child_norm != parent_norm:
                    # 親 has more vol
                    if parent["n_isbn"] > child["n_isbn"]:
                        parent_map[child["id"]] = parent["id"]
                        break
                # 副題ある child は parent と base title が一致 (= no prefix relation)
                # ケースも spinoff 扱い
                elif child.get("subtitle") and parent_norm == child_norm:
                    if parent["n_isbn"] > child["n_isbn"]:
                        parent_map[child["id"]] = parent["id"]
                        break
    try:
        cache.parent.mkdir(parents=True, exist_ok=True)
        with cache.open("wb") as f:
            pickle.dump(parent_map, f, protocol=pickle.HIGHEST_PROTOCOL)
    except Exception:
        pass
    return parent_map


def get_max_release_year(con: sqlite3.Connection, series_id: int) -> int | None:
    cur = con.cursor()
    cur.row_factory = sqlite3.Row
    r = cur.execute("""
        SELECT MAX(SUBSTR(v.release_date, 1, 4)) AS y
        FROM volumes v JOIN editions e ON e.id=v.edition_id
        WHERE e.series_id=? AND v.release_date IS NOT NULL
    """, (series_id,)).fetchone()
    if r and r["y"]:
        try:
            return int(r["y"])
        except ValueError:
            return None
    return None


def find_series(con: sqlite3.Connection, slug: str, title: str, qid: str | None,
                series_key: str | None = None) -> dict | None:
    """旧 yml の (slug, title, qid) から db-v2 で series 探す。

    ★series_key が渡されたら **series_key で直接照合**(slug-final駆動の確実join。
      homophone接尾辞で title照合が曖昧になるのを回避)。
    優先順(series_key 無し時):
      1. qid + title 完全一致
      2. title 完全一致 (= qid なし時)
      3. title 部分一致
    """
    cur = con.cursor()
    cur.row_factory = sqlite3.Row
    if series_key:
        rows = cur.execute(
            "SELECT * FROM series WHERE series_key=? LIMIT 1", (series_key,)
        ).fetchall()
        if rows:
            return dict(rows[0])
        return None
    if qid:
        rows = cur.execute(
            "SELECT * FROM series WHERE qid=? AND title=? ORDER BY adult_score LIMIT 1",
            (qid, title),
        ).fetchall()
        if rows:
            return dict(rows[0])
    rows = cur.execute(
        "SELECT * FROM series WHERE title=? ORDER BY adult_score LIMIT 1", (title,)
    ).fetchall()
    if rows:
        return dict(rows[0])
    return None


def _title_punct_suffix(title: str | None) -> str:
    """title から alphanumeric + kana + 漢字 を 全部 strip し、 残った punctuation を 返す。

    例: 'バクマン。' → '。'、 'BAKUMAN。' → '。'、 'バクマン!' → '!'
    『BAKUMAN。』 と 『バクマン。』 は match (= 同作品の表記揺れ)、
    『バクマン!』 (= 別作品) は punct 違いで 非 match。
    """
    if not title:
        return ""
    return re.sub(r"[a-zA-Z0-9ぁ-んァ-ヶー一-龯々〆〇 　]", "", title)


def _normalize_kana(kana: str | None) -> str:
    """title_kana を normalize (= 空白 / 中黒 / × 等 strip)。

    'ハンター ハンター' と 'ハンター × ハンター' を 共通 'ハンターハンター' に
    寄せて kana match の 表記揺れ吸収。
    """
    if not kana:
        return ""
    return re.sub(r"[^ぁ-んァ-ヶー一-龯]", "", kana)


def _is_ascii_title(title: str | None) -> bool:
    """title に 漢字/かな が 含まれない なら ASCII (= ローマ字表記) 扱い。

    'Hunter×hunter' = ASCII (= 'H','u','n',...,×,'h','u','n','t','e','r' で kana/kanji なし)
    'ハンター×ハンター' = non-ASCII (= カナ含む)
    """
    if not title:
        return False
    return not bool(re.search(r"[ぁ-んァ-ヶー一-龯]", title))


def _strip_trailing_punct(title: str | None) -> str:
    """title 末尾 の punct (= '.', ',', '。', '．' 等) を strip。
    '銀河英雄伝説.' と '銀河英雄伝説' を 同一視 する 用途。
    """
    if not title:
        return ""
    return re.sub(r"[.,。．・、]+$", "", title.strip())


# publisher prefix + kana normalize cache (= 起動時 1 回 build、 lookup O(1))
# extract で 2000 candidates × find_related_series_ids = 大量 SQL を 回避
_PUB_CACHE: dict | None = None
_MAJOR_CACHE: dict | None = None
_KANA_INDEX: dict | None = None  # normalized_kana → list of (series_id, title, title_kana)
_TITLE_STRIP_INDEX: dict | None = None  # qid-null series: title_strip → [series_id]
_TITLE_LOWER_NULL_INDEX: dict | None = None  # qid-null series: lower(title) → [series_id]


def _build_kana_index(con: sqlite3.Connection) -> None:
    """全 series で normalize_kana(title_kana) → [(id, title, title_kana)] map 構築。"""
    global _KANA_INDEX
    if _KANA_INDEX is not None:
        return
    from collections import defaultdict
    _KANA_INDEX = defaultdict(list)
    cur = con.cursor()
    rows = cur.execute(
        "SELECT id, title, title_kana FROM series WHERE title_kana IS NOT NULL"
    ).fetchall()
    for sid, title, kana in rows:
        k_norm = _normalize_kana(kana)
        if k_norm:
            _KANA_INDEX[k_norm].append((sid, title, kana))


def _build_title_strip_index(con: sqlite3.Connection) -> None:
    """qid IS NULL の series を title_strip → [id] で索引化(= per-page の全表scan回避)。
    起動時 1 回 build、 find_related_series_ids の orphan title 一致を O(1) に。"""
    global _TITLE_STRIP_INDEX, _TITLE_LOWER_NULL_INDEX
    if _TITLE_STRIP_INDEX is not None:
        return
    from collections import defaultdict
    _TITLE_STRIP_INDEX = defaultdict(list)
    _TITLE_LOWER_NULL_INDEX = defaultdict(list)
    cur = con.cursor()
    for sid, title in cur.execute(
        "SELECT id, title FROM series WHERE qid IS NULL"
    ).fetchall():
        _TITLE_STRIP_INDEX[_strip_trailing_punct(title)].append(sid)
        if title:
            _TITLE_LOWER_NULL_INDEX[title.lower()].append(sid)


def _build_publisher_cache(con: sqlite3.Connection) -> None:
    """全 series の publisher prefixes を 1 回 SQL scan で 構築 (= cache)。"""
    global _PUB_CACHE, _MAJOR_CACHE
    if _PUB_CACHE is not None:
        return
    from collections import defaultdict, Counter
    _PUB_CACHE = defaultdict(set)
    counters: dict = defaultdict(Counter)
    cur = con.cursor()
    rows = cur.execute(
        "SELECT e.series_id, v.isbn13, e.type, e.imprint "
        "FROM volumes v JOIN editions e ON e.id=v.edition_id "
        "WHERE v.isbn13 IS NOT NULL"
    ).fetchall()
    for sid, isbn, type_, imp in rows:
        if type_ not in KEEP_EDITION_TYPES:
            continue
        imp = imp or ""
        if any(pat in imp for pat in DROP_IMPRINT_PATTERNS):
            continue
        imp_l = imp.lower()
        if any(pat in _lower_for_drop(imp_l) for pat in DROP_IMPRINT_LOWER_PATTERNS):
            continue
        if _drop_by_no_eq(imp):
            continue
        p = (isbn or "").replace("-", "")
        if len(p) >= 6:
            prefix = p[:6]
            _PUB_CACHE[sid].add(prefix)
            counters[sid][prefix] += 1
    _MAJOR_CACHE = {
        sid: cnt.most_common(1)[0][0]
        for sid, cnt in counters.items()
    }


def get_major_publisher_prefix(con: sqlite3.Connection, series_id: int) -> str | None:
    """cache から series の 最大 vol 数 publisher prefix 取得。"""
    _build_publisher_cache(con)
    return _MAJOR_CACHE.get(series_id) if _MAJOR_CACHE else None


# === publisher 解決 (設計b: 種2 ISBN→当時社名(版表示) → キー(work集合)) ===
# edition.publisher = 当時の生社名(事実・表示)、 work.publishers = 全版の社キー distinct、
# work.publisher = 代表(最多巻の社キー)。 名前→キーは publishers.yml(display名norm照合) +
# publisher-aliases.yml(別名同一実体 merge、 ISBN帯確認済)。 long尾は key無し=生社名表示のみ。
_PUBKEY: dict | None = None        # norm社名 → key
_ISBN2PUB: dict | None = None      # isbn(digits) → 生社名
_ISBN2MULTI: dict = {}             # isbn(digits) → 元の書誌に並んでいる社名(2社以上の本だけ)


def _to_isbn13(s) -> str | None:
    """ISBN文字列(10/13、ハイフン有無)→ 13桁digits。 不正は None。"""
    d = re.sub(r"[^0-9Xx]", "", str(s))
    if len(d) == 13:
        return d
    if len(d) == 10:
        core = "978" + d[:9]
        c = sum((1 if i % 2 == 0 else 3) * int(x) for i, x in enumerate(core))
        return core + str((10 - c % 10) % 10)
    return None


def _norm_pub(s: str) -> str:
    import unicodedata
    s = unicodedata.normalize("NFKC", s or "")
    s = re.sub(r"[\(\[（【].{0,6}?(発売|発行|製作|配給).{0,2}?[\)\]）】]", "", s)
    s = re.sub(r"(株式会社|有限会社|合同会社|\(株\)|\(有\)|㈱|㈲)", "", s)
    s = re.sub(r"[\s・･,，\.\-—–]", "", s).strip()
    return s


# ★本のクレジット名(2026-07-26 ユーザ方針「表示はその本のクレジット」):
#   MADB は schema:creator に**その本に刷られた名義**を持つ(美月めいあ/さんかく)。
#   一方 dcterms:creator の典拠IDで人物解決すると mangaka.name は**代表名**(風緒/生倉大福)になり、
#   従来はそちらで上書きしていたため本の名義が失われていた
#   (2026-07-26 実測: 本番の 2,820頁 がこの型。ユーザ提供のMADB生RDFで判明)。
#   ★典拠解決は同定にだけ使い、**表示名は本のクレジット**にする。
_ISBN2CREDIT: dict | None = None
_PREFIX_PUB: dict | None = None
_PREFIX_RATIO: dict | None = None


def _implied_pub(isbn13: str, table: dict, ratio: dict):
    """ISBN出版者記号が示す社名。 ★最長の有効記号だけを見る(桁をまたいで降りない)。
    その記号が割れている(majority<0.6)なら **判定不能=None**(誤判定より取りこぼしを選ぶ)。"""
    for pf in sorted(_isbn_prefixes(isbn13), key=len, reverse=True):
        if pf not in table:
            continue
        return table[pf] if ratio.get(pf, 0) >= 0.6 else None
    return None


def _isbn_prefixes(isbn13: str) -> list:
    """ISBN13 の出版者記号候補(978-4-XXXX..)。 桁数不定なので 2..7桁を全部返す。"""
    body = isbn13[4:]
    return [body[:n] for n in (2, 3, 4, 5, 6, 7)]


def _credit_names(v) -> list:
    """schema:creator から **ja の素の名前だけ** 取り出す(ja-hrkt の読みは除外)。
    形は ["名", {@value:"ヨミ",@language:ja-hrkt}] / [{@value:[ヨミ,ヨミ]}, ["名","名"]] 等が混在。"""
    out = []

    def walk(x):
        if isinstance(x, str):
            t = x.strip()
            if t:
                out.append(t)
        elif isinstance(x, list):
            for y in x:
                walk(y)
        elif isinstance(x, dict):
            if x.get("@language") == "ja-hrkt":
                return            # 読み(カナ)は名前ではない
            walk(x.get("@value"))
    walk(v)
    return out


def _apply_book_credit(authors: list[dict], isbns: list, alias: dict) -> list[dict]:
    """著者の**表示名だけ**を「その本のクレジット」へ1:1で寄せる。
    ★人の追加/削除は絶対にしない(監修者・原作者・題名の混入を原理的に防ぐ。
      2026-07-26: 追加を許すと『妖怪マンガで楽しい古典→小松和彦(監修)』型の事故が出た)。
    条件 = 現在名が本のクレジットに無く、かつ **その人物の別名(alt_names)がクレジットに在る** 時だけ改名。
    ★_ISBN2CREDIT は _load_pub_resolver() の遅延ロードで埋まるが、その初回呼び出しは
      build_yml 内の edition_pub_name() = **この関数より後**。 そのため従来は
      **再生成の1頁目だけ是正が効かず**、フルpromoteでは無害でも `--only`(targeted反映)では
      唯一の頁が代表名に化けた(2026-09-10 実踏: 成仏させてよ! が「百地元」→「みやこかっく」)。
      冪等なので、ここで明示的に先にロードする。"""
    if not authors or not isbns:
        return authors
    _load_pub_resolver()
    cred = []
    for ib in isbns:
        cred += (_ISBN2CREDIT or {}).get(str(ib), [])
    if not cred:
        return authors
    cset = {_norm_pub(c): c for c in cred}      # 空白/記号を落とした照合キー
    out = []
    for a in authors:
        nm = a.get("name") or ""
        if _norm_pub(nm) in cset:
            out.append(a); continue
        hits = sorted({cset[k] for k in (_norm_pub(x) for x in alias.get(nm, ())) if k in cset})
        hit = hits[0] if hits else None
        if len(hits) > 1:
            # ★別名が2つ以上クレジットに在る時(DB の同一人物まとめに別人が混ざっている型。 只野さとる=青乃下|ヤッペン)。
            #   旧実装は set の反復順(実行のたびに変わる)で先に当たった名前を採っていた = 再生成のたびに著者が入れ替わった
            #   (2026-10-12 実踏: 日本へようこそエルフさん。 青乃下→ヤッペン / サイコパス彼女… HUILAMSI→桜井竜矢)。
            #   巻書誌の役割つきクレジットで決める: 作画側の人は[作画]に載る名前、原作側は[原作]に載る名前。 それでも決まらなければ載る巻の多い順。
            from collections import Counter as _C2
            rc = get_role_credits()
            want = "o" if a.get("role") in ("original_author", "writer") else "a"
            tagged, freq = _C2(), _C2(cred)
            for ib in isbns:
                e = rc.get(str(ib))
                if e:
                    for n in set(e.get(want) or []):
                        tagged[_norm_pub(n)] += 1
            hit = sorted(hits, key=lambda h: (-tagged.get(_norm_pub(h), 0), -freq.get(h, 0), h))[0]
        out.append({**a, "name": hit} if hit else a)
    return out


_NDLA_MERGED: dict | None = None


def _split_ndla_merged(authors: list[dict], isbns: list) -> list[dict]:
    """★NDL典拠IDの8桁切りで別人が1行に合体した作者を、その本のクレジットに載る組の名前へ分け直す(2026-10-20)。
    作者表の行「瞳ちご」(ndl:00121192)= 喜月かこ(001211922)+ 瞳ちご(001211925)の合体 → クレジットが喜月かこなら喜月かこ。
    組の2人がどちらもクレジットに居れば2人に分ける(共作者が隣の典拠IDで1人に潰れた型)。
    ★組の外の人は足さない・クレジットに組の誰も居なければ触らない(= _apply_book_credit と同じ「載っている名前だけ」)。
    組の表 = data/seeds/ndla-merged-groups.json(scripts/_gen-ndla-merged-groups.py・月次 intake の ndlagroups 段)。"""
    global _NDLA_MERGED
    if _NDLA_MERGED is None:
        p = ROOT / "data" / "seeds" / "ndla-merged-groups.json"
        _NDLA_MERGED = (json.load(open(p, encoding="utf-8")).get("groups") or {}) if p.exists() else {}
    if not authors or not isbns or not _NDLA_MERGED or not any(a.get("name") in _NDLA_MERGED for a in authors):
        return authors
    _load_pub_resolver()
    cred = [c for ib in isbns for c in (_ISBN2CREDIT or {}).get(str(ib), [])]
    if not cred:
        return authors
    from collections import Counter as _C3
    freq = _C3(cred)
    # 2人に分けた時の役割 = 巻書誌の役割タグの過半数([原作]=原作欄 / [作画]=artist)。 タグが無ければ元の役割のまま
    #   (サイコアゲンスト 原作平石六+作画景山愁・外科医エリーゼ 原作yuin+作画mini が隣の典拠IDで1人に潰れていた)
    rc = get_role_credits()
    oc, ac, nv = _C3(), _C3(), 0
    for ib in isbns:
        e = rc.get(str(ib))
        if e:
            nv += 1
            for n in set(e.get("o") or []):
                oc[_norm_pub(n)] += 1
            for n in set(e.get("a") or []):
                ac[_norm_pub(n)] += 1
    need = (nv + 1) // 2

    def _role(k, base):
        if nv and oc[k] >= need and ac[k] < need:
            return "original_author"
        if nv and ac[k] >= need and oc[k] < need:
            return "artist"
        return base

    out, seen, changed = [], set(), []
    for a in authors:
        mem = _NDLA_MERGED.get(a.get("name") or "")
        names = [a.get("name") or ""]
        if mem:
            ms = {_norm_pub(x) for x in mem}
            hits = sorted({c for c in cred if _norm_pub(c) in ms}, key=lambda c: (-freq[c], c))
            if hits:
                names = hits
        for nm in names:
            k = _norm_pub(nm)
            if k in seen:
                continue
            seen.add(k)
            r = _role(k, a.get("role")) if len(names) >= 2 else a.get("role")
            if r != a.get("role"):
                changed.append(len(out))
            out.append({**a, "name": nm, "role": r})
    # 全員が原作欄に移ると作者欄が空になる → 役割の付け替えだけ戻す
    if out and not any(x.get("role") != "original_author" for x in out):
        for i in changed:
            out[i] = {**out[i], "role": next((a.get("role") for a in authors), "writer_artist")}
    return out


_MANGAKA_ALIAS: dict | None = None


def _mangaka_alias(con) -> dict:
    """name -> 別名集合(mangaka.alt_names)。 本のクレジットへ寄せる時の**同一人物の証拠**。"""
    global _MANGAKA_ALIAS
    if _MANGAKA_ALIAS is None:
        _MANGAKA_ALIAS = {}
        for nm, al in con.execute("SELECT name, alt_names FROM mangaka"):
            if al:
                _MANGAKA_ALIAS[nm] = {x.strip() for x in str(al).split("|") if x.strip()}
    return _MANGAKA_ALIAS


def _load_pub_resolver() -> None:
    global _PUBKEY, _ISBN2PUB
    if _PUBKEY is not None:
        return
    pub = yaml.safe_load(open(ROOT / "data" / "publishers.yml", encoding="utf-8")) or {}
    _PUBKEY = {_norm_pub(v["name"]): k for k, v in pub.items()}
    ali = ROOT / "data" / "publisher-aliases.yml"
    if ali.exists():
        for nm, key in (yaml.safe_load(open(ali, encoding="utf-8")) or {}).items():
            _PUBKEY[nm] = key   # alias key は norm社名 → 既存/新キー
    _ISBN2PUB = {}
    from collections import Counter as _Counter, defaultdict as _dd
    _votes, _multi = _dd(_Counter), {}
    global _ISBN2CREDIT
    _ISBN2CREDIT = {}
    meta = ROOT / ".cache" / "madb" / "metadata101-clean.json"
    if meta.exists():
        g = json.load(open(meta, encoding="utf-8"))
        rows = g.get("@graph", g) if isinstance(g, dict) else g
        for r in rows:
            p = r.get("schema:publisher") or r.get("publisher")
            if isinstance(p, list):
                p = p[0] if p else None
            if isinstance(p, dict):
                p = p.get("@value") or p.get("name")
            i = r.get("schema:isbn") or r.get("isbn")
            if isinstance(i, list):
                i = i[0] if i else None
            if not p or not i:
                continue
            k = _to_isbn13(i)   # ★metadata101はISBN-10混在 → 13に正規化してDB(isbn13)と突合
            if k:
                _raw = r.get("schema:publisher")
                _cands = [x.strip() for x in ([_raw] if isinstance(_raw, str) else _raw)
                          if isinstance(x, str) and x.strip()] if _raw else []
                _ISBN2PUB[k] = p
                if len(_cands) > 1:
                    _multi[k] = _cands          # ★複数候補は後で ISBN出版者記号 で選び直す
                    _ISBN2MULTI[k] = _cands
                elif _cands and k.startswith("9784"):
                    for _pf in _isbn_prefixes(k):
                        _votes[_pf][_cands[0]] += 1
                cr = _credit_names(r.get("schema:creator"))
                if cr:
                    _ISBN2CREDIT[k] = cr
    # ★発行元 vs 頒布元の取り違え是正(2026-07-26 ユーザ提供のMADB生RDFで発覚):
    #   MADB raw は ["一迅社", "[頒布]講談社"] と役割を明示するが、clean が
    #   stripLeadingRolePrefix で [頒布]/[発売] を落とすため区別が消え、従来は
    #   **配列の先頭**を採っていた(順序に意味は無い)。 実測4,149版が食い違い、
    #   うち1,537版が複数候補からの誤採用(講談社←→一迅社だけで501)。
    #   ★ISBN出版者記号は不変の事実なので、単一出版社ISBNから記号→社名を自己学習し、
    #     複数候補のときは記号に一致する候補を採る。
    global _PREFIX_PUB, _PREFIX_RATIO
    # ★票数だけで採否を決め、比率で切らない。 引く時に「最長の有効記号だけ」を使い
    #   **桁をまたぐフォールバックをしない**(短い記号は別社と共有する帯。
    #   4-8342[ホーム社126/集英社54]が未学習→4-83..→芳文社 に化けた 2026-07-26)。
    _table, _ratio = {}, {}
    for _pf, _c in _votes.items():
        _top, _n = _c.most_common(1)[0]
        _tot = sum(_c.values())
        if _tot >= 8:
            _table[_pf] = _top
            _ratio[_pf] = _n / _tot
    _fixed = 0
    for k, _cands in _multi.items():
        _want = _implied_pub(k, _table, _ratio)
        if _want and _want in _cands and _ISBN2PUB.get(k) != _want:
            _ISBN2PUB[k] = _want
            _fixed += 1
    # ★売る会社(発売元)の名前 → 出した会社(発行元)(2026-12-25 ユーザ裁定・テレクラの秘密型):
    #   加工前の書誌は ["[発売]星雲社", "アルファポリス"] と印で書き分けている。記号では決められない組
    #   (アルファポリスは自分の番号を持たず星雲社の番号で出す 等)が先頭採用で「星雲社」になっていた
    #   = 載っている巻の 11,526冊。同じグループ(幻冬舎/幻冬舎コミックス 等)は今の名前のまま。
    #   決まり = data/seeds/publisher-seller-rulings.yml。(発売)・●・読みがなの社名もここで整える。
    _role_n = 0
    for k, p in _ISBN2PUB.items():
        q = _pub_role.resolve(k, p)
        if q != p:
            _ISBN2PUB[k] = q
            _role_n += 1
    for _pf, p in _table.items():
        _table[_pf] = _pub_role.spell(_pub_role.display(p))
    _PREFIX_PUB, _PREFIX_RATIO = _table, _ratio
    for k, p in _outside_books.load()["pub"].items():      # 元の記録に無い本の会社(元の記録に在る本はそちらを使う)
        _ISBN2PUB.setdefault(k, p)
    for k, p in _pub_role.rules()["isbn"].items():         # 元の記録に無い本で、1冊ずつ確かめて社名を決めた物(2026-12-29: 社名が空の版にも効くように)
        _ISBN2PUB.setdefault(k, p)
    print(f"  出版社: ISBN出版者記号で是正 {_fixed:,} 件 (記号表 {len(_table):,}) / 発売元→発行元・書き方 {_role_n:,} 件", file=sys.stderr)


_PUB_DISPLAY: dict | None = None


def _pub_display_name(key: str) -> str | None:
    """publishers.yml のキー → 表示名(cygames→Cygames / home-sha→ホーム社)。
    ★ISBN出版者記号が未学習の小規模社(2026-07-26 実測41版)の最終フォールバック。
    キーは我々が付けた内部識別子なので、表示名は yml が唯一の正。"""
    global _PUB_DISPLAY
    if _PUB_DISPLAY is None:
        _doc = yaml.safe_load(open(ROOT / "data" / "publishers.yml", encoding="utf-8")) or {}
        _PUB_DISPLAY = {k: (v or {}).get("name") for k, v in _doc.items() if (v or {}).get("name")}
    return _PUB_DISPLAY.get(key)


def edition_pub_name(ed: dict) -> str | None:
    """版の当時社名 = 巻ISBN群から最多の生社名 (= 種2 ISBN→metadata101)。"""
    from collections import Counter
    _load_pub_resolver()
    c = Counter()
    for v in ed.get("volumes", []):
        isbn = v.get("isbn13")
        if not isbn:
            continue
        k13 = _to_isbn13(isbn)
        nm = _ISBN2PUB.get(k13)
        if nm:
            c[nm] += 1
    return c.most_common(1)[0][0] if c else None


def _pub_by_code(vols) -> str | None:
    """記録の無い本だけの版の社名を、本の番号の「出版社の番号」から引く(最後まで社名が空の版だけに使う)。
    日本の本は 978-4 の後の数字で桁数が決まっている(00-19=2桁, 200-699=3桁, 7000-8499=4桁, 85000-89999=5桁,
    900000-949999=6桁, それより上=7桁)。その桁ちょうどの番号を使い、記録の95%以上が同じ社の時だけ名乗る。
    ★短い桁に下りて探さない: 2026-07-26 に入れた _implied_pub での推測は、割合の表が関数の外に渡っておらず
    1度も効いていなかった。効かせると小さな出版社を別の社と取り違える版が約140出た(2026-12-28 実測)ので外した。"""
    from collections import Counter
    c = Counter()
    for v in vols:
        k = _to_isbn13(str(v.get("isbn13") or "")) if v.get("isbn13") else None
        if not k or not k.startswith("9784"):
            continue
        b = k[4:]
        n = 2 if b[:2] < "20" else 3 if b[:3] < "700" else 4 if b[:4] < "8500" else 5 if b[:5] < "90000" else 6 if b[:6] < "950000" else 7
        nm = (_PREFIX_PUB or {}).get(b[:n])
        if nm and (_PREFIX_RATIO or {}).get(b[:n], 0) >= 0.95:
            c[nm] += 1
    return c.most_common(1)[0][0] if c else None


def _record_says(isbn, shown: str) -> str | None:
    """元の書誌に記録の在る本で、いま出す社名が記録のどの会社とも合わない時、記録の会社名を返す(合う・記録が無い = None)。
    種に手で書かれた版は、版を足した時の社名(別の版の社・「不明」・今の社名)が残っていた(2026-12-26 ユーザGO「2直して」:
    ベルサイユのばらのマーガレットコミックスが「中央公論社」ほか102版)。同じ会社の別名・同じグループ・
    書誌の側の誤記は publisher-seller-rulings.yml で「今のまま」にできる。"""
    k = _to_isbn13(str(isbn or ""))
    rec = _ISBN2PUB.get(k) if k else None
    if not rec or not shown or k in _pub_role.rules()["isbn"]:
        return None
    a = _pub_role.spell(_pub_role.display(shown))
    r = _pub_role.roles().get(k)
    for x in [rec] + (_ISBN2MULTI.get(k) or []) + ((r[0] + r[1]) if r else []):
        b = _pub_role.spell(_pub_role.display(x))
        if _pub_role.norm(a) == _pub_role.norm(b) or _pub_role.keep(a, b) or _pub_role.keep(b, a):
            return None
    return _pub_role.resolve(k, rec)         # 記録が売る会社の名前なら、出した会社に読み替える


def _seller_to_publisher(o: dict) -> bool:
    """種に書かれた社名(edition-canonical / edition-overrides / 付加版)にも同じ決まりを当てる最終pass。
    これらの版は clean_edition を通らない・ISBNから引き直さないので、昔の「発売元」の名前が残る(2026-12-25)。
    版の社名は巻ごとに引いた名前の多数決、巻に付いた社名は1冊ずつ。戻り値 = 変えたか。"""
    from collections import Counter
    _load_pub_resolver()
    changed = False
    for e in o.get("editions") or []:
        for x in [e] + (e.get("versions") or []):
            base = x.get("publisher")
            vols = x.get("volumes") or []
            if not base and x is e:                          # 社名の無い版 = 元の書誌に在る本から入れる
                if any(_ISBN2PUB.get(_to_isbn13(str(v.get("isbn13") or ""))) for v in vols):
                    x["publisher"] = base = edition_pub_name(x)
                    changed = True
                else:                                        # 記録が1冊も無い版 = 出版社の番号が1社だけの物なら入れる
                    q = _pub_by_code(vols)
                    if q:
                        x["publisher"] = base = q
                        changed = True
            if base and re.fullmatch(r"[a-z0-9-]+", base):   # 種に内部の印(kadokawa 等)で書かれた版 = そのままページに出る
                q = edition_pub_name(x) or _pub_display_name(base) or base
                if q != base:
                    x["publisher"] = base = q
                    changed = True
            denied = False                                   # 元の書誌が「この社ではない」と言う巻が在る
            if base:
                votes, sure = [], []
                for v in vols:
                    if not v.get("isbn13"):
                        continue
                    r = _record_says(v["isbn13"], base)
                    denied = denied or bool(r)
                    q = r or _pub_role.resolve(v["isbn13"], base)
                    votes.append(q)
                    if _ISBN2PUB.get(_to_isbn13(str(v["isbn13"]))) or str(v["isbn13"]) in _pub_role.rules()["isbn"]:
                        sure.append(q)
                if denied and base not in sure:              # 今の社名を裏づける巻が1冊も無い = 記録の無い巻は票に数えない
                    votes = sure
                c = Counter(votes)
                q = c.most_common(1)[0][0] if c else _pub_role.spell(_pub_role.display(base))
                if denied and c.get(base) == c[q]:
                    q = base                                 # 同数なら今の社名
                if q and q != base:
                    x["publisher"] = q
                    changed = True
            for v in vols:
                if v.get("publisher"):
                    q = _record_says(v.get("isbn13"), v["publisher"]) or _pub_role.resolve(v.get("isbn13"), v["publisher"])
                    if q == x.get("publisher"):
                        del v["publisher"]          # 版と同じになった巻は印を外す(版と違う巻だけに付ける決まり)
                        changed = True
                    elif q != v["publisher"]:
                        v["publisher"] = q
                        changed = True
                elif base and (_pub_role.roles().get(str(v.get("isbn13") or ""))
                               or str(v.get("isbn13") or "") in _pub_role.rules()["isbn"]
                               or (denied and _ISBN2PUB.get(_to_isbn13(str(v.get("isbn13") or ""))))):
                    # 種で並べた版は _mark_volume_publishers を通らない = 版の多数決と違う社の巻に、ここで印を付ける
                    q = _record_says(v["isbn13"], base) or _pub_role.resolve(v["isbn13"], base)
                    p = x.get("publisher") or ""
                    if q != p and not (denied and (_pub_role.keep(q, p) or _pub_role.keep(p, q))):   # 同じグループの別名には付けない
                        v["publisher"] = q
                        changed = True
    return changed


def pub_key_of(name: str | None) -> str | None:
    """生社名 → publishers.yml キー (norm照合 + alias)。 未登録(long尾)は None。"""
    if not name:
        return None
    _load_pub_resolver()
    return _PUBKEY.get(_norm_pub(name))


# === 著者ヨミ (50音索引用、 MADB metadata504 公式ヨミ由来) ===
_AUTHOR_YOMI: dict | None = None
_AUTHOR_CORR: dict | None = None


def _load_page_dedup() -> set:
    """page-dedup.yml の drop slug 集合(= 中身同一の二重出力ページ。 canonical 側だけ出力)。"""
    p = ROOT / "data" / "seeds" / "page-dedup.yml"
    if not p.exists():
        return set()
    doc = yaml.safe_load(open(p, encoding="utf-8")) or {}
    return {e["drop"] for e in doc.get("dedup", []) if e.get("drop")}


_PAGE_DEDUP_DROPS: set = _load_page_dedup()


def _load_company_drops() -> set:
    # ★会社/編集部著者の非漫画(編集部編纂のアンソロ/ガイド/ムック)= slug単位drop。 多ソース検証(WF)で確定分。
    p = ROOT / "data" / "seeds" / "company-nonmanga-drop.json"
    return set(json.loads(p.read_text(encoding="utf-8"))) if p.exists() else set()


_COMPANY_DROPS: set = _load_company_drops()


def _load_drop_series_keys() -> set:
    """非掲載 series_key 集合(non-manga-drop.yml)。 ★merge除外用: drop済series(外国版/
    フィルムコミック等)が find_related_series_ids で他ページに混入するのを防ぐ。
    drop は「単独ページ化を止める」だけだったため、同題merge経由で巻が漏れ込んでいた
    (= コナン映画フィルムコミックが同題コミカライズページに混入)。"""
    p = ROOT / "data" / "seeds" / "non-manga-drop.yml"
    if not p.exists():
        return set()
    doc = yaml.safe_load(open(p, encoding="utf-8")) or {}
    return {e["series_key"] for e in doc.get("non_manga", []) if e.get("series_key")}


_DROP_SERIES_KEYS: set = _load_drop_series_keys()


def _load_genre_additions() -> dict:
    """genre-additions.yml(野球/サッカー手動)+ genre-wiki.yml(Wikipediaカテゴリ突合)。
    どちらも信頼源の純粋追加 = series_key -> 追加ジャンルkey list。"""
    out: dict = {}
    for fn in ("genre-additions.yml", "genre-wiki.yml"):
        p = ROOT / "data" / "seeds" / fn
        if not p.exists():
            continue
        doc = yaml.safe_load(open(p, encoding="utf-8")) or {}
        for e in doc.get("additions", []):
            k = e.get("series_key")
            if k:
                out.setdefault(k, []).extend(e.get("add") or [])
    return out


_GENRE_ADDITIONS: dict = _load_genre_additions()


def _load_rakuten_labels() -> tuple[dict, dict]:
    """楽天あらすじ由来ラベル(Phase③、 slug単位の純粋追加。 [[genre_from_rakuten_story_plan]])。
    genre-rakuten.yml = provisional work(trusted空)へ振るジャンル。
    tag-rakuten.yml   = theme tag未保有 work へ足す要素タグ。
    どちらも較正(信頼度閾値)済の高精度ラベルのみ。 trusted/手動は不変。"""
    g: dict = {}; t: dict = {}
    pg = ROOT / "data" / "seeds" / "genre-rakuten.yml"
    if pg.exists():
        for e in (yaml.safe_load(open(pg, encoding="utf-8")) or {}).get("additions", []):
            if e.get("slug"):
                g[e["slug"]] = e.get("genres") or []
    pt = ROOT / "data" / "seeds" / "tag-rakuten.yml"
    if pt.exists():
        for e in (yaml.safe_load(open(pt, encoding="utf-8")) or {}).get("additions", []):
            if e.get("slug"):
                t[e["slug"]] = e.get("tags") or []
    return g, t


_RAKUTEN_GENRES, _RAKUTEN_TAGS = _load_rakuten_labels()


def _load_genre_append() -> dict:
    """genre-append.yml = 既存 genres を消さずに **足すだけ** の seed(slug単位)。

    ★他の3つのジャンルseed(genre-additions/genre-wiki, genre-rakuten, genre-enrich)は
      どれも排他分岐の中で `genres` に**代入**し、さらに genres_provisional / genres_rakuten の
      フラグまで書き換える = 「provisionalを保ったまま1ジャンルだけ足す」経路が無かった。
      その穴を埋めるのがこれ(2026-07-31 新設)。

    仕様:
      - ジャンル決定(trusted/rakuten/enrich/AI)が終わった **後** に union するだけ。
      - **フラグは一切変えない** = 出所と信頼度を詐称しない。
      - ファイル不在なら空dict = 挙動は完全に不変。
      - trusted 作を載せれば trusted にも足さる。載せない方針は **生成スクリプト側**で担保する
        (例 _genre-rakuten-branch-apply.py は genres_provisional / 空 のみを候補にする)。

    用途: 高精度だが単発のシグナル。 例 = 楽天 booksGenreId の主題枝
          001029002(TL)→romance P=100% / 001021002(BL)→romance P=90%。
    """
    out: dict = {}
    p = ROOT / "data" / "seeds" / "genre-append.yml"
    if p.exists():
        for e in (yaml.safe_load(open(p, encoding="utf-8")) or {}).get("additions", []):
            if e.get("slug"):
                out.setdefault(e["slug"], []).extend(e.get("add") or [])
    return out


_GENRE_APPEND: dict = _load_genre_append()


def _load_enrich_genres_tags():
    # ★enrich作り直し(vol1 caption基点・closed vocab)の genre/要素タグ。 slug単位。 trusted無時のAI上書き。
    gp = ROOT / "data" / "seeds" / "genre-enrich-2425.json"
    tp = ROOT / "data" / "seeds" / "tags-enrich-2425.json"
    g = json.loads(gp.read_text(encoding="utf-8")) if gp.exists() else {}
    t = json.loads(tp.read_text(encoding="utf-8")) if tp.exists() else {}
    return g, t


_GENRE_ENRICH, _TAGS_ENRICH = _load_enrich_genres_tags()


def _load_tags_hide():
    # ★表示から外す要素タグ(2026-10-28 ユーザ「隠す判定は本番でも隠したい。 ただ羅針盤の判定では使う」)。
    #   key = SRC slug(stem)。 値 = 頁の tags の name(英名か和名)。 書くのは scripts/_element-review.py apply だけ。
    #   ★ジャンル派生(_derive_genres)の**後**に外す = タグ由来のジャンルは変えない。 羅針盤の近さには残る
    #     (element-hidden.json の鍵 + _build-compass-hidden.py が「頁に出ていない AniList の票40以上」を拾う)。
    p = ROOT / "data" / "seeds" / "tags-hide.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


_TAGS_HIDE = _load_tags_hide()


def _hide_tags(page: dict, keys) -> bool:
    """頁の tags から tags-hide.json の語を外す(Demographic は外さない)。 → 外したか"""
    th = {n for k in keys for n in (_TAGS_HIDE.get(k) or [])}
    tags = page.get("tags") or []
    if not th or not tags:
        return False
    kept = [t for t in tags if not (isinstance(t, dict) and t.get("category") != "Demographic" and t.get("name") in th)]
    if len(kept) == len(tags):
        return False
    page["tags"] = kept
    return True


def _load_author_yomi() -> None:
    global _AUTHOR_YOMI
    if _AUTHOR_YOMI is not None:
        return
    p = ROOT / "data" / "seeds" / "author-yomi.yml"
    _AUTHOR_YOMI = (yaml.safe_load(open(p, encoding="utf-8")) or {}).get("yomi", {}) if p.exists() else {}
    # ★ひらがなで入っている よみ はカタカナにそろえる(2026-12-27 実測 209人・487か所が作者の頁にひらがなで出ていた)
    _AUTHOR_YOMI = {k: ("".join(chr(ord(c) + 96) if "ぁ" <= c <= "ゖ" else c for c in v) if isinstance(v, str) else v)
                    for k, v in _AUTHOR_YOMI.items()}


def _load_author_corr() -> None:
    """著者補正seed (生MADB役割タグ由来) を series_key -> {drop:set, add:list} で読む。
    drop=非著者role(編/解説/発売等)除去 / add=実在人物の取りこぼし著者(救済)。 種2不変overlay。"""
    global _AUTHOR_CORR
    if _AUTHOR_CORR is not None:
        return
    _AUTHOR_CORR = {}
    p = ROOT / "data" / "seeds" / "author-role-corrections.yml"
    if not p.exists():
        return
    doc = yaml.safe_load(open(p, encoding="utf-8")) or {}
    for e in doc.get("corrections", []):
        k = e.get("series_key")
        if not k:
            continue
        creds = e.get("credits") or []
        _AUTHOR_CORR[k] = {"drop": {cc["name"] for cc in creds if cc.get("name")},
                           "credits": creds,
                           "original": set(e.get("original") or []),
                           "add": list(e.get("add") or []),
                           # ★remove=誤クレジット人物の完全除去(creditsに出さない。うさ銀太郎/むつきらん型 2026-07-10)
                           "remove": set(e.get("remove") or [])}


def get_author_credits(series_key: str) -> list[dict]:
    """series_key の credits(副次クレジット name+role)。 表示用、 著者でない。"""
    _load_author_corr()
    corr = _AUTHOR_CORR.get(series_key)
    return list(corr["credits"]) if corr else []


def apply_author_corrections(authors: list[dict], series_key: str) -> list[dict]:
    """series_key の補正を適用(生MADB役割タグ由来):
      drop     = 非著者role(編/監修/訳/装丁/協力/企画...)を除去
      original = 原作系を role=original_author に(promoteが original_authors 欄へ振り分け)
      add      = 取りこぼし著者の救済追加(writer_artist)
    enrich_author で kana/romaji は後段付与。 種2不変。"""
    _load_author_corr()
    corr = _AUTHOR_CORR.get(series_key)
    if not corr:
        return authors
    drop, orig = corr["drop"] | corr.get("remove", set()), corr["original"]
    out = []
    for a in authors:
        nm = a.get("name")
        if nm in drop:
            continue
        if nm in orig and a.get("role") != "original_author":
            a = {**a, "role": "original_author"}
        out.append(a)
    have = {a.get("name") for a in out}
    for nm in corr["add"]:
        if nm not in have:
            # ★add×original 両指定=「取りこぼした原作者」の救済(FF Lost Stranger水瀬葉月 2026-07-10)。
            #   従来はwriter_artist固定で原作がauthors欄に混ざった。既存seedにadd∩original重複は0=無影響。
            out.append({"name": nm, "role": "original_author" if nm in orig else "writer_artist"})
            have.add(nm)
    # ★最終安全網: 原作化で authors(非original)が0になったら、 我々が原作化した分を著者へ戻す
    if out and not any(a.get("role") != "original_author" for a in out):
        out = [{**a, "role": "writer_artist"} if a.get("name") in orig else a for a in out]
    return out


_SLUG_OVR = None
def _slug_override(slug: str) -> str:
    """slug-overrides.yml (主版slug是正の恒久指示) を適用。 旧slug→無印 等。 再promoteでも保持。"""
    global _SLUG_OVR
    if _SLUG_OVR is None:
        _SLUG_OVR = {}
        p = ROOT / "data" / "seeds" / "slug-overrides.yml"
        if p.exists():
            doc = yaml.safe_load(open(p, encoding="utf-8")) or {}
            for old, v in (doc.get("overrides") or {}).items():
                if isinstance(v, dict) and v.get("slug"):
                    _SLUG_OVR[old] = v["slug"]
    return _SLUG_OVR.get(slug, slug)


# ★seed キーの共通引き(2026-12-06 仕様書試作で発覚 = docs/spec-page-field-origins.md 問題1〜3)。
#   頁には SRC slug(ファイル名)と公開 slug(slug-overrides 後)の2つの名前があり、seed ごとに
#   どちらで書くかがばらばらだった → 改名頁(2,029枚)で「書いたのに届かない」seed が出ていた
#   (volume-exclude 3件=除外した巻が本番に残存・author-overrides 9件・catch/synopsis 等)。
#   規則: SRC slug を先に引き、無ければ公開 slug。ただし公開 slug が**別の頁の SRC 名**と同じ時
#   (無印の付け替え 71件)は取り違えるので公開 slug では引かない。
#   SRC 優先 = 両方のキーが在る時の結果は従来と同一(純粋に「届かなかった分が届く」だけ)。
_SRC_STEMS: set = set()


def _seed_keys(slug) -> tuple:
    slug = str(slug or "")
    pub = _slug_override(slug)
    if pub == slug or pub in _SRC_STEMS:
        return (slug,)
    return (slug, pub)


def _sget(d, slug, default=None):
    """slug キーの seed(dict)から SRC→公開slug の順に引く。"""
    if not d:
        return default
    for k in _seed_keys(slug):
        if k in d:
            return d[k]
    return default


def _sin(coll, slug) -> bool:
    return bool(coll) and any(k in coll for k in _seed_keys(slug))


_SKEY_OVR = None
def _skey_override(slug: str, fallback):
    """skey-overrides.yml (どのdb-v2 seriesに繋ぐかの恒久是正・git追跡)。誤クラスタjoinの恒久fix。"""
    global _SKEY_OVR
    if _SKEY_OVR is None:
        _SKEY_OVR = {}
        p = ROOT / "data" / "seeds" / "skey-overrides.yml"
        if p.exists():
            doc = yaml.safe_load(open(p, encoding="utf-8")) or {}
            for s, v in (doc.get("overrides") or {}).items():
                if isinstance(v, dict) and v.get("skey"):
                    _SKEY_OVR[s] = v["skey"]
    return _SKEY_OVR.get(slug, fallback)


# ★著者の表示名・読みに典拠形の生没年が残る型(2026-10-20 月次1.2.21 実踏 25頁: 「ゆうしょう1985-」
#   「ヤハギトシヒコ1950-」)。 MADB/NDL の典拠は「名前, 1985-」「ヤハギ, トシヒコ, 1950-」の形で、
#   カンマを詰めると年が名前に付いたまま残る。 種2(mangaka)と author-yomi seed は不変のまま、
#   頁を書き出す直前に1か所で落とす(年はハイフン付きの4桁だけ=「296」等の数字ペンネームは触らない)。
_LIFE_DATES = re.compile(r"[\s,，、]*(\d{3,4}\??-(\d{3,4}\??)?|生没年不詳|生年不詳)$")


def _strip_author_life_dates(doc: dict) -> bool:
    changed = False
    for fld in ("authors", "original_authors"):
        for a in doc.get(fld) or []:
            if not isinstance(a, dict):
                continue
            for k in ("name", "kana"):
                v = a.get(k)
                if isinstance(v, str):
                    t = _LIFE_DATES.sub("", v).strip()
                    if t and t != v:
                        a[k] = t
                        changed = True
                        if k == "kana" and a.get("romaji"):
                            a["romaji"] = romanize_kana(t) or a["romaji"]
    return changed


def enrich_author(a: dict) -> dict:
    """著者dictに kana(504由来カタカナ)+ romaji(kana→ヘボン)を付与。 無ければ素のまま。"""
    _load_author_yomi()
    # ★AniList の控えから足した名前は末尾に空白が付いていることがある(「藤原嗚呼子 」)。 空白のままではよみの種を引けず、
    #   空白は後の段(_strip_author_life_dates)で落ちるので、「種によみが在るのに頁に無い」状態になっていた(2026-12-25 実測 44人・120か所)
    if isinstance(a.get("name"), str):
        a["name"] = a["name"].strip()
    kana = _AUTHOR_YOMI.get(a.get("name"))
    if kana:
        a["kana"] = kana
        rom = romanize_kana(kana)
        if rom:
            a["romaji"] = rom
    # ★NDL典拠の同名区別「あさひ (漫画家)」のかっこ落ち(=「あさひ漫画家」)を「あさひ（漫画家）」に戻す(2026-10-22 ユーザ裁定A)。
    #   職業名を削ると同名の別人(別の「あさひ」)の著者頁と合流するため、区別は残す。 読みは元の名前で引いた後に変える
    #   (author-yomi のキーが元の名前)。 著者頁のURLは読み(romaji)由来なので変わらない。
    nm = a.get("name") or ""
    m = _AUTHOR_QUALIFIER.match(nm)
    if m and nm not in _AUTHOR_QUALIFIER_REAL:
        a["name"] = f"{m.group(1)}（{m.group(2)}）"
    return a


_AUTHOR_QUALIFIER = re.compile(r"^(.+?)(漫画家|作家|イラストレーター|小説家|デザイナー|公認会計士)$")
_AUTHOR_QUALIFIER_REAL = {"ファンタスティック小説家"}  # 職業名で終わる本物のペンネーム(かっこを付けない)


def _get_major_publisher_prefix_legacy(con: sqlite3.Connection, series_id: int) -> str | None:
    """旧 (= cache 不使用) 実装、 比較 / 確認 用。"""
    from collections import Counter
    cur = con.cursor()
    rows = cur.execute(
        "SELECT v.isbn13, e.type, e.imprint "
        "FROM volumes v JOIN editions e ON e.id=v.edition_id "
        "WHERE e.series_id=? AND v.isbn13 IS NOT NULL", (series_id,)
    ).fetchall()
    counter: Counter = Counter()
    for r in rows:
        if r[1] not in KEEP_EDITION_TYPES:
            continue
        imp = r[2] or ""
        if any(pat in imp for pat in DROP_IMPRINT_PATTERNS):
            continue
        imp_l = imp.lower()
        if any(pat in _lower_for_drop(imp_l) for pat in DROP_IMPRINT_LOWER_PATTERNS):
            continue
        if "=" not in imp and any(pat in imp_l for pat in DROP_IMPRINT_LOWER_PATTERNS_NO_EQ):
            continue
        p = (r[0] or "").replace("-", "")
        if len(p) >= 6:
            counter[p[:6]] += 1
    if not counter:
        return None
    return counter.most_common(1)[0][0]


def get_publisher_prefixes(con: sqlite3.Connection, series_id: int) -> set:
    """cache から series の publisher prefixes set 取得。"""
    _build_publisher_cache(con)
    return _PUB_CACHE.get(series_id, set()) if _PUB_CACHE else set()


def _get_publisher_prefixes_legacy(con: sqlite3.Connection, series_id: int) -> set:
    """旧 (= cache 不使用) 実装。"""
    cur = con.cursor()
    prefixes: set = set()
    rows = cur.execute(
        "SELECT v.isbn13, e.type, e.imprint "
        "FROM volumes v JOIN editions e ON e.id=v.edition_id "
        "WHERE e.series_id=? AND v.isbn13 IS NOT NULL", (series_id,)
    ).fetchall()
    for r in rows:
        if r[1] not in KEEP_EDITION_TYPES:
            continue
        imp = r[2] or ""
        if any(pat in imp for pat in DROP_IMPRINT_PATTERNS):
            continue
        imp_l = imp.lower()
        if any(pat in _lower_for_drop(imp_l) for pat in DROP_IMPRINT_LOWER_PATTERNS):
            continue
        if "=" not in imp and any(pat in imp_l for pat in DROP_IMPRINT_LOWER_PATTERNS_NO_EQ):
            continue
        p = (r[0] or "").replace("-", "")
        if len(p) >= 6:
            prefixes.add(p[:6])
    return prefixes


_SID_AUTH_IDX: dict | None = None
_SID_VOLNUM_IDX: dict | None = None


def _build_author_vol_index(con: sqlite3.Connection) -> None:
    """homonym guard用: sid→正規化著者名集合 / sid→巻番号集合 を1回build。"""
    global _SID_AUTH_IDX, _SID_VOLNUM_IDX
    if _SID_AUTH_IDX is not None:
        return
    _SID_AUTH_IDX = {}
    for sid, name in con.execute(
        "SELECT sa.series_id, m.name FROM series_authors sa JOIN mangaka m ON m.id=sa.mangaka_id"
    ):
        _SID_AUTH_IDX.setdefault(sid, set()).add(re.sub(r"[\s　・･,，]", "", name or ""))
    _SID_VOLNUM_IDX = {}
    for sid, num in con.execute(
        "SELECT e.series_id, v.number FROM volumes v JOIN editions e ON e.id=v.edition_id WHERE v.number IS NOT NULL"
    ):
        _SID_VOLNUM_IDX.setdefault(sid, set()).add(num)


def _is_homonym(main_id: int, cand_id: int) -> bool:
    """別作homonym判定: 共通著者が無く かつ 巻番号が重複(=各々独立した完結作)なら True。
    ★FULL SWING型(同名別qid)は共通著者ありで False=merge維持。 原作/作画(相補巻)も重複無しで
    False=merge維持。 JIPANG(速水翼)≠ジパング(かわぐち)等(別著者+巻重複)のみ True=分離。"""
    au = _SID_AUTH_IDX or {}
    vn = _SID_VOLNUM_IDX or {}
    ma, ca = au.get(main_id, set()), au.get(cand_id, set())
    if not ma or not ca or (ma & ca):
        return False  # 著者不明 or 共通著者あり → homonym扱いしない(安全側=merge)
    mv, cv = vn.get(main_id, set()), vn.get(cand_id, set())
    if not mv or not cv:
        return False
    # ∩/min(=小さい方の何割が重複)。 JIPANG[1,2,3]⊂ジパング[1..46]=3/3=1.0=別作。
    # 巻数差で薄まるJaccardでなくmin基準(片方が完全に他方の巻番号域に被る=独立した別作)。
    overlap = len(mv & cv) / min(len(mv), len(cv))
    return overlap >= 0.5  # 別著者 かつ 小さい方の半数以上が巻番号重複 = 別作


_MERGE_EXC = None


def find_related_series_ids(con: sqlite3.Connection, main: dict) -> list[int]:
    """main series と 関連 series id を 返す。

    cluster 分裂で 同一作品の volumes が 別 series row に 散らばってる cases を 統合する。

    rules:
      - main 自身
      - 同 qid で title が case-insensitive 一致
      - 同 title (= 完全一致 + 末尾 punct strip 後) で qid IS NULL な orphan
      - title_kana + punct suffix 一致 (= ローマ字/カタカナ 表記揺れ)
      - **publisher group check**: main の publisher と 候補の publisher が 別 (= 6桁
        ISBN prefix で 別 系列) なら merge しない (= 銀河英雄伝説 道原版 徳間 vs
        藤崎竜版 集英社 の 誤統合 防止)
    """
    cur = con.cursor()
    ids = {main["id"]}
    main_title_lower = (main["title"] or "").lower()
    main_title_strip = _strip_trailing_punct(main["title"])
    main_kana = main.get("title_kana") or ""
    main_punct = _title_punct_suffix(main["title"])
    main_pubs = get_publisher_prefixes(con, main["id"])

    def pub_compatible(cand_id: int) -> bool:
        """候補の major publisher (= 最多 vol publisher prefix) が main の publishers
        set に 含まれる か 候補 不明なら merge OK。

        - 銀英伝 117723 (= 主 集英社 ヤング ジャンプ 33 vols、 副 徳間 アニメ 6 vols)
          → major=集英社 978408、 道原 main pubs={978419} → skip
        - ドラえもん 78712 (= 主 小学館 てんとう虫 36、 副 中公 35)
          → major=小学館 978409、 main pubs={978409} → merge OK
        """
        if not main_pubs:
            return True
        cand_major = get_major_publisher_prefix(con, cand_id)
        if not cand_major:
            return True
        return cand_major in main_pubs

    # 同 qid で title case-insensitive 一致
    if main.get("qid"):
        for r in cur.execute(
            "SELECT id, title FROM series WHERE qid=?", (main["qid"],)
        ).fetchall():
            if (r[1] or "").lower() == main_title_lower and pub_compatible(r[0]):
                ids.add(r[0])
    # 同 title (= 末尾 punct strip 後) で qid 無し orphan (= ★索引で O(1)、 全表scan回避)
    _build_title_strip_index(con)
    for sid in _TITLE_STRIP_INDEX.get(main_title_strip, []):
        if pub_compatible(sid):
            ids.add(sid)
    # title_kana + punct suffix 一致 (= romaji/katakana 表記揺れ cluster)
    # 安全策: 片方が ASCII (= ローマ字表記、 e.g. 'BAKUMAN。', 'Hunter×hunter') の cases のみ。
    # でないと 'テレビアニメ版 犬夜叉' と '犬夜叉' (= 両方 kana='イヌヤシャ') が
    # 誤 merge され、 別作品 が 統合されてしまう。
    # kana は normalize (= 空白/×/中黒 strip) で 'ハンター ハンター' と
    # 'ハンター × ハンター' を 同 'ハンターハンター' として 比較。
    main_title = main["title"] or ""
    main_is_ascii = _is_ascii_title(main_title)
    main_kana_norm = _normalize_kana(main_kana)
    if main_kana_norm:
        # cache から 同 normalized kana の series を 即取得 (= 旧 full table scan 回避)
        _build_kana_index(con)
        for sid, other_title, _other_kana in _KANA_INDEX.get(main_kana_norm, []):
            if sid == main["id"]:
                continue
            other_title = other_title or ""
            other_is_ascii = _is_ascii_title(other_title)
            if not (main_is_ascii or other_is_ascii):
                continue
            if _title_punct_suffix(other_title) == main_punct and pub_compatible(sid):
                ids.add(sid)
    # transitive expansion: 既に merge 済 ids の titles から 同 qid +
    # case-insensitive title match を 追加探索 (= e.g. HUNTER で kana=NULL な
    # 'HUNTER×HUNTER' cluster を 'Hunter×hunter' cluster 経由で 拾う)
    merged_titles_lower = set()
    if ids:
        ph = ",".join("?" for _ in ids)
        for r in cur.execute(
            f"SELECT title, qid FROM series WHERE id IN ({ph})", list(ids)
        ).fetchall():
            if r[0]:
                merged_titles_lower.add((r[0].lower(), r[1] or ""))
    for t_lower, q in merged_titles_lower:
        # 同 qid + title case-insensitive 一致 で merge (= 安全: ASCII variant 同士)
        if q:
            for r in cur.execute(
                "SELECT id, title FROM series WHERE qid=?", (q,)
            ).fetchall():
                if (r[1] or "").lower() == t_lower and pub_compatible(r[0]):
                    ids.add(r[0])
        # qid 無し orphan で title case-insensitive 一致 (= ★索引で O(1)、 LOWER()全表scan回避)
        for sid in _TITLE_LOWER_NULL_INDEX.get(t_lower, []):
            if pub_compatible(sid):
                ids.add(sid)
    # ★ merge.yml の merge_sids 強制統合 (= 個別判断、 既存 logic で 漏れる
    # 表記揺れ / 著者振り分け差異 等 を ユーザ明示で 統合)
    merge_sids_map = get_merge_sids(con)
    _forced: set = set()          # ★ユーザ明示mergeで足した sid(下のhomonym guardより優先させる)
    for sid in list(ids):
        if sid in merge_sids_map:
            ids.update(merge_sids_map[sid])
    _hand = get_hand_merge_sids(con)          # ★免除は手書きseedの群だけ(autoは対象外)
    for sid in list(ids):
        if sid in _hand:
            _forced |= set(_hand[sid])
    # ★ drop済(非掲載)series を merge cluster から除外。
    #   同題auto-mergeで フィルムコミック等(non-manga-drop登録済)が 実ページ(コミカライズ
    #   /本編)に巻として混入するのを防ぐ。 main自身はmain loopでdrop判定通過済なので必ず保持。
    if _DROP_SERIES_KEYS and len(ids) > 1:
        keep = {main["id"]}
        ph = ",".join("?" for _ in ids)
        for r in cur.execute(
            f"SELECT id, series_key FROM series WHERE id IN ({ph})", list(ids)
        ).fetchall():
            if r[1] not in _DROP_SERIES_KEYS:
                keep.add(r[0])
        ids = keep
    # ★homonym guard(実行時): main と「共通著者なし＋巻番号重複」の候補をclusterから除外。
    #   JIPANG(速水翼)≠ジパング(かわぐち)等の読み/題衝突mergeを構造的に阻止。
    #   FULL SWING型(同名別qid)=共通著者ありでmerge維持(regression無し)。原作/作画=相補巻でmerge維持。
    #   ★ただし series-merge.yml で**ユーザが明示的に足した sid** はガードの対象外
    #     (2026-09-01 デビルマンレディー実踏: 本編『永井豪』と文庫版『永井豪＆ダイナミックプロ』は
    #      著者行が別なので「共通著者なし＋巻番号重複」に当たり、明示mergeが機械ガードで打ち消されていた)。
    if len(ids) > 1:
        _build_author_vol_index(con)
        ids = {i for i in ids
               if i == main["id"] or i in _forced or not _is_homonym(main["id"], i)}
    # ★merge例外seed(2026-07-03 ドカベン発): 同qidスピンオフ(プロ野球編/スーパースターズ編)が
    #   本編clusterに吸われ番号衝突で不可視化する型を、明示ペアでblock(git追跡・対称)。
    global _MERGE_EXC
    if _MERGE_EXC is None:
        _MERGE_EXC = set()
        _mep = ROOT / "data" / "seeds" / "merge-exceptions.yml"
        if _mep.exists():
            for pair in (yaml.safe_load(_mep.read_text(encoding="utf-8")) or {}).get("blocks", []):
                if isinstance(pair, list) and len(pair) == 2:
                    _MERGE_EXC.add(frozenset(pair))
    if _MERGE_EXC and len(ids) > 1:
        ids = {i for i in ids if i == main["id"] or frozenset({main["id"], i}) not in _MERGE_EXC}
    return list(ids)


# ★著者名に紛れた「pub. 年」アーティファクトを除去(db-v2 mangaka 189件の汚染)。
#   例: 「Aipub. 2025」→「Ai」 / 「HIKARIpub. 2022」→「HIKARI」 / 「Sugar.Pub. 2021」→「Sugar」。
#   「pub. 19xx/20xx(.月)」は実著者名に現れない=機械的に安全に剥がせる。 種2不変・promote出力時のみ。
_AUTHOR_PUB_RE = re.compile(r'\s*[\(（]?\s*\.?\s*pub\.?\s*(?:19|20)\d\d(?:\.\d+)?\s*[\)）]?\s*$', re.I)

def _clean_author_name(n: str) -> str:
    return _AUTHOR_PUB_RE.sub('', str(n or '')).strip()


# ★著者override(楽天種突合+多ソース回収で確証ある分のみ。 slug単位で本番著者を是正。 種2不変overlay)
_AUTHOR_OVERRIDES = None
def _load_author_overrides() -> dict:
    global _AUTHOR_OVERRIDES
    if _AUTHOR_OVERRIDES is None:
        p = ROOT / "data" / "seeds" / "author-overrides.json"
        # ★_alias_expand(2026-12-06): 旧名キーで書かれた9件が改名後に届いていなかった(問題2)
        _AUTHOR_OVERRIDES = _alias_expand(json.loads(p.read_text(encoding="utf-8")) if p.exists() else {})
    return _AUTHOR_OVERRIDES


def _apply_author_override(o: dict) -> bool:
    """手で決めた作者(author-overrides.json・公開slug)を頁に入れる。 本流と予約頁の**両方**から呼ぶ。
    ★2026-12-27: 予約頁には効いていなかった(「予約頁は本流を通らない」穴の14件目)= 国会図書館の記録で
      原作と絵の人を分けても、予約から作った頁だけ全員「作・画」のまま残る形だった。"""
    _ov = _load_author_overrides().get(o.get("slug"))
    if not (_ov and _ov.get("authors")):
        return False
    _before = json.dumps([o.get("authors"), o.get("original_authors"), o.get("credits")], ensure_ascii=False, sort_keys=True, default=str)

    def _uniq(lst):
        seen, out = set(), []
        for a in lst:
            nk = re.sub(r"[\s　・.,]", "", str(a.get("name") or "")).lower()
            if nk not in seen:
                seen.add(nk)
                out.append(a)
        return out
    _auth = [a for a in _ov["authors"] if a.get("role") in ("artist", "writer_artist", "editor")]
    _orig = [{"name": a["name"], "role": "writer"} for a in _ov["authors"] if a.get("role") == "writer"]
    # 原作の人は authors に role=writer で書く決まり。 頁の yml と同じ original_authors で書いてあっても黙って捨てない(2026-12-27 PLUTO の手塚治虫が消えかけた)
    _orig += [{"name": a["name"], "role": "writer"} for a in _ov.get("original_authors") or [] if a.get("name")]
    if not _auth:   # 原作のみ等 = authors空回避(現role保持)
        _auth = [{"name": a["name"], "role": a.get("role", "writer_artist")} for a in _ov["authors"]]
        _orig = []
    # 予約頁は種の yml に書いたよみが在る = 同じ人なら引き継ぐ
    _yk = {a.get("name"): a["kana"] for k in ("authors", "original_authors") for a in o.get(k) or [] if a.get("kana")}
    o["authors"] = [enrich_author(a) for a in _uniq(_auth)]
    o["original_authors"] = [enrich_author(a) for a in _uniq(_orig)]
    for a in o["authors"] + o["original_authors"]:
        if not a.get("kana") and _yk.get(a["name"]):
            a["kana"] = _yk[a["name"]]
    if _ov.get("credits"):
        o["credits"] = [{"name": c["name"], "role": c.get("role", "編集")} for c in _ov["credits"] if c.get("name")]
    elif o.get("credits"):
        # ★手の表で原作の欄に入れた人・会社を、役の欄の「原作」に重ねて出さない(2026-12-27 総点検)
        _hv = {x["name"] for x in o["authors"] + o["original_authors"]}
        _cr = [c for c in o["credits"] if not (c.get("role") == "原作" and c.get("name") in _hv)]
        if _cr:
            o["credits"] = _cr
        else:
            o.pop("credits", None)
    return json.dumps([o.get("authors"), o.get("original_authors"), o.get("credits")], ensure_ascii=False, sort_keys=True, default=str) != _before


_EDITION_OVERRIDES = None


def _load_edition_overrides() -> dict:
    """教育系の年代版分離/補完を本番durability化 (= preview編集を seed 化、 promote が editions を置換)。"""
    global _EDITION_OVERRIDES
    if _EDITION_OVERRIDES is None:
        p = ROOT / "data" / "seeds" / "edition-overrides.json"
        _EDITION_OVERRIDES = _alias_expand(json.loads(p.read_text(encoding="utf-8")) if p.exists() else {})
    return _EDITION_OVERRIDES


_ISBN_FILL = None


def _alias_expand(d: dict) -> dict:
    """★公開slugをキーにする seed を **改名に追従**させる(2026-09-07 新設)。

    promote は `o["slug"] = _slug_override(src.slug)` = **改名後の公開slug**で seed を引く。
    そのため slug-overrides で頁を改名すると、旧slugをキーに書かれた seed が
    **無警告で効かなくなる**(エラーも警告も出ない = 静かに死ぬ)。
    2026-09-07 実害: 2026-09-05 の改名で isbn-fill.json の4頁が外れ、
    紅い牙 ブルー・ソネット v1,2,3,13 / サンダー大王 v2,3 / 純愛とセックス v2 /
    ハーレム革命 v2,3 の **ISBN 9本が本番から消えた**(ISBN消失監査で発覚)。
    掃引すると edition-overrides 52頁・status-corrections 32頁も同じ状態だった。

    対策 = 読み込み時に **旧キーを改名後のキーでも引けるように複製**する。
    seed 側の書き換えは不要(来歴が消えない)。 新キーが既に在れば新キーを優先(上書きしない)。
    """
    if not d:
        return d
    out = dict(d)
    for k, v in d.items():
        nk = _slug_override(k)
        if nk != k and nk not in out:
            out[nk] = v
    return out


def _load_isbn_fill() -> dict:
    """★ガラスの仮面型ISBN補充 seed (2026-07-18)。旧刊初版書誌のISBN欠け巻に、
    Wiki×楽天等2ソース確証済みの現行刷ISBNを純粋補充する。
    形式: {slug: [{edition, number, isbn13, release_date?}, ...]}
    ★空欄のみ埋める(既存isbn13は不可侵)。release_dateはseedが持つ時だけ確定日で置換。"""
    global _ISBN_FILL
    if _ISBN_FILL is None:
        p = ROOT / "data" / "seeds" / "isbn-fill.json"
        _ISBN_FILL = _alias_expand(json.loads(p.read_text(encoding="utf-8")) if p.exists() else {})
    return _ISBN_FILL


def _load_status_corrections() -> dict:
    """★Wiki検証済みの完結漏れ是正(2026-07-09)。slug→{status,year_ended,wiki_url}。種3不変を汚さず可逆。"""
    p = ROOT / "data" / "seeds" / "status-corrections.yml"
    if p.exists():
        return _alias_expand((yaml.safe_load(p.read_text(encoding="utf-8")) or {}).get("corrections", {}))
    return {}


_STATUS_CORR = _load_status_corrections()


_ANILIST_STATUS = None


def _load_anilist_status() -> dict:
    """★AniList連載状態map (2026-08-18 連載中再検査)。{anilist_id(str): [status, endYear]}。
    dump(v3)から `scripts/_gen-anilist-status-map.py` で再生成可能なため .cache 置き(=永続化しない原則)。
    無ければ空= AniList層skip(降格はBookLive/機械判定のみで動く)。"""
    global _ANILIST_STATUS
    if _ANILIST_STATUS is None:
        p = ROOT / ".cache" / "anilist-status-map.json"
        _ANILIST_STATUS = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    return _ANILIST_STATUS


_BOOKLIVE_COMPLETED = None


def _load_booklive_completed() -> dict:
    """★BookLive最終巻照会の完結証拠 seed (2026-08-18、`scripts/_harvest-booklive-status.py` が収穫)。
    タグ=完結(tag_kanketsu) / あらすじ強文言(desc_strong=「堂々の完結編」「全N巻」等) のみ採用。
    弱文言(desc_weak)・部分完結(desc_part)は自動適用しない(保留=人が裁く)。
    形式: {slug: evidence文字列}。外部照会が高価なのでgit追跡seed(synopsis-jaと同格)。"""
    global _BOOKLIVE_COMPLETED
    if _BOOKLIVE_COMPLETED is None:
        _BOOKLIVE_COMPLETED = {}
        p = ROOT / "data" / "seeds" / "status-booklive.jsonl"
        if p.exists():
            for _line in p.read_text(encoding="utf-8").splitlines():
                try:
                    _r = json.loads(_line)
                except Exception:
                    continue
                if _r.get("verdict") in ("tag_kanketsu", "desc_strong"):
                    _BOOKLIVE_COMPLETED[_r["slug"]] = _r.get("evidence") or _r["verdict"]
    return _BOOKLIVE_COMPLETED


def _latest_first_print(yml: dict) -> str:
    """頁ymlから「最新巻番号の初版日」を取る(= status機械判定の軸。新装/復刻は各巻minで無害化)。"""
    eds = yml.get("editions") or []
    std = [e for e in eds if e.get("type") == "standard"] or eds
    per: dict = {}
    for e in std:
        for v in e.get("volumes") or []:
            n, d = v.get("number"), str(v.get("release_date") or "")
            if not n or not d:
                continue
            if n not in per or d < per[n]:
                per[n] = d
    return max(per.values()) if per else ""


_VOLNUM_OV = None


def _apply_volnum_override(o: dict) -> int:
    """★巻番号 override(data/seeds/volnum-override.yml = isbn13→正番号)を promote の中で当てる(2026-12-07)。
    叢書の通し番号が巻番号に入った単独本(名香智子 PFコミックス 7巻→1 等)を 1 にする seed。
    旧=月次 intake の後工程(_apply-volnum-override.py)だけが当てていた = 「反映して」等の promote で
    頁を作り直すたびに元の番号へ戻っていた(12/6 巻抜け調査で 46頁が戻っていたのを発見)。
    規則は後工程と同じ: ★同じ版に正番号の巻が既に在れば当てない(恨ミシュラン 1・1・3 型の二重化防止)。"""
    global _VOLNUM_OV
    if _VOLNUM_OV is None:
        p = ROOT / "data" / "seeds" / "volnum-override.yml"
        raw = ((_yload(p.open(encoding="utf-8")) or {}).get("overrides") or {}) if p.exists() else {}
        _VOLNUM_OV = {_norm_isbn(str(k)): int(v) for k, v in raw.items() if _norm_isbn(str(k))}
    n = 0
    for e in (o.get("editions") or []):
        vs = e.get("volumes") or []
        ch = False
        for v in vs:
            want = _VOLNUM_OV.get(_norm_isbn(str(v.get("isbn13") or "")))
            if want is None or v.get("number") == want:
                continue
            if any(w is not v and w.get("number") == want for w in vs):
                continue
            v["number"] = want
            ch = True
            n += 1
        if ch:
            vs.sort(key=lambda v: (v.get("number") is None, v.get("number") or 0))
    return n


_LABEL_FIX = None


def _label_fix_map() -> dict:
    """版(タブ)の1冊目の ISBN → その版のレーベル名(空 = 出さない)。 data/seeds/edition-label-fix.tsv(2026-12-28)。"""
    global _LABEL_FIX
    if _LABEL_FIX is None:
        _LABEL_FIX = {}
        p = ROOT / "data" / "seeds" / "edition-label-fix.tsv"
        if p.exists():
            with p.open(encoding="utf-8", newline="") as f:
                for r in csv.DictReader(f, delimiter="\t"):
                    if r.get("isbn13"):
                        _LABEL_FIX[_norm_isbn(r["isbn13"])] = (r.get("label") or "").strip() or None
    return _LABEL_FIX


def _apply_label_fix(o: dict) -> bool:
    """★レーベル名だけを直す口(2026-12-28)。 出版社の欄は「出版社 / レーベル」と出るが、別の版のレーベル・雑誌の名前・
    巻の番号などが入っている版が約1,400あった。 edition-overrides で直すと巻の並びごと固定され新刊が入らなくなる
    (月次 #35 の型)ので、レーベルだけの表にする。 鍵は版の1冊目の ISBN = 中身が別の本に入れ替われば何もしない。"""
    m, hit = _label_fix_map(), False
    for e in (o.get("editions") or []):
        i = next((_norm_isbn(v["isbn13"]) for v in (e.get("volumes") or []) if v.get("isbn13")), None)
        if i in m and (e.get("imprint") or None) != m[i]:
            e["imprint"] = m[i]
            hit = True
    return hit


def _final_fill_page(o: dict, _st: dict | None = None) -> bool:
    """★頁の最終充填(2026-12-06 仕様書§5): 著者ヨミ + 巻ごとの書影/巻説明/Kindle/発売日の正規化・精密化。
    本流と予約頁の合流経路の**両方**から呼ぶ(予約頁は本流を通らない=片方だけ直す穴の12件目を作らない)。
    中身は本流にインラインで在ったものをそのまま移した。 変化があれば True。"""
    if _st is None:
        _st = {}
    _before = json.dumps(o, ensure_ascii=False, sort_keys=True, default=str)
    _apply_volnum_override(o)  # ★巻番号 override(叢書番号の単独本→1。2026-12-07 promote へ結線)
    _apply_label_fix(o)  # ★レーベル名の直し(2026-12-28)= 本流・予約頁とも最後はここを通る
    # ★著者ヨミ最終pass(2026-07-04 join漏れ659名/974頁の根治): どの経路で入った著者でも
    #   kana欠け×seed有りなら充填(冪等)。個別経路のenrich漏れを構造的にカバー
    for _ak in ("authors", "original_authors"):
        for _a in (o.get(_ak) or []):
            if not _a.get("kana"):
                enrich_author(_a)
            if _a.get("kana"):   # ★国会図書館の「亀, 漫画家」の肩書きが よみ に付く型(カメマンガカ)を落とす(2026-12-27)
                _a["kana"] = _kana_rules.strip_author_title(_a.get("name"), _a["kana"])
    # ★題のよみの助詞は「ワ・オ」(2026-12-27 ユーザ裁定)。言い切れる所だけ直す= _kana_rules
    if o.get("title_kana"):
        o["title_kana"] = _kana_rules.fix_particles(o.get("title"), o["title_kana"])
    # ★書影 最終充填 (= 全edition操作後=edition-canonical/override/exclude/version の後。
    #   clean_vol充填が canonical再構築で消える件を確実に埋める。 旧 _apply-covers-stage 廃止)。
    # ★発売日 精密化も同じ最終passで(2026-07-18): 現在値が空 or 新値のprefix(年月→年月日)の時だけ。
    for _ce in (o.get("editions") or []):
        for _vs in [_ce.get("volumes") or []] + [_vv.get("volumes") or [] for _vv in (_ce.get("versions") or [])]:
            for _v in _vs:
                if not _v.get("cover_url"):
                    _cu = _cover_for(_v.get("isbn13"))
                    if _cu:
                        _v["cover_url"] = _cu
                _cov_ovr = get_cover_override()
                if _v.get("isbn13") and _norm_isbn(_v["isbn13"]) not in _cov_ovr:   # ★固定された古い絵に負けない(2026-12-27)
                    _fc = _fresher_cover(_v["isbn13"], _v.get("cover_url"))
                    if _fc != _v.get("cover_url"):
                        _v["cover_url"] = _fc
                        _st["cover_fresher"] = _st.get("cover_fresher", 0) + 1
                if _v.get("isbn13") and _norm_isbn(_v["isbn13"]) in _COVER_PAPER:
                    _v["paper_listed"] = True
                # ★版違い(特装版/限定版)の書影にも cover-override を通す(2026-12-25)。
                #   特装版の書影は special-edition-fix 系 seed の組み立て URL がそのまま出ており、画像が消えた13冊
                #   (ぱにぽに11・12巻 等)を直す口が無かった。規則は巻と同じ=キーが在れば勝つ・空文字は「書影なし確定」。
                for _va in (_v.get("variants") or []):
                    if not (isinstance(_va, dict) and _va.get("isbn13")):
                        continue
                    if _norm_isbn(_va["isbn13"]) in _cov_ovr:
                        _va["cover_url"] = _norm_cover_ex(_cov_ovr[_norm_isbn(_va["isbn13"])]) or None
                    elif _va.get("cover_url"):
                        _va["cover_url"] = _fresher_cover(_va["isbn13"], _va["cover_url"])
                    else:   # ★空の時は種から(2026-12-27 = 種には在るのに出ていない版違いが729冊)。電子の絵(別の本)と文字だけの .gif は使わない
                        _cu = _cover_for(_va["isbn13"])
                        if _cu and "/rakutenkobo-ebooks/" not in _cu and ".gif" not in _cu:
                            _va["cover_url"] = _cu
                # ★巻説明も同じ最終passで充填(canonical再構築でclean_vol充填が消えるため。書影と同型)
                if not _v.get("description"):
                    _dd = _desc_for(_v.get("isbn13"))
                    if _dd:
                        _v["description"] = _dd
                if not _v.get("kindle_asin"):
                    # ★特装版が主の位置に居た時に集めた分は、番号が特装版のまま(2026-12-28 とある科学の超電磁砲21)= 引き継ぐ
                    _ka = _kindle_for(_v.get("isbn13")) or next(filter(None, (
                        _kindle_for(_va.get("isbn13")) for _va in (_v.get("variants") or []) if isinstance(_va, dict))), None)
                    if _ka:
                        _v["kindle_asin"] = _ka
                # ★2026-11-26: 最終passの充填は clean_vol の _norm_date を通らない(ガラスの城2巻=「１９９１」が
                #   ここから入り、ビルド検証で頁ごとskip→週次pruneで本番から消えた)。充填値も既存値も正規化する。
                if _v.get("release_date"):
                    _v["release_date"] = _norm_date(_v["release_date"])
                _nd = _norm_date(_date_fill_for(_v.get("isbn13")))
                if _nd:
                    _cur = str(_v.get("release_date") or "")
                    if not _cur or (_nd.startswith(_cur) and len(_nd) > len(_cur)):
                        _v["release_date"] = _nd
                        _st["date_filled"] = _st.get("date_filled", 0) + 1
                    elif _cur != _nd:
                        _st["date_conflict_skip"] = _st.get("date_conflict_skip", 0) + 1
                else:
                    # ★NDL補完(release-date-supplement)を最終passでも通す(2026-11-25 NDL全件データ #7):
                    #   本流の _eff_date を通らない頁(源頁・種4経由など)で日付なしの巻が残っていた(122中102)。
                    #   規則は上と同じ「純粋な精密化だけ」= 空 or 年だけ → その年で始まる年月。 食い違いは書かない。
                    _sd = get_release_date_supplement().get(_norm_isbn(_v.get("isbn13") or ""))
                    if _sd:
                        _cur = str(_v.get("release_date") or "")
                        if not _cur or (len(_cur) == 4 and str(_sd).startswith(_cur) and len(str(_sd)) > 4):
                            _v["release_date"] = _sd
                            _st["date_supp_final"] = _st.get("date_supp_final", 0) + 1
    return json.dumps(o, ensure_ascii=False, sort_keys=True, default=str) != _before


def _final_years_status_publisher(o: dict, slug: str, recalc_years: bool):
    """★年・連載状態・出版社の最終pass(2026-12-06 新設 = docs/spec-page-field-origins.md 問題3〜5・10)。

    以前は volume-exclude 後 / canonical 後 / 完結やり直し / 外部権威層 の4か所で別々に再計算していて、
    ①除外後の year_ended が「全版の最大年」(本計算は通常版の最大巻の初版年)で文庫の再刊年に化ける
    ②edition-overrides の publisher を canonical の再計算が踏む ③override/付加版で差し替えた版の社が
    publishers[] に入らない、が起きていた。版を組み直す全工程の後にここで1回だけ決める。

    順番(後が勝つ):
      1. 年(volume-exclude / canonical で版が組み直された頁だけ): started=全巻min /
         ended=通常版(無ければ全版)の巻ごと初版日で最大巻番号の年。
         edition-overrides の年明示・status-corrections 頁は触らない(終了年が空でも ongoing でなければ埋める)。
      2. 完結→連載中の戻し(最新巻の初版が12か月内、または24か月内で AniList RELEASING)/ 連載中→完結の降格
         (AniList FINISHED > BookLive > 24か月新刊なし[AniList RELEASING でも] > 12〜24か月で AniList RELEASING でない)。
         status-corrections 頁は触らない。★種3 の status は使わない(2026-12-12 ユーザ裁定①A)。
         降格時の year_ended は edition-overrides の明示 > 最新巻初版の年 > AniList endYear > year_started。
      3. ongoing なら year_ended = null(どの経路で入った値でも)。
      4. publishers = 最終の版の社キー(代表=最多巻)。edition-overrides の publisher 明示が最後に勝つ。
    戻り値 = (戻したか, 降格の種類 or None)
    """
    eov = (_load_edition_overrides().get(_slug_override(slug))
           or _load_edition_overrides().get(slug) or {})
    sc = _STATUS_CORR.get(slug) or _STATUS_CORR.get(o.get("slug") or "")
    eds = o.get("editions") or []
    if recalc_years:
        ys = [int(_first_pub(v)[:4]) for e in eds
              for vs in [e.get("volumes") or []] + [x.get("volumes") or [] for x in (e.get("versions") or [])]
              for v in vs if v.get("release_date") and str(v["release_date"])[:4].isdigit()]
        if ys and eov.get("year_started") is None:
            o["year_started"] = min(ys)
    _ry = _EDITION_RUNS_YEAR.get(slug)
    if _ry and eov.get("year_started") is None and _ry < (o.get("year_started") or 9999):
        o["year_started"] = _ry
    if recalc_years:
        # ★終了年が空でも、連載中でなければ計算する(2026-12-06 81番地の犬: 完結なのに終了年が空のまま残った)。
        #   ongoing はこの後の 3. で null に戻るので、ここで埋めても害はない。
        if (o.get("year_ended") is not None or o.get("status") != "ongoing") and not sc and eov.get("year_ended") is None:
            stds = [e for e in eds if e.get("type") == "standard"
                    and any(v.get("number") and v.get("release_date") for v in (e.get("volumes") or []))] or eds
            pvm: dict = {}
            for e in stds:
                for v in (e.get("volumes") or []):
                    n, d = v.get("number"), _first_pub(v)
                    if n and d and (n not in pvm or str(d) < str(pvm[n])):
                        pvm[n] = str(d)
            if pvm and pvm[max(pvm)][:4].isdigit():
                o["year_ended"] = int(pvm[max(pvm)][:4])
    reopen, demote = False, None
    if not sc:
        # ★2026-12-12 ユーザ裁定①A(仕様書 6.1): 種3 を見ない統一規則。
        #   完結是正 > AniList/BookLive 完結 > 新刊12か月内=連載中 > 12〜24か月前は AniList 連載中なら連載中 > それ以外は完結。
        #   ★24か月超は AniList 連載中でも守らない(8/18 の保護をやめた: 最新巻2018年の作品にも RELEASING が付く=古い作品では当てにならない)。
        #   以前は「完結」の頁を見直さなかったため、種3=完結だと AniList 連載中が効かなかった(12〜24か月で171頁)。
        lf = _latest_first_print(o)
        _today = datetime.date.today()
        recent12 = bool(lf) and lf[:10] >= (_today - datetime.timedelta(days=365)).isoformat()[: len(lf[:10])]
        recent24 = bool(lf) and lf[:10] >= (_today - datetime.timedelta(days=730)).isoformat()[: len(lf[:10])]
        ast = _load_anilist_status().get(str(o.get("anilist_id") or ""))
        blev = _load_booklive_completed().get(slug) or _load_booklive_completed().get(o.get("slug") or "")
        _releasing = bool(ast) and ast[0] == "RELEASING"
        if o.get("status") == "completed":
            if recent12 or (recent24 and _releasing and not blev):
                o["status"] = "ongoing"
                reopen = True
        if o.get("status") == "ongoing":
            why = None
            if ast and ast[0] in ("FINISHED", "CANCELLED"):
                why = ("anilist", ast[1])
            elif blev:
                why = ("booklive", None)
            elif not recent24:
                why = ("stale24", None)
            elif not recent12 and not _releasing:
                why = ("stale12", None)
            if why:
                o["status"] = "completed"
                lfy = int(lf[:4]) if lf[:4].isdigit() else None
                if eov.get("year_ended") is not None:
                    o["year_ended"] = eov["year_ended"]
                else:
                    o["year_ended"] = lfy or why[1] or o.get("year_started")
                demote = why[0]
                if reopen:          # 12か月内に新刊があるのに証拠で完結 = 証拠が勝つ(従来どおり)
                    reopen = False
    if o.get("status") == "ongoing":
        o["year_ended"] = None
    _seller_to_publisher(o)         # ★種に書かれた「売る会社」の名前 → 出した会社(2026-12-25)
    # ★代表 = 頁に出ている全部の版で最多巻の社(付加版・全集タブも数える= 文書どおりの規則)。
    #   ★同数の時は今の代表を残す(版の並び順で入れ替わらない)。同数で今の代表が外れた時は頁で先に並ぶ版の社。
    from collections import Counter as _C3
    pv = _C3()
    for e in eds:
        k = pub_key_of(e.get("publisher"))
        if k:
            pv[k] += len(e.get("volumes") or [])
    if pv:
        o["publishers"] = sorted(pv)
        top = max(pv.values())
        tied = {k for k, n in pv.items() if n == top}
        if o.get("publisher") not in tied:
            o["publisher"] = next(k for k in pv if k in tied)   # 同数なら頁で先に並ぶ版の社
    if eov.get("publisher"):
        o["publisher"] = eov["publisher"]
        o["publishers"] = eov.get("publishers") or [eov["publisher"]]
    return reopen, demote


def _load_magazine_corrections() -> dict:
    """★掲載誌の per-case 是正(2026-08-07 夢幻の如く=スーパージャンプをヤングジャンプと誤記)。
    magazine は種3のAI fill由来で根拠のない推定が混じるが、種3は純粋追加onlyで直せない。
    slug→{magazine,...}。種3不変を汚さず可逆。値は data/magazines.yml のキー。"""
    p = ROOT / "data" / "seeds" / "magazine-corrections.yml"
    if p.exists():
        # ★_alias_expand(2026-12-06): 改名すると旧名キーが静かに死ぬ穴を塞ぐ(edition-overrides と同じ扱い)
        return _alias_expand((yaml.safe_load(p.read_text(encoding="utf-8")) or {}).get("corrections", {}))
    return {}


_MAG_CORR = _load_magazine_corrections()

# ★連載誌の強い根拠(2026-12-12 ユーザ裁定②A・仕様書 6.2): 種3 の magazine は、根拠台帳
#   (data/seeds/magazine-evidence/ = scripts/_magazine-ledger.py の正本)の**強い根拠**に同じ誌が在る時だけ使う。
#   強い根拠 = MADB 初出欄 / MADB 目次 / Wikipedia(作品記事・掲載作品一覧)/ 人の裁定。楽天説明文は弱い根拠なので数えない
#   (台帳の「根拠なし・楽天だけ一致」と同じ線引き)。根拠のある頁で種3の誌名の当たりは約5割だった(1,194 対 1,003)。
#   根拠が後から見つかれば(台帳の sweep)次の promote で自動的に出る。キー = 台帳の slug(=公開slug)。
#   ★2026-12-13: Wikipedia 作者記事の作品一覧(wiki-author)を追加。強い根拠のある 5,607頁で初出誌の一致 94.6%
#   (読み方は _magazine-ledger.py author_article_hits。種3と作者記事の2つが同じ誌を言う時に種3を使う=64頁で戻る)。
#   ★同日: Wikipedia 雑誌の記事の連載作品(wiki-magazine・全誌)も追加。MADB/作品記事のある 7,328頁で一致 94.3%。
_MAG_STRONG_SOURCES = ("madb-shoshutsu", "madb-mokuji", "wiki-article", "wiki-list", "manual", "wiki-author", "wiki-magazine")


def _load_magazine_strong_evidence() -> dict:
    out: dict = {}
    d = ROOT / "data" / "seeds" / "magazine-evidence"
    # ★2026-12-13: 台帳の hits は記録した日の別名表で引いた値のまま(「?YOU」= 当時マスタに無かった)。
    #   一覧表(_magazine-ledger.py build)は clean_hits で今の別名表に引き直していたが、promote は古い「?」のまま読んでいた
    #   = 後から誌や別名を足しても頁に効かなかった(とんがり帽子のアトリエ=月刊モーニングtwo 等)。同じ関数で引き直す。
    _clean = None
    _path0 = list(sys.path)   # 台帳の道具は読み込み時に scripts/magazine-verify を sys.path へ足す = 後の import を横取りさせない
    try:
        import importlib.util as _ilu
        _sp = _ilu.spec_from_file_location("_magledger_for_promote", ROOT / "scripts" / "_magazine-ledger.py")
        _mlm = _ilu.module_from_spec(_sp)
        _sp.loader.exec_module(_mlm)
        _clean = _mlm.clean_hits
    except Exception as _e:
        print(f"  ! 連載誌の根拠台帳: 別名表を読めない({_e})= 記録どおりの値で読む", file=sys.stderr)
    finally:
        sys.path[:] = _path0
    for src in _MAG_STRONG_SOURCES:
        p = d / f"{src}.jsonl"
        if not p.exists():
            continue
        with p.open(encoding="utf-8") as f:
            for line in f:
                try:
                    r = json.loads(line)
                except Exception:
                    continue
                if not r.get("slug"):
                    continue
                _hs = r.get("hits") or []
                if _clean and any(str(h.get("mag") or "").startswith("?") for h in _hs):
                    try:
                        _hs = _clean([dict(h) for h in _hs if h.get("mag")])
                    except Exception:
                        pass
                for h in _hs:
                    m = h.get("mag")
                    if m and not str(m).startswith("?"):
                        out.setdefault(r["slug"], set()).add(m)
    return _alias_expand(out)


_MAG_STRONG = _load_magazine_strong_evidence()


def get_authors(con: sqlite3.Connection, series_id: int) -> list[dict]:
    cur = con.cursor()
    cur.row_factory = sqlite3.Row
    rows = cur.execute(
        """
        SELECT m.name, sa.role
        FROM series_authors sa
        JOIN mangaka m ON m.id = sa.mangaka_id
        WHERE sa.series_id = ?
        """,
        (series_id,),
    ).fetchall()
    return [{"name": _clean_author_name(r["name"]), "role": r["role"]} for r in rows]


def edition_passes_filter(ed_row: dict) -> bool:
    """edition の type / imprint で 本編判定。 step B filter。"""
    if ed_row["type"] not in KEEP_EDITION_TYPES:
        return False
    imp = ed_row["imprint"] or ""
    for pat in DROP_IMPRINT_PATTERNS:
        if pat in imp:
            return False
    imp_l = imp.lower()
    for pat in DROP_IMPRINT_LOWER_PATTERNS:
        if pat in _lower_for_drop(imp_l):
            return False
    # 'complete works' 等 「=」 並列表記 除く 英訳 全集 系
    if _drop_by_no_eq(imp):
        return False
    return True


# AniList genre → master key 対応(種a/種3 カテゴリ統合。 Hentai は除外=成年フラグで処理)
ANILIST_GENRE_TO_MASTER = {
    "Romance": "romance", "Comedy": "comedy", "Drama": "drama", "Action": "action",
    "Fantasy": "fantasy", "Slice of Life": "slice-of-life", "Adventure": "adventure",
    "Sci-Fi": "sci-fi", "Mystery": "mystery", "Horror": "horror", "Sports": "sports",
    "Mecha": "mecha", "Music": "music", "Thriller": "suspense",
    "Supernatural": "supernatural", "Ecchi": "ecchi", "Psychological": "mind-game",
    "Mahou Shoujo": "mahou-shoujo",
}


def _sanitize_volnum(number, release_date, volume_label):
    """誤 parse された巻番号を 0 (= 号扱い) に降格:
      - 季刊/年刊 issue の『年』 (= 「2022 春」→ number 2022)
      - ★タイトルの漢数字混入 (= 「千」→1000 / 「人間噂八百」→800 / 「一騎当千」→1000)
    ★実漫画の最大巻数は ちび本当にあった笑える話 236 が最大級、 [237,1899] に正規番号は
    存在しない (= 609/800/999/1000 は全て誤値) ため number≥400 を無条件で誤値判定
    (= ちびの成長余地も確保しつつ外れ値を捕捉)。 release日null/ズレでも確実に捕捉。
    → 既存 number=0 ロジックが、 混在 series は正規巻のみ残し、 号番号は連番化する。"""
    if number and number >= 400:
        return 0
    return number


_EDITION_TYPE_JP = {
    "standard": "通常版", "wideban": "ワイド版", "bunkobon": "文庫版",
    "kanzenban": "完全版", "shinsoban": "新装版", "aizoban": "愛蔵版", "deluxe": "デラックス版",
}
# ★版ブランドの title 内マーカー(優先抽出。 imprint より作品横断ブランドを優先)。
_EDITION_TITLE_MARKERS = [
    "CLAMP PREMIUM COLLECTION", "CLAMP CLASSIC COLLECTION",
    "完全版", "新装版", "愛蔵版", "復刻版", "オールカラー", "カラー版",
]


def _sep_edition_label(src_title: str, imprint: str | None, etype: str, volumes: list[dict]) -> str:
    """separate_editions 版の人間可読ラベル。 = 版名 +（年範囲）。
    版名 = ①title内ブランドマーカー(CLAMP PREMIUM等) ②imprint ③type日本語名 の順。
    同 imprint 別年(KCデラックス 1994/2002/2022)も 年で 区別できる。"""
    name = None
    for m in _EDITION_TITLE_MARKERS:
        if m in (src_title or ""):
            name = m
            break
    if not name:
        name = (imprint or "").strip() or _EDITION_TYPE_JP.get(etype, etype) or "通常版"
    yrs = sorted((v.get("release_date") or "")[:4] for v in volumes if v.get("release_date"))
    if yrs:
        y0, y1 = yrs[0], yrs[-1]
        name += f"（{y0}）" if y0 == y1 else f"（{y0}–{y1}）"
    return name


# ★版の割り当て表(2026-12-28・scripts/_edition_runs.py が作る)。同じ種類の版を1つのタブに畳む時、番号の取り合いに負けた本が
#   記録も残さず消え、元の版が丸ごと出ない頁・2つの版が混ざる頁ができていた(根本の原因)。表が在れば、そこに書かれた本を
#   「別のタブ(tab)」「出さない(hide・理由つき)」「別の行に分かれた記録から足す(add)」に分けてから畳む。
#   表が無い時は従来と同じ。環境変数 MANGAL_EDITION_RUNS で別の表を試せる(試しに作る時だけ使う)。
_EDITION_RUNS = None
_EDITION_RUNS_YEAR = {}                       # 頁 → 始まりの年(出さない古い本 = 特装版だけの初版などが、漫画の始まりの時)
_EDITION_RUNS_PUB = {}                        # (頁, 種別, 組) → 会社の名前(ISBN の無い版は、ISBN から会社を引けない)
_EDITION_RUNS_STAT = {"tab": 0, "hide": 0, "add": 0}


def _edition_runs(stem) -> dict:
    """頁(源頁のファイル名)→ {元の記録の番号: (扱い, 種別, 組, タブ名か理由)}"""
    global _EDITION_RUNS
    if _EDITION_RUNS is None:
        _EDITION_RUNS = {}
        _p = Path(os.environ.get("MANGAL_EDITION_RUNS") or (ROOT / "data" / "seeds" / "edition-runs.tsv"))
        if _p.exists():
            with open(_p, encoding="utf-8") as _f:
                next(_f, None)
                for _ln in _f:
                    _c = _ln.rstrip("\n").split("\t")
                    if len(_c) >= 6 and _c[3] == "year":
                        _EDITION_RUNS_YEAR[_c[1]] = int(_c[5])
                    elif len(_c) >= 6 and _c[3] == "pub":
                        _EDITION_RUNS_PUB[(_c[1], _c[2], _c[4])] = _c[5]
                    elif len(_c) >= 6:
                        _EDITION_RUNS.setdefault(_c[1], {})[_c[0]] = (_c[3], _c[2], _c[4], _c[5])
    return _EDITION_RUNS.get(stem) or {}


def _outside_vol(b) -> dict:
    """元の記録に無い本(outside-books.tsv)の1行 → volumes の行と同じ形"""
    return {"id": f"R{b['ISBN']}", "madb_book_id": f"R{b['ISBN']}", "number": b["番号"], "volume_label": b["札"] or None,
            "isbn13": b["ISBN"], "release_date": b["日付"] or None, "cover_url": None, "asin": None}


def _edition_run_parts(cur, eds, table, stem="") -> list[tuple]:
    """[(版の行, その版の本, 組, タブ名)]。表が空なら版の行ごとにそのまま返す。
    元の記録に無い本(outside-books.tsv)もここで版に入れる(2026-12-28): どの版の本かは表が「R + ISBN」の番号で決めている。"""
    q = "SELECT * FROM volumes WHERE edition_id=? ORDER BY number, (release_date IS NULL), release_date"
    out = []
    _ob = _outside_books.load()
    renum, tags, extra, gone = _ob["num"].get(stem) or {}, _ob["tag"].get(stem) or {}, _ob["add"].get(stem) or [], set()
    if extra:
        _ph = ",".join("?" * len(eds))
        _own = {_norm_isbn(i) for (i,) in cur.connection.execute(f"SELECT isbn13 FROM volumes WHERE isbn13 IS NOT NULL AND edition_id IN ({_ph})", [ed["id"] for ed in eds]).fetchall()}
        extra = [b for b in extra if b["ISBN"] not in _own]      # 後から元の記録に入った本は、元の記録の方を使う
        gone = {x for b in extra if f"R{b['ISBN']}" in table for x in b["元の記録"]}      # 同じ本の、番号(ISBN)の無い記録(表に載った時だけ置きかえる)
    want = {k for k, t in table.items() if t[0] in ("tab", "add") and k[:1] != "R"}
    rows = [(ed, None) for ed in eds]
    if want:                                  # 別の行に分かれた記録の本(この頁の記録の行には無い)を足す
        ph = ",".join("?" * len(want))
        have = {ed["id"] for ed in eds}
        for (eid,) in cur.connection.execute(f"SELECT DISTINCT edition_id FROM volumes WHERE madb_book_id IN ({ph})", sorted(want)).fetchall():
            if eid not in have:
                rows.append((cur.execute("SELECT * FROM editions WHERE id=?", (eid,)).fetchone(), want))
    for ed, only in rows:
        vols = cur.execute(q, (ed["id"],)).fetchall()
        if only is not None:
            vols = [v for v in vols if v["madb_book_id"] in only]
        if gone:
            vols = [v for v in vols if v["madb_book_id"] not in gone]
        if renum:
            vols = [{**dict(v), "number": renum[_i], "volume_label": tags.get(_i) or v["volume_label"]}
                    if (_i := _norm_isbn(v["isbn13"] or "")) in renum else v for v in vols]
        if vols and not any(_sanitize_volnum(v["number"], v["release_date"], v["volume_label"]) for v in vols):
            _byd = [b for b in extra if not b["番号"] and b["種別"] == ed["type"]]      # 「日付順」の本 = 巻の番号の無い版に混ぜて数える
            vols = list(vols) + [_outside_vol(b) for b in _byd]
            extra = [b for b in extra if not any(b is x for x in _byd)]
        if not table:
            out.append((ed, vols, "", ""))
            continue
        parts: dict = {}
        for v in vols:
            t = table.get(v["madb_book_id"] or f"v{v['id']}")
            if t:
                _EDITION_RUNS_STAT[t[0]] += 1
            if t and t[0] == "hide":
                continue
            g = (t[2], t[3]) if t and t[0] == "tab" else ("", "")
            parts.setdefault(g, []).append(v)
        out += [(ed, vs, g, nm) for (g, nm), vs in parts.items()]
    parts = {}
    for b in extra:
        t = table.get(f"R{b['ISBN']}")
        if t:
            _EDITION_RUNS_STAT[t[0]] += 1
        if t and t[0] in ("tab", "add"):
            parts.setdefault((b["種別"], b["レーベル"], (t[2], t[3]) if t[0] == "tab" else ("", "")), []).append(_outside_vol(b))
    out += [({"id": f"R{stem}", "series_id": eds[0]["series_id"] if eds else 0, "type": ty, "label": _EDITION_TYPE_JP.get(ty, "通常版"), "imprint": lab,
              "year_started": None, "year_ended": None}, vs, g, nm) for (ty, lab, (g, nm)), vs in parts.items()]
    return out


def get_editions_with_volumes(con: sqlite3.Connection, series_ids: list[int] | int, stem: str = "") -> list[dict]:
    """editions + volumes を まとめて取得し、 同 type editions を 1 つに merge。

    merge logic (= 同 series 内の 同 type editions = 限定版/DVD付き 等 packaging variant が
                  imprint 違いで 分裂しているため):
      - imprint 違いの 同 type editions を 1 つに統合
      - volume number で dedup、 同 number は 最古 release_date の entry を採用
      - 統合後 edition の imprint = 最多 volumes を持つ imprint
      - label は 最多 volumes を持つ edition から
    """
    cur = con.cursor()
    cur.row_factory = sqlite3.Row
    if isinstance(series_ids, int):
        series_ids = [series_ids]
    placeholders = ",".join("?" for _ in series_ids)
    # ★renumber(巻割れ統合): 全巻が個別題の0巻/extra本 → 全巻を発売日順に 1..N 連番付与。
    #   cm104凍結のorphanを著者+題で merge した群(series-merge.yml の renumber:true)。
    #   ISBN重複は除去。 1ページにN巻として正しく表示する(by_num collapse を回避)。
    if get_renumber_sids(con) & set(series_ids):
        from collections import Counter as _Counter
        _rows = cur.execute(
            f"SELECT v.*, e.type AS _etype, e.imprint AS _eimprint, e.series_id AS _sid "
            f"FROM volumes v JOIN editions e ON e.id=v.edition_id "
            f"WHERE e.series_id IN ({placeholders})", series_ids).fetchall()
        _excl_isbn = get_art_book_exclude_isbn()
        # ★volume-exclude(全体除外集合)も尊重(2026-07-27 あなたのオモチャ: 新装版再販ISBNが
        #   別巻として混入する型。renumber経路だけ素通りだった)
        _passed = [r for r in _rows if edition_passes_filter(
            {"type": r["_etype"], "imprint": r["_eimprint"]})
            and _norm_isbn(r["isbn13"]) not in _excl_isbn
            and _norm_isbn(r["isbn13"]) not in _all_excluded_isbns()]
        # ★日付=精密化チェーン(override>種2>NDL補完seed)で並べる(2026-07-27: 種2日付欠落巻が
        #   renumber順を壊していた。emitも同じ実効日付)
        _rds = get_release_date_supplement()
        _rdo = get_release_date_override()
        def _rn_date(r):
            ni = _norm_isbn(r["isbn13"])
            return _rdo.get(ni) or r["release_date"] or _rds.get(ni)
        # ★代表巻 = (source series_id, 巻番号) 単位で最古release→最小ISBN。
        #   同一書籍の別版ISBN(通常版/文庫版等・同番号)を別巻に数えない = 過剰巻数を防ぐ。
        #   ★sid単位だった旧実装は、1sidが別の本を複数持つ時(VPアンソロ第1集+第3集が同sid)に
        #   2冊目以降を取りこぼした(2026-07-07是正)。番号が違えば別書籍として代表を立てる。
        _by_sid: dict = defaultdict(list)
        for r in _passed:
            _by_sid[(r["_sid"], r["number"])].append(r)
        _reps = [min(rs, key=lambda v: (_rn_date(v) or "9999-99", v["isbn13"] or ""))
                 for rs in _by_sid.values()]
        _reps.sort(key=lambda v: (_rn_date(v) or "9999-99", v["isbn13"] or ""))
        # ★巻題の搬送(2026-07-27 ユーザ指示「ソーサリアン方式で題名だけ入れて」):
        #   巻割れ統合の各巻は「元クラスタの題」がその巻の個別題(世紀末☆ダーリン2006 /
        #   ハニ太郎です。の「だって〜」等)。群内に複数の題がある時だけ title_display に載せる
        #   (単一題の群=真の番号巻なので付けない)。
        _stitles = {r["id"]: r["title"] for r in cur.execute(
            f"SELECT id, title FROM series WHERE id IN ({placeholders})", series_ids)}
        _multi = len({t for t in _stitles.values() if t}) > 1
        _rvols = [{"number": i + 1, "volume_label": v["volume_label"], "isbn13": v["isbn13"],
                   "release_date": _rn_date(v), "cover_url": v["cover_url"], "asin": v["asin"], "_mid": v["madb_book_id"],
                   **({"title_display": _stitles[v["_sid"]]}
                      if _multi and _stitles.get(v["_sid"]) else {})}
                  for i, v in enumerate(_reps)]
        if not _rvols:
            return []
        _impc = _Counter(r["_eimprint"] for r in _passed if r["_eimprint"])
        return [{"type": "standard", "label": "通常版",
                 "imprint": _impc.most_common(1)[0][0] if _impc else "",
                 "year_started": None, "year_ended": None, "volumes": _rvols}]
    eds = cur.execute(
        f"SELECT * FROM editions WHERE series_id IN ({placeholders})", series_ids
    ).fetchall()
    # ★STEP5: 重複巻 dedup の決定的 tie-break。 同 number に複数 ISBN が compete する時、
    #   ★多数派出版者線(= series内で巻数最多の出版線 = 主たる版/通常版)を ★最優先 し、
    #   その中で 最古 release_date、 最終は 最小 ISBN で完全決定化(= rebuild で flip しない)。
    #   ★2026-06-22 是正: 旧実装は「日付優先」だったため、 本物巻が release_date 欠落(None)の時に
    #   ★日付を持つ別社の混入巻に負けて化ける穴があった(菜 #4/#6型)。 多数派出版線を先に置いて封鎖。
    #   出版者線キーは ★_jp_pub_prefix(可変長の出版者記号を正確抽出。 isbn[:9]固定長は大手を誤分割)。
    _pfreq: dict[str, int] = {}
    for (_isbn,) in cur.execute(
        f"SELECT v.isbn13 FROM volumes v JOIN editions e ON e.id=v.edition_id "
        f"WHERE e.series_id IN ({placeholders}) AND v.isbn13 IS NOT NULL", series_ids
    ):
        _p = _jp_pub_prefix(_isbn)
        _pfreq[_p] = _pfreq.get(_p, 0) + 1

    _rdsupp = get_release_date_supplement()  # release_date欠落巻のNDL補完日付(isbn→date)
    _rdovr = get_release_date_override()      # ★発売日逆行是正の強制上書き(種2値より優先)

    def _eff_date(isbn, rd):
        # ★強制override(再版日→初版日正規化)が有ればそれを最優先。
        # 無ければ 種2の発売日、 それも無ければ NDL補完seed。
        ni = _norm_isbn(isbn)
        if ni in _rdovr:
            return _rdovr[ni]
        return rd or _rdsupp.get(ni)

    def _dedup_key(isbn, rd):
        isbn = isbn or ""
        # ★volume-exclude予定ISBNは必ず負けさせる(こち亀vol1=ノベライズが偽日付タイ+最小ISBNで
        #   真巻に勝ち、その後の除去でvol1消失した穴 2026-07-07)。
        _vex = 1 if _norm_isbn(isbn) in _all_excluded_isbns() else 0
        # 多数派出版者線を最優先(降順) → その中で最古日付(NDL補完込み) → 最小ISBN。
        return (_vex, -_pfreq.get(_jp_pub_prefix(isbn), 0), _eff_date(isbn, rd) or "9999-99", isbn)

    # merge_edition_types: true の sid なら shinsoban/aizoban 等 → standard 統合
    merge_edt_sids = get_merge_edition_types(con)
    apply_edt_merge = any(sid in merge_edt_sids for sid in series_ids)
    # ★版統合(opt-in): separate_editions 群は (type × imprint) で別版を分離(畳まない)。
    #   無印は従来通り type 単位で畳む(最古正典)。 blanket化=古典重版爆発のため opt-in 限定。
    _sep_map = get_separate_edition_sids(con)
    _sep_modes = {_sep_map[s] for s in series_ids if s in _sep_map}
    sep_editions = bool(_sep_modes)
    # ★"imprint" が1つでも指定されていればそちらを採る(1 sid に複数版がぶら下がる古典用)。
    sep_mode = "imprint" if "imprint" in _sep_modes else "sid"
    # type → [edition+volumes] list
    by_type: dict[str, list[dict]] = defaultdict(list)
    # 本は number 順・release_date NULL を後回しで取る (= date あり record を dedup で 優先採用)。
    #   版の割り当て表が在る頁は、ここで「別のタブ」「出さない」「足す」に分ける(_edition_run_parts)。
    _table = _edition_runs(stem) if stem and not sep_editions else {}
    for ed, vols, _run, _run_label in _edition_run_parts(cur, [e for e in eds if edition_passes_filter(dict(e))], _table, "" if sep_editions else stem):
        # ★画集混在巻を漫画の巻列から除外 (= うる星等に紛れた原画集1巻。 art-book-exclude-isbn.yml)
        _excl_isbn = get_art_book_exclude_isbn()
        if _excl_isbn:
            vols = [v for v in vols if _norm_isbn(v["isbn13"]) not in _excl_isbn]
        if not vols:
            continue
        # number=0 (= 巻号 extract 失敗) 扱い:
        #   - edition 内に 1 つでも numbered vol あれば → number=0 は skip (= 偽 #1 dedup 弊害除去)
        #   - edition 内 全部 number=0 → release_date 昇順で #1, #2,... 連番付与 (= 短編集等)
        # ★年番号サニタイズ(「2022春」= number 2022 を 0=号扱いに降格)
        nonzero_exists = any(_sanitize_volnum(v["number"], v["release_date"], v["volume_label"]) for v in vols)
        # 同 number 内で 1 件採用 (= 初版 representative)。 ★STEP5: _dedup_key で
        #   決定的選択(最古日→支配ISBN線→最小ISBN)。 同 edition 内 dedup。
        primary_vols = []
        if nonzero_exists:
            by_n: dict[int, list] = defaultdict(list)
            _vol0_show = get_vol0_show()
            for v in vols:
                sn = _sanitize_volnum(v["number"], v["release_date"], v["volume_label"])
                if sn:
                    by_n[sn].append(v)
                elif v["number"] == 0 and v["isbn13"] and _norm_isbn(v["isbn13"]) in _vol0_show:
                    # ★真の0巻を出す opt-in(2026-09-03 ユーザ裁定「0巻は全部漫画なら出してok」):
                    #   number=0 は「巻号抽出失敗=偽#1」として捨ててきたが、前日譚/短編集の商業0巻
                    #   (ハヤテのごとく!0/地縛少年花子くん0/ケンガンアシュラ0…)が同じ規則で消えていた。
                    #   seed data/seeds/vol0-show.yml に ISBN を列挙した巻だけ number=0 のまま出す。
                    primary_vols.append(
                        {
                            "number": 0,
                            "volume_label": v["volume_label"],
                            "isbn13": v["isbn13"],
                            "release_date": _eff_date(v["isbn13"], v["release_date"]),
                            "cover_url": v["cover_url"],
                            "asin": v["asin"],
                            "_mid": v["madb_book_id"],
                        }
                    )
            for n in sorted(by_n):
                v = min(by_n[n], key=lambda r: _dedup_key(r["isbn13"], r["release_date"]))
                primary_vols.append(
                    {
                        "number": n,
                        "volume_label": v["volume_label"],
                        "isbn13": v["isbn13"],
                        "release_date": _eff_date(v["isbn13"], v["release_date"]),
                        "cover_url": v["cover_url"],
                        "asin": v["asin"],
                        "_mid": v["madb_book_id"],
                    }
                )
        else:
            # 全 vol が number=0 → release_date 順で連番(NDL補完込み)
            vols_sorted = sorted(vols, key=lambda x: _eff_date(x["isbn13"], x["release_date"]) or "9999-99")
            for idx, v in enumerate(vols_sorted, start=1):
                primary_vols.append(
                    {
                        "number": idx,
                        "volume_label": v["volume_label"],
                        "isbn13": v["isbn13"],
                        "release_date": _eff_date(v["isbn13"], v["release_date"]),
                        "cover_url": v["cover_url"],
                        "asin": v["asin"],
                        "_mid": v["madb_book_id"],
                    }
                )
        if not primary_vols:
            continue
        # merge_edition_types: true なら shinsoban/aizoban/kanzenban → standard 統合
        effective_type = ed["type"]
        _ed_imprint = ed["imprint"]
        _ed_label = ed["label"]
        if apply_edt_merge and effective_type in ("shinsoban", "aizoban", "kanzenban", "deluxe"):
            effective_type = "standard"
            _ed_label = "通常版"   # ★2026-12-28: 種類を合わせた後も「デラックス版」のタブ名が残っていた(RiN・蝶か犯か ほか)
        # ★「Akita Bunko」= 秋田文庫(2026-12-28): 種2 はこの表記の22版を standard で持つ。通常版の巻と番号を取り合い、
        #   文庫版のタブは歯抜けになっていた(男どアホウ甲子園 1〜18 / 750ライダー 1〜10 / 妖精国の騎士 1〜5)。
        if effective_type == "standard" and (_ed_imprint or "").strip().lower() == "akita bunko":
            effective_type, _ed_label, _ed_imprint = "bunkobon", "文庫版", "秋田文庫"
        # ★版統合 opt-in: separate_editions 群は source sid 単位で別版を畳まない。
        #   ("type" フィールドは実 edition type を保持 = 後段 output で primary_ed["type"] 採用)
        #   ★sid単位 = imprint共有(KCデラックス通常版/新装版/premium 全部同imprint)でも分離可。
        #    各 source series_id = 1 版 (= MADB の登録単位 = 版違いの単位) という前提。
        group_key = effective_type
        if sep_editions:
            if sep_mode == "imprint":
                # ★1 sid に複数版が入っている古典(銀河鉄道999 等)は imprint で割る。
                #   ★ed は sqlite3.Row(.get 不可・publisher列も無い)なので imprint 空は sid へ。
                _k = _norm_imprint(_ed_imprint) or f"sid{ed['series_id']}"
                group_key = f"{effective_type}\x00imp{_k}"
            else:
                group_key = f"{effective_type}\x00sid{ed['series_id']}"
        _jcw = JA_COMPLETE_WORKS_IMPRINTS.get((ed["imprint"] or "").strip().lower())
        if not _jcw and _norm_imprint(ed["imprint"] or "") in JA_COMPLETE_WORKS_IMPRINTS.values():
            # 同じ全集の「和文 = 欧文」並列表記の記録も同じタブへ(海の王子=3冊が2記録に分かれる)
            _jcw = _norm_imprint(ed["imprint"])
        if _run and not _jcw:
            group_key = f"{effective_type}\x00run{_run}"
            _ed_label = _run_label
        if _jcw:
            # ★英字表記の日本語版全集(藤子・F・不二雄大全集 2026-12-11): 種2は type=standard で持つため、
            #   そのままだと本編の通常版と同typeで合流し、同じ巻番号の本編を押しのける(中年スーパーマン左江内氏の
            #   中公1巻が大全集に化けた=dry-run実測)。既存の手当て(21エモン/ミキオとミキオの canonical)と同じく
            #   kanzenban・ラベル「藤子・F・不二雄大全集」の別タブに固定する。
            effective_type = "kanzenban"
            group_key = f"kanzenban\x00imp{_jcw}"
            _ed_label = _jcw
        by_type[group_key].append(
            {
                "type": effective_type,
                "label": _ed_label,
                "imprint": _ed_imprint,
                "year_started": ed["year_started"],
                "year_ended": ed["year_ended"],
                "volumes": primary_vols,
                "_src_sid": ed["series_id"],  # ★sep版ラベル生成用(出力前にpop)
                "_run_pub": _EDITION_RUNS_PUB.get((stem, ed["type"], _run)) if _table else None,
            }
        )
    # ★ 種4 補完 = volumes-supplement.yml from 該当 sid の vol を 該当 edition_type に 追加
    supp_map = get_supplement_vols(con)
    # ★同じ巻(ISBN+巻番号)が種2側の**どの版にでも**既に在れば種4は足さない(2026-10-20 月次1.2.21 実踏:
    #   楽天予約で standard として種4に入った新刊を MADB が deluxe で取り込み、メイク・ディア・ホーム3巻 /
    #   最強で最速の無限レベルアップ6-13巻 等が同じ本2冊で出た)。 下の番号ガードは同じ版の中しか見ない。
    #   ★番号違いは足す(番号0の1巻化・MADB誤番号の是正など、同ISBNを別番号で出す正当な用途が204件ある)。
    #   ★判定は「在るか」でなく「同番号の取り合い(by_num)の後に頁に残ったか」で(2026-10-20 フルpromote 実踏:
    #     「在れば足さない」だと、種2に在るのに同じ版種の別レーベルに番号を取られて出ない巻を種4で別版に
    #     出していた表示修復=おそ松くんKCデラックス3-5巻・サイレントメビウス文庫等12冊が頁から消えた)。
    #     → ここでは足しておき、下の out 組み立て後に、残った種2の巻と同じ(ISBN,巻番号)の種4だけ外す。
    _s2_vol_keys = {(_norm_isbn(v.get("isbn13")), v.get("number"))
                    for _g in by_type.values() for _e in _g for v in _e["volumes"] if v.get("isbn13")}
    _s4_dup_ids: set[int] = set()   # 種2と同じ(ISBN,巻番号)の種4巻(dict の id)= out 後に残った種2があれば外す
    for sid in series_ids:
        for supp_vol in supp_map.get(sid, []):
            _s4_dup = bool(supp_vol.get("isbn13")) and (_norm_isbn(supp_vol["isbn13"]), supp_vol.get("number")) in _s2_vol_keys
            target_type = supp_vol["_edition_type"]
            if apply_edt_merge and target_type in ("shinsoban", "aizoban", "kanzenban", "deluxe"):
                target_type = "standard"
            # ★separate_editions群は補完巻も source sid 単位で該当版へ合流(sid=版単位)。
            #   種4 は supp_map[sid] 由来=紐付き sid が分かるので imprint一致不要・確実。
            target_key = target_type
            if sep_editions:
                if sep_mode == "imprint":
                    # ★imprint モードでは種4側の imprint/publisher で該当版へ合流させる
                    #   (sid は本体と同じで割れないため)。
                    _k = (_norm_imprint(supp_vol.get("_imprint")) or supp_vol.get("_publisher")
                          or f"sid{sid}")
                    target_key = f"{target_type}\x00imp{_k}"
                else:
                    target_key = f"{target_type}\x00sid{sid}"
            if supp_vol.get("_run_with"):                 # 表で分けたタブの抜けた巻(2026-12-28)。そのタブが無ければ足さない(主の版に混ぜない)
                _rw = (_table or {}).get(supp_vol["_run_with"])
                target_key = f"{target_type}\x00run{_rw[2]}" if _rw and _rw[0] == "tab" else ""
                if target_key not in by_type:
                    continue
            ed_group = by_type.get(target_key)
            if not ed_group:
                # 新 edition group 作成 (= 補完巻 1 巻のみ)
                ed_group = [{
                    "type": target_type, "label": supp_vol.get("_edition_label") or "通常版",
                    "imprint": supp_vol["_imprint"] or "",
                    "year_started": None, "year_ended": None,
                    "volumes": [],
                }]
                by_type[target_key] = ed_group
            # 既存 ed_group の volumes に追加。 ★同 number が既に在れば skip
            #   (= MADBが後の更新で追いついた巻を 種4 と二重表示しない = 種2優先・自己retire)。
            #   単一edition は後段 by_num dedup が効かないため、 ここで番号重複を防ぐ。
            #   ★volume-exclude 予定のISBN巻・ISBN無し幽霊巻は番号占有と見なさない
            #     (こち亀vol1: ノベライズ混入→除去予定 + ISBN無し旧レコード が番号1を握り
            #      真巻の種4を二重に弾いた 2026-07-07是正)。ISBN付き種4は同番号のISBN無し幽霊を置換。
            clean_vol = {k: v for k, v in supp_vol.items() if not k.startswith("_")}
            _num = clean_vol.get("number")
            def _occupies(v):
                _i = v.get("isbn13")
                return _i is not None and _norm_isbn(_i) not in _all_excluded_isbns()
            existing_nums = {v.get("number") for v in ed_group[0]["volumes"] if _occupies(v)}
            # ★特装版が通常版を押し出す型(上の _rakuten_title の注記): 同番号を握る種2の巻が楽天題で特装版/限定版を
            #   名乗り、種4の巻は名乗らない(種4題・楽天題とも)なら、種4(通常版)を主にして種2の巻は variants へ。
            #   同じ出版者記号(ISBN 5-6桁目)の時だけ(別社の本=別作品の取り違えを入れ替えない)。
            if _num in existing_nums and clean_vol.get("isbn13"):
                _ci = _norm_isbn(clean_vol["isbn13"])
                _occ = next((v for v in ed_group[0]["volumes"]
                             if v.get("number") == _num and _occupies(v)), None)
                _oi = _norm_isbn(_occ.get("isbn13")) if _occ else ""
                _ot = _rakuten_title(_oi) if _oi else ""
                _ct = (supp_vol.get("_title") or "") + " " + _rakuten_title(_ci)
                # ★特装版是正seedに通常版の登録が在る巻は seed が正(下流で通常版ISBNへ差し替わる)= ここで入れ替えない
                #   (2026-12-22 五等分14型: 別の巻を主にすると seed の差し替えが効かず通常版ISBNが消えた)。
                _sf_occ = _special_fix_map().get(_oi) if _oi else None
                if (_occ is not None and _oi and _oi != _ci and _oi[4:6] == _ci[4:6]
                        and _special_label(_ot) and not _special_label(_ct)
                        and not (_occ.get("variants") or [])
                        and not (_sf_occ and str(_sf_occ.get("normal_isbn") or "") != _ci)):
                    clean_vol["variants"] = [{"label": _special_label(_ot), "isbn13": _oi,
                                              "cover_url": _occ.get("cover_url") or _cover_for(_oi),
                                              "price": None}]
                    if not clean_vol.get("release_date") and _occ.get("release_date"):
                        clean_vol["release_date"] = _occ["release_date"]
                    ed_group[0]["volumes"] = [v for v in ed_group[0]["volumes"] if v is not _occ]
                    existing_nums.discard(_num)
                    _SPECIAL_SWAPS.append((_ci, _oi))
            if _num not in existing_nums:
                if clean_vol.get("isbn13"):
                    ed_group[0]["volumes"] = [v for v in ed_group[0]["volumes"]
                                              if not (v.get("number") == _num and not _occupies(v))]
                ed_group[0]["volumes"].append(clean_vol)
                if _s4_dup:
                    _s4_dup_ids.add(id(clean_vol))
    # 全 edition_group の volumes を number 順 sort (= 単一 edition + 補完追加 で 順序崩れ防止)
    def _vol_sort_key(v):
        try: return (0, int(v.get("number") or 0))
        except (ValueError, TypeError): return (1, str(v.get("number") or ""))
    for ed_group in by_type.values():
        for ed in ed_group:
            ed["volumes"].sort(key=_vol_sort_key)
    out = []
    for type_key, ed_group in by_type.items():
        if len(ed_group) == 1:
            out.append(ed_group[0])
            continue
        # 同 type で 複数 edition → merge
        # 全 volumes を集めて number で dedup。 ★STEP5: _dedup_key で決定的選択
        #   (最古日→支配ISBN線→最小ISBN)。 同日competeの非決定を固定。
        by_num: dict[int, dict] = {}
        for ed in ed_group:
            for v in ed["volumes"]:
                n = v["number"]
                cur_v = by_num.get(n)
                # ★同番号の取り合いで片方だけが楽天題で特装版/限定版を名乗るなら、名乗らない方(通常版)を主に
                #   (2026-12-19 ちいかわ9: 特装版の発売日が早く「最古日」で勝って通常版が消えた)。 同じ出版者記号の時だけ。
                if cur_v is not None and v.get("isbn13") and cur_v.get("isbn13"):
                    _vi, _ki = _norm_isbn(v["isbn13"]), _norm_isbn(cur_v["isbn13"])
                    # ★特装版是正seedに載る特装版ISBNとの取り合いは、従来の選択(最古日)→seedで通常版ISBNへ差し替え に任せる
                    #   (2026-12-22 五等分の花嫁14: 特装版14 vs フルカラー版14 で後者を主にし、seed の通常版14が消えた・10頁)。
                    _sfm_m = _special_fix_map()
                    if _vi != _ki and _vi[4:6] == _ki[4:6] and _vi not in _sfm_m and _ki not in _sfm_m:
                        _vs = _special_label(_rakuten_title(_vi) + " " + (v.get("title_display") or ""))
                        _ks = _special_label(_rakuten_title(_ki) + " " + (cur_v.get("title_display") or ""))
                        if bool(_vs) != bool(_ks):
                            _norm_v, _spec_v, _lab = (cur_v, v, _vs) if _vs else (v, cur_v, _ks)
                            if not (_norm_v.get("variants") or []):
                                _norm_v["variants"] = [{"label": _lab, "isbn13": _norm_isbn(_spec_v["isbn13"]),
                                                        "cover_url": _spec_v.get("cover_url") or _cover_for(_spec_v["isbn13"]),
                                                        "price": None}]
                                _SPECIAL_SWAPS.append((_norm_isbn(_norm_v["isbn13"]), _norm_isbn(_spec_v["isbn13"])))
                            by_num[n] = _norm_v
                            continue
                if cur_v is None or _dedup_key(v.get("isbn13"), v.get("release_date")) < _dedup_key(cur_v.get("isbn13"), cur_v.get("release_date")):
                    by_num[n] = v
        merged_vols = [by_num[n] for n in sorted(by_num.keys())]
        # 代表 imprint / label 選定:
        #   1. 最古 first vol release_date を 持つ edition (= 元祖 imprint 優先)
        #   2. 同点なら 最多 vol 数
        # 例: ドラえもん で 中公 35 vols (1984~) と てんとう虫 34 vols (1974~) → てんとう虫
        #   ★0. 特装版ISBNだけの edition は後回し(2026-09-24 ちいかわ: 種2で1・2巻の特装版だけの
        #     「通常版」が講談社キャラクターズAで登録され、1巻が最古のため代表になり、特装版是正でISBNは
        #     通常版に差し替わるのにレーベルだけ特装版側が残っていた。種2で190 series)
        _sfm = _special_fix_map()
        def _ed_priority(e):
            dates = [v["release_date"] for v in e["volumes"] if v["release_date"]]
            first_date = min(dates) if dates else "9999-99"
            _isb = [str(v.get("isbn13") or "") for v in e["volumes"] if v.get("isbn13")]
            _all_special = bool(_isb) and all(i in _sfm for i in _isb)
            return (_all_special, first_date, -len(e["volumes"]))
        # ★レーベルは「実際に並べた本」の版から取る(2026-12-28)。全部の版から最古を選んでいたので、同じ番号の取り合いに
        #   負けて1冊も並んでいない元の版のレーベルが残り、「本は角川書店・レーベルは小学館」のような頁が約1,000できていた。
        #   巻の除外(volume-exclude)に載る本は、このあと頁から消えるので数えない。
        _used = {id(v) for v in merged_vols if _norm_isbn(v.get("isbn13")) not in _all_excluded_isbns()}
        _shown_eds = [e for e in ed_group if any(id(v) in _used for v in e["volumes"])]
        primary_ed = sorted(_shown_eds or ed_group, key=_ed_priority)[0]
        # ★元の版(頁に並べていない一番古い版)のレーベルは、連載誌・ジャンル・対象読者を決める手がかりとして控える
        #   (2026-12-28: 表示のレーベルを正しくしたら、ボンバーガール=ジャンプ・亜紀子=マーガレット 等33頁の連載誌が空になった)。
        _first_ed = sorted(ed_group, key=_ed_priority)[0]
        if _first_ed is not primary_ed and _first_ed.get("imprint") and _first_ed["imprint"] != primary_ed.get("imprint"):
            for v in merged_vols:
                if v.get("isbn13"):
                    _ORIG_LABEL[_norm_isbn(v["isbn13"])] = _first_ed["imprint"]
        out.append(
            {
                "type": primary_ed["type"],  # ★composite group_key でなく実 edition type
                "label": primary_ed["label"],
                "imprint": primary_ed["imprint"],
                "year_started": primary_ed["year_started"],
                "year_ended": primary_ed["year_ended"],
                "volumes": merged_vols,
                "_src_sid": primary_ed.get("_src_sid"),
                "_run_pub": primary_ed.get("_run_pub"),
            }
        )
    # ★種4の重複外し(上の _s4_dup_ids の後半): 取り合いの後に残った種2の巻と同じ(ISBN,巻番号)の種4だけ外す。
    #   種2側が別レーベルに番号を取られて消えていれば種4を残す(=表示修復が効く)。 空になった版は落とす。
    if _s4_dup_ids:
        _s2_shown = {(_norm_isbn(v.get("isbn13")), v.get("number"))
                     for e in out for v in e["volumes"] if v.get("isbn13") and id(v) not in _s4_dup_ids}
        for e in out:
            e["volumes"] = [v for v in e["volumes"]
                            if not (id(v) in _s4_dup_ids and (_norm_isbn(v.get("isbn13")), v.get("number")) in _s2_shown)]
        out = [e for e in out if e["volumes"]]
    # ★MADB誤番号是正: 上下/上中下/前後 が完全に揃っているのに番号が連番でない
    #   (= 「下」を上中下の3番目として number=3 にする系統的バグ。 上下2冊が[1,3]に水増し)
    #   → ラベル順(上<中<下)で 1..N に振り直す。 全DB ~1,677件 + カラーED型。
    #   ★完全な sequence のみ対象 (= 片側欠落の取りこぼしは触らない)。
    for ed_dict in out:
        _fix_complete_sequence_numbers(ed_dict["volumes"])
    if _table:                                # ★版の割り当て表の頁の印(build_yml の最後で、デラックスだけの頁の主の版を通常版に戻すのに使う)
        for e in out:
            e["_run_split"] = True
    # editions を 第1巻 (= 最古 volume) の release_date 昇順 で sort
    def first_vol_date(ed_dict):
        dates = [v["release_date"] for v in ed_dict["volumes"] if v["release_date"]]
        return min(dates) if dates else "9999-99"
    out.sort(key=first_vol_date)
    # ★separate_editions: 版ラベルを「版名（年範囲）」へ再構成(同imprint別年も区別可能に)。
    #   無印ページは従来 label("通常版"等)維持 = sep群のみ。 元title は _src_sid から引く。
    if sep_editions:
        src_sids = [e["_src_sid"] for e in out if e.get("_src_sid")]
        title_of: dict[int, str] = {}
        if src_sids:
            ph = ",".join("?" * len(src_sids))
            title_of = {r[0]: r[1] for r in con.execute(
                f"SELECT id, title FROM series WHERE id IN ({ph})", src_sids)}
        for e in out:
            e["label"] = _sep_edition_label(
                title_of.get(e.get("_src_sid"), ""), e.get("imprint"), e["type"], e["volumes"])
    for e in out:
        e.pop("_src_sid", None)  # ★schema外の内部キーは出力前に除去
    return out


# 上下/前後 ラベルの順位 (= 振り直し時の並び)。 上=前=先頭、 下=後=末尾。
_SEQ_RANK = {"上": 0, "前": 0, "中": 1, "下": 2, "後": 2}
# 認識する完全 sequence (= ラベル集合 → 期待巻数)
_COMPLETE_SEQS = {
    frozenset({"上", "下"}): 2, frozenset({"上", "中", "下"}): 3,
    frozenset({"前", "後"}): 2, frozenset({"前", "中", "後"}): 3,
}


def _fix_complete_sequence_numbers(volumes: list[dict]) -> None:
    """上下/上中下/前後 が完全に揃うのに番号が 1..N でない edition を in-place 振り直し。

    ★MADB系統バグ是正: 「下」が number=3 (上中下の3番目扱い) になり 上下2冊が [1,3] と
    水増し表示される。 ★片側欠落 (= 上 or 下 のみ) は対象外 (= 取りこぼし、 別処理)。
    """
    if not volumes:
        return
    norm = []
    for v in volumes:
        lab = (v.get("volume_label") or "").replace("巻", "").strip()
        norm.append(lab if lab in _SEQ_RANK else None)
    labset = {x for x in norm if x}
    expected = _COMPLETE_SEQS.get(frozenset(labset))
    # 全 volume が sequence ラベル付き かつ 完全集合 かつ 巻数一致
    if expected is None or None in norm or len(volumes) != expected:
        return
    cur_nums = [v.get("number") for v in volumes]
    if cur_nums == list(range(1, expected + 1)):
        return  # 既に正しい連番
    order = sorted(
        range(len(volumes)),
        key=lambda i: (_SEQ_RANK[norm[i]], volumes[i].get("release_date") or "9999-99",
                       volumes[i].get("isbn13") or ""),
    )
    for new_num, idx in enumerate(order, start=1):
        volumes[idx]["number"] = new_num
    volumes.sort(key=lambda v: v["number"])


_REDUNDANT_VOLLABEL = re.compile(r"^[\[\(（【]?\s*(\d{1,4})\s*[\]\)）】]?$")


def clean_vol(v: dict) -> dict:
    """yml に出力する volume dict を 作る (= null を 適切に省略)"""
    o = {"number": v["number"]}
    if v.get("volume_label"):
        # ★巻番号をそのまま書いただけの volume_label は捨てる(2026-08-29 CREWでございます!で実踏)。
        #   MADBに「[4]」のような値が入っている巻があり、既定表示「第4巻」を潰して『[4]』と出ていた。
        #   数字が巻番号と食い違う時は意味のある値なので残す(分冊の通し番号など)。
        _m = _REDUNDANT_VOLLABEL.match(str(v["volume_label"]).strip())
        if not (_m and int(_m.group(1)) == v["number"]):
            o["volume_label"] = v["volume_label"]
    if v.get("title_display"):
        # ★巻個別題の搬送(renumber統合の元クラスタ題=ソーサリアン方式 2026-07-27)
        o["title_display"] = v["title_display"]
    o["asin"] = v.get("asin")
    if v.get("isbn13"):
        o["isbn13"] = str(v["isbn13"])
    else:
        o["isbn13"] = None
    # ★書影を promote 内で直接充填 (= 別 cover stage 廃止)。 override>既存値>seed fallback。
    #   ★override は「キーが在れば必ず勝つ」= 空文字なら書影なし確定(noimage型の除去 2026-08-04)。
    _covr = get_cover_override()
    _ck = _norm_isbn(o["isbn13"])
    if _ck in _covr:
        # ★override も _ex 正規化を通す(2026-09-11 ユーザ「小さくて汚い」で発覚)。
        #   _cover_for 経由は正規化されるのに override 直挿しだけ素通りで、seed に書いた
        #   ?_ex=200x200 のまま出ていた = 楽天マスター原寸(300)より小さい絵が本番に出る。
        o["cover_url"] = _norm_cover_ex(_covr[_ck]) or None
    else:
        o["cover_url"] = v.get("cover_url") or _cover_for(o["isbn13"])
    o["release_date"] = _norm_date(v.get("release_date"))  # ★schema形式に正規化(404防止)
    # ★巻説明 = volume-desc seed(isbn13キー)から充填(既存値優先・純粋追加)。 skill volume-desc。
    _desc = v.get("description") or _desc_for(o["isbn13"])
    if _desc:
        o["description"] = _desc
    if v.get("publisher"):
        o["publisher"] = v["publisher"]      # ★版と異なる巻だけ(下の _mark_volume_publishers が付ける)
    if v.get("variants"):
        # ★edition-override等が明示したvariants(特装/限定併存)を保持(2026-07-03。出版社跨ぎ特装=シャイナ・ダルク型はseedペア不可なのでoverride直書き)
        o["variants"] = v["variants"]
    return o


def _mark_volume_publishers(ed: dict) -> None:
    """★版の途中で発行元が変わる作品に、**版と違う巻だけ** publisher を付ける。
    publisherは版に1つしか持てず、従来は巻ISBN群の多数決で1社に丸めていたため
    片方の社が消えていた(2026-07-26 ユーザ指摘。実測1,672版:
    鬼平犯科帳122巻=文藝春秋46+リイド社76 / 静かなるドン54巻=小学館→実業之日本社)。
    ★出所は種2 ISBN→metadata101 の当時社名。 推測はしない(引けない巻は付けない)。"""
    base = (ed.get("publisher") or "").strip()
    if not base:
        return
    for v in (ed.get("volumes") or []):
        ib = v.get("isbn13")
        if not ib:
            continue
        nm = _ISBN2PUB.get(_to_isbn13(str(ib)))
        if nm and nm != base:
            v["publisher"] = nm


_IMPRINT_SERIAL_RE = re.compile(r"\s*(?:[;；]\s*)?[NnＮｎ][OoＯｏ][.．]\s*[0-9０-９]+\s*$")


_IMPRINT_JA_RE = re.compile(r"[ぁ-んァ-ヶ一-龥]")


def _norm_imprint_parallel(s: str) -> str:
    """MADB並列表記「欧文 = 和文」のレーベル名を和文側へ寄せる(表示のみ)。詳細は _norm_imprint。"""
    if " = " not in s:
        return s
    out = []
    for seg in re.split(r"(?<=\.)\s+", s):
        if " = " in seg:
            parts = [p.strip() for p in seg.split(" = ")]
            ja = [p for p in parts if _IMPRINT_JA_RE.search(p)]
            non = [p for p in parts if not _IMPRINT_JA_RE.search(p)]
            if len(ja) == 1 and non:      # 和文が1つに定まる時だけ寄せる
                out.append(ja[0].rstrip(".") + ("." if seg.endswith(".") else ""))
                continue
        out.append(seg)
    return " ".join(out)


def _norm_imprint(s):
    """レーベル名末尾の**叢書通し番号**(「… no.74」「…; no.142」)を落として表示名に戻す。

    ★2026-08-29 「困った時には星に聞け!」型: MADB(cm101)はレーベル名に叢書番号まで
    含めて持つ巻があり(いち好き・コミックス no.74 / ラキッシュ・コミックス no.9 …)、
    同一レーベルなのに巻ごとに別 edition 行として割れる=版タブ分裂の元になる。
    番号は「そのレーベルの何冊目か」であってレーベル名の一部ではないので表示から外す。
    ★実データ検査(種2 の該当268 edition・全72レーベル)で「名前自体がNo.数字で終わる
    レーベル」は存在しないことを確認済み。表示のみの正規化で巻/ISBNには触れない。

    ★2026-09-10 追加「Sirius KC = シリウスKC」型: MADB(NDL由来)はレーベル名を
    **並列表記「欧文 = 和文」**で持つ版があり(種2で116種/495版)、そのまま表示に出ていた。
    NDL の「=」は並列書名の記法であって名前の一部ではない。「. 」区切りのセグメントごとに
    見て、かな/漢字を含む側を採る。★両側とも和文/両側とも非和文なら**触らない**
    (判定不能=現状維持。実データ116種のうち該当は「Manga bang!コミックス = マンガbangコミックス」1種)。
    ここも表示のみ = 版の統合キーや巻/ISBNには影響しない。
    """
    if not s:
        return s
    out = _IMPRINT_SERIAL_RE.sub("", str(s)).rstrip(" ;；")
    out = JA_COMPLETE_WORKS_IMPRINTS.get(out.strip().lower(), out)  # ★英字表記の日本語版全集→和文(2026-12-11)
    out = _norm_imprint_parallel(out)
    return out or s


def clean_edition(ed: dict) -> dict:
    out = {
        "type": ed["type"],
        "label": ed["label"],
    }
    # publisher = 版の当時社名 (= 種2 ISBN由来、 事実・タブ表示)。 imprint(レーベル)とは別。
    #   番号(ISBN)の無い本だけの版は ISBN から引けない → 元の記録の番号(_mid)で引く(2026-12-29: 花とゆめコミックス ほか約370版が空欄だった)
    _pub = edition_pub_name(ed) or ed.get("_run_pub") or _pub_role.of_records(v.get("_mid") for v in ed["volumes"])
    if _pub:
        out["publisher"] = _pub
        ed["publisher"] = _pub          # ★巻差分の基準にする
    if ed.get("_run_split"):
        out["_run_split"] = True
    _mark_volume_publishers(ed)
    if ed.get("imprint"):
        out["imprint"] = _norm_imprint(ed["imprint"])
    if ed.get("year_started"):
        out["year_started"] = ed["year_started"]
    if ed.get("year_ended"):
        out["year_ended"] = ed["year_ended"]
    out["volumes"] = [clean_vol(v) for v in ed["volumes"]]
    # ★versions[] = 同巻数の別刷/別版を畳んだ刷タブ(タッチ完全復刻版/うる星初版カバー型)。保持。
    if ed.get("versions"):
        out["versions"] = [{
            **({"label": _ver["label"]} if _ver.get("label") else {}),
            **({"publisher": _ver["publisher"]} if _ver.get("publisher") else {}),
            **({"imprint": _ver["imprint"]} if _ver.get("imprint") else {}),
            "volumes": [clean_vol(v) for v in (_ver.get("volumes") or [])],
        } for _ver in ed["versions"]]
    return out


def _apply_cluster_best(con, row, related_ids):
    """merge cluster 内の title variant から最良を row(merged_series)に反映。

    ・中黒(・)是正のみ: 代表が・無で、 cluster に「・を入れただけ(=・除去で代表と一致)」の
      variant が在れば採用 (= シャングリラフロンティア→シャングリラ・フロンティア)。
      ★別 variant(綴り違い)へは変えない=保守的。
    ・★副題の cluster 自動回収は **行わない**: cluster に画集/巻セット/映画等の非本編が
      混じり、 その subtitle が漏れて誤付与される (= one-piece「尾田栄一郎画集」型)。
      副題は seed3.subtitle(手動 curate)/ 種2 代表行 由来のみとする。 代表行自身の
      末尾ゴミ(「.」等)だけは安全に除去。
    ★seed3 override(seed3.title / seed3.subtitle)は build_yml 側で優先されるため、
      ここは 種2 fallback 値の改善に限る (= 手動 curate を上書きしない)。
    """
    if not related_ids:
        return
    ph = ",".join("?" * len(related_ids))
    members = con.execute(
        f"SELECT title FROM series WHERE id IN ({ph})", list(related_ids)).fetchall()

    # --- title: 中黒(・)是正のみ ---
    at = row.get("title") or ""
    if at and "・" not in at:
        base = at.replace("・", "")
        cands = [t for (t,) in members if t and "・" in t and t.replace("・", "") == base]
        if cands:
            row["title"] = min(cands, key=len)  # 最短の・形(余計な・装飾を避ける)

    # --- subtitle: 代表行 自身の末尾ゴミ除去のみ(cluster 回収はしない) ---
    cur = row.get("subtitle")
    if cur:
        cleaned = cur.strip().rstrip(".．。 　")
        if cleaned and cleaned != cur:
            row["subtitle"] = cleaned


def build_yml(
    src_yml: dict,
    series_row: dict,
    authors: list[dict],
    editions: list[dict],
    seed3: dict | None,
    valid_pubs: set,
    valid_mags: set,
    valid_gens: set,
) -> dict:
    """db-v2 + 種3 + 旧 yml の slug / 一部 metadata から 新 yml dict を build。

    旧 yml から流用:
      - slug
      - title_romaji (= ローマ字化は ロジック移植せず 既存値 再利用)
      - anime_first_year / awards / wikipedia_url 等 既存補強
    """
    o: dict = {}
    o["slug"] = _slug_override(src_yml["slug"])
    # title: seed3.title(手動 override)優先 → series_row.title(cluster-best 反映済)。
    # ★_title_force(2026-07-04): 新頁stubが本編series rowを基盤にする時の題強制(激マン!Z&グレート編型)
    o["title"] = _strip_pua(src_yml.get("_title_force") or (seed3 or {}).get("title") or series_row["title"])
    # title_kana は スペース削除 (= MANGAL protocol: ふりがな に空白 入れない)
    # ★フリガナ補正 seed を最優先(種2[series_row]も種3[src_yml]も誤っていた key)。
    corr = load_furigana_corrections().get(series_row["series_key"])
    # 優先: NDL補正(corr) → 種2(db) → MADB補完(fill、 欠落埋め) → src
    fill = load_kana_fill().get(series_row["series_key"])
    raw_kana = ((corr or {}).get("title_kana") or series_row["title_kana"]
                or fill or src_yml.get("title_kana", ""))
    o["title_kana"] = _strip_pua(re.sub(r"[\s　]+", "", raw_kana)) if raw_kana else ""
    if src_yml.get("_kana_force"):  # ★_title_forceのkana版(影響半径=このsrcのみ。正規代入の後で上書き)
        o["title_kana"] = src_yml["_kana_force"]
    # title_romaji = 分かち書きかな(corr_segmented優先)からヘボン式生成。
    seg_kana = (corr or {}).get("title_kana_segmented") or raw_kana
    if src_yml.get("_kana_force"):  # ★ヨミを強制した頁はローマ字も強制後のヨミから(仕様書 問題9 2026-12-11)
        seg_kana = src_yml["_kana_force"]
    _rom = romanize_kana(_strip_pua(seg_kana))
    if not _rom and o["title"] and not re.search(r"[一-龠ぁ-んァ-ヶ]", o["title"]):
        # 漢字/かな を含まない=ラテン題(ZERO HOUR等)→ 題名小文字をromajiに
        _rom = o["title"].lower()
    # ★最終fallback: slug(常に存在・小文字romaji形)→ title_romaji を空にしない
    #   (kana末尾の小書き/kana内latin混入で romanize_kana が空を返す35件の床違反是正)
    o["title_romaji"] = _rom or src_yml.get("title_romaji", "") or o["slug"].replace("-", " ")
    # subtitle: ★種3 curate(seed3.subtitle)を最優先 → 種2(series_row.subtitle)fallback。
    #   種3取込=merge時に副題を持たない代表行が選ばれて脱落する問題の是正(2026-06-02)。
    #   edition 名 (= '新装再編版' 等) なら strip (= 全 edition 含む page には不適)。
    sub = (seed3 or {}).get("subtitle") or series_row["subtitle"]
    if sub:    # ★「X : アンコール出版」型は imprint suffix のみ剥がし本文Xは残す
        sub = re.sub(r"\s*[:：]\s*(アンコール出版|Nazomizu Comics?)\s*$", "", sub).strip() or None
    EDITION_NAME_SUBTITLES = {"新装再編版", "新装版", "完全版", "愛蔵版", "文庫版",
                              "ワイド版", "デラックス", "新装新版", "リニューアル版",
                              "廉価版", "新装版コミックス", "新装版", "復刻版"}
    if sub and sub in EDITION_NAME_SUBTITLES:
        sub = None
    if sub and _SUBTITLE_NOISE_RE.search(sub):    # ★出版社/レーベル/形式が副題欄に漏れた物を除去
        sub = None
    if sub:
        o["subtitle"] = _strip_pua(sub)
    sub_kana = (seed3 or {}).get("subtitle_kana") or series_row["subtitle_kana"]
    if sub_kana and sub:
        o["subtitle_kana"] = re.sub(r"[\s　]+", "", sub_kana)

    # 年代: editions の volumes.release_date から 計算
    # year_started = 最も古い edition の 最初の volume year
    # year_ended = 「最初の edition (= 本編初版)」 の 最後の volume year
    #              (= リニューアル版を 含めずに 原作連載終了年を出す)
    def year_of(d: str | None) -> int | None:
        if not d or len(d) < 4:
            return None
        try:
            return int(d[:4])
        except ValueError:
            return None

    all_years = []
    for ed in editions:
        for v in ed["volumes"]:
            y = year_of(v.get("release_date"))
            if y:
                all_years.append(y)
    o["year_started"] = min(all_years) if all_years else src_yml.get("year_started", 2000)
    if not all_years:
        # ★この時点で日付のある巻が無い = 年は仮(既定2000)。 発売日は最終pass(_final_fill_page)で入ることがあるので、
        #   充填の後に年・状態を計算し直す印(2026-12-13: 1000日のディアナ=1988刊なのに開始年2000・完結年なし等 約490頁)
        o["_years_default"] = True

    # year_ended: standard edition の 「最大 vol number の 初版 date」 (= 真の 連載完結年)
    # standard edition が ない (= 文庫/愛蔵 のみ 等) 場合は 全 editions
    # vol 1 の 「reissue date 2000」 が 混入 する のを 避ける ため、 各 vol の MIN
    # (= 初版) を 取り、 最大 vol number の date を 採用
    if editions:
        # ★通常版の巻に日付が1つも無い時は全版から取る(2026-12-13: 通常版=日付なし・文庫=日付ありの頁 約400 で
        #   完結なのに完結年が空だった。くそババア!!/ヒッピーちゃん 等)
        standard_eds = [ed for ed in editions if ed.get("type") == "standard"
                        and any(v.get("number") and v.get("release_date") for v in ed["volumes"])]
        target_eds = standard_eds if standard_eds else editions
        per_vol_min_date: dict = {}
        for ed in target_eds:
            for v in ed["volumes"]:
                n = v.get("number")
                d = v.get("release_date")
                if not n or not d:
                    continue
                if n not in per_vol_min_date or d < per_vol_min_date[n]:
                    per_vol_min_date[n] = d
        if per_vol_min_date:
            max_vol = max(per_vol_min_date.keys())
            o["year_ended"] = year_of(per_vol_min_date[max_vol])
        else:
            o["year_ended"] = src_yml.get("year_ended")
    else:
        o["year_ended"] = src_yml.get("year_ended")
    # status は 種3 から。★status-corrections(Wiki検証済み完結是正 2026-07-09)を最優先(種3不変を汚さず可逆)
    _sc = _STATUS_CORR.get(o["slug"])
    if _sc and _sc.get("status"):
        o["status"] = _sc["status"]
        if _sc.get("year_ended"):
            o["year_ended"] = _sc["year_ended"]
    else:
        # ★「不明=完結」既定の廃止+種3status不信任(2026-07-16 ユーザGO・勇者さま型誤完結の是正):
        #   種3のstatusはfill期のAI推測が全件に入っており根拠にならない(76,435全entryがstatus持ち)。
        #   判定 = 「standard版の初版(per_vol_min_date)で新しい巻番号が直近12ヶ月内に出たか」。
        #   出ていれば連載中 / 出ていなければ完結。真の完結は status-corrections(Wiki検証+
        #   完結判定caption=証拠ベース)が最優先で上書きする。新装版/復刻は初版minを動かさないので誤爆しない。
        # ★2026-12-12 ユーザ裁定①A(仕様書 6.1): 種3 の status は見ない。12〜24か月前で AniList の答えが分かる
        #   1,212頁で種3の当たりは60%=「全部完結」(61%)より良くなかった。SRC stub に status 欄は無い(0/7万)。
        #   ここは「新刊12か月内=連載中・それ以外=完結」だけ。AniList/BookLive は最終pass(_final_years_status_publisher)。
        _st = None
        _latest_first = ""
        try:
            if per_vol_min_date:
                _latest_first = max(per_vol_min_date.values())
        except NameError:
            pass
        if not _latest_first:
            for _ed in editions:
                for _v in _ed["volumes"]:
                    _rd = str(_v.get("release_date") or "")
                    if _rd > _latest_first:
                        _latest_first = _rd
        _cut = (datetime.date.today() - datetime.timedelta(days=365)).isoformat()
        _recent = bool(_latest_first) and _latest_first[:10] >= _cut[: len(_latest_first[:10])]
        if not _st:
            _st = "ongoing" if _recent else "completed"
        elif _st == "completed" and _recent:
            _st = "ongoing"
        o["status"] = _st
    # status=ongoing なら year_ended は null
    if o["status"] == "ongoing":
        o["year_ended"] = None

    # authors / original_authors
    writers, originals = [], []
    for a in authors:
        if a["role"] == "original_author":
            originals.append({"name": a["name"], "role": "writer"})  # 旧 schema 互換
        else:
            writers.append({"name": a["name"], "role": a["role"]})
    if not writers:
        writers = src_yml.get("authors") or [{"name": "(unknown)", "role": "writer_artist"}]
    # ★正規化重複の除去(空白/中黒/ピリオド除去で同一なら先勝ち=「J.P.ホーガン」vs「J.P. ホーガン」)
    def _dedup_authors(lst):
        seen, out = set(), []
        for a in lst:
            # ★数値ペンネーム(「296」型)がYAML/DB経由でintになるとre.subが落ちる→str化(2026-08-21実踏)
            nk = re.sub(r"[\s　・.,]", "", str(a.get("name") or "")).lower()
            if nk in seen:
                continue
            seen.add(nk); out.append(a)
        return out
    writers = _dedup_authors(writers)
    originals = _dedup_authors(originals)
    # 著者ヨミ(50音索引用)+ romaji を付与 (= MADB 504 公式ヨミ。 無い著者は素のまま)
    o["authors"] = [enrich_author(w) for w in writers]
    o["original_authors"] = [enrich_author(x) for x in originals]
    # ★巻書誌の役割付きクレジットで原作者抜け・作画者の役割を直す(2026-10-04 ゴブリンスレイヤー型)。
    #   著者override(下)より前 = 頁単位の手の上書きが常に勝つ。
    _rc_add, _rc_fix = _role_credit_fix(
        o, [v.get("isbn13") for ed in editions for v in (ed.get("volumes") or []) if v.get("isbn13")])
    if _rc_add or _rc_fix:
        _ROLE_FIX_STATS["pages"] += 1
        _ROLE_FIX_STATS["added"] += _rc_add
        _ROLE_FIX_STATS["fixed"] += _rc_fix
    # 副次クレジット(編集/監修/訳/装丁/解説/企画/協力 等)= 表示+検索用、 著者でない
    creds = get_author_credits(series_row.get("series_key", ""))
    if creds:
        o["credits"] = creds

    # ★著者override適用(slug単位・confident分のみ。 writer=原作→original_authors / artist・writer_artist→authors)
    _apply_author_override(o)

    # publisher: 種3 → 旧 yml の 優先で 取得、 master 未定義なら 旧 yml に fallback
    pub_cand = (seed3 or {}).get("publisher") or src_yml.get("publisher")
    if pub_cand and valid_pubs and pub_cand not in valid_pubs:
        pub_cand = src_yml.get("publisher", pub_cand)
    o["publisher"] = pub_cand or "(unknown)"

    # magazine: 種3 由来は AI fill で 旧 master key と 揃ってない 可能性
    # master 未定義時は 旧 yml に fallback、 それでも未定義なら brand から推定、
    # 最後に null
    mag_cand = (seed3 or {}).get("magazine") or src_yml.get("magazine")
    # ★2026-12-12 ユーザ裁定②A: 種3 の誌名は強い根拠に同じ誌が在る時だけ使う。無ければ**空欄**
    #   (レーベル名からの推定でも埋めない=推定表は粗い: 20世紀少年 スピリッツ→ビッグコミック 等。dry-run で227頁が別の値に化けた)
    #   ★同日の是正: 種3 の値が連載誌一覧のキーでない(「週刊少年ジャンプ」の生表記・未登録キー)時は
    #   元から表示に使われず下の旧yml→レーベル推定へ落ちていた = 裁定の対象外(推定も止めない)。
    #   これを外していなかったため BLUE DRAGON ラルΩグラド(強い根拠=ジャンプ)等が空欄に化けた。
    _s3_mag_dropped = False
    _ev = _MAG_STRONG.get(o["slug"]) or _MAG_STRONG.get(_slug_override(o["slug"])) or set()
    if (seed3 or {}).get("magazine") and mag_cand == seed3.get("magazine") \
            and (not valid_mags or mag_cand in valid_mags):
        if mag_cand not in _ev:
            mag_cand = src_yml.get("magazine")
            _s3_mag_dropped = True
    if mag_cand and valid_mags and mag_cand not in valid_mags:
        old_mag = src_yml.get("magazine")
        mag_cand = old_mag if old_mag and old_mag in valid_mags else None
    # brand → magazine 推定 (= 種3 fill 漏れ 補完)。★当たりを確かめた誌×時期か、強い根拠に同じ誌が在る時だけ(2026-12-25)
    if not mag_cand and not _s3_mag_dropped:
        mag_cand = infer_magazine_from_brand(editions, valid_mags, _ev)
    # ★magazine-corrections(2026-08-07): 外部権威で確認した誤記を最優先で上書き(種3不変)
    _mc = _MAG_CORR.get(o["slug"])
    if _mc and _mc.get("magazine"):
        if not valid_mags or _mc["magazine"] in valid_mags:
            mag_cand = _mc["magazine"]
        else:
            print(f"  ! magazine-corrections: {o['slug']} の {_mc['magazine']} は "
                  f"data/magazines.yml 未登録=無視", file=sys.stderr)
    o["magazine"] = mag_cand

    # ★"other"は出荷しない(2026-07-13 ユーザ裁定: 意味がないカテゴリ。不明=キー自体を出さない=UI非表示)
    # ★既定 "shounen" は廃止(2026-11-27 ユーザ裁定): 根拠の無い頁を少年で埋めない。不明は空のまま
    #   一覧(scripts/_demographic-worklist.py)に載せ、後から調べて imprint-demographic.yml へ。
    _demo = (seed3 or {}).get("demographic") or src_yml.get("demographic")
    if _demo and _demo != "other":
        o["demographic"] = _demo
    else:
        o.pop("demographic", None)

    # genres: 種3 由来 keys を validate
    # ★"other"は出荷しない(2026-07-13 ユーザ裁定: 意味がないカテゴリ。不明=空=索引ガードも空を許容)
    genres_cand = (seed3 or {}).get("genres") or src_yml.get("genres") or []
    genres_cand = [g for g in genres_cand if g != "other"]
    if valid_gens:
        filtered = [g for g in genres_cand if g in valid_gens]
        if not filtered:
            filtered = [g for g in (src_yml.get("genres") or []) if g != "other" and g in valid_gens]
        genres_cand = filtered
    o["genres"] = genres_cand

    # synopsis: ★種3 の AI 生成文は使わない(ユーザ指示 2026-05-31)。
    #   種a description の和訳を enrich(anilist_id)経由で join。 無ければ空(=消去)。
    o["synopsis"] = ""

    # anime / alternative_titles
    anime_adapted = (seed3 or {}).get("anime_adapted")
    if anime_adapted is None:
        anime_adapted = src_yml.get("anime_adapted")
    if anime_adapted is not None:
        o["anime_adapted"] = anime_adapted
    if "anime_first_year" in src_yml:
        o["anime_first_year"] = src_yml["anime_first_year"]

    # alt_en 優先順: 種3 (= ユーザ手動修正) > 種3 で明示削除 (= en: null) > db-v2 (= 種1直) > src_yml
    # L3 計画 Phase C: 旧 logic は 種3 を 全く参照せず、 _fix-seed3-en-values.py 修正が 永久 未反映 bug。
    seed3_alt = (seed3 or {}).get("alternative_titles") or {}
    src_alt = src_yml.get("alternative_titles") or {}
    db_alt_en = series_row["title_official_en"]

    # 種3 で 「en: null」 明示 = 削除意思 (= ranma 等)
    if "en" in seed3_alt and seed3_alt.get("en") is None:
        merged_alt = {k: v for k, v in seed3_alt.items() if v is not None}
    else:
        merged_alt = dict(src_alt)
        # 種3 値で 上書き (= ユーザ手動修正 を 最優先)
        for k, v in seed3_alt.items():
            if v is not None:
                merged_alt[k] = v
        # db-v2 alt_en fallback (= 種3/旧 yml に en なければ)
        if db_alt_en and "en" not in merged_alt:
            merged_alt["en"] = db_alt_en

    if merged_alt:
        o["alternative_titles"] = merged_alt

    if "awards" in src_yml:
        o["awards"] = src_yml["awards"]
    if series_row["qid"]:
        o["wikidata_qid"] = series_row["qid"]
    if "wikipedia_url" in src_yml:
        o["wikipedia_url"] = src_yml["wikipedia_url"]

    o["editions"] = [clean_edition(ed) for ed in editions]

    # work-level publisher (設計b): 全版の社キー distinct + 代表(最多巻の社キー)。
    # 種2 ISBN由来を最優先。 1社も解決できない時のみ L1597 の seed3/src fallback を残す。
    from collections import Counter as _C
    _pv = _C()
    for ce in o["editions"]:
        k = pub_key_of(ce.get("publisher"))
        if k:
            _pv[k] += len(ce.get("volumes", []))
    if _pv:
        o["publishers"] = sorted(_pv)
        o["publisher"] = _pv.most_common(1)[0][0]  # 代表 = 最多巻のキー
    else:
        o["publishers"] = []
    # ★edition-override (= 教育系の年代版分離/NDL補完の本番durability。 最終確定 editions/著者を置換)
    # ★キーは公開slug(規約)。slug-override頁では o["slug"]=SRC stemのため _slug_override で
    #   公開slugに変換してから引く(2026-08-17 ふしぎな少年-1978で実踏=3412行と同じ罠の別現場。
    #   後方互換でSRC stem直キーもfallbackで引く)
    _eov = (_load_edition_overrides().get(_slug_override(o["slug"]))
            or _load_edition_overrides().get(o["slug"]))
    if _eov:
        if _eov.get("editions"):
            _eov_pubs = [ed.get("publisher") for ed in _eov["editions"]]
            o["editions"] = [clean_edition(ed) for ed in _eov["editions"]]
            # ★ISBN から社名を引けない版は、seed に書いた社名を使う(2026-12-24: 秋田書店 1982 等で空欄になった)。
            #   和文の社名だけ=内部キー(kadokawa 等)は出さない。
            for _oe, _op in zip(o["editions"], _eov_pubs):
                if not _oe.get("publisher") and _op and re.search(r"[ぁ-んァ-ヶ一-龥]", _op):
                    _oe["publisher"] = _op
        # ★年の明示指定(override直書き)最優先=再版edition混在で連載期間が化ける時の確定手段。
        #   ★editions有無を問わず適用(2026-07-09: あしたのジョー=1968連載だがMANGALは1972再版のみ保有→year単独overrideで是正)。
        #   (ヤマトひおあきら版: 原作連載1974-83だがMF文庫再版2005が混じり年が化けた 2026-07-08)
        if _eov.get("year_started") is not None:
            o["year_started"] = _eov["year_started"]
            o["year_ended"] = _eov.get("year_ended")
        # ★出版年の是正: editions確定時かつ年明示無し時のみ、交差しないなら再計算
        #   (上杉謙信: 種2由来1969-2004 vs 確定巻2005-2006=交差なし→再計算。
        #    タッチ: 1981-1987は確定巻1981-2013と交差→連載年を保持=復刻年で延ばさない 2026-07-07)
        if _eov.get("editions") and _eov.get("year_started") is None:
            _yrs = [int(str(v["release_date"])[:4]) for ed in o["editions"] for v in (ed.get("volumes") or [])
                    if v.get("release_date") and str(v["release_date"])[:4].isdigit()]
            if _yrs:
                _ys, _ye = o.get("year_started"), o.get("year_ended")
                _cur = (_ys or 9999, _ye or _ys or 9999)
                if _cur[1] < min(_yrs) or _cur[0] > max(_yrs):
                    o["year_started"] = min(_yrs)
                    if _ye is not None or o.get("status") == "completed":
                        o["year_ended"] = max(_yrs)
        # ★title/kana override(2026-07-10 ToHeart2族: latin書誌題クラスタの頁を正題で建てる。
        #   kanaは必ずNDL/楽天ヨミ確証を添えること=捏造禁止)
        if _eov.get("title"):
            o["title"] = _eov["title"]
        if _eov.get("title_kana"):
            o["title_kana"] = _eov["title_kana"]
            # ★ヨミだけ直した頁のローマ字が旧ヨミ(=作者名のヨミ等)のまま残っていた(仕様書 問題9・
            #   2026-12-11 実測167頁)。title_romaji の明示が無ければ直したヨミから作り直す
            if not _eov.get("title_romaji"):
                o["title_romaji"] = romanize_kana(_strip_pua(_eov["title_kana"])) or o["title_romaji"]
        if "title_en" in _eov:
            # ★英語の題(2026-12-26): 種1の併記題は1冊ぶんの題なので、巻番号やシリーズ名が付いた物が在る
            #   (「Kirby of the Stars 2」「Yumi Tada best 4」)。書いた題に替える / null = 出さない。
            _alt = {k: v for k, v in (o.get("alternative_titles") or {}).items() if k != "en"}
            if _eov["title_en"]:
                _alt["en"] = _eov["title_en"]
            if _alt:
                o["alternative_titles"] = _alt
            else:
                o.pop("alternative_titles", None)
        if _eov.get("title_romaji"):
            o["title_romaji"] = _eov["title_romaji"]
        # ★subtitle override(2026-09-03 王様の仕立て屋 4部分割): 副題は種3curate/種2代表行由来のため、
        #   1頁に複数シリーズが同居していた頁を部ごとに分けると**別の部の副題が残る**
        #   (第1部の頁に第2部「サルトリア・ナポレターナ」が出ていた)。空文字=副題を消す
        #   (題名側に部名を含める頁=フィオリ式で二重表示になるため)。title override と同型の opt-in。
        if "subtitle" in _eov:
            if _eov["subtitle"]:
                o["subtitle"] = _eov["subtitle"]
                if _eov.get("subtitle_kana"):
                    o["subtitle_kana"] = re.sub(r"[\s　]+", "", _eov["subtitle_kana"])
            else:
                o.pop("subtitle", None)
                o.pop("subtitle_kana", None)
        if _eov.get("publisher"):
            o["publisher"] = _eov["publisher"]
            o["publishers"] = _eov.get("publishers") or [_eov["publisher"]]
        if _eov.get("demographic"):
            # ★分野(demographic)override(2026-08-10 赤と黒型: 種3のAI fillがBL/大人向け文学まんがを児童と誤付与)
            o["demographic"] = _eov["demographic"]
        if _eov.get("authors"):
            o["authors"] = [enrich_author(a) for a in _eov["authors"]]
        if _eov.get("original_authors") is not None:
            # ★空リスト[]=原作クレジット全消去も有効(2026-07-10 高橋K: 混入クラスタ由来のGoRA等を剥がす)
            o["original_authors"] = [enrich_author(a) for a in _eov["original_authors"]]
        if _eov.get("credits"):
            o["credits"] = [{"name": c["name"], "role": c.get("role", "編集")} for c in _eov["credits"] if c.get("name")]
        if _eov.get("related_pin"):
            o["related_pin"] = list(_eov["related_pin"])
    # ★isbn-fill (= ガラスの仮面型: ISBN欠け巻へ確証済み現行刷ISBNを補充。空欄のみ・上書き禁止)
    #   ★2026-09-06 拡張(ユーザ発見の同ISBN二重巻の是正用。どちらも**現在値を名指しした時だけ**効く=だろう運転禁止):
    #     replaces: '<いまの誤ISBN>'    … 一致した時だけ isbn13 を上書き(空欄禁止の例外)
    #     drop_if_isbn: '<いまのISBN>'  … 一致した時だけその巻行を削除(他巻とISBNが重複した幽霊行の始末)
    _fills = _load_isbn_fill().get(o["slug"])
    if _fills:
        _fmap = {(f["edition"], f["number"]): f for f in _fills}
        for _ed in o.get("editions") or []:
            _keep = []
            for _v in _ed.get("volumes") or []:
                _f = _fmap.get((_ed.get("type"), _v.get("number")))
                _cur = str(_v.get("isbn13") or "")
                if _f and _f.get("drop_if_isbn") and _cur == str(_f["drop_if_isbn"]):
                    continue  # 幽霊行(同ISBNが別巻に在る)を落とす
                if _f and _f.get("replaces") and _cur == str(_f["replaces"]):
                    _v["isbn13"] = str(_f["isbn13"])
                    if _f.get("release_date"):
                        _v["release_date"] = _norm_date(_f["release_date"])
                    _cov3 = get_cover_override()
                    _ck3 = _norm_isbn(_v["isbn13"])
                    _v["cover_url"] = ((_norm_cover_ex(_cov3[_ck3]) if _ck3 in _cov3 else _cover_for(_v["isbn13"])) or None)
                _keep.append(_v)
            _ed["volumes"] = _keep
        for _ed in o.get("editions") or []:
            for _v in _ed.get("volumes") or []:
                _f = _fmap.get((_ed.get("type"), _v.get("number")))
                if _f and not _v.get("isbn13"):
                    _v["isbn13"] = str(_f["isbn13"])
                    if _f.get("release_date"):
                        _v["release_date"] = _norm_date(_f["release_date"])
                    if not _v.get("cover_url"):
                        _cov2 = get_cover_override()
                        _ck2 = _norm_isbn(_v["isbn13"])
                        _v["cover_url"] = ((_norm_cover_ex(_cov2[_ck2]) if _ck2 in _cov2 else _cover_for(_v["isbn13"]))
                                           or None)
    # ★単独版の deluxe 降格(2026-09-06 ユーザ指摘「BLで、1つしか無いのに"デラックス版"を自称する
    #   通常版がある」)。実体は **レーベル名**(KCデラックス/ビーボーイコミックスデラックス/
    #   ジャンプ・コミックスデラックスなど)で、豪華版ではない。版が1本しか無い頁でこれを
    #   「デラックス版」タブとして出すと、読者は「どこかに通常版がある」と誤解する(実測787頁)。
    #   ★★必ず isbn-fill の**後**に置く: isbn-fill.json のキーは (edition_type, number) で、
    #     これらの頁の既存エントリは edition="deluxe" で書かれている。先に降格するとキーが外れて
    #     **補充済みのISBNが13冊消えた**(2026-09-06 reflectの減少ゲートが検出)。
    #   ★版が1本だけの時だけ降格する= 何も隠せない(比較対象が無い)ので安全。imprint(実レーベル名)は残す。
    #   ★2026-12-28: 版の割り当て表でデラックスの版だけが2つ以上のタブに分かれた頁も同じ(主の版 = 「デラックス版」の名前のままの版を通常版に)。
    _eds1 = o.get("editions") or []
    _split1 = [e.pop("_run_split", None) for e in _eds1]
    if _eds1 and all(e.get("type") == "deluxe" for e in _eds1) and (len(_eds1) == 1 or any(_split1)):
        _main1 = _eds1[0] if len(_eds1) == 1 else next((e for e in _eds1 if e.get("label") in (None, "", "デラックス版")), None)
        if _main1 is not None:
            _main1["type"] = "standard"
            if not _main1.get("label") or _main1.get("label") == "デラックス版":
                _main1["label"] = "通常版"
    return o


def build_artbook(
    con: sqlite3.Connection,
    series_key: str,
    meta: dict,
    sid: int,
    group_sids: list[int],
    seed3: dict,
) -> dict | None:
    """画集 (ArtBook) dict を build (= 設計 §1-3)。 漫画と別軽量型: editions を持たず
    volumes 直下。 volumes は通常 Volume と同形 = 書影・アフィリンクが同じ仕組みで効く。

    ★slug は暫定 `artbook-<sid>` (= 一意・決定的)。 ローマ字 slug 生成器が未実装(GO待ち=
      pending_slug_generator)なため。 art-books.v2 は再生成中間物で production を固定しない。
    ★linked_works は build/表示段 (step5) で計算 (= 作画家→漫画 slug 群)。 ここでは空。
    """
    editions = get_editions_with_volumes(con, group_sids)
    # ★種4補完(画集にも取込もれ巻がある=INTRON DEPOT等。manga経路と同じsupp_mapを合流 2026-07-07)
    supp_map = get_supplement_vols(con)
    supp_flat = []
    for _sid in group_sids:
        for sv in supp_map.get(_sid, []):
            supp_flat.append({k: v for k, v in sv.items() if not k.startswith("_")})
    if not editions and not supp_flat:
        return None
    # 全 edition の volumes を集約 → ISBN dedup → 発売日順 → 1..N 連番 (画集は版分岐が薄い)
    seen_isbn: set[str] = set()
    flat: list[dict] = []
    for ed in (editions or []):
        for v in ed["volumes"]:
            isbn = _norm_isbn(v.get("isbn13"))
            if isbn and isbn in seen_isbn:
                continue
            if isbn:
                seen_isbn.add(isbn)
            flat.append(v)
    for v in supp_flat:  # 種4巻(既存ISBNはdedupで弾く)
        isbn = _norm_isbn(v.get("isbn13"))
        if isbn and isbn in seen_isbn:
            continue
        if isbn:
            seen_isbn.add(isbn)
        flat.append(v)
    if not flat:
        return None
    flat.sort(key=lambda v: (v.get("release_date") or "9999-99", v.get("number") or 0,
                             _norm_isbn(v.get("isbn13"))))
    # ★同じ月に ISBN つきの同じ本が在る時、ISBN も巻の名も無い控えは二重なので出さない(2026-12-27 セラフィック・フェザー)
    _ym = {str(v.get("release_date"))[:7] for v in flat if _norm_isbn(v.get("isbn13"))}
    flat = [v for v in flat if _norm_isbn(v.get("isbn13")) or v.get("volume_label")
            or str(v.get("release_date"))[:7] not in _ym]
    volumes = []
    for i, v in enumerate(flat, start=1):
        cv = clean_vol(v)
        cv["cover_url"] = _norm_cover_ex(cv.get("cover_url"))   # 漫画の頁と同じ大きさの画像にそろえる
        cv["number"] = i
        volumes.append(cv)

    row = con.execute("SELECT * FROM series WHERE id=?", (sid,)).fetchone()
    cols = [d[0] for d in con.execute("SELECT * FROM series WHERE id=?", (sid,)).description]
    series_row = dict(zip(cols, row)) if row else {}

    s3 = seed3.get(series_key) or {}
    # ★art-books.yml の title 上書き(MADB誤parse是正)を最優先 → seed3 → 種2。
    title = _strip_pua((meta.get("title") or s3.get("title") or series_row.get("title") or "").strip())
    corr = load_furigana_corrections().get(series_key) or {}
    raw_kana = meta.get("title_kana") or corr.get("title_kana") or series_row.get("title_kana") or ""
    title_kana = _strip_pua(re.sub(r"[\s　]+", "", raw_kana)) if raw_kana else ""

    years = [int(v["release_date"][:4]) for v in volumes
             if v.get("release_date") and len(v["release_date"]) >= 4 and v["release_date"][:4].isdigit()]
    qid = series_row.get("qid")

    # 分かち書きフリガナ (= slug生成用)。 NDL spaced 由来 seed。 整合性(nospace==title_kana)確認済。
    seg = get_art_book_segmented().get(series_key)
    o: dict = {
        "slug": f"artbook-{sid}",   # ★暫定 (= 一意決定的、 最終 slug 規則は §6 未決)
        "category": "画集",
        "title": title,
        "title_kana": title_kana,
        "title_romaji": "",          # ★ローマ字化生成器 未実装 (GO待ち)
        "artist": meta.get("artist") or "",
        "adult": bool(meta.get("adult")),
        "linked_works": [],          # ★step5 で計算
        "publisher": series_row.get("publisher_key") or None,
        "year": min(years) if years else None,
        "volumes": volumes,
    }
    if seg:
        o["title_kana_segmented"] = seg
    if meta.get("multi_artist"):
        o["multi_artist"] = True
    if qid and re.fullmatch(r"Q\d+", str(qid)):
        o["wikidata_qid"] = str(qid)
    return o


def load_master_keys() -> tuple[set, set, set]:
    """data/magazines.yml + publishers.yml + genres.yml の 有効 key set を返す。"""
    pub_yml = ROOT / "data" / "publishers.yml"
    mag_yml = ROOT / "data" / "magazines.yml"
    gen_yml = ROOT / "data" / "genres.yml"
    pubs, mags, gens = set(), set(), set()
    if pub_yml.exists():
        with pub_yml.open("r", encoding="utf-8") as f:
            d = _yload(f) or {}
        pubs = set(d.keys())
    if mag_yml.exists():
        with mag_yml.open("r", encoding="utf-8") as f:
            d = _yload(f) or {}
        mags = set(d.keys())
    if gen_yml.exists():
        with gen_yml.open("r", encoding="utf-8") as f:
            d = _yload(f) or {}
        gens = set(d.keys())
    return pubs, mags, gens


def main():
    print(f"loading {SEED3} ...", file=sys.stderr)
    seed3 = load_seed3()
    print(f"  entries: {len(seed3)}", file=sys.stderr)

    valid_pubs, valid_mags, valid_gens = load_master_keys()
    print(
        f"  master keys: pubs={len(valid_pubs)} mags={len(valid_mags)} gens={len(valid_gens)}",
        file=sys.stderr,
    )

    con = sqlite3.connect(DB)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    # 既存 v2 dir clean (= --only 時は 全削除せず 該当ページのみ後で上書き)
    # ★Windows: Defender 即時スキャン等で一時ロック(WinError 32)→ リトライ
    if not ONLY_SLUGS:
        import time as _t
        for p in OUT_DIR.glob("*.yml"):
            for _attempt in range(5):
                try:
                    p.unlink()
                    break
                except FileNotFoundError:
                    break          # 既に削除済 = OK
                except PermissionError:
                    _t.sleep(0.3)
            else:
                print(f"  [warn] unlink失敗(ロック継続) skip: {p.name}", file=sys.stderr)
    else:
        print(f"[--only] 対象 slug: {sorted(ONLY_SLUGS)} (= 他ページ温存)", file=sys.stderr)

    # step A: 親 series 検出 map
    print("[step A] 親 series 検出 中 ...", file=sys.stderr)
    parent_map = build_parent_map(con)
    print(f"  検出 spinoff series 数: {len(parent_map)}", file=sys.stderr)
    # ★series-keep: spinoff誤判定で消える独立作をslugで救済(=独立ページ化)。data/seeds/series-keep.yml
    _SPINOFF_KEEP = set()
    _skp = ROOT / "data" / "seeds" / "series-keep.yml"
    if _skp.exists():
        for _e in (yaml.safe_load(_skp.read_text(encoding="utf-8")) or {}).get("keep", []):
            if isinstance(_e, str): _SPINOFF_KEEP.add(_e)
            elif isinstance(_e, dict) and _e.get("slug"): _SPINOFF_KEEP.add(_e["slug"])
    print(f"  series-keep(spinoff救済): {len(_SPINOFF_KEEP)} slug", file=sys.stderr)

    # adult_us(米基準フラグ)= 種a isAdult な series_key + sid→series_key 逆引き
    adult_us_keys = _load_adult_us_map()
    sid2key = {sid: sk for sid, sk in con.execute("SELECT id, series_key FROM series")}
    adult_us_pages = 0
    print(f"  adult_us(種a isAdult)map: {len(adult_us_keys):,} series_key", file=sys.stderr)
    # AniList enrich(productionization)= series_key → {anilist_id, synonyms, genres_anilist, tags}
    enrich_map = _load_anilist_enrich_map()
    enrich_pages = 0
    status_demote_pages = {"anilist": 0, "booklive": 0, "stale24": 0, "stale12": 0}
    status_reopen_pages = 0
    print(f"  anilist enrich map: {len(enrich_map):,} series_key", file=sys.stderr)
    # synopsis 和訳 map = {anilist_id(str): ja}。 種a description の日本語要約。
    # ★git追跡 seed(高価なAI生成物=種3と同格で永続化。 旧.cache から移行 2026-06-02)。
    _syn_path = ROOT / "data" / "seeds" / "synopsis-ja.json"
    synopsis_ja = json.loads(_syn_path.read_text(encoding="utf-8")) if _syn_path.exists() else {}
    synopsis_pages = 0
    print(f"  synopsis 和訳 map: {len(synopsis_ja):,} anilist_id", file=sys.stderr)
    # ★新刊用 slug-key synopsis(distill AI要約)= anilist_id未マッチの新作に効かせる
    _synslug_path = ROOT / "data" / "seeds" / "distill-synopsis-2026.json"
    synopsis_slug = json.loads(_synslug_path.read_text(encoding="utf-8")) if _synslug_path.exists() else {}
    if "out" in synopsis_slug:
        synopsis_slug["out-mizutamakoto"] = synopsis_slug["out"]  # 同名別作の別slug
    print(f"  synopsis slug map(新刊): {len(synopsis_slug):,} slug", file=sys.stderr)
    # ★新刊著者の統合修正 seed = 再パース済authors(連結著者の分割・役割分離・&デコード)で上書き(再promote durability。 種2不変のまま表示是正)
    _arp_path = ROOT / "data" / "seeds" / "author-reparse-2026.json"
    author_reparse = json.loads(_arp_path.read_text(encoding="utf-8")) if _arp_path.exists() else {}
    author_reparse_pages = 0
    print(f"  著者修正 map(新刊): {len(author_reparse):,} slug", file=sys.stderr)
    # ★巻ISBN除去 = slug単位で過剰統合により混入した別作の巻を除去(docs/overmerge-6-investigation.md)。
    #   ★グローバル除外と違いslug単位=同ISBNが正しい別ページには残る([[feedback_dont_repeat_regrouping_error]])。
    _vex_path = VEX_YML
    volume_exclude = {}
    if _vex_path.exists():
        for _e in (yaml.safe_load(_vex_path.read_text(encoding="utf-8")) or {}).get("excludes", []):
            if _e.get("slug") and _e.get("isbn13"):
                volume_exclude.setdefault(_e["slug"], set()).add(_norm_isbn(_e["isbn13"]))
    volume_exclude_pages = 0
    print(f"  巻ISBN除去 map: {len(volume_exclude)} slug", file=sys.stderr)
    # ★版分離 canonical seed (golgo/釣りバカ等の版混在を Wikipedia確定版で上書き)
    edition_canonical = get_edition_canonical()
    edition_canonical_pages = 0
    print(f"  版canonical map: {len(edition_canonical)} slug", file=sys.stderr)
    # ★版付加 seed (extra-editions.yml = 既存版に触れず版を末尾追加。手塚全集タブ等)
    extra_editions_map = get_extra_editions()
    extra_editions_pages = 0
    print(f"  版付加 map: {len(extra_editions_map)} slug", file=sys.stderr)
    # ★数値/bool風の文字列(著者「029」等)を強制引用(JS yaml誤読=schema違反404を封鎖)
    import re as _re_q
    _NUMLIKE_Q = _re_q.compile(r"^[-+]?(\d[\d_]*|\d*\.\d+([eE][-+]?\d+)?|0x[0-9a-fA-F]+|0o[0-7]+)$")
    def _str_rep_q(dumper, data):
        if _NUMLIKE_Q.match(data) or data.lower() in ("true", "false", "null", "yes", "no", "on", "off", "~"):
            return dumper.represent_scalar("tag:yaml.org,2002:str", data, style="'")
        return dumper.represent_scalar("tag:yaml.org,2002:str", data)
    yaml.add_representer(str, _str_rep_q)
    # ★キャッチコピー map = {slug: copy}。 高価なAI生成物(別案トーン)=種3同格でgit永続化。
    #   slug キー(=作品ページ単位)。 あらすじ素材から生成、 「わからないものは埋めない」。
    _catch_path = ROOT / "data" / "seeds" / "catch-ja.json"
    catch_map = json.loads(_catch_path.read_text(encoding="utf-8")) if _catch_path.exists() else {}
    catch_pages = 0
    # ★synopsis(slugキー)seed = enrich-catch-synopsis skill用(2026-07-06。anilist synopsis-jaとは別系=非AniList作品向け)
    _synslug_path = ROOT / "data" / "seeds" / "synopsis-slug-ja.json"
    synslug_map = json.loads(_synslug_path.read_text(encoding="utf-8")) if _synslug_path.exists() else {}
    synslug_pages = 0
    # ★AniList和訳あらすじの頁遮断(2026-12-05 こわい本型): 1つの anilist_id を複数頁が共有すると、
    #   和訳あらすじ(aidキー)が別の本の頁にも同じ文で出る。 本体でない頁を遮断表で止める
    #   (anilist_id/ジャンル/タグは付けたまま=あらすじだけ)。 表は _gen-anilist-synopsis-block.py が作る。
    _synblock_path = ROOT / "data" / "seeds" / "anilist-synopsis-block.json"
    synopsis_block = set(json.loads(_synblock_path.read_text(encoding="utf-8"))) if _synblock_path.exists() else set()
    synopsis_block_pages = 0
    # ★アニメ化フラグ否定override(2026-08-11): 種3のAI fillが実写化等を誤ってtrueにした頁の打ち消し。
    #   slugキー(=SRC stem)。適用は enrich union の直前=AniListに関係が登録されればtrueへ自動復帰(自己修復)。
    _animeov_path = ROOT / "data" / "seeds" / "anime-adapted-overrides.yml"
    try:
        _animeov = yaml.safe_load(_animeov_path.read_text(encoding="utf-8")) or {}
    except FileNotFoundError:
        _animeov = {}
    anime_override_false = set(str(s) for s in (_animeov.get("false_slugs") or []))
    # ★2026-12-26 false_always: AniList の関係には向きが無い(漫画→アニメ も アニメ→漫画 も ADAPTATION)ので、
    #   アニメや小説が先の漫画は、false_slugs に書いても下の enrich union で印が戻る。ここに書いた頁は戻さない。
    anime_false_always = set(str(s) for s in (_animeov.get("false_always") or []))
    anime_override_pages = 0
    # ★アニメ化フラグ×季節データ(2026-12-12 ④裁定): アニメ化コーナー(anime-season-links.jsonl =
    #   AniList季節+アニメイトタイムズ+裁定accept)に結線済みの頁は旗も立てる(コーナーに居るのに頁に
    #   印が無い食い違い=152頁の是正)。 ラノベ原作の漫画版はAniListのアニメ関係が原作小説側に付くため
    #   enrich union では届かない。 override(false_slugs)より後に適用=結線があれば true(自己修復)。
    #   キー=SRC stem(_anime-season-join.py の map がファイル名)。 誤結線は accepts の slug:null で止める。
    _season_links_path = ROOT / "data" / "seeds" / "anime-season-links.jsonl"
    anime_season_slugs = set()
    if _season_links_path.exists():
        for _l in _season_links_path.read_text(encoding="utf-8").splitlines():
            try:
                _s = json.loads(_l).get("slug")
            except Exception:
                continue
            if _s:
                anime_season_slugs.add(str(_s))
    anime_season_pages = 0
    print(f"  catch コピー map: {len(catch_map):,} slug", file=sys.stderr)

    # 作品(work)Wikidata QID map = {anilist_id(str): {"qid","label"}}。
    #   ★AniList漫画ID(P8731)経由で一意取得=誤joinゼロ。 著者QID(series.qid)とは別物。
    _wq_path = ROOT / ".cache" / "work-qid-map.json"
    work_qid = json.loads(_wq_path.read_text(encoding="utf-8")) if _wq_path.exists() else {}
    work_qid_pages = 0
    print(f"  作品QID map: {sum(1 for v in work_qid.values() if v):,} anilist_id", file=sys.stderr)

    # ★他言語名(2026-10-19 らんま型): AniList公式英題+Wikidata言語別ラベル+AniList別名(文字種判定)。
    #   ★AIが埋めた英題(_fills)は使わない(ユーザ裁定A1)。 全頁に other_names を書く(空でも [] = 処理済みの印)。
    other_names_src = _other_names.Sources()
    other_names_pages = 0
    print(f"  他言語名の出所: {other_names_src.summary()}", file=sys.stderr)

    # 著者ゼロ補完 map = {anilist_id(str): {authors:[{name,role}], original_authors:[name]}}。
    #   ★AniList staff から原作/作画を厳密分離(_build-author-fill-map.py)。
    _af_path = ROOT / ".cache" / "author-fill-map.json"
    author_fill = json.loads(_af_path.read_text(encoding="utf-8")) if _af_path.exists() else {}
    author_fill_pages = 0
    print(f"  著者補完 map(AniList): {len(author_fill):,} anilist_id", file=sys.stderr)

    # MADB再導出の安全fallback = {series_key: {authors,original_authors}}。
    #   ★AniList無しの著者ゼロ用。 外国名除去後の単独日本語著者のみ(原作者誤主著/汚染を回避)。
    _afm_path = ROOT / ".cache" / "madb-author-fill-safe.json"
    author_fill_madb = json.loads(_afm_path.read_text(encoding="utf-8")) if _afm_path.exists() else {}
    author_fill_madb_pages = 0
    print(f"  著者補完 map(MADB安全): {len(author_fill_madb):,} series_key", file=sys.stderr)

    # 雑誌 drop(cm105 雑誌マスター準拠)= series_key 集合。 雑誌は作品でないため除外。
    _mag_path = ROOT / "data" / "seeds" / "magazines-drop.yml"
    mag_drop_keys = set()
    if _mag_path.exists():
        for e in (yaml.safe_load(_mag_path.read_text(encoding="utf-8")) or {}).get("magazines", []):
            if e.get("series_key"):
                mag_drop_keys.add(e["series_key"])
    print(f"  雑誌drop(cm105): {len(mag_drop_keys):,} series_key", file=sys.stderr)

    # 非漫画 drop(= 外国語版/壊れ書誌。 series_key で除外。 種2/種3 不変。 2026-06-02)。
    _nm_path = ROOT / "data" / "seeds" / "non-manga-drop.yml"
    non_manga_keys = set()
    if _nm_path.exists():
        for e in (yaml.safe_load(_nm_path.read_text(encoding="utf-8")) or {}).get("non_manga", []):
            if e.get("series_key"):
                non_manga_keys.add(e["series_key"])
    print(f"  非漫画drop(外国版/壊れ): {len(non_manga_keys):,} series_key", file=sys.stderr)

    # ★画集 = 漫画と別カテゴリ・別ストリーム。 manga.v2 から除外し art-books.v2 へ別出力。
    art_books = load_art_books()
    art_book_keys = set(art_books.keys())
    print(f"  画集(別ストリーム): {len(art_book_keys):,} series_key / 混在ISBN除外 {len(get_art_book_exclude_isbn())} 件", file=sys.stderr)

    # ★成年ネット(defense-in-depth、 2026-06-13)。 成年判定は slug-apply-prep の
    #   ゲートが第一線だが、 promote は data/manga を信頼して emit するだけで独立チェックが
    #   無かった = 5月の漏れ(2,233頁)の構造的根因。 data/manga がゲート未通過で再生成
    #   されたり promote 単体実行でも漏れないよう、 ここでも adult_score>=3 を弾く
    #   (override force非adult は除外)。 現データはクリーンなので実質no-op = 安全網。
    _adult_net_ovr = _load_adult_overrides()
    _adult_net_force = _load_adult_force()

    stats = {"total": 0, "regenerated": 0, "not_found_in_db": 0,
             "no_editions": 0, "dropped_spinoff_old": 0,
             "dropped_non_manga": 0, "dropped_art_book": 0}
    written_slugs: set = set()  # 今回のrunで種2側から実際に書いた頁(preorder自己retire判定用)
    not_found = []
    dropped = []
    dropped_non_manga = []

    # ★源頁は2箇所: data/manga(gitignore=このPC限り) + data/seeds/source-pages(★git追跡=恒久)。
    #   2026-07-25: 取りこぼし頁化で作った源頁が data/manga だと git clean/別PCで消える
    #   ([[orphan_series_promote_is_srcpage_driven]])。 新規生成分は必ず後者に置く。
    _src_files = sorted(SRC_DIR.glob("*.yml"))
    _extra_src = ROOT / "data" / "seeds" / "source-pages"
    if _extra_src.is_dir():
        _seen_stems = {p.stem for p in _src_files}
        _src_files += [p for p in sorted(_extra_src.glob("*.yml")) if p.stem not in _seen_stems]
    _SRC_STEMS.update(p.stem for p in _src_files)   # ★_seed_keys の衝突判定用(全源頁=--only でも全件)
    for ypath in _src_files:
        if ONLY_SLUGS and ypath.stem not in ONLY_SLUGS:
            continue
        stats["total"] += 1
        with ypath.open("r", encoding="utf-8") as f:
            src = _yload(f)
        slug = src["slug"]
        if not slug or not str(slug).strip():
            stats["empty_slug"] = stats.get("empty_slug", 0) + 1
            continue                       # 空slug = 出力ファイル名不正(.yml) → skip
        if slug in _PAGE_DEDUP_DROPS:
            stats["dedup_skip"] = stats.get("dedup_skip", 0) + 1
            continue                       # 重複ページ(page-dedup.yml) = canonical 側だけ出力
        if slug in _COMPANY_DROPS:
            stats["dropped_non_manga"] += 1
            dropped_non_manga.append(f"{ypath.name}  会社著者の非漫画(編集部編纂)")
            continue                       # 会社/編集部著者の編集部編纂物(アンソロ/ガイド) = 非漫画
        title = src["title"]
        qid = src.get("wikidata_qid")
        # 漫画以外(アニメの絵を並べた本・ガイドブック・アンソロジー・画集 等)は対象外。 判定表が先(title_word_drop)
        _twd = title_word_drop(ypath.stem, title)
        if _twd:
            stats["dropped_non_manga"] += 1
            dropped_non_manga.append(f"{ypath.name}  title={title}  (= {_twd})")
            continue
        series = find_series(con, slug, title, qid, _skey_override(slug, src.get("_skey")))
        if not series:
            stats["not_found_in_db"] += 1
            not_found.append(f"{ypath.name}  title={title}")
            continue
        # ★成年ネット(defense-in-depth): 成年(adult_score>=3)は本番に出さない。
        #   slug-apply-prep ゲートの第二線(data/manga 汚染・promote単体実行でも漏らさない)。
        if ((series.get("adult_score") or 0) >= 3 and series.get("series_key") not in _adult_net_ovr) \
                or series.get("series_key") in _adult_net_force:
            stats["dropped_adult"] = stats.get("dropped_adult", 0) + 1
            continue
        # 雑誌(cm105マスター準拠)は作品でないため除外
        if series.get("series_key") in mag_drop_keys:
            stats["dropped_non_manga"] += 1
            dropped_non_manga.append(f"{ypath.name}  title={title}  (= 雑誌cm105)")
            continue
        # 非漫画(外国語版/壊れ書誌)を series_key で除外
        if series.get("series_key") in non_manga_keys:
            stats["dropped_non_manga"] += 1
            dropped_non_manga.append(f"{ypath.name}  title={title}  (= 非漫画/外国版)")
            continue
        # ★画集 = 漫画と別カテゴリ。 manga.v2 には絶対出さない (= 別ストリーム art-books.v2 へ)。
        if series.get("series_key") in art_book_keys:
            stats["dropped_art_book"] += 1
            dropped_non_manga.append(f"{ypath.name}  title={title}  (= 画集→art-books.v2)")
            continue
        # 種2 subtitle に隠れた 抜粋本 (= title が本編名 + sub=「○○傑作集」 等) を drop(判定表が先)
        sub = series.get("subtitle") or ""
        _twd = title_word_drop(ypath.stem, title, sub)
        if _twd:
            stats["dropped_non_manga"] += 1
            dropped_non_manga.append(f"{ypath.name}  title={title}  sub={sub}  (= {_twd})")
            continue
        # step A: spinoff 判定 (= 親があれば 子 = spinoff)
        is_spinoff = series["id"] in parent_map
        # ★series-keep: spinoff誤判定で消える独立作(カムイ伝第二部等)をslugで救済(=独立ページ化)
        if is_spinoff and slug in _SPINOFF_KEEP:
            is_spinoff = False
        # ★2026-07-26 ユーザ裁定「未発見の2015年以前は排除は条件としておかしい」:
        #   掲載方針は【版違い=統合 / 続編など独立作品=ページ作成 / コンビニ本=排除】であって、
        #   **発売年で独立作品を落とすのは筋が通らない**。 旧 CUTOFF_YEAR(2015) 判定を撤廃。
        #   実害: ドラゴンボールZ 39巻 / ドカベン スーパースターズ編 53巻 /
        #   シュート!新たなる伝説 35巻 等 **1,499 series** が非掲載だった。
        #   ★親子(parent_map)判定そのものは残す = 将来 巻数比などで真の派生本を弾く土台。
        #   コンビニ本/抜粋本の排除は imprint・題patternが別途担っているのでここでは不要。
        if False:  # 旧: is_spinoff and max_year < CUTOFF_YEAR で drop していた
            pass
        # 同一作品 cluster 分裂 を 検出 (= main + 同qid + 同title orphan)、 全部 merge
        # yml の title_kana を fallback (= db series row の kana が NULL の cases、
        # e.g. id=128570 'ハンター×ハンター' kana=NULL では kana match 効かない)
        merged_series = dict(series)
        if not merged_series.get("title_kana") and src.get("title_kana"):
            merged_series["title_kana"] = src["title_kana"]
        related_ids = find_related_series_ids(con, merged_series)
        editions = get_editions_with_volumes(con, related_ids, ypath.stem)
        if not editions:
            # ★edition-override が editions を持つ頁は skip しない(2026-07-10 忍空2nd stage:
            #   種2実体がリミックス(ムック=filter落ち)のみでも override の確定版で頁を建てる。
            #   override は build_yml 終盤で editions を全置換するので空のまま进めてよい)
            if not (_load_edition_overrides().get(_slug_override(src.get("slug", ""))) or {}).get("editions"):
                stats["no_editions"] += 1
                continue
        # ★cluster-best: merge cluster の title/subtitle variant から最良を merged_series へ
        #   反映(中黒是正 + 代表脱落副題の回収)。 seed3 override は build_yml で優先。
        _apply_cluster_best(con, merged_series, related_ids)
        authors = get_authors(con, series["id"])
        authors = apply_author_corrections(authors, series["series_key"])
        # ★典拠ID8桁切りで合体した作者行は、本のクレジットに載る組の名前へ分け直す(2026-10-20)
        authors = _split_ndla_merged(
            authors, [v.get("isbn13") for ed in editions for v in (ed.get("volumes") or []) if v.get("isbn13")])
        # ★表示名は「その本のクレジット」(ユーザ方針 2026-07-26)。 典拠解決の代表名で上書きしない。
        authors = _apply_book_credit(
            authors, [v.get("isbn13") for ed in editions for v in (ed.get("volumes") or []) if v.get("isbn13")],
            _mangaka_alias(con))
        seed_entry = seed3.get(series["series_key"])
        new_yml = build_yml(src, merged_series, authors, editions, seed_entry,
                            valid_pubs, valid_mags, valid_gens)
        # ★新刊著者の統合修正: 再パース済authorsで上書き(連結→分割・役割分離)。 enrich_authorでヨミ/romaji再付与。
        if _sin(author_reparse, slug):
            arp = _sget(author_reparse, slug)
            if arp.get("authors"):  # 安全: 著者ゼロの seed は触らない
                new_yml["authors"] = [enrich_author(a) for a in arp["authors"]]
                new_yml["original_authors"] = [enrich_author(a) for a in (arp.get("original_authors") or [])]
                if arp.get("credits"):
                    new_yml["credits"] = arp["credits"]
                author_reparse_pages += 1
        _recalc_years = False   # ★volume-exclude / canonical で版が組み直された頁だけ年を再計算する
        # ★巻ISBN除去: 過剰統合で混入した別作の巻を slug 単位で除去(正しい別ページには残る)
        _vex = _sget(volume_exclude, slug)
        if _vex:
            for _ed in (new_yml.get("editions") or []):
                _ed["volumes"] = [v for v in (_ed.get("volumes") or []) if _norm_isbn(v.get("isbn13")) not in _vex]
                for _ver in (_ed.get("versions") or []):
                    _ver["volumes"] = [v for v in (_ver.get("volumes") or []) if _norm_isbn(v.get("isbn13")) not in _vex]
            new_yml["editions"] = [e for e in (new_yml.get("editions") or []) if (e.get("volumes") or e.get("versions"))]
            # ★年の再計算は最終pass(_final_years_status_publisher)で1回だけ(2026-12-06 仕様書 問題3)
            _recalc_years = True
            volume_exclude_pages += 1
        # ★版分離: canonical seed があれば standard/compact 版を権威データで再構築(版混在汚染の是正)
        if _sin(edition_canonical, slug):
            new_yml["editions"] = apply_edition_canonical(slug, new_yml.get("editions") or [], edition_canonical)
            edition_canonical_pages += 1
            # ★年・出版社の再計算は最終pass(_final_years_status_publisher)で1回だけ(2026-12-06 仕様書 問題3〜5)
            _recalc_years = True
        # ★版付加(extra-editions.yml): 既存版はそのまま、指定版を末尾に追加(手塚全集タブ等 2026-07-21)
        if _sin(extra_editions_map, slug):
            new_yml["editions"], _xadded = apply_extra_editions(
                slug, new_yml.get("editions") or [], extra_editions_map)
            if _xadded:
                extra_editions_pages += 1
        _apply_label_fix(new_yml)   # ★ジャンル・対象読者の「レーベルから決める」規則より前に直しておく(2026-12-28)
        # ★キャッチコピーを slug 経由で join(無ければ未設定=カードは出版社表示にfallback)
        if _sget(catch_map, slug):
            new_yml["catch"] = _sget(catch_map, slug)
            catch_pages += 1
        _synslug_set = False
        if not new_yml.get("synopsis") and _sget(synslug_map, slug):
            new_yml["synopsis"] = _sget(synslug_map, slug)
            synslug_pages += 1
            _synslug_set = True
        # (ジャンルは下の trusted優先マージで確定 = AniList+Wiki+手動を採用、 AIはfallback)
        # ★adult_us(米基準): ページの series_key(merge込)が種a isAdult なら付与。
        #   非日本geoで非表示用(日本は表示)。 採用作品集合は不変=表示制御のみ追加。
        page_keys = [sid2key.get(sid) for sid in related_ids]
        page_keyset = {k for k in page_keys if k}
        if adult_us_keys and (page_keyset & adult_us_keys):
            new_yml["adult_us"] = True
            adult_us_pages += 1
        # ★アニメ化フラグ否定override: 種3由来の誤true(実写化型)を打ち消す。この直後の
        #   enrich union がより新しい証拠(dump relations)でtrueを再主張できる=override は enrich に負ける設計。
        if _sin(anime_override_false, slug) and new_yml.get("anime_adapted"):
            new_yml.pop("anime_adapted", None)
            anime_override_pages += 1
        if _sin(anime_season_slugs, slug) and not new_yml.get("anime_adapted"):
            new_yml["anime_adapted"] = True
            anime_season_pages += 1
        # ★AniList enrich(productionization): main series_key 優先で anilist_id/synonyms/
        #   genres_anilist/tags を本番に付与(箱を埋める)。 種3不変・match-v14 由来。
        # ★per頁遮断(2026-08-17 ギャラ型): 同一クラスタに原作とリメイクが同居し頁分離した場合、
        #   enrichはseries_key単位なので両頁に同じAniList(=リメイク側)が付き、原作頁の
        #   synopsis/synonyms/popularity が別作品のものになる。edition-overrides の
        #   `"anilist": false`(キー=公開slug)で当該頁だけ enrich/synopsis join を止める。
        #   (genres_trusted は下の別loopでkey単位のまま=同一ストーリーのリメイク分離では共有が正)
        en = None
        _eov_anilist_off = (_load_edition_overrides().get(_slug_override(slug)) or {}).get("anilist") is False
        if enrich_map and not _eov_anilist_off:
            en = enrich_map.get(series["series_key"])
            if not en:  # main 未マッチなら merge 内の他 series_key から
                for k in page_keys:
                    if k and k in enrich_map:
                        en = enrich_map[k]; break
            if en:
                new_yml["anilist_id"] = en["anilist_id"]
                if en.get("synonyms"):
                    new_yml["synonyms"] = en["synonyms"]
                if en.get("genres_anilist"):
                    new_yml["genres_anilist"] = en["genres_anilist"]  # 表示/比較用(genres本体は下のtrusted優先)
                if en.get("tags"):
                    new_yml["tags"] = en["tags"]
                # ★人気/評価(discovery用・コミュニティ不要)
                if en.get("popularity"):
                    new_yml["popularity"] = en["popularity"]
                if en.get("score"):
                    new_yml["score"] = en["score"]
                # ★アニメ化フラグunion(2026-08-11): 種3は初回fill以降更新されない凍結値のため、
                #   dump relations 由来(ADAPTATION×ANIME)を OR で重ねる。false化はしない(報告のみ)。
                if en.get("anime") and not new_yml.get("anime_adapted") and not _sin(anime_false_always, slug):
                    new_yml["anime_adapted"] = True
                enrich_pages += 1
                # ★種a和訳 synopsis を anilist_id 経由で join(無ければ空のまま)
                # ★2026-12-05: 頁ごとのあらすじ(synopsis-slug-ja)を優先 = 和訳で上書きしない
                #   (和訳は英語版からの訳し戻しで人名・地名がずれる[小春→こはる・結城葵→結木あおい]・
                #   頁ごとは日本語の紹介文から書く)。 遮断表の頁にも入れない(こわい本型)。
                ja = synopsis_ja.get(str(en["anilist_id"]))
                if ja and _sin(synopsis_block, slug):
                    synopsis_block_pages += 1
                    ja = None
                if ja and not _synslug_set:
                    new_yml["synopsis"] = ja
                    synopsis_pages += 1
                # ★作品Wikidata QID を anilist_id 経由で付与(著者QIDとは別フィールド)
                wq = work_qid.get(str(en["anilist_id"]))
                if wq and wq.get("qid"):
                    new_yml["work_wikidata_qid"] = wq["qid"]
                    work_qid_pages += 1
                # ★著者ゼロ((unknown))ページのみ AniList staff から著者補完。
                #   原作(Original Story)→original_authors、 作画(Story&Art/Art/Story)→authors で厳密分離。
                #   既存の正しい著者は上書きしない(unknown の時だけ)。
                cur_au = new_yml.get("authors") or []
                is_unknown = (not cur_au) or (len(cur_au) == 1 and cur_au[0].get("name") == "(unknown)")
                af = author_fill.get(str(en["anilist_id"]))
                if is_unknown and af and af.get("authors"):
                    new_yml["authors"] = [enrich_author(dict(a)) for a in af["authors"]]
                    if af.get("original_authors") and not new_yml.get("original_authors"):
                        new_yml["original_authors"] = [{"name": n, "role": "writer"} for n in af["original_authors"]]
                    author_fill_pages += 1
        # ★完結判定のやり直し・外部権威層(連載中→完結)は最終pass(_final_years_status_publisher)へ移した(2026-12-06)。
        #   特装版是正・volume-exclude②・電子のみの巻 の後の**最終の巻**で判定するため。
        # ★ジャンル trusted優先マージ(2026-06-13、 [[genre_quality_improvement]]):
        #   trusted = AniList(genres+themes=genres_trusted) ∪ Wiki/手動(genre-additions+genre-wiki)。
        #   trusted有→それを採用(AIノイズ=drama乱発を落とす)。 trusted空→AI fallback+provisional印。
        trusted = set(en["genres_trusted"]) if (en and en.get("genres_trusted")) else set()
        for k in [series["series_key"], *page_keys]:
            if not k:
                continue
            e2 = enrich_map.get(k) if enrich_map else None
            if e2 and e2.get("genres_trusted"):
                trusted |= set(e2["genres_trusted"])
            trusted |= set(_GENRE_ADDITIONS.get(k, []))
        trusted = {g for g in trusted if g in valid_gens}
        if trusted & {"baseball", "soccer"}:
            trusted.add("sports")  # 階層検索: 野球/サッカーは sports 併記(CLAUDE.md)
        if trusted:
            new_yml["genres"] = sorted(trusted)
            new_yml.pop("genres_provisional", None)
        else:
            # ★楽天あらすじ由来ジャンル(Phase③) = trusted空(=provisional/未ラベル)のみ採用。
            #   較正済の高精度ラベル。 trusted があれば上で確定済なので ここには来ない=trusted不変。
            rk = [g for g in _sget(_RAKUTEN_GENRES, slug, []) if g in valid_gens]
            if rk:
                rks = set(rk)
                if rks & {"baseball", "soccer"}:
                    rks.add("sports")
                new_yml["genres"] = sorted(rks)
                new_yml["genres_rakuten"] = True
                new_yml.pop("genres_provisional", None)
            else:
                # ★enrich作り直し(vol1 caption基点・closed vocab・較正済)= 旧AIより高品質 → trusted/rakuten無時に優先
                ge = [g for g in _sget(_GENRE_ENRICH, slug, []) if g in valid_gens and g != "other"]
                if ge:
                    geset = set(ge)
                    if geset & {"baseball", "soccer"}:
                        geset.add("sports")
                    new_yml["genres"] = sorted(geset)
                    new_yml["genres_provisional"] = True
                else:
                    ai_g = [g for g in (new_yml.get("genres") or []) if g in valid_gens and g != "other"]
                    # ★信頼源ゼロは空のまま出荷(2026-07-13裁定=otherを出さない。旧['other']fallbackは
                    #   索引ガードのmaster外拒否でページごと一覧から消える実害=2026-07-18に84頁で発覚)
                    new_yml["genres"] = ai_g
                    new_yml["genres_provisional"] = True  # 信頼源ゼロ=AI暫定(信頼源が来たら上書き)
        # ★純粋追加ジャンル(genre-append.yml)= 上の決定の**後**に union するだけ(2026-07-31新設)。
        #   既存 genres を消さない / フラグ(genres_provisional・genres_rakuten)も変えない。
        #   = trusted を汚さずに「高精度だが単発のシグナル」を足す唯一の経路。
        #   ★key は **公開slug(override後)でも SRC slug でも引く**(2026-08-03 実害): seed は
        #     本番索引の公開slugで書かれるが、ここの `slug` は override 前。slug-overrides を通る頁
        #     (実測1,037件)は公開slugキーの追加が**永久に届かなかった**(ラブコメ適用の25頁で発覚)。
        _gap_keys = {slug, new_yml.get("slug") or slug}
        gap = [g for k in _gap_keys for g in _GENRE_APPEND.get(k, []) if g in valid_gens]
        if gap:
            merged = set(new_yml.get("genres") or []) | set(gap)
            if merged & {"baseball", "soccer"}:
                merged.add("sports")  # 階層検索: 他の経路と同じ規約(CLAUDE.md)
            new_yml["genres"] = sorted(merged)
        # ★楽天あらすじ由来 要素タグ(Phase③) = theme tag未保有 work へ追加(category=Rakuten)。
        #   既存 tag 名は dedup。 表示は要素欄(tag-i18n 和訳)。
        rkt = _sget(_RAKUTEN_TAGS, slug)
        if rkt:
            existing = {t.get("name") for t in (new_yml.get("tags") or [])}
            add = [{"name": n, "category": "Rakuten", "rank": 60}
                   for n in rkt if n not in existing]
            if add:
                new_yml["tags"] = (new_yml.get("tags") or []) + add
        # ★enrich作り直しの要素タグ(異世界転生/悪役令嬢/復讐/グルメ等)= 未保有 work へ追加
        ent = _sget(_TAGS_ENRICH, slug)
        if ent:
            existing2 = {t.get("name") for t in (new_yml.get("tags") or [])}
            add2 = [{"name": n, "category": "AI", "rank": 55}
                    for n in ent if n and n not in existing2]
            if add2:
                new_yml["tags"] = (new_yml.get("tags") or []) + add2
        # ★MADB安全fallback: AniListで埋まらなかった著者ゼロを series_key で補完
        #   (外国名除去後の単独日本語著者のみ=原作者誤主著/汚染を回避)。
        cur_au2 = new_yml.get("authors") or []
        if (not cur_au2) or (len(cur_au2) == 1 and cur_au2[0].get("name") == "(unknown)"):
            for k in [series["series_key"], *(page_keys or [])]:
                if k and k in author_fill_madb:
                    e2 = author_fill_madb[k]
                    new_yml["authors"] = [enrich_author(dict(a)) for a in e2["authors"]]
                    if e2.get("original_authors") and not new_yml.get("original_authors"):
                        new_yml["original_authors"] = [{"name": n, "role": "writer"} for n in e2["original_authors"]]
                    author_fill_madb_pages += 1
                    break
        # ★新刊: anilist synopsis 無 かつ slug-key distill synopsis 有 → 補完(既存上書きしない)
        if not new_yml.get("synopsis") and _sin(synopsis_slug, slug):
            new_yml["synopsis"] = _sget(synopsis_slug, slug)
            synopsis_pages += 1
        # ★派生ジャンル規則(2026-08-03 ユーザ裁定「自動で増えない構造を改善」= 枯れキーの恒久給水):
        #   タグ名・題名・紹介文の**明記**から yokai/war/4-koma/gag/samurai/mahou-shoujo/romcom を
        #   決定的に導出(規則の正本= scripts/_genre_rules.py。全タグjoin+catch/synopsis確定の後に置く)。
        #   union only・フラグ不変= genre-append と同じ流儀。新規作品も蒸留のたび自動で付く。
        _drv = _derive_genres(
            new_yml.get("title") or "",
            new_yml.get("tags") or [],
            f"{new_yml.get('catch') or ''}／{new_yml.get('synopsis') or ''}",
            # ★レーベル規則(2026-09-24): BL/4コマ/時代劇の専門レーベル=刊行の事実から付ける
            # ★元の版のレーベルも見る(2026-12-28: BL の専門レーベルから別の社の一般のレーベルへ移った本)
            [x for e in (new_yml.get("editions") or []) if isinstance(e, dict)
             for x in (e.get("imprint"), _orig_label(e)) if x],
        ) & set(valid_gens)
        if _drv - set(new_yml.get("genres") or []):
            new_yml["genres"] = sorted(set(new_yml.get("genres") or []) | _drv)
        _hide_tags(new_yml, dict.fromkeys((slug, new_yml.get("slug") or slug)))  # ★表示から外す要素(派生ジャンルの後)
        # ★imprint最終pass(2026-09-06): imprint が **その版自身のタブ名(版ラベル)と同じ** なら落とす。
        #   種2(MADB)のレーベル欄に「愛蔵版」とだけ入っている行が17件あり、頁の出版社行が
        #   「講談社 / 愛蔵版」と出ていた(VolumeCoverflow は publisher と imprint を " / " で連結)。
        #   ★情報がゼロで、しかも imprint を鍵にする検出器がこれを実在レーベルとして比較してしまう。
        #   seed 側の label 代用は _imprint_from_label で止めてある = ここは種2由来の分の受け皿。
        for _ce in (new_yml.get("editions") or []):
            _im, _lb = (_ce.get("imprint") or "").strip(), (_ce.get("label") or "").strip()
            if _im and _im in _LABEL_NOT_IMPRINT and (_lb == _im or _lb.startswith(_im)):
                _ce["imprint"] = None
        # ★対象読者 最終pass(2026-11-27 ユーザ裁定): demographic が空の頁だけ、レーベル→対象読者の
        #   対応表(seeds/imprint-demographic.yml)で埋める。既に値がある頁は書き換えない(fill only)。
        #   混在レーベルは表に載せない=空のまま(7/13裁定「不明は空」を守る)。
        _fill_demographic_from_imprint(new_yml, slug)
        if _demographic_from_magazine(new_yml, slug):  # ★2026-12-13 裁定: 連載誌に強い根拠がある頁は誌の対象読者に合わせる
            stats["demo_from_magazine"] = stats.get("demo_from_magazine", 0) + 1
        # ★著者ヨミ・巻ごとの最終充填は _final_fill_page へ(下の書影最終充填の位置で1回呼ぶ)
        # ★特装版是正 最終pass(standardのみ): special ISBN→通常版差替+variants併存(書影無し補正はskip=空タイル回避)
        _sfm = _special_fix_map()
        _sef_rewritten = []   # ★置換した巻(下の重複つぶしで使う)= (edition, volume)
        for _ce in (new_yml.get("editions") or []):
            for _v in (_ce.get("volumes") or []):
                _c = _sfm.get(str(_v.get("isbn13") or ""))
                # ★seed の表紙が空でも、書影の種に通常版の表紙が在れば入れ替える(2026-12-28: 登録した時に表紙が無かった
                #   63件のうち BECK 13巻・ぱにぽに 3〜9巻など24巻が、表紙が手に入った後も特装版のままだった)。
                _c_cov = (_c.get("normal_cover") or _cover_for(_c.get("normal_isbn"))) if _c else None
                if not _c_cov:
                    continue
                # standard 以外の版(愛蔵版/完全版等)は seed が any_edition_type: true で明示した時だけ
                # (2026-11-25 テニスの王子様完全版Season3 8巻=版の型が aizoban で効かなかった)
                if _ce.get("type") != "standard" and not _c.get("any_edition_type"):
                    continue
                # ★版の割り当て表で別のタブに分けた版(ワイド版・新装版など)の本は、入れ替え先の本が別のタブにもう在るなら入れ替えない
                #   (2026-12-28 犬夜叉: 種がワイド版30冊を「特装版」とみなして通常版の番号に替え、2つのタブが同じ本になった)。
                if _edition_runs(ypath.stem) and any(str(x.get("isbn13") or "") == str(_c["normal_isbn"])
                                                     for _oe in new_yml["editions"] if _oe is not _ce for x in (_oe.get("volumes") or [])):
                    continue
                _v["isbn13"] = _c["normal_isbn"]
                _v["cover_url"] = _norm_cover_ex(_c_cov)
                # ★cover-override は「キーが在れば必ず勝つ」(2026-09-11 汗と石鹸7巻で発覚)。
                #   この pass は巻のISBNを 特装版→通常版 に差し替えてから seed の凍結書影を焼くため、
                #   上流の override 適用時点では通常版ISBNがまだ巻に無く、参照されない。
                #   = seedに書いたのに黙って効かない型 [[seed_silently_ineffective_class]]。
                #   差し替えた**後**の通常版ISBNで引き直す(空文字=書影なし確定も尊重)。
                _sef_ovr = get_cover_override()
                _sef_k = _norm_isbn(_c["normal_isbn"])
                if _sef_k in _sef_ovr:
                    _v["cover_url"] = _norm_cover_ex(_sef_ovr[_sef_k]) or None
                if _c.get("normal_date"):
                    _od = str(_v.get("release_date") or "")
                    if _od and _od[:4] < str(_c["normal_date"])[:4]:
                        _SEF_FIRST[_norm_isbn(_c["normal_isbn"])] = _od
                    _v["release_date"] = _c["normal_date"]
                # ★発売日の上書きの種(release-date-override)は、差し替えた**後**の通常版の番号でも引く
                #   (2026-12-28 おにいちゃん★コントロール1巻: 1年後に出た限定版の日付が残り、種に書いても効かなかった)。
                if get_release_date_override().get(_sef_k):
                    _v["release_date"] = get_release_date_override()[_sef_k]
                _var = _c.get("variant") or {}
                _v["variants"] = [{k: _var.get(k) for k in ("label", "isbn13", "cover_url", "price")}]
                _sef_rewritten.append((_ce, _v))
        # ★★置換で生まれた同ISBN二重巻を潰す(2026-09-06 ユーザ発見「1と2のisbnが一緒」= 保健室の僕ら型)。
        #   種2が「通常版と特装版を別々の無番号巻(number=0/is_extra)」として持つ作品では、promoteが
        #   両方を連番に振ってから上の置換が走るため、**同じ本が2巻に化ける**(実測23頁中12頁がこの型)。
        #   → 置換した巻の新ISBNが同じ版の他の巻と衝突したら、置換した側を落として本物へvariantを寄せる。
        #   ★落とすのは「置換した行」だけ(元から在る巻は触らない)= ゴルゴ13型の別要因の重複は対象外。
        for _ce, _v in _sef_rewritten:
            _vols = _ce.get("volumes") or []
            if _v not in _vols:
                continue  # 既に落とした
            _twin = next((x for x in _vols
                          if x is not _v and str(x.get("isbn13") or "") == str(_v.get("isbn13") or "")), None)
            if _twin is None:
                continue
            if not _twin.get("variants") and _v.get("variants"):
                _twin["variants"] = _v["variants"]
            if not _twin.get("cover_url") and _v.get("cover_url"):
                _twin["cover_url"] = _v["cover_url"]
            _nums_before = [x.get("number") for x in _vols]
            _ce["volumes"] = [x for x in _vols if x is not _v]
            # 連番が 1..N で完全だった版だけ詰め直す(= 番号は種2の無番号巻から機械導出されたもの)。
            # 歯抜け/不規則な版は番号を触らない(実在の巻番号かもしれないため)。
            if _nums_before == list(range(1, len(_nums_before) + 1)):
                for _i, _x in enumerate(_ce["volumes"], 1):
                    _x["number"] = _i
        # ★通常版が既に主枠の巻にも特装variantを添付(2026-07-03拡張: 落語心中/ろこどる型)
        _sbn = _special_by_normal()
        for _ce in (new_yml.get("editions") or []):
            for _v in (_ce.get("volumes") or []):
                if _v.get("variants"):
                    continue
                _c = _sbn.get(str(_v.get("isbn13") or ""))
                if _c and _c.get("variant") and (_ce.get("type") == "standard" or _c.get("any_edition_type")):
                    _var = _c["variant"]
                    _v["variants"] = [{k: _var.get(k) for k in ("label", "isbn13", "cover_url", "price")}]
        for _v in [x for _ce in (new_yml.get("editions") or []) for x in (_ce.get("volumes") or [])]:
                for _c in _special_also().get(str(_v.get("isbn13") or ""), []):   # 上の「もう在る」巻にも、種が also の分は足す
                    _var = _c["variant"]
                    if all(str(x.get("isbn13")) != str(_var.get("isbn13")) for x in (_v.get("variants") or [])):
                        _v["variants"] = (_v.get("variants") or []) + [{k: _var.get(k) for k in ("label", "isbn13", "cover_url", "price")}]
        # ★volume-exclude 再適用(2026-07-26): 上の特装版是正は special_isbn を normal_isbn に**置換**するため、
        #   先に除外したISBNが**ここで復活し得る**(僕のヒーローアカデミア14で実害: 除外しても消えなかった)。
        #   除外は「この頁に出すな」の最終意思なので、置換系passの後でもう一度効かせる。
        # ★★ただし「意図的seedが明示的に足したISBN」は削らない(2026-07-29 ユーザ発見=手塚全集タブ全滅の根因):
        #   7/21の全集タブ集約は「volume-excludeで既存版から除去 + extra-editions/edition-overridesで
        #   タブとして再追加」のペア設計。この再適用(7/26)が後段でタブ巻まで剥がし、手塚漫画全集184巻/
        #   文庫全集161巻が本編頁から消えていた(103/115頁で交差を実測)。追加seedは除去より後の意思=勝たせる。
        if _vex:
            _seed_keep: set = set()
            for _xed in (_sget(extra_editions_map, slug) or []):
                for _xv in (_xed.get("volumes") or []):
                    _seed_keep.add(_norm_isbn(_xv.get("isbn13")))
            # ★公開slugで引く(2026-12-06 問題3: ここだけ SRC で引いていて改名頁で保護が効かなかった)
            for _xed in (((_load_edition_overrides().get(_slug_override(slug))
                           or _load_edition_overrides().get(slug)) or {}).get("editions") or []):
                for _xv in (_xed.get("volumes") or []):
                    _seed_keep.add(_norm_isbn(_xv.get("isbn13")))
                for _xver in (_xed.get("versions") or []):
                    for _xv in (_xver.get("volumes") or []):
                        _seed_keep.add(_norm_isbn(_xv.get("isbn13")))
            _vex_eff = _vex - _seed_keep
        else:
            _vex_eff = _vex
        if _vex_eff:
            for _ce in (new_yml.get("editions") or []):
                _ce["volumes"] = [v for v in (_ce.get("volumes") or [])
                                  if _norm_isbn(v.get("isbn13")) not in _vex_eff]
                for _ver in (_ce.get("versions") or []):
                    _ver["volumes"] = [v for v in (_ver.get("volumes") or [])
                                       if _norm_isbn(v.get("isbn13")) not in _vex_eff]
            new_yml["editions"] = [e for e in (new_yml.get("editions") or [])
                                   if (e.get("volumes") or e.get("versions"))]
        # ★空骨格の掃除(2026-07-29 漫画大学型): 巻ゼロ×全versionタブも空のeditionは死んだ骨組み
        #   (7/21 override×除去の残骸)。残すとZodのvolumes≥1で頁ごとビルドskip=404になるため常時prune。
        #   主巻ゼロ×タブ有り(ロストワールド型)は先頭タブを主版へ昇格(Zodはeditionごとにvolumes≥1を要求)。
        for _ce in (new_yml.get("editions") or []):
            if _ce.get("versions"):
                _ce["versions"] = [vv for vv in _ce["versions"] if vv.get("volumes")]
                if not _ce["versions"]:
                    del _ce["versions"]
            if not _ce.get("volumes") and _ce.get("versions"):
                _head = _ce["versions"].pop(0)
                _ce["volumes"] = _head.get("volumes") or []
                if not _ce["versions"]:
                    del _ce["versions"]
        new_yml["editions"] = [e for e in (new_yml.get("editions") or [])
                               if (e.get("volumes") or e.get("versions"))]
        # ★巻書誌の役割で著者是正の2回目(2026-10-04): build_yml の1回目の後に、AniList/MADB の著者補完が著者を差し替え、
        #   canonical 等が巻を組み直す = 最終形の著者・巻で取り直す(冪等=1回目と二重にならない)。
        #   ★手で決めた著者(author_reparse / author-overrides / edition-overrides の著者指定)の頁は触らない。
        _eov_au = _load_edition_overrides().get(_slug_override(slug)) or {}
        if (not _sin(author_reparse, slug)
                and not _load_author_overrides().get(new_yml.get("slug"))
                and _eov_au.get("authors") is None and _eov_au.get("original_authors") is None):
            _rc_add2, _rc_fix2 = _role_credit_fix(new_yml, [
                v.get("isbn13") for e in (new_yml.get("editions") or [])
                for vs in [e.get("volumes") or []] + [x.get("volumes") or [] for x in (e.get("versions") or [])]
                for v in vs if v.get("isbn13")])
            if _rc_add2 or _rc_fix2:
                _ROLE_FIX_STATS["pass2"] = _ROLE_FIX_STATS.get("pass2", 0) + 1
                _ROLE_FIX_STATS["added"] += _rc_add2
                _ROLE_FIX_STATS["fixed"] += _rc_fix2
        # ★電子書籍のみの巻(2026-10-04 ユーザ裁定「案2」): 全edition操作の後に版の末尾へ足す
        #   (canonical/override/exclude で版が組み直された後でないと消える)。 seed = ebook-only-volumes.yml。
        if _append_ebook_only(slug, new_yml):
            stats["ebook_only_added"] = stats.get("ebook_only_added", 0) + 1
        # ★年・連載状態・出版社の最終pass(2026-12-06 仕様書 問題3〜5・10): 版を組み直す全工程の後に1回だけ。
        _reopen, _demote = _final_years_status_publisher(new_yml, slug, _recalc_years)
        if _reopen:
            status_reopen_pages += 1
        if _demote:
            status_demote_pages[_demote] += 1
        # ★ジャンル・連載誌の明示指定(2026-12-23 頁分け: 種3が同題の別作の値を持つ頁)。edition-overrides の
        #   "genres"(空でない一覧=置換)/ "magazine"(null=空欄に戻す)。キーが無い頁の挙動は不変。
        if _eov_au.get("genres"):
            new_yml["genres"] = [g for g in _eov_au["genres"] if not valid_gens or g in valid_gens]
        if "magazine" in _eov_au:
            new_yml["magazine"] = _eov_au["magazine"]
        _final_fill_page(new_yml, stats)  # ★著者ヨミ+書影/巻説明/Kindle/発売日の最終充填(予約頁経路と共通)
        new_yml.pop("_years_default", None)
        # ★2026-12-13: 年・状態は「最終的に表示する巻」で最後に必ず1回計算し直す。
        #   build_yml の年は版の組み直し(特装版差し替え・重複整理)や最終充填(発売日)の**前**の巻で計算されるため、
        #   通常版の最終巻と1年ずれる頁(9番目のムサシ レッドスクランブル 2014↔2015 等)・巻に日付が無く種3の年が残る頁
        #   (DOGS 2014↔2001 等)・Angel型(文庫の年)・仮の2000年 が出ていた。 この関数は人の指定(edition-overrides の年・
        #   status-corrections の頁)を守り、日付が無ければ今の値を残すので、毎回呼んでも害は無い。
        _y0 = (new_yml.get("year_started"), new_yml.get("year_ended"), new_yml.get("status"))
        _r3, _d3 = _final_years_status_publisher(new_yml, slug, True)
        if (new_yml.get("year_started"), new_yml.get("year_ended"), new_yml.get("status")) != _y0:
            stats["years_final_recalc"] = stats.get("years_final_recalc", 0) + 1
        if _r3:
            status_reopen_pages += 1
        # ★同名タブの回避 (2026-08-29 ユーザ報告 orenosora型): 1頁に **まったく同じ label の版**が
        #   2つ以上並ぶことがある(同じレーベルで刷を重ねた別run / 種2のクラスタ分裂の残骸)。
        #   読者にはどちらがどちらか判別できないので、**表示名だけ**に初刊年を足して区別する。
        #   ★レーベル名(imprint)は事実なのでそのまま。巻・ISBN・発売日にも触れない。
        #   統合はしない(同名でもISBNが別=別の刷/別版のことがあるため。自動統合禁止)。
        _eds = new_yml.get("editions") or []
        _bylabel = {}
        for _ce in _eds:
            _bylabel.setdefault(str(_ce.get("label") or ""), []).append(_ce)
        for _lb, _grp in _bylabel.items():
            if len(_grp) < 2 or not _lb:
                continue
            # 既に末尾に (…) が付いている同名同士なら、その括弧を外して付け直す
            _base = re.sub(r"\([^()]*\)$", "", _lb).strip() or _lb
            def _first_date(e):
                _ds = [str(v.get("release_date") or "")
                       for vs in [e.get("volumes") or []] + [x.get("volumes") or [] for x in (e.get("versions") or [])]
                       for v in vs]
                _ds = [d for d in _ds if d[:4].isdigit()]
                return min(_ds) if _ds else ""
            _fd = [_first_date(e) for e in _grp]
            for _cut in (4, 7):                      # 年 → 年月 の順に細かくして区別を試みる
                _sfx = [d[:_cut] for d in _fd]
                if all(_sfx) and len(set(_sfx)) == len(_sfx):
                    for _ce, _x in zip(_grp, _sfx):
                        _ce["label"] = f"{_base}({_x})"
                    break
            else:
                for _i, (_ce, _d) in enumerate(zip(_grp, _fd), 1):
                    _ce["label"] = f"{_base}({_d[:4]})[{_i}]" if _d else f"{_base}[{_i}]"
        _strip_author_life_dates(new_yml)
        _kana_rules.tidy_authors(new_yml)  # ★同じ人の書かれ方の違い(「新井 英樹」)をそろえる(2026-12-27・作者の頁が2つに割れる)
        _author_keys.apply(new_yml, romanize_kana)  # ★作者の頁のアドレスは台帳の値(2026-12-27)
        # ★他言語名: 全edition操作・enrich join の後(英題/AniList/作品QIDが確定してから)に組む
        new_yml["other_names"] = _other_names.build(new_yml, other_names_src, series["series_key"])
        if new_yml["other_names"]:
            other_names_pages += 1
        new_yml = _fix_page_text(new_yml)  # ★文字参照・切れたレーベル名(2026-11-04)= 全工程の後
        _org_authors_to_original(new_yml)  # ★団体名の作者=原作側へ(2026-12-19)= 著者を触る全工程の後
        out_path = OUT_DIR / f"{slug}.yml"
        with out_path.open("w", encoding="utf-8") as f:
            f.write("# Regenerated by scripts/_promote-bulk-v2.py (= path B' step G)\n")
            yaml.dump(new_yml, f, allow_unicode=True, sort_keys=False, default_flow_style=False)
        stats["regenerated"] += 1
        written_slugs.add(str(slug))

    # ===== 画集 = 別ストリーム (art-books.v2)。 ★manga.v2 とは別出力 = 構造的に混ざらない =====
    art_stats = {"written": 0, "adult_held": 0, "no_editions": 0, "not_in_db": 0, "dup_group": 0}
    if not ONLY_SLUGS:
        ART_OUT_DIR = ROOT / "data" / ("art-books.dryrun" if "--dry-run" in sys.argv else "art-books.v2")
        ART_OUT_DIR.mkdir(parents=True, exist_ok=True)
        for p in ART_OUT_DIR.glob("*.yml"):
            p.unlink()
        for p in ART_OUT_DIR.glob("*.yml.adult"):
            p.unlink()
        key2sid = {v: k for k, v in sid2key.items()}
        merge_groups = get_merge_sids(con)
        seen_groups: set[frozenset] = set()
        for sk, meta in sorted(art_books.items()):
            sid = key2sid.get(sk)
            if sid is None:
                art_stats["not_in_db"] += 1
                continue
            group = merge_groups.get(sid, [sid])
            gkey = frozenset(group)
            if gkey in seen_groups:
                art_stats["dup_group"] += 1
                continue
            seen_groups.add(gkey)
            ab = build_artbook(con, sk, meta, sid, group, seed3)
            if ab is None:
                art_stats["no_editions"] += 1
                continue
            # ★成人画集: データは保持しつつ本番カタログには出さない (= .adult 退避、 loader 非読込)。
            if ab["adult"]:
                art_stats["adult_held"] += 1
                ap = ART_OUT_DIR / f"{ab['slug']}.yml.adult"
            else:
                art_stats["written"] += 1
                ap = ART_OUT_DIR / f"{ab['slug']}.yml"
            with ap.open("w", encoding="utf-8") as f:
                f.write("# Regenerated by scripts/_promote-bulk-v2.py (= art book stream)\n")
                yaml.dump(ab, f, allow_unicode=True, sort_keys=False, default_flow_style=False)
        print(f"\n=== art-books (別ストリーム) ===", file=sys.stderr)
        for k, v in art_stats.items():
            print(f"  {k}: {v}", file=sys.stderr)
        print(f"  → {ART_OUT_DIR}", file=sys.stderr)

        # ★「漫画一覧に画集が1件も無い」機械検査 (= 混ざらない保証の最終確認、 設計 §5-3)
        excl_isbn = get_art_book_exclude_isbn()
        leaks = []
        for p in OUT_DIR.glob("*.yml"):
            d = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
            for ed in d.get("editions", []) or []:
                for v in ed.get("volumes", []) or []:
                    if _norm_isbn(v.get("isbn13")) in excl_isbn:
                        leaks.append(f"{p.name}: {v.get('isbn13')}")
        if leaks:
            print(f"  ❌ 混在検査 FAIL: 漫画.v2 に画集ISBN {len(leaks)} 件残存", file=sys.stderr)
            for lk in leaks:
                print(f"     {lk}", file=sys.stderr)
        else:
            print(f"  ✅ 混在検査 PASS: 漫画.v2 に画集混在ISBN 0 件", file=sys.stderr)

    print(f"\n=== stats ===", file=sys.stderr)
    for k, v in stats.items():
        print(f"  {k}: {v}", file=sys.stderr)
    print(f"  adult_us(米基準=非日本geoで非表示): {adult_us_pages}", file=sys.stderr)
    print(f"  anilist enrich(id/synonyms/genres/tags 付与): {enrich_pages}", file=sys.stderr)
    print(f"  他言語名(other_names 非空): {other_names_pages}", file=sys.stderr)
    print(f"  連載中→完結 降格(外部権威層): anilist={status_demote_pages['anilist']} "
          f"booklive={status_demote_pages['booklive']} stale24={status_demote_pages['stale24']} "
          f"stale12(12〜24か月・AniList連載中でない)={status_demote_pages['stale12']}", file=sys.stderr)
    print(f"  完結→連載中 戻し(足した巻が直近12ヶ月): {status_reopen_pages}(うち証拠ありは上の降格で完結に再確定)",
          file=sys.stderr)
    print(f"  synopsis 種a和訳 付与: {synopsis_pages}(残りは空=種3 AI文不使用)", file=sys.stderr)
    print(f"  synopsis 種a和訳 遮断(共有aidの本体でない頁): {synopsis_block_pages}", file=sys.stderr)
    print(f"  アニメ化: 否定override {anime_override_pages} / 季節データ結線で付与 {anime_season_pages}", file=sys.stderr)
    print(f"  catch コピー付与: {catch_pages}", file=sys.stderr)
    print(f"  synopsis(slug seed)付与: {synslug_pages}", file=sys.stderr)
    print(f"  著者修正(新刊・連結是正): {author_reparse_pages}", file=sys.stderr)
    print(f"  巻ISBN除去(過剰統合是正): {volume_exclude_pages}", file=sys.stderr)
    print(f"  作品Wikidata QID 付与: {work_qid_pages}", file=sys.stderr)
    print(f"  著者ゼロ→AniList補完: {author_fill_pages}", file=sys.stderr)
    print(f"  著者ゼロ→MADB安全補完: {author_fill_madb_pages}", file=sys.stderr)
    if not_found:
        print(f"\n=== not found in db-v2 ===", file=sys.stderr)
        for n in not_found:
            print(f"  ❌ {n}", file=sys.stderr)
    if dropped:
        print(f"\n=== dropped (= spinoff & old) ===", file=sys.stderr)
        for d in dropped:
            print(f"  🗑️  {d}", file=sys.stderr)
    if dropped_non_manga:
        print(f"\n=== dropped (= non-manga: anime/movie/novel) ===", file=sys.stderr)
        for d in dropped_non_manga:
            print(f"  🚫 {d}", file=sys.stderr)

    # ★予約新規頁の恒久合流(2026-07-06 → 2026-07-25 seed適用機構): data/seeds/preorder-pages/*.yml
    #   (git追跡=消えない保管庫)を出力へ合流。種2側が今回のrunで実際に書いた頁は種2優先=自己retire。
    #   ★逐語コピーを廃止し、slugキーseed(catch/synopsis/書影)を通してから書く(2026-07-25:
    #     新292 seriesでpreorder頁にseedが一切届かない実害。--only指定時はpreorder頁も再生成される)。
    #   種2への正式INSERTは月次蒸留時に別途(それまでの恒久化がこのseed)。
    _pp_dir = ROOT / "data" / "seeds" / "preorder-pages"
    if _pp_dir.is_dir():
        _pp_n = _pp_skip = _pp_seeded = _pp_anilist = 0
        for _f in sorted(_pp_dir.glob("*.yml")):
            _dst = OUT_DIR / _f.name
            _stem = _f.stem
            if _stem in written_slugs:
                _pp_skip += 1          # 種2側が今回書いた=自己retire
                continue
            if ONLY_SLUGS and _stem not in ONLY_SLUGS:
                if not _dst.exists():  # targeted時の対象外は従来どおり温存(無ければ補充コピー)
                    _dst.write_bytes(_f.read_bytes())
                    _pp_n += 1
                continue
            if not ONLY_SLUGS and _dst.exists():
                _pp_skip += 1          # フル時に種2 srcが先に書いた頁(旧ロジック互換の保険)
                continue
            try:
                with _f.open("r", encoding="utf-8") as _fh:
                    _pd = _yload(_fh)
            except Exception:
                _dst.write_bytes(_f.read_bytes())  # 読めない時は従来コピー(安全側)
                _pp_n += 1
                continue
            _touched = False
            if not _pd.get("catch") and _sget(catch_map, _stem):
                _pd["catch"] = _sget(catch_map, _stem)
                _touched = True
            if not _pd.get("synopsis") and _sget(synslug_map, _stem):
                _pd["synopsis"] = _sget(synslug_map, _stem)
                _touched = True
            # ★AniList も本流と同じ箱へ(2026-10-20 ユーザ GO・「予約頁は本流を通らない」穴の9件目)。
            #   予約頁は series_key が無く本流の enrich join に乗らない = 2,454頁中 AniList 付きは1頁だった。
            #   enrich map の `preorder:<stem>` キー(_match-preorder-anilist.py が 巻ISBN→種2 series / 題+作画側の著者 で結ぶ。
            #   食い違い・年差4年以上・続編同居型は結ばない)を引く。 規則:
            #   anilist_id / 別名 / AniListジャンル / 人気 / 評価 / 作品QID = 頁に無い時だけ、 要素 = AniList の語を先頭に
            #   (既存の語は消さない)、 アニメ化 = OR、 ★あらすじ = 空の時だけ(予約頁のあらすじは出荷前レビュー済み =
            #   本流のように和訳で上書きしない)、 ジャンル = 下の決定で trusted(AniList)を AI/楽天推定より優先(本流と同じ)。
            #   edition-overrides の "anilist": false(キー=公開slug)で頁ごと止める(本流と同じ)。
            _pen = None
            if enrich_map and not _pd.get("anilist_id"):
                _pen = enrich_map.get("preorder:" + _stem)
                if _pen and (_load_edition_overrides().get(_pd.get("slug") or _stem) or {}).get("anilist") is False:
                    _pen = None
            if _pen:
                _pd["anilist_id"] = _pen["anilist_id"]
                for _fk in ("synonyms", "genres_anilist", "popularity", "score"):
                    if _pen.get(_fk) and not _pd.get(_fk):
                        _pd[_fk] = _pen[_fk]
                if _pen.get("tags"):
                    _tn0 = {t.get("name") for t in _pen["tags"]}
                    _pd["tags"] = list(_pen["tags"]) + [t for t in (_pd.get("tags") or [])
                                                        if not (isinstance(t, dict) and t.get("name") in _tn0)]
                if _pen.get("anime") and not _pd.get("anime_adapted"):
                    _pd["anime_adapted"] = True
                _ja0 = synopsis_ja.get(str(_pen["anilist_id"]))
                if _ja0 and not _pd.get("synopsis") and _stem not in synopsis_block:
                    _pd["synopsis"] = _ja0
                _wq0 = work_qid.get(str(_pen["anilist_id"]))
                if _wq0 and _wq0.get("qid") and not _pd.get("work_wikidata_qid"):
                    _pd["work_wikidata_qid"] = _wq0["qid"]
                _touched = True
                _pp_anilist += 1
            # ★アニメ化×季節データ(2026-12-12): 本流と同じく コーナー結線済みなら旗を立てる
            if _sin(anime_season_slugs, _stem) and not _pd.get("anime_adapted"):
                _pd["anime_adapted"] = True
                _touched = True
            # ★掲載誌の per-case 是正も本流と同じくここに通す(2026-08-08 実害・下のジャンルと同型)。
            #   予約頁は種2を通らない=L2818の決定点に来ないため、magazine-corrections.yml に
            #   正しく書いても**頁の magazine が空のまま**だった(ひぐらし新規4頁で silent 空振り)。
            #   キーは公開slug(本流と同じ)。頁が既に magazine を持つ時は触らない。
            if not _pd.get("magazine"):
                _mcp = _MAG_CORR.get(_pd.get("slug") or _stem) or _MAG_CORR.get(_stem)
                if _mcp and _mcp.get("magazine"):
                    if not valid_mags or _mcp["magazine"] in valid_mags:
                        _pd["magazine"] = _mcp["magazine"]
                        _touched = True
                    else:
                        print(f"  ! magazine-corrections(preorder): {_stem} の {_mcp['magazine']} は "
                              f"data/magazines.yml 未登録=無視", file=sys.stderr)
            # ★ジャンル決定seed(rakuten/enrich)も本流と同じ優先順でここに通す(2026-08-03 実害)。
            #   予約頁は種2を通らない=本流の決定点に来ないため、エンリッチ柱が genre-enrich-2425.json に
            #   正しく書いても**頁のgenresが空のまま**だった(新作25件が silent 空振り)。
            #   本流の順(trusted > rakuten > enrich)に合わせ、**頁が既にgenresを持つ時は触らない**。
            #   ★trusted(AniList genres+themes)は本流と同じく最優先(2026-10-20): 頁のジャンルが空 / AI暫定 / 楽天推定 の時に置き換える
            #   (旗の無いジャンル=手で入れた可能性があるものは触らない)。
            _ptr = {g for g in ((_pen or {}).get("genres_trusted") or []) if g in valid_gens}
            if _ptr and (not (_pd.get("genres") or []) or _pd.get("genres_provisional") or _pd.get("genres_rakuten")):
                if _ptr & {"baseball", "soccer"}:
                    _ptr.add("sports")
                _pd["genres"] = sorted(_ptr)
                _pd.pop("genres_provisional", None)
                _pd.pop("genres_rakuten", None)
                _touched = True
            if not (_pd.get("genres") or []):
                for _src_map in (_RAKUTEN_GENRES, _GENRE_ENRICH):
                    _cand = [g for k in {_stem, _pd.get("slug") or _stem}
                             for g in _src_map.get(k, []) if g in valid_gens and g != "other"]
                    if _cand:
                        _cs = set(_cand)
                        if _cs & {"baseball", "soccer"}:
                            _cs.add("sports")
                        _pd["genres"] = sorted(_cs)
                        if _src_map is _RAKUTEN_GENRES:
                            _pd["genres_rakuten"] = True
                        else:
                            _pd["genres_provisional"] = True
                        _touched = True
                        break
            # ★純粋追加ジャンル(genre-append.yml)= 本流と同じ union をここでも通す(2026-08-03 実害)。
            #   予約頁は種2を通らない=本流の genre-append 適用点に来ないため、seed が**永久に届かなかった**
            #   (ラブコメ適用の hayate-no-gotoku-kanzenban で発覚)。既存 genres は消さない・フラグ不変。
            _pgap = [g for k in {_stem, _pd.get("slug") or _stem}
                     for g in _GENRE_APPEND.get(k, []) if g in valid_gens]
            if _pgap:
                _pm = set(_pd.get("genres") or []) | set(_pgap)
                if _pm & {"baseball", "soccer"}:
                    _pm.add("sports")
                if _pm != set(_pd.get("genres") or []):
                    _pd["genres"] = sorted(_pm)
                    _touched = True
            # ★要素タグseed(tag-rakuten.yml / tags-enrich-2425.json)= 本流と同じ union をここでも通す
            #   (2026-09-30 実害)。予約頁は本流の要素タグ適用点に来ないため、1巻見直しで書いた要素が
            #   **頁に1つも出なかった**(ジャンルは届くのに要素だけ空)。既存 tag 名は dedup・カテゴリは本流と同じ。
            for _tmap, _tcat, _trank in ((_RAKUTEN_TAGS, "Rakuten", 60), (_TAGS_ENRICH, "AI", 55)):
                _tn = [n for k in dict.fromkeys((_stem, _pd.get("slug") or _stem))
                       for n in (_tmap.get(k) or []) if n]
                _tex = {t.get("name") for t in (_pd.get("tags") or []) if isinstance(t, dict)}
                _tadd = [{"name": n, "category": _tcat, "rank": _trank} for n in dict.fromkeys(_tn) if n not in _tex]
                if _tadd:
                    _pd["tags"] = (_pd.get("tags") or []) + _tadd
                    _touched = True
            # ★派生ジャンル規則 = 本流と同じ層を予約頁にも(2026-08-03。規則の正本=_genre_rules.py)
            if _apply_label_fix(_pd):   # ★本流と同じ(レーベルから決める規則より前)
                _touched = True
            _pdrv = _derive_genres(
                _pd.get("title") or "",
                _pd.get("tags") or [],
                f"{_pd.get('catch') or ''}／{_pd.get('synopsis') or ''}",
                [e.get("imprint") for e in (_pd.get("editions") or []) if isinstance(e, dict)],
            ) & set(valid_gens)
            if _pdrv - set(_pd.get("genres") or []):
                _pd["genres"] = sorted(set(_pd.get("genres") or []) | _pdrv)
                _touched = True
            if _hide_tags(_pd, dict.fromkeys((_stem, _pd.get("slug") or _stem))):  # ★表示から外す要素(本流と同じ・派生ジャンルの後)
                _touched = True
            # ★年レンジの追随用に「override 適用前」の巻年を控える(下で使う)。
            def _pp_years(_page):
                _ys = set()
                for _e2 in _page.get("editions") or []:
                    for _pool2 in [_e2.get("volumes") or []] + \
                            [vv.get("volumes") or [] for vv in (_e2.get("versions") or [])]:
                        for _v2 in _pool2:
                            _d2 = str((_v2 or {}).get("release_date") or "")
                            if len(_d2) >= 4 and _d2[:4].isdigit():
                                _ys.add(int(_d2[:4]))
                return _ys
            _years_before = _pp_years(_pd)
            for _e in _pd.get("editions") or []:
                # ★edition.publisher が **内部キー**(kadokawa/kodansha…)のままだと表示に漏れる。
                #   予約頁は種2を通らないので edition_pub_name が効かず、実測1,248版が生キー表示だった
                #   (2026-07-26)。 巻ISBNの**出版者記号**から当時社名に解決する。
                _pb = str(_e.get("publisher") or "")
                if not _pb or re.fullmatch(r"[a-z0-9-]+", _pb):
                    # ★ISBN記号 → 無ければ publishers.yml の表示名(キーの正式な表示形)
                    _nm = edition_pub_name(_e) or (_pub_display_name(_pb) if _pb else None)
                    if _nm:
                        _e["publisher"] = _nm
                        _touched = True
                        # 社名が空だった版(2026-12-29 実測6頁): 頁の社も (unknown) のままだったので合わせる
                        if not _pb and _pd.get("publisher") in (None, "", "(unknown)") and pub_key_of(_nm):
                            _pd["publisher"] = pub_key_of(_nm)
                            _pd["publishers"] = sorted({k for k in (pub_key_of(_x.get("publisher")) for _x in _pd["editions"]) if k})
                for _pool in [_e.get("volumes") or []] + [vv.get("volumes") or [] for vv in (_e.get("versions") or [])]:
                    for _v in _pool:
                        if not _v.get("isbn13"):
                            continue
                        # ★cover-override は本流(L2493付近)と同じ「キーが在れば必ず勝つ」規則で通す
                        #   (2026-08-04 実害: 旧実装は `not cover_url` の時しか埋めず、**仮書影(.gif)は
                        #   非空なので永久に置き換わらなかった**。仮書影が出るのは発売前=予約頁そのもので、
                        #   一番必要な層に seed が届いていなかった。 空文字=書影なし確定も尊重する。
                        #   同ブロックの genre-enrich/genre-append と同型の「予約頁は本流を通らない」漏れ)。
                        _co = get_cover_override()
                        _ck3 = _norm_isbn(_v["isbn13"])
                        if _ck3 in _co:
                            _new = _norm_cover_ex(_co[_ck3]) or None
                            if _v.get("cover_url") != _new:
                                _v["cover_url"] = _new
                                _touched = True
                        elif not _v.get("cover_url"):
                            _cu = _cover_for(_v["isbn13"])
                            if _cu:
                                _v["cover_url"] = _cu
                                _touched = True
                        # ★発売日も本流(_eff_date)と同じ規則でここに通す(2026-09-04 ユーザ発見・実害)。
                        #   予約巻は **後から発売日が動く**(延期/前倒し)のに、予約頁は本流を通らないため
                        #   release-date-override.jsonl に正しく書いても**永久に届かなかった**
                        #   = 「予約頁は本流を通らない」穴の5件目(magazine/genre/genre-append/cover に続く)。
                        #   実例: すてごろブッチ!(9784091543295) 2026-08-28 のまま → 実際は 2026-09-28(1か月延期)。
                        #   規則は cover-override と同型「キーが在れば必ず勝つ」。補完(supplement)は空の時だけ。
                        _rdo_p = get_release_date_override()
                        if _ck3 in _rdo_p:
                            if _v.get("release_date") != _rdo_p[_ck3]:
                                _v["release_date"] = _rdo_p[_ck3]
                                _touched = True
                        elif not _v.get("release_date"):
                            _rd_s = get_release_date_supplement().get(_ck3)
                            if _rd_s:
                                _v["release_date"] = _rd_s
                                _touched = True
                        # ★巻説明も本流(clean_vol + 最終pass)と同じ規則でここに通す
                        #   (2026-09-17 ユーザ発見・実害)。 予約頁は本流を通らないため、
                        #   volume-desc-ja.jsonl に文章が在っても**何度promoteしても永久に出ない**
                        #   = 「予約頁は本流を通らない」穴の6件目
                        #   (magazine / genre / genre-append / cover / 発売日 に続く)。
                        #   実測 213頁 358巻が該当(bff・chikuwa-senki 等)。
                        #   規則は補完と同型「空の時だけ」= 既存値は上書きしない(純粋追加)。
                        if not _v.get("description"):
                            _dd = _desc_for(_v["isbn13"])
                            if _dd:
                                _v["description"] = _dd
                                _touched = True
            if _seller_to_publisher(_pd):   # ★本流と同じ(予約頁の種に書いた「売る会社」の名前 → 出した会社)
                _touched = True
                # 頁の社(種のキー)も版の社に合わせる = 版が出した会社に変わったのに頁だけ売る会社のまま、にしない
                _pks = [k for k in (pub_key_of(_e.get("publisher")) for _e in _pd.get("editions") or []) if k]
                if _pks and _pd.get("publisher") not in _pks:
                    _pd["publisher"] = _pks[0]
                    _pd["publishers"] = sorted(set(_pks))
            # ★発売日が動いたら頁の出版年レンジも追随させる(2026-09-04)。
            #   予約頁は種2を通らない=年を再計算する経路が無く、日付だけ override で直すと
            #   「出版年 2026〜2026」なのに巻は 2027 発売、という食い違いが残る。
            #   ★安全弁: 現在の年が「巻から導かれた値」と一致する時だけ追随する
            #   (手で入れた年・連載開始年を上書きしない)。
            # ★本流と同じ最終充填(2026-12-06 仕様書§5 = 「予約頁は本流を通らない」穴の12件目を関数共有で封じる):
            #   著者ヨミ(実測127頁179人が空)・発売日の精密化(63頁70巻)・Kindle・日付正規化。
            if _apply_author_override(_pd):   # ★本流と同じ(2026-12-27)
                _touched = True
            if _final_fill_page(_pd):
                _touched = True
            _years_after = _pp_years(_pd)
            if _years_before and _years_after and _years_after != _years_before:
                if _pd.get("year_started") == min(_years_before):
                    if _pd["year_started"] != min(_years_after):
                        _pd["year_started"] = min(_years_after)
                        _touched = True
                if _pd.get("year_ended") == max(_years_before):
                    if _pd["year_ended"] != max(_years_after):
                        _pd["year_ended"] = max(_years_after)
                        _touched = True
            # ★始まりの年は「載っている最古の巻の年」より後にならない(2026-12-25 ユーザ「不具合直して」・実測207頁)。
            #   予約の巻(2026年)だけで頁を作り、後から前の巻(1巻=2020年 等)を足すと、上の安全弁は
            #   「今の年 = 足した後の最古の巻の年」でないと動かないため、作成時の2026年が残り続けていた
            #   (らーめん再遊記=2020年・信長を殺した男 日輪=2021年)。本流は最古の巻の年から計算するので起きない。
            #   早い方の年(連載開始年として手で入れた年)と、edition-overrides の年の明示は触らない。
            if _years_after and (_pd.get("year_started") or 0) > min(_years_after) \
                    and (_load_edition_overrides().get(_pd.get("slug") or _stem) or {}).get("year_started") is None:
                _pd["year_started"] = min(_years_after)
                _touched = True
            if _strip_author_life_dates(_pd):
                _touched = True
            if _kana_rules.tidy_authors(_pd):  # ★本流と同じ(予約頁の名前は楽天の「姓 名」のままの物が在る)
                _touched = True
            # ★作者の頁のアドレスも本流と同じく(2026-12-27・「予約頁は本流を通らない」穴の13件目):
            #   予約頁はよみだけで romaji が無く、予約頁にしか出ない作者 約2,900人に作者の頁が作られていなかった
            if _author_keys.apply(_pd, romanize_kana):
                _touched = True
            # ★他言語名も本流と同じ規則で(予約頁は本流を通らない穴の7件目にしない)
            _on_new = _other_names.build(_pd, other_names_src)
            if _pd.get("other_names") != _on_new:
                _pd["other_names"] = _on_new
                _touched = True
            # ★文字参照も本流と同じ最終passで(予約頁は本流を通らない穴の8件目にしない。2026-11-04)
            _pd_fixed = _fix_page_text(_pd)
            if _pd_fixed != _pd:
                _pd = _pd_fixed
                _touched = True
            # ★完結の是正(status-corrections)も本流と同じく最優先で通す(2026-11-18・「予約頁は本流を通らない」穴の10件目)。
            #   実害: 「完結適用して」で楽天紹介文に完結明示の86作を seed に入れたのに、予約頁の34作は連載中のままだった
            #   (本流は builder の `_STATUS_CORR.get(o["slug"])` で適用・予約頁はそこを通らない)。
            #   キーは SRC stem か公開 slug(本流と同じ2通り)。
            _scp = _STATUS_CORR.get(_stem) or _STATUS_CORR.get(_pd.get("slug") or "")
            if _scp and _scp.get("status"):
                if _pd.get("status") != _scp["status"]:
                    _pd["status"] = _scp["status"]
                    _touched = True
                if _scp.get("year_ended") and _pd.get("year_ended") != _scp["year_ended"]:
                    _pd["year_ended"] = _scp["year_ended"]
                    _touched = True
            # ★対象読者もレーベル対応表で(2026-11-27・「予約頁は本流を通らない」穴の11件目にしない)
            if _fill_demographic_from_imprint(_pd, _stem):
                _touched = True
            if _demographic_from_magazine(_pd, _stem):  # ★2026-12-13 裁定(本流と同じ・予約頁の穴にしない)
                _touched = True
            if _org_authors_to_original(_pd):  # ★団体名の作者=原作側へ(本流と同じ)
                _touched = True
            with _dst.open("w", encoding="utf-8") as _fh:
                _fh.write("# Regenerated by scripts/_promote-bulk-v2.py (= preorder-pages合流+seed適用)\n")
                yaml.dump(_pd, _fh, allow_unicode=True, sort_keys=False, default_flow_style=False)
            _pp_n += 1
            if _touched:
                _pp_seeded += 1
        print(f"  preorder-pages合流: {_pp_n} (seed適用={_pp_seeded} / 種2側優先skip={_pp_skip} / AniList結線={_pp_anilist})", file=sys.stderr)

    print(f"  巻書誌の役割で著者是正: {_ROLE_FIX_STATS['pages']}頁 (原作者を足した {_ROLE_FIX_STATS['added']}人 / "
          f"作画の役割を直した {_ROLE_FIX_STATS['fixed']}人 / うち最終段で拾った頁 {_ROLE_FIX_STATS.get('pass2', 0)})", file=sys.stderr)
    print(f"  文字参照を戻した頁: {_TEXT_FIX_STATS['pages']} (切れたレーベル名 直した {_TEXT_FIX_STATS['imprint_fixed']}版 / "
          f"空にした {_TEXT_FIX_STATS['imprint_cleared']}版)", file=sys.stderr)
    print(f"  特装版→通常版の入れ替え(種4の通常版を主に): {len(_SPECIAL_SWAPS)}巻", file=sys.stderr)
    print(f"  団体名の作者を原作側へ: {_ORG_AUTHOR_STATS['pages']}頁 / {_ORG_AUTHOR_STATS['moved']}件", file=sys.stderr)
    print(f"\nwrote {stats['regenerated']} yml to {OUT_DIR}", file=sys.stderr)

    # ★版補完seed(editions-supplement.yml)の再適用 = --only 時だけ(2026-10-04 週次preflightで実踏)。
    #   この seed は intake 後段 edisup(_apply-editions-supplement.py)でしか貼られないため、
    #   targeted反映・書影追従の再promote等の --only で seed の版が丸ごと剥がれ、そのまま本番へ出ていた
    #   (9/22〜 ばるぼら/菜/ネオ・ファウスト/ふしぎなメルモ/ルードウィヒ・B の17冊が2週間不可視)。
    #   フルpromote は従来どおり intake の edisup+coverfill に任せる(二重適用しない)。
    #   書影は本流と同じ _cover_for(cover-override 優先 → covers seed)で埋める。
    if ONLY_SLUGS:
        import importlib.util as _ilu
        _spec = _ilu.spec_from_file_location("_edisup", str(ROOT / "scripts" / "_apply-editions-supplement.py"))
        _edisup = _ilu.module_from_spec(_spec)
        _spec.loader.exec_module(_edisup)
        _works = _edisup.load_works()
        _bak = ROOT / ".cache" / f"edisup-bak-only-{datetime.datetime.now().strftime('%Y%m%d-%H%M%S')}"
        _hit = []
        for _stem in sorted(ONLY_SLUGS & set(_works)):
            _fp = OUT_DIR / f"{_stem}.yml"
            if _fp.exists() and _edisup.apply_work(str(_fp), _works[_stem], str(_bak), f"{_stem}.yml", _cover_for):
                _hit.append(_stem)
        if _hit:
            print(f"  版補完seed 再適用(--only): {len(_hit)}作 {_hit}", file=sys.stderr)


if __name__ == "__main__":
    main()
    # ★Windows: 1.9GB級 heap の解放でプロセスが完了後も数分〜居座る(見かけ上ハング=[[promote_hangs_on_exit_windows]])。
    #   出力は全部 with で閉じ済み・スレッド/atexit 無し → flush して即終了(intake.py 経由の終了待ちも消える)。
    #   main() 内の sys.exit(2) 等は SystemExit がここより先に伝播するので終了コードは保たれる。
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(0)
