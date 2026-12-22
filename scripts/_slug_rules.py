"""slug ローマ字化の共通規則 (= 2026-06-10 ユーザ裁定 4規則の実装。 CLAUDE.md「ローマ字化4規則」)。

①長音 = 保持 (= おう→ou / うう→uu 逐字。 旧5/31裁定の drop_long は廃止)
   例外: 英語圏で定着した固有名詞 (= Tokyo 等) は定着綴り (FIXED_SPELLING)
②助詞「ヲ」= o (= ヘボン標準。 wo は使わない。 token 単独の ヲ のみ = 語中の ヲ は不変)
③敬称ハイフン = 呼び出し側 (= v1 split_honorific) が token 分離してから本 module に渡す
④カタカナ外来語 = 英綴り資産 (= gap a/b override 層) が優先、 本 module はヘボン fallback

v1/_slug-assemble/_slug-num-fix が共用。 drop_long は比較・正規化用途でのみ各所に残存
(= 姓ローマ字 [AniList 慣行=長音落ち] / 音写骨格比較 は意図的に旧式維持)。
"""
import json
import re
from pathlib import Path

import pykakasi

_kks = pykakasi.kakasi()
_ROOT = Path(__file__).resolve().parent.parent

# ①例外: 英語圏で定着した固有名詞 (token 単位、 hep 後の綴りで引く)。
# ★2026-06-11 ユーザ採用(A全部)。 ※カントウは「巻頭」同音のため不採用 / 人名(tarou等)は
#   同読み一般語(週一/高1/勇気)と不可分のためヘボン維持(ユーザ報告済)。
FIXED_SPELLING = {
    "toukyou": "tokyo", "tookyoo": "tokyo",
    "kyouto": "kyoto",
    "oosaka": "osaka",
    "koube": "kobe",
    "koushien": "koshien",
    "ooedo": "oedo",
    "shougun": "shogun",
    "shougi": "shogi",
    "juudou": "judo",
    "hokkaidou": "hokkaido",
    "ryuukyuu": "ryukyu",
    "sumou": "sumo",
    "kendou": "kendo",
    "toukai": "tokai",
    "touhoku": "tohoku",
    "kyuudou": "kyudo",
}

# ④埋込カタカナ外来語 = kata-dict(検証済2,412語)を ★ガード付きで token 適用(2026-06-11 ユーザC採用)。
#   ガード: 全カタカナ・2文字以上 / 値=英字のみ3字以上 / 切断防止(値が読みの半分未満なら不採用)。
#   → ゲーム→game / アンソロジー→anthology は通り、 オ→wo / ツー→2 / スローライフ→life は弾く。
_KATA_RE = re.compile(r"^[゠-ヿー・]+$")
_VAL_RE = re.compile(r"^[a-z][a-z-]*$")
try:
    KATA_DICT = json.loads((_ROOT / ".cache" / "kata-dict.json").read_text(encoding="utf-8"))
except OSError:
    KATA_DICT = {}


def hep(kana):
    """かな→ヘボン (pykakasi)。 長音は逐字 (マホウカ→mahouka / スクール→sukuuru)。"""
    return "".join(it["hepburn"] for it in _kks.convert(kana)).lower()


# ★2-3カナの和語/敬称と英単語の同音衝突を防ぐ(サン→sun/ジン→jing/ユウ→iu の実害を確認済)
_DICT_BLACKLIST = {"サン", "クン", "チャン", "サマ", "ドノ", "センパイ", "タン"}


def _dict_value(tok):
    """埋込カタカナ外来語の英綴り (ガード通過時のみ)。 不採用なら None。"""
    if len(tok) < 3 or not _KATA_RE.match(tok) or tok in _DICT_BLACKLIST or tok in _DICT_DENY:
        return None
    v = KATA_DICT.get(tok)
    if not v or not _VAL_RE.match(v):
        return None
    core = v.replace("-", "")
    if len(core) < 3:
        return None
    if 2 * len(core) < len(hep(tok)):   # 切断ガード (スローライフ→life 型)
        return None
    # ★和語の読みが英綴りとして入った誤りを弾く(2026-12-19 月次1.2.23: ヘンキョウハク→henkyou /
    #   ツイホウ→tsuihousareta / オウジョ→joou で頁の slug が化けた)。 値が「ローマ字として読める」かつ
    #   ヘボンの頭/尻が切れた・伸びた・文字の並べ替え = 和語の取り違え(実測46語・英単語の誤爆はマリン/ユートピアだけ)。
    _h = hep(tok)
    if (tok not in _DICT_AFFIX_OK and core != _h and _ROMAJI_RE.match(core)
            and (_h.startswith(core) or core.startswith(_h) or _h.endswith(core) or core.endswith(_h)
                 or sorted(core) == sorted(_h))):
        return None
    return v


_ROMAJI_RE = re.compile(r"^(?:(?:kk|ss|tt|pp|cc|gg|zz|dd|bb|hh|jj|mm|rr|yy|ww|ff)?"
                        r"(?:sh|ch|ts|ky|gy|ny|hy|by|py|my|ry|j|f|[kgsztdnhbpmyrw])?[aiueo]|n)+$")
_DICT_AFFIX_OK = {"マリン", "ユートピア", "ヨンコマ"}   # 上のガードに掛かるが正しい(marine / utopia / 4コマ=4-koma)
#   ★ワタクシ→watashi は NDL のヨミの決まり(私=ワタクシ)を実際の読みに戻す働きなので止めない(_DICT_DENY に入れない)

# ★学習辞書の「意味で訳した/別の読みにすり替わった」誤り(2026-12-19 目視裁定・ローマ字として読める値293語から)。
#   音の似かたでは英単語(make/fate/house)と切り分けられないので名指しで止める → ヘボン(ヨミどおり)に倒れる。
_DICT_DENY = {
    "ダンシ", "ガング", "ケイジ", "ギマイ", "リリス", "セイボ", "ケンメイ", "リユウ", "テツメン", "キンイロ",
    "ゲンソウキョク", "サンセイ", "カケヌケル", "ショモウ", "ヤクシ", "クスシ",
    "ショウケイ", "ガイシャ", "ドケイ", "ソウザブロウ", "メイサクセン", "ナナオ", "ツバメ", "ジュウシチサイ",
    "アヤコ", "ビヨリ", "ガエリ", "カリュウド", "シャッキング", "カンベエ", "ジュウベエ", "トーボ", "デース",
    "チヤン", "タノミ",
}


def token_roman(tok):
    """分かち書き token 1つ → ローマ字 (規則①②④適用、 記号除去)。"""
    if tok in ("ヲ", "を"):
        return "o"
    v = _dict_value(tok)
    if v:
        return v
    r = re.sub(r"[^a-z0-9]+", "", hep(tok))
    return FIXED_SPELLING.get(r, r)
