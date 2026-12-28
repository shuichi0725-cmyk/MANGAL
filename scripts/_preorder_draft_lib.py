#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""予約ドラフト整形の共通ライブラリ(2026-07-09 全面作り直し)。

今日のユーザ指摘8点への恒久対処:
  1. 〜副題〜 / ～副題～ を副題として分離(slug/kanaに入れない)
  2. slug=分かち書き(pykakasi語境界 or 楽天titleKanaのスペース)でハイフン区切り
  3. title_kana=カタカナのみ(ひらがな→カタカナ変換、漢字残る=捏造→None返し=hold)
  4. slug空→None(hold)。"2026"だけのゴミslug禁止
  5. 英語はそのまま(STRAY等・pykakasiがローマ字化しない英字は保持)
  6. 末尾@COMIC / (仮) / 巻番号 を題からもkanaからも除去
  7. genreは楽天caption経由(enrich)=ここでは空。demographic=subgenre写像
  8. pykakasi(汎用装置)を使う。手書きK2Rでなく。

使い方: from _preorder_draft_lib import clean_title, clean_kana, make_slug
"""
import re
import unicodedata

try:
    import pykakasi
    _KKS = pykakasi.kakasi()
except Exception:
    _KKS = None

# ★末尾の巻表示(2026-08-08 大幅拡張。それまで取りこぼしていた型をユーザに次々指摘された):
#   旧: (N) / 第N巻 / 空白+N / かな漢字の直後のN  だけ
#   追加: **(全N)/(全N巻)/(N巻)**(温泉シャーク(全1)・Mother(全1)・ツノカクシ(全1)・エドゼニ(1巻)) /
#         **ラテン・記号の直後の裸数字**(THE COMIC10 / ズバババァーン!!1) /
#         **上下中・前後編**(ムジナの城（上）・サムライトルーパー 上)。
#   ★巻表示は題ではないので必ず剥がす。剥がし忘れると「よけいな文字」として表示に出る。
_VOL_TAIL = re.compile(
    r"(?:[（(]\s*全?\s*\d{1,3}\s*巻?\s*[)）]"          # (1) (全1) (1巻) (全1巻)
    r"|[（(]\s*第?\s*[一二三四五六七八九十百]+\s*巻\s*[)）]"  # ★漢数字の巻表示(一巻)(第三巻) 2026-09-04
    r"|第\s*\d{1,3}\s*巻"                               # 第1巻
    r"|[\s　]*(?<![\d全既・〜~\-－,、.．+＋&＆])\d{1,3}\s*巻"                      # ★裸の「N巻」(空白あり/記号直結。2026-11-11 一迅社の楽天題「…悪くもない？1巻」「死神と令嬢　2巻」型。split_title は読めていたのに題に残り slug生成不可/全巻回収不成立に落ちた)
    r"|[\s　]*[\[［]\s*\d{1,3}\s*[\]］]"                 # ★[2](2026-10-31 ジャックジャンヌ FOLIAGE [2] 型。split_title A0 と対)
    r"|[\s　]+全?\d{1,3}"                               # 空白+1 / 空白+全1
    r"|(?<=[ぁ-んァ-ヶ一-鿿])\d{1,3}"                   # かな漢字の直後の裸数字(既存)
    r"|[\s　]*[（(](?:(?:上|下|中)巻?|前編|後編)[)）]"     # ★括弧付きの上下中(巻付き可)・前後編
    r"|[\s　]+(?:(?:上|下|中)巻|前編|後編)"                # ★空白+上下中巻・前後編
    r"|[\s　]+(?:上|下|中)"                              # ★空白+上下中(裸)
    r"|(?<=.{3})(?<![+＋&＆・/／])(?:上|下|中)巻"                        # ★直結の上巻/中巻/下巻(2026-10-13 それゆけ!! 魔界学校上巻 型。split_title D2 と対)
    r"|[\s　]*(?:VOLUME|VOL\.?)[\s　]*\d{1,3}"          # ★VOLUME N / VOL.N (2026-09-14 痛覚探偵型)
    r"|[\s　]*[（(]?\s*[巻其][ノの之]\s*(?:\d{1,3}|[一二三四五六七八九十]{1,4})\s*(?:[（(][^()（）]*[)）])?\s*[)）]?"  # ★巻ノ1/巻之五/其ノ2(2026-09-24)
    r"|[\s　]*[（(]\s*第?\s*\d{1,3}\s*集\s*(?:[（(][^()（）]*[)）])?\s*[)）]?"            # ★(第2集)/(12集)
    r"|[\s　]+第\s*(?:\d{1,3}|[一二三四五六七八九十]{1,4})\s*集"                         # ★ 第3集
    r"|[\s　]*[（(]\s*v\.\s*\d{1,3}\s*[)）]"                                             # ★(v.2)
    r"|[\s　]*[（(]\s*第?\s*\d{1,3}\s*巻?\s*[（(][^()（）]*[)）]\s*[)）]"                 # ★(2(副題))
    r"|[\s　]*[（(](?:XC|XL|L?X{0,3})(?:IX|IV|V?I{0,3})[)）]"   # ★括弧付きローマ数字(Ⅻ=XII 2026-09-14 部長の夜テク型)
    r"|[\s　]*\d{1,3}\s*[（(]コミックス[)）]"            # ★N（コミックス）(2026-10-08 酔っ払い令嬢…3（コミックス）型)
    r"|[\s　]*[（(]コミック[)）][\s　]*\d{0,3}"          # ★（コミック）1(2026-11-25 学園一かわいい後輩の…。（コミック）1 型=GAコミック)
    r"|(?<=[^\d〜～][〜～])\d{1,3}"                           # ★閉じ〜直後の数字(2026-11-25 “愛されない運命”…〜時戻り王妃の二度目の結婚〜1 型。split_title は確定扱い)
    r"|(?<=[」』])\d{1,3}"                                    # ★閉じかぎ直後の数字(2026-12-19 「ねえ、俺だけにして？」1 型。楽天累積で該当4題=全部巻番号・本番題に該当0)
    r"|(?<=。)\d{1,3}"                                       # ★句点直後の数字(2026-12-06 乙女ゲームの悪役貴族に…買ってみた。1 型。楽天累積で36題=全部巻番号。全角ピリオド．は Vol．N があるので含めない)
    r"(?:[\s　]+(?:ONE|TWO|THREE|FOUR|FIVE|SIX|SEVEN|EIGHT|NINE|TEN|ELEVEN|TWELVE))?"
    r")\s*$", re.I)
# ★**ラテン/記号の直後の裸数字は剥がさない**(2026-08-08 検討して却下)。
#   「THE COMIC10」型は剥がしたいが、同じ規則が「ワイルド7」「AKIRA1」型の**題に含まれる数字**を壊す。
#   数字の剥離は本質的に曖昧なので、**曖昧な型は簿(出荷前レビュー)に回して人が裁く**方針にする。
#   ★なお既存の「かな漢字の直後の裸数字」も「ワイルド7」→「ワイルド」と壊す既知の穴だが、
#   長年の挙動なので今回は触らない(変えると別の回帰が出る)。新規題に数字が付く作品は簿で拾うこと。
_SUB = re.compile(r"[\s　]*[〜～\-][^〜～]*?[〜～]\s*$")   # 〜副題〜 / ～副題～
_ATCOMIC = re.compile(r"(?:[@＠]\s*comic|[\s　]+THE\s+COMIC)\s*$", re.I)  # ★「〜 THE COMIC」尾も剥離(ユーザ裁定 2026-07-15)
_PROV = re.compile(r"[（(]\s*仮\s*[)）]")


_SCOPE_OUT = re.compile(r"めくり|カレンダー|ぬりえ|塗り絵|写真集|(?<![漫怪劇])画集|イラスト集|ファンブック|設定資料|ガイドブック|公式ガイド|データブック|ビジュアルブック|原画集|ムック|フィギュア|カードゲーム|トレカ|グッズ|下敷き|ノート|手帳|(?:^|\s)artbook"
                        r"|ポスター(?:コレクション|ブック|BOOK|BOX|大全)", re.I)
# ★大事典型(ドラえもんひみつ道具大事典すり抜け 2026-07-15)は「言葉だけで決めない」組へ移した(2026-12-25 ユーザ「表の通り」):
#   『キテレツ大百科』『歴史年表大事典』のような漫画の題にも使う言葉。 scope_out ではなく scope_review が拾い、
#   保留の理由に「漫画かどうか人が見る」と書く(黙って「非漫画」にしない)。
_SCOPE_REVIEW = re.compile(r"大事典|大百科|大図鑑|名鑑")   # ほかの言葉(攻略本・必勝法 等)は前からここで止めていない
# ★ポスター本(2026-10-08 ドラミちゃん かわいいポスターコレクション2 が頁『ドラミちゃん』(1巻)の2巻として続巻判定された)。
#   裸の「ポスター」は使わない(バットマン：インポスター)。楽天ローカル36.7万題で34件=全部ポスター本か特装版、本番題0件。


# ★楽天の著者欄を1人ずつに分ける(2026-12-25 新設)。括弧の中の「/」「,」では割らない
#   =「なしのき/「刀剣乱舞ONLINE」より (DMM GAMES/NITRO PLUS)」が3人に割れ、「NITRO PLUS)」という作者ができていた。
#   閉じ忘れの括弧が在る時は、括弧を見ずに今までどおり割る(1人に固まるより安全)。
_CREDIT_SEP = "/,、;；"
_CREDIT_OPEN, _CREDIT_CLOSE = "（(「『[［【", "）)」』]］】"


def split_credits(s):
    s = str(s or "")
    out, cur, depth = [], "", 0
    for ch in s:
        if ch in _CREDIT_OPEN:
            depth += 1
        elif ch in _CREDIT_CLOSE:
            depth -= 1
        if ch in _CREDIT_SEP and depth <= 0:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    out.append(cur)
    if depth != 0:
        out = re.split("[" + re.escape(_CREDIT_SEP) + "]", s)
    return [x.strip() for x in out if x.strip()]


def scope_out(title):
    """漫画でない(カレンダー/画集/グッズ等)=Trueなら掲載対象外。"""
    return bool(_SCOPE_OUT.search(str(title or "")))


def scope_review(title):
    """★言葉だけでは決めない題 = 保留の理由を返す("" = 該当なし)。 漫画家が描いた漫画なら載せる・関連書なら外す、を人が見て決める。"""
    m = _SCOPE_REVIEW.search(str(title or ""))
    return f"題の言葉『{m.group()}』=漫画家が描いた漫画なら載せる・図鑑や攻略本なら外す(人が見る)" if m else ""


# ★評論/研究書ゲート(2026-09-04 手塚SFの世界型)。漫画作品名を含む題は _SCOPE_OUT を素通りするので
#   題でなく **caption の語彙** で見る。①コミックレーベル(seriesName)が無い ②評論の語がある
#   ③caption が自分を漫画だと名乗っていない、の3条件AND。
#   ★③が要る: ②だけだと「グルメコミックエッセイ」「夕暮宇宙船短編集(あとがき/解説付き)」など
#   本物の漫画まで拾う(2026-09-04 実測で2件誤検出→③を足して0件に)。
#   実測: 楽天予約2,823件中3件のみ発火(手塚SF評論/地球の歩き方Dr.STONE/手塚マンガで憲法九条を読む)= 全て真陽性。
#   ★deny でなく hold(人が裁定)にする [[never_delete_because_broken]]。
_CRITICISM_CAPTION = re.compile(
    r"読み解く|読み解き|論じ|考察|評論|研究書|入門の決定版|にせまる一冊|に迫る一冊|作品解説|評伝|の全貌に迫")
_SELF_DECLARED_MANGA = re.compile(r"コミック|漫画|マンガ|まんが|画・|作画")


def looks_like_criticism(rec):
    """★評論/研究書の疑い(=hold にして人が裁く)。deny はしない。
    rec = 楽天harvestの1レコード。実例: 『アトム』と『火の鳥』手塚SFの世界(鳥影社・レーベル無し・
    caption に「読み解く」「作品解説を超えた」)。本番66k頁で鳥影社の漫画は0件だった。"""
    if str(rec.get("seriesName") or "").strip():
        return False                      # コミックレーベルが付いている=漫画側として扱う
    cap = str(rec.get("caption") or rec.get("itemCaption") or "")
    if not cap or not _CRITICISM_CAPTION.search(cap):
        return False
    return not _SELF_DECLARED_MANGA.search(cap)   # 自分を漫画だと名乗る紹介文は除外


def author_is_anthology(rec):
    """★アンソロジー誌/合同誌(= 掲載対象外。CLAUDE.md 関連書patterns「アンソロジー」)。
    楽天は複数作家の合同本の著者欄に **文字どおり「アンソロジー」** を入れる。
    2026-09-20 ユーザ指摘(ねこぱんち)を起点に掃引したところ、この signal で本番に
    **14頁**すり抜けていた(思い出食堂/ひとりごはん/ときめきごはん/みんなの食卓/アウトドアごはん/
    世にも奇妙な時代劇/まんがでイッキ読み/ねこぱんち 各号)。全14頁とも予約経路由来=ここが唯一の漏れ口。
    ★実測(2026-09-20 harvest 3,674件): 該当25件は**全部アンソロジー**(偽陽性0)。
    題に「アンソロジー」が無い号(思い出食堂 豆腐の味噌汁編 等)も捕まるので題ゲートでは代替できない。
    ★完全一致で見ること: 「アンソロジー編集部」等の部分一致まで拾うと作家名を巻き込みうる。"""
    return any(x.strip() == "アンソロジー" for x in str(rec.get("author") or "").split("/"))


def looks_like_many_credits(rec):
    """★書籍(小説/アンソロジー/グラフィックノベル)の疑い(= hold にして人が裁く)。deny はしない。
    2026-09-19 ユーザ指摘『宇宙戦艦ヤマト 黎明篇 第3部 ツァラトゥストラ・ゾーン』=小説が
    preview まで通った。著者欄= 岡秀樹(SF小説家)/アステロイド6/umegrafix 梅野隆児/西川伸司
    (メカデザイン・挿絵)/西崎義展/西崎彰司(原案) の6人で、楽天seriesName(コミックレーベル)が空。

    signal = 「コミックレーベル無し かつ 著者クレジット5人以上」。漫画は原作+作画+キャラ原案で
    多くても3〜4人に収まり、5人以上は小説の挿絵陣・アンソロジーの寄稿者・翻訳コミックの制作陣になる。
    ★実測(2026-09-19 harvest 3,674件): 該当4件のうち3件が掲載対象外
    (ヤマト小説 / 我慢できないギャル アンソロジーコミック / デューン 砂の惑星 グラフィックノベル3)、
    真漫画は1件(裏切られた盗賊=一迅社)。偽陽性1件は人が1行見れば通せる密度なので hold が妥当。
    ★deny にしないこと: 原作+作画+キャラ原案+監修+協力 の正当な5人組は在りうる。"""
    if str(rec.get("seriesName") or "").strip():
        return False                      # コミックレーベルが付いている=漫画側として扱う
    n = len([x for x in str(rec.get("author") or "").split("/") if x.strip()])
    return n >= 5


_ANIME_COMIC_CAPTION = re.compile(r"アニメコミックス?化|アニメコミックス[】」』]|フィルムコミック|フィルムブック")


def scope_out_rec(rec):
    """★題だけを見る scope_out() の死角(2026-10-03 実踏3件)。掲載対象外の疑い理由を返す(無ければ None)。
    ・題の「グラフィックノベル」= 翻訳コミック(MrBeast/マンダロリアン/デューン)。アメコミ翻訳=scope外
    ・レーベル欄(seriesName)の「ムック」= 雑誌扱いの関連書(遊☆戯☆王ジャンプ=集英社ムック)。題には出ない
    ・caption の「アニメコミックス化」= アニメ映像のコミック(名探偵コナン エピソードZERO 工藤新一水族館事件)。
      題に「アニメコミック」が無くても紹介文が自分で名乗る
    実測(2026-10-03 楽天予約 4,025件): 8件発火・全て真陽性。★deny でなく hold(人が裁定)。"""
    t = str(rec.get("title") or "")
    if "グラフィックノベル" in t:
        return "翻訳グラフィックノベル(題に『グラフィックノベル』)=アメコミ翻訳=掲載scope外の疑い→人裁定"
    # ★英字の Mook も同じ(2026-12-10 HAL'S MOTO FINAL = レーベル「Motor Magazine Mook」・紹介文なし)
    if re.search(r"ムック|mook", str(rec.get("seriesName") or ""), re.I):
        return "レーベルがムック(雑誌扱いの関連書)=掲載scope外の疑い→人裁定"
    m = _ANIME_COMIC_CAPTION.search(str(rec.get("caption") or rec.get("itemCaption") or ""))
    if m:
        return f"アニメコミック(caption『{m.group()}』)=掲載scope外の疑い→人裁定"
    # ★画集(2026-10-08 千歳くんはラムネ瓶のなか raemz ARTWORKS = 「初画集」・レーベル欄「原画集・イラストブック」)。
    #   題に「画集」が無いので scope_out を素通りしていた。レーベル欄と題の英語表記で拾う。
    m = re.search(r"原画集|画集|イラストブック|イラスト集|アートブック|ビジュアルブック", str(rec.get("seriesName") or ""))
    if m:
        return f"画集レーベル(seriesName『{m.group()}』)=漫画でない→人裁定"
    m = re.search(r"ART\s?WORKS|アートワークス|ビジュアルアートブック", t, re.I)
    if m:
        return f"画集(題『{m.group()}』)=漫画でない→人裁定"
    # ★小説版(2026-10-31 小説 機動戦士ガンダム 水星の魔女 全6巻が新作頁になった)。題が「小説␣」で始まる/ノベライズを名乗る。
    #   「小説家…」型の漫画題は空白が無いので当たらない
    if re.match(r"\s*小説[\s　]", t) or "ノベライズ" in t:
        return "小説版(題『小説 …』/ノベライズ)=漫画でない→人裁定"
    return None


_SERIES_NTH = re.compile(r"(?:シリーズ)?第\s*([2-9２-９]|[1-9１-９][0-9０-９]|[二三四五六七八九十]+)\s*弾")


def new_work_hold_reason(rec):
    """★新作1巻(gen-preview)だけに効かせる保留理由(2026-10-08)。無ければ None。捨てない= 人が裁く。
    ・著者欄が「…ほか」で切れている + 題に巻数が無い + 紹介文が無い = アンソロジーの疑い
      (FLOW GLOW -MAKE IT GLOW- / スペリオールμ BIBLE。巻数の付いた ホロビート（1）=原作者クレジットの「ほか」は通す)
    ・紹介文が自分を「シリーズ第N弾」(N>=2)と名乗る = 頁の無いシリーズの途中の本(心霊浄化師 神楽京 魂の狩人 = 第9弾)。
      巻番号が題に無いので分類器は新作1巻と見る= 単巻先行登録の禁止に当たる → 全巻回収が先。"""
    cap = str(rec.get("caption") or rec.get("itemCaption") or "")
    if re.search(r"(?:ほか|他)\s*$", str(rec.get("author") or "")) and not cap.strip():
        try:
            from _preorder_title_lib import split_title
            st = split_title(rec.get("title"))
            novol = st.get("vol") is None and not st.get("vol_suspect") and not st.get("part")
        except Exception:
            novol = False
        if novol:
            return "アンソロジー疑い(著者欄が『…ほか』+題に巻数なし+紹介文なし)→人裁定"
    m = _SERIES_NTH.search(cap)
    if m:
        return f"紹介文が『{m.group()}』=頁の無いシリーズの途中の本(単巻先行登録禁止)→全巻回収して人裁定"
    return None


_BONUS_PREFIX = re.compile(r"^【楽天ブックス限定(?:デジタル)?特典】[\s　]*")


def _strip_trailing_paren(t):
    """末尾の括弧ひと組(入れ子ごと)を落とす。末尾が ) でなければそのまま。"""
    t = t.rstrip()
    if not t.endswith(")"):
        return t
    depth = 0
    for i in range(len(t) - 1, -1, -1):
        if t[i] == ")":
            depth += 1
        elif t[i] == "(":
            depth -= 1
            if depth == 0:
                return t[:i].rstrip() or t
    return t


def clean_title(title):
    """→ (base, subtitle, provisional). provisional=True なら (仮)=hold対象。"""
    t = unicodedata.normalize("NFKC", str(title or "")).strip()
    # ★楽天の限定特典つき商品の題(2026-12-14 実踏: 「【楽天ブックス限定デジタル特典】国際線外資系CA、 カフェ店長になる
    #   (描きおろし画像データ(限定動画QRコードつき))」がそのまま題になった)。本体は普通のISBNの本=題だけ戻す:
    #   先頭の【楽天ブックス限定(デジタル)特典】・末尾の特典の説明(入れ子の括弧ごと)・読点のあとの空白を落とす。
    #   この前置きの付いた題だけに効かせる(楽天累積9,711題で 978/979 始まりは4題)。
    if _BONUS_PREFIX.match(t):
        t = _strip_trailing_paren(_BONUS_PREFIX.sub("", t))
        t = re.sub(r"(?<=[、。])[\s　]+", "", t)
    prov = bool(_PROV.search(t))
    t = _PROV.sub("", t).strip()
    # ★最終巻の印「(完)」は題ではない(2026-10-13 スクウェア・エニックスの楽天題「…（2）(完)」「…下巻(完)」)。
    #   残すと後ろの巻表示が末尾でなくなり _VOL_TAIL が何も剥がせず、題に「(2)(完)」が出る。
    t = re.sub(r"[\s　]*[（(]完[)）]\s*$", "", t).strip()
    # ★ヨミ注記の【カナ】は題ではない(2026-12-11 実踏: 「THE A-MEN【ザ ア メン】（1）」の題に【ザ ア メン】が残った)。
    #   ★英字の直後に来る、中身がカナ/空白/中黒だけの【】に限る(英字題のヨミ注記)。
    #   【テイム】【パリイ】【ダンジョン】のような題の一部(カナ語の強調)は残す=楽天累積9,700題で突合して絞った。
    t = re.sub(r"(?<=[A-Za-z])【[ァ-ヶー\s　・]+】", "", t).strip()
    sub = None
    # ★末尾の [巻番号 / @COMIC / 〜副題〜] を順不同で安定するまでループ除去(@COMIC後に(N)型に対応)
    for _ in range(5):
        t0 = t
        m = _SUB.search(t)
        if m:
            sub = m.group().strip(" 　〜～-")
            t = t[:m.start()].strip()
        t = _VOL_TAIL.sub("", t).strip()      # 末尾巻番号 (N)/第N巻/裸N
        t = _ATCOMIC.sub("", t).strip()       # @COMIC
        # ★題中の巻数+副題型(2026-07-14 アメと傷2型): 「base N 副題文」→ base+副題に分離
        #   (巻数は捨てる=巻番号はISBN側が正。baseが数字で終わる題(20世紀少年等)は対象外)
        m2 = re.match(r"^(.{2,}?)[\s　]*[（(]?(\d{1,2})[)）]?[\s　]+(.{4,})$", t)
        if m2 and sub is None and not re.search(r"\d$", m2.group(1).strip()):
            t = m2.group(1).strip()
            sub = m2.group(3).strip()
        if t == t0:
            break
    t = re.sub(r"[\s　]+$", "", t)
    return t, sub, prov


def _hira2kata(s):
    return "".join(chr(ord(c) + 0x60) if "ぁ" <= c <= "ゖ" else c for c in s)


_ATCOMIC_KANA = re.compile(r"(?:アット|ザ)コミック\s*$")  # ★ザコミック=THE COMICの読み尾(2026-07-15)
# ★ラテンの巻表示がヨミ欄へ素通しされる型(痛覚探偵 …VOLUME2TWO 2026-09-14)も剥がす。
#   楽天は題のラテン部をそのままヨミに入れるため、カナ読みの規則だけでは落ちない。
# ★2026-12-03 是正(14歳の裁判官→「サイバ」・ドカベン→「ドカベ」型): 数詞を**文字クラス**で書いていたため
#   「ン」単独(サ**ン**/ヨ**ン**の字)に当たり、題末尾の「…ンカン」(裁判官/空間/館/5年間)を巻読みとして削っていた。
#   数詞を**語の選択**にした。楽天予約6,362ヨミで新旧突合=変化19件・全て改善(悪化0)。
_VOL_NUM_WORD = r"(?:イチ|ニ|サン|ヨン|ゴ|ロク|ナナ|ハチ|キュウ|ジュウ|ゼロ|第)"
_VOL_KANA = re.compile(r"(?:ダイ)?" + _VOL_NUM_WORD + r"+カン\s*$"
                       r"|[\s　]*(?:マキノ|カンノ)" + _VOL_NUM_WORD + r"+\s*$"  # ★巻之五=マキノゴ/カンノサン(2026-09-24 楽天ヨミ実測)。★ソノN は剥がさない(題側の「その六」は巻として剥がしていない=題とヨミがずれる)
                       r"|(?:VOLUME|VOL\.?)\s*\d{1,3}"
                       r"(?:\s*(?:ONE|TWO|THREE|FOUR|FIVE|SIX|SEVEN|EIGHT|NINE|TEN|ELEVEN|TWELVE))?\s*$", re.I)


def _to_kata_reading(text):
    """漢字/かな混じり→カタカナ読み(pykakasi)。副題読みの差し引き用。"""
    if not text or not _KKS:
        return ""
    r = "".join(p["hira"] for p in _KKS.convert(str(text)))
    r = _hira2kata(r)
    return re.sub(r"[^ァ-ヶー]", "", r)


_KANA_NUM_TAIL = re.compile(
    r"^(イチ|ニ|サン|ヨン|ゴ|ロク|ナナ|ハチ|キュウ|ジュウ(イチ|ニ|サン|ヨン|ゴ|ロク|ナナ|ハチ|キュウ)?|"
    r"ジョウ|ゲ|チュウ|(ザ)?コミック(イチ|ニ|サン|ヨン|ゴ)?|"
    # ★N（コミックス）のヨミ尾(2026-10-08 楽天実測「…ケッカサンコミック」): 巻数読み+コミック(ス)。
    #   kana_tail_trim は接頭辞が題の装置読みと一致した時だけ切るので、ここを広げても題の一部は切らない。
    r"(イチ|ニ|サン|ヨン|ゴ|ロク|ナナ|ハチ|キュウ|ジュウ(イチ|ニ|サン|ヨン|ゴ|ロク|ナナ|ハチ|キュウ)?)コミックス?)$")

_slug_device = None
def _device():
    global _slug_device
    if _slug_device is None:
        try:
            from _slug_kana_lib import make_slug as _impl
            _slug_device = _impl
        except Exception:
            _slug_device = False
    return _slug_device or None


_DIGIT_READ = {"0": "zero", "1": "ichi", "2": "ni", "3": "san", "4": "yon", "5": "go",
               "6": "roku", "7": "nana", "8": "hachi", "9": "kyuu", "10": "juu"}


def _letters(s):
    """比較用正規化(等値判定専用): 記号除去+小文字。数字→音読み展開(slug数字keep vs ヨミのイチニ差吸収)。
    助詞ゆらぎ(は=wa/ha・を=o/wo・へ=e/he)は両辺同写像で潰す(比較にのみ使い表示には使わない)。"""
    t = re.sub(r"[^a-z0-9]", "", str(s or "").lower())
    t = re.sub(r"10|\d", lambda m: _DIGIT_READ.get(m.group(), m.group()), t)
    return t.replace("wo", "o").replace("ha", "wa").replace("he", "e")


_VOL_READ = {1: "イチ", 2: "ニ", 3: "サン", 4: "ヨン", 5: "ゴ", 6: "ロク", 7: "ナナ", 8: "ハチ",
             9: "キュウ", 10: "ジュウ", 11: "ジュウイチ", 12: "ジュウニ", 13: "ジュウサン"}


def strip_kana_known_vol(kana, vol=None, part=None, base=None):
    """★楽天ヨミ末尾の巻数読みを「巻番号が判っている時だけ」剥がす (= 2026-09-14)

    kana_tail_trim は基底題の装置読みとの一致を頼りにするため、題に当て字/ラテンが混じると
    不発になる(聖弁護士の罪と罰→ヒジリベンゴシノツミトバツ「イチ」/ カメの足でポップステップ「イチ」/
    100万分の1ルクス→…ルクス「ジョウ」が preview まで通った)。
    ここでは**その巻の番号(または上下巻ラベル)が既知**なので、末尾がその読みに一致する時だけ落とす。
    推測はしない= 番号と読みが噛み合わない末尾は触らない(捏造回避)。"""
    if not kana:
        return kana
    k = str(kana).strip()
    # ★偽陽性ガード(史上最強の弟子ケンイチ型): 題そのものの読みが同じ尾で終わるなら巻数読みではない。
    #   base を渡さない/装置が無い時は**剥がさない**(捏造回避の保守側に倒す)。
    base_read = None
    if base:
        dev = _device()
        if dev:
            try:
                base_read = _letters(dev(base))
            except Exception:
                base_read = None
    tails = []
    if part in ("上", "下", "中"):
        tails += [{"上": "ジョウ", "下": "ゲ", "中": "チュウ"}[part] + "カン",
                  {"上": "ジョウ", "下": "ゲ", "中": "チュウ"}[part]]
    if isinstance(vol, int):
        if vol == 1:
            tails += ["ジョウカン", "ジョウ"]          # 上下巻の第1巻はヨミが「ジョウ」のことがある
            tails += ["ダイイッカン", "イッカン"]     # ★「1」の楽天ヨミが促音の「イッカン」(2026-12-24 魔王様、結婚です！→…デスイッカン)
        if vol == 2:
            tails += ["ゲカン", "ゲ"]
        if _VOL_READ.get(vol):
            tails += [f"ダイ{_VOL_READ[vol]}カン", f"{_VOL_READ[vol]}カン", _VOL_READ[vol]]
        tails.append(str(vol))
    for t in sorted(set(tails), key=len, reverse=True):
        if len(k) <= len(t) + 2 or not k.endswith(t):
            continue
        t_read = _letters(_device()(t)) if base_read else ""
        if base_read and t_read and base_read.endswith(t_read):
            continue                                   # 題の読み自体がその尾=巻数読みでない
        return k[: -len(t)].strip()
    return k


def kana_tail_trim(base, kana):
    """★2026-07-14(1,029ドラフト裁定の学び): 楽天titleKanaは巻タイトル由来のため
    末尾に裸の巻数読み(アカルイミライ「ニ」型)が乗ることがある。
    基底題の装置読みに一致する接頭辞+残尾が数読み → 接頭辞に自動トリム。該当なしはそのまま返す。"""
    dev = _device()
    if not (dev and base and kana):
        return kana
    try:
        tgt = _letters(dev(base))
    except Exception:
        return kana
    # ★第2の照合先(2026-09-04 Code;OSINT型): 題にラテンが混じると装置読みが一致せずトリムが
    #   不発になる。題からカタカナだけを抜いた文字列との**完全一致**なら安全にトリムできる
    #   (推測でなく題に実在するカタカナとの一致なので捏造にならない)。
    tgt_kata = re.sub(r"[^ァ-ヶー]", "", unicodedata.normalize("NFKC", str(base)))
    if len(tgt_kata) < 3:
        tgt_kata = None
    if not tgt or _letters(dev(kana)) == tgt:
        return kana
    for i in range(len(kana) - 1, max(2, len(kana) // 2) - 1, -1):
        tail = kana[i:]
        if not _KANA_NUM_TAIL.match(tail):
            continue
        if tgt_kata and kana[:i] == tgt_kata:
            return kana[:i]
        try:
            if _letters(dev(kana[:i])) == tgt:
                return kana[:i]
        except Exception:
            return kana
    return kana


def _kana_dict_reading(base, kana):
    """★辞書英語化の差でヨミ一致ゲートが誤flagしないための第2読み(2026-09-04 #介護ロボット型)。
    janome はヨミ側の長いカタカナ連を1語(未知語)として扱うため katakana-english.yml の変換が効かず、
    題側だけ英語綴り(robot)・ヨミ側はカナ転写(robotto)になって「不一致」に見える。
    ★題に**実在する**辞書見出し語だけをヨミ側にも空白で切り出し、同じ装置に通して比べる
    (推測で語を足さない=捏造にならない)。該当語が無ければ None。"""
    try:
        from _slug_kana_lib import KEYS as _KEYS, make_slug as _dev
    except Exception:
        return None
    b, k = str(base or ""), str(kana or "")
    keys = [x for x in _KEYS if x and len(x) >= 2 and x in b]   # 題に実在する見出し語だけ
    if not keys:
        return None
    # ★左から最長一致で1回だけ走査する(2026-09-04)。単純な replace の繰り返しだと
    #   部分一致キーが既に切った語の内側をさらに割る(シャーロック→シャー+ロック / ホームズ→ホーム+ズ)。
    out, i = [], 0
    while i < len(k):
        for x in keys:                   # _KEYS は長い順
            if k.startswith(x, i):
                out.append(" " + x + " ")
                i += len(x)
                break
        else:
            out.append(k[i])
            i += 1
    seg = re.sub(r"[\s　]+", " ", "".join(out)).strip()
    if seg == k:
        return None
    try:
        return _dev(seg)
    except Exception:
        return None


def slug_kana_gate(base, kana, slug, out_tsv="docs/production-diagnostics/slug-gate-pending.tsv"):
    """★ヨミ一致ゲート(2026-07-14): 装置が題から読んだ綴りとヨミから読んだ綴りが不一致
    (剣聖→ken-hijiri型の漢字誤読リスク)なら pending tsv に1行残す(fail-open=生成は止めない)。
    戻り値 True=一致/False=flag済み。"""
    dev = _device()
    if not (dev and base and kana and slug):
        return True
    try:
        if _letters(slug) == _letters(dev(kana)):
            return True
        # ★辞書英語化の差は誤flagにしない(2026-09-04): 題に在る辞書語でヨミを切って比べ直す
        _alt = _kana_dict_reading(base, kana)
        if _alt and _letters(slug) == _letters(_alt):
            return True
    except Exception:
        return True
    try:
        import os
        os.makedirs(os.path.dirname(out_tsv), exist_ok=True)
        # ★追記dedup(2026-09-05): 同じ頁を何度検査しても行が積み上がり、簿が膨らんで
        #   誰も読まなくなっていた(実測 346行中143行が重複)。既存と同じ行は書かない。
        _row = f"{slug}\t{base}\t{kana}"
        if os.path.exists(out_tsv):
            with open(out_tsv, encoding="utf-8") as _f:
                if any(ln.rstrip("\r\n") == _row for ln in _f):
                    return False
        with open(out_tsv, "a", encoding="utf-8") as f:
            f.write(_row + "\n")
    except Exception:
        pass
    return False


def clean_kana(kana, subtitle=None, base=None):
    """楽天titleKana→カタカナのみ基底読み。漢字残る/空/汚染=None(hold=捏造回避)。
    ★楽天kanaの空白=語境界(副題境界でない)なので空白は除去して連結。
    ★副題は「副題読み(pykakasi)を末尾から差し引く」で除去(空白前取りは誤り=リターンズ事故)。
    末尾@COMIC読み(アットコミック)/巻読み(ダイN/Nカン)/(N)/裸数字も除去。
    ★base付きで呼ぶと裸の巻数読み尾(アカルイミライニ型)も装置照合で自動トリム(2026-07-14)。"""
    if not kana:
        return None
    k = unicodedata.normalize("NFKC", str(kana)).strip()
    k = _hira2kata(k)
    _raw_segs = k.split()   # 楽天ヨミの空白=語境界(下の副題差し引きの裏付けに使う)
    # ★英字の副題(2026-12-11 実踏: 街ブラJOKER〜Discover The Next Gotham〜 → ヨミ「マチブラジョーカー ディスカバー ザ
    #   ネクスト ゴッサム1」)。英字は下の機械読みで差し引けないので、楽天ヨミの空白(=語境界)を使い、副題の語数ぶん末尾の
    #   区切りを落とす。副題が英字2語以上・ヨミの区切りが語数+1以上の時だけ。
    if subtitle and re.fullmatch(r"[A-Za-z0-9'&.,!?\-]+(?:[\s　]+[A-Za-z0-9'&.,!?\-]+)+", subtitle.strip()):
        _nw = len(subtitle.split())
        _segs = re.sub(r"[\s　]*[\d０-９]+$", "", k).split()
        # 落とす区切りが全部カタカナ・残る側に英字が無い時だけ(ヨミ欄に英字のまま入った楽天記録=デュエル・マスターズGT3型は触らない)
        if (len(_segs) >= _nw + 1 and all(re.fullmatch(r"[ァ-ヶー・]+", x) for x in _segs[-_nw:])
                and not re.search(r"[A-Za-z]", "".join(_segs[:-_nw]))):
            k = " ".join(_segs[:-_nw])
    # ★副題が分離済みなら、ヨミ側の対の波ダッシュ「〜副題〜」(+後続の巻数)を先に落とす(2026-10-03 実踏:
    #   光の庭〜調香師と失われた香り〜 1 → 下の長音符正規化が開き側の〜を「ー」に変え「ヒカリノニワー」が残った)。
    #   対の〜は括弧であって長音ではない。単独の〜(と〜ふ型)は残るので下の正規化はそのまま効く。
    if subtitle:
        k = re.sub(r"[〜～~][^〜～~]+[〜～~](?=[\s　\d０-９()（）]*$)", "", k)
    # ★カナに挟まれた波ダッシュ=長音符の装飾表記(と〜ふのあわこ→ト〜フノアワコ 2026-09-04)。
    #   ヨミ欄でカナとカナの間に来る〜/～は長音以外に意味を持てないので「ー」へ正規化する。
    #   (カナ以外に挟まれた〜は範囲記号のことがあるので触らない)
    k = re.sub(r"(?<=[ァ-ヶー])[〜～](?=[ァ-ヶー])", "ー", k)
    # ★集英社の楽天ヨミは巻を「／1」で付ける(2026-12-19 実踏: 天才姉妹 1 → テンサイシマイ／1 → 「テンサイシマイ/」が残った)。
    #   NFKC で ／→/ 。スラッシュ+巻数の尾を先に落とす(下の記号除去は / を持たず、数字だけ消えて / が残っていた)。
    k = re.sub(r"[\s　]*/[\s　]*\d+[\s　]*$", "", k)
    k = re.sub(r"[\s　（）()・:：!！?？、。,\.「」『』]+", "", k)   # 空白=語境界→除去・記号除去
    # 末尾の @COMIC読み/巻読み/裸数字 をループ除去
    for _ in range(4):
        k2 = _ATCOMIC_KANA.sub("", k)
        k2 = _VOL_KANA.sub("", k2)
        k2 = re.sub(r"\d+$", "", k2)
        if k2 == k:
            break
        k = k2
    # ★副題の読みを末尾から差し引く(pykakasi読みでfuzzy suffix)
    if subtitle:
        sr = _to_kata_reading(subtitle)
        if sr and len(sr) >= 3 and k.endswith(sr):
            k = k[:-len(sr)]
        elif sr and len(sr) >= 5 and sr[:len(sr) * 3 // 4] in k:  # 部分一致(読みズレ許容)
            k = k[:k.index(sr[:len(sr) * 3 // 4])]
        elif sr and len(sr) >= 8:
            # ★副題の途中で機械読みがずれる型(2026-12-21 実踏: 最恐呪物令嬢 〜彼女は呪物を愛しすぎている〜
            #   愛し=楽天アイシ/機械イトシ → 3/4 一致が効かずヨミに副題が丸ごと残った)。
            #   末尾から副題読みと同じ長さ(±2)の位置で、先頭の半分以上が一致し、かつ★その位置が楽天ヨミの
            #   空白(語境界)の直後である所だけ切る(空白の裏付けが無いと 呪術廻戦/ 型の半端な切れ方をした)。
            _h = max(5, len(sr) // 2)
            _bounds = set()
            _acc = 0
            for _sg in _raw_segs[:-1]:
                _acc += len(re.sub(r"[（）()・:：!！?？、。,\.「」『』〜～~]", "", _sg))
                _bounds.add(_acc)
            for _p in range(max(1, len(k) - len(sr) - 2), max(1, len(k) - len(sr) + 3)):
                if _p in _bounds and k[_p:_p + _h] == sr[:_h]:
                    k = k[:_p]
                    break
    for _ in range(3):
        k2 = _VOL_KANA.sub("", _ATCOMIC_KANA.sub("", k))
        k2 = re.sub(r"\d+$", "", k2)
        if k2 == k:
            break
        k = k2
    # ★副題を差し引いた後に残る前後の波ダッシュ/チルダを落とす(2026-09-19 実踏:
    #   「ツガイシッカク~」「オットガシニカケタノデ…ハナシ~」が preview まで通った)。
    #   楽天ヨミは副題を ~…~ で括るため、差し引き後に開き側の ~ が語尾に残る。
    #   ★長音符 ー は落とさない(コーヒー型を壊す)。内側の ~ も触らない(範囲記号のことがある)。
    k = re.sub(r"^[〜～~]+|[〜～~]+$", "", k)
    if re.search(r"[一-鿿]", k):                # 漢字残り=楽天ヨミ無し→hold
        return None
    if "アットコミック" in k:                     # 差し引けなかった@COMIC=汚染→hold
        return None
    # ★安全網(捏造回避): 副題読みの差し引きは pykakasi 読みズレで失敗しうる。
    #   基底題ヨミは通常32字以下。超過=副題連結が残った疑い→hold(NDL照合キューへ)。
    #   ★長題誤holdの是正(2026-07-10 不貞の子=基底40字なろう系): 基底題の機械読み長と
    #     整合する(比0.6〜1.5)なら本物の長題として通す(副題汚染なら読み長より大きく膨らむ)。
    if len(k) > 32:
        br = _to_kata_reading(base) if base else None
        if not (br and 0.6 <= len(k) / max(1, len(br)) <= 1.5):
            return None
    if not re.search(r"[ァ-ヶー]", k) and not re.search(r"[A-Za-z0-9]", k):
        return None
    if base:
        k = kana_tail_trim(base, k)   # ★裸巻数読み尾の自動トリム(2026-07-14)
    return k or None


# カタカナ英単語→英語綴り(明白なもののみ・slug用)。グレーはヘボン。
_KATA_EN = {
    "ストレイ": "stray", "ラブ": "love", "ワン": "one", "スター": "star",
    "バス": "bus", "ドラゴン": "dragon", "ナイト": "night", "クイーン": "queen",
    "キング": "king", "ワールド": "world", "ゲーム": "game", "スクール": "school",
}


def _romaji_word(w):
    """カタカナ語1つ→ローマ字。明白英単語は英語綴り。"""
    if re.fullmatch(r"[A-Za-z0-9]+", w):
        return w.lower()
    if w in _KATA_EN:
        return _KATA_EN[w]
    if _KKS:
        return "".join(p["hepburn"] for p in _KKS.convert(w))
    return ""


def real_cover_and_date(isbn, covers_dict=None, live_fn=None, env=None, need_date=False):
    """書影+salesDate(ISO)を同一API応答から取る(★1API全フィールド捕捉。2026-07-11:
    回収先行巻の発売日が種2未収載の時、cover照会と同じ応答のsalesDateを捨てていた穴を封鎖)。
    ★書影は構築禁止(2026-07-09): cabinetパス/サフィックス/拡張子はISBNから推測不可=実URLのみ。"""
    if not isbn:
        return None, None
    cov = None
    if covers_dict:
        u = covers_dict.get(isbn)
        if u and "noimage" not in u:
            cov = u
    date = None
    if (cov is None or need_date) and live_fn and env:
        try:
            items = live_fn(env, isbn=isbn) or []
            if items:
                it = items[0]
                if cov is None:
                    img = str(it.get("largeImageUrl") or it.get("mediumImageUrl") or "")
                    if img and "noimage" not in img:
                        cov = img
                m = re.search(r"(\d{4})年(\d{1,2})月(?:(\d{1,2})日)?", str(it.get("salesDate") or ""))
                if m:
                    date = f"{m.group(1)}-{int(m.group(2)):02d}" + (f"-{int(m.group(3)):02d}" if m.group(3) else "")
        except Exception as _e:
            # ★黙って捨てない(2026-12-11 実踏: とりあえず、ヤりましょう2 の発売日が空のまま preview に出た)
            import sys as _sys
            print(f"  ★楽天照会失敗 {isbn}: {_e}(書影/発売日は空のまま)", file=_sys.stderr)
    return norm_cover_ex(cov), date


COVER_EX = "?_ex=300x300"


def clean_caption(s):
    """楽天の紹介文の「見えない改行」(U+2028・U+2029・U+0085)をふつうの改行に直す。空なら None。
    ★2026-12-29 リ・リ・リィンカーネーション: Python はこの字を改行として書き、サイトの読み込みは改行と見ないので、
      その頁だけ「引用符が閉じていない」で読めずテスト環境で404になった。頁に紹介文を書く道具は必ずここを通す。"""
    return re.sub("[\u2028\u2029\x85]", "\n", str(s)) if s else None


def norm_cover_ex(url):
    """★楽天書影の解像度を 300x300 に揃える(2026-09-19 ユーザ指摘で発覚)。
    裁定 [[cover_resolution_policy]] = 一覧カード/巻ストリップは 300x300、**下げない**
    (高DPI端末では 64〜120px の枠でも実192〜360px要る)。`_ex` を触ってよいのは上げる方向だけ。
    ★穴: 予約harvestの cover は 200x200 で降ってきて、ドラフト生成器は promote の
    `_norm_cover_ex` を通らないため **preview がまるごと 200x200** で出ていた
    (2026-09-19 実測 114巻/114巻)。promote の cover-override 直挿しが素通りしていた
    2026-09-11 の型と同根 = 「seedにURLを書く層を足したら既存の正規化を通るか経路ごとに確かめる」。
    実装は _promote-bulk-v2._norm_cover_ex と同じ(想定外クエリは触らない)。"""
    if not url or not url.startswith("https://thumbnail.image.rakuten.co.jp/"):
        return url
    base, _, q = url.partition("?")
    if q and not q.startswith("_ex="):
        return url                      # 想定外クエリは触らない
    return base + COVER_EX


def real_cover(isbn, covers_dict=None, live_fn=None, env=None):
    """後方互換wrapper。新規コードは real_cover_and_date を使う。"""
    return real_cover_and_date(isbn, covers_dict, live_fn, env)[0]


def kata_pending_log(base, slug, frags, out_tsv="docs/production-diagnostics/slug-katakana-pending.tsv"):
    """★カタカナ語ヘボンfallbackの簿記(2026-07-14 ユーザ要望=自動で決められない箇所を言ってくれ):
    katakana-english.yml に掛からずカナ転写した断片を保留簿へ(既存行はskip=追記dedup)。fail-open。"""
    try:
        import os
        os.makedirs(os.path.dirname(out_tsv), exist_ok=True)
        seen = set()
        if os.path.exists(out_tsv):
            with open(out_tsv, encoding="utf-8") as f:
                seen = {ln.split("\t")[0] + "\t" + ln.split("\t")[1] for ln in f if ln.count("\t") >= 2}
        with open(out_tsv, "a", encoding="utf-8") as f:
            for fr in frags:
                key = f"{fr}\t{base}"
                if key in seen:
                    continue
                f.write(f"{fr}\t{base}\t{slug or ''}\n")
                seen.add(key)
    except Exception:
        pass


def make_slug(base, kana_raw=None, existing=None):
    """slug生成。★正規装置 _slug_kana_lib(janome分かち+katakana-english.yml貪欲辞書変換+ヘボン)に委譲
    (2026-07-09 ユーザ指摘=英語綴り辞書を使え)。clean base題(副題/巻/@COMIC除去済)を渡す。
    英語綴り(summer-blend/duel-masters/beauty-pop)・助詞は→wa/を→o・長音保持。空/短すぎ/衝突=None(hold)。"""
    try:
        from _slug_kana_lib import make_slug as _slug_impl, FALLBACK
        slug = _slug_impl(base)
        # ★辞書に掛からなかったカタカナ語=自動で決められない箇所を保留簿へ(fail-open。ユーザ報告用 2026-07-14)
        if FALLBACK:
            kata_pending_log(base, slug, FALLBACK)
    except Exception:
        # fallback: pykakasi(辞書無し)。装置が使えない時のみ
        slug = ""
        if _KKS:
            parts = []
            for p in _KKS.convert(base):
                orig = p["orig"].strip()
                h = p["hepburn"].strip()
                parts.append(orig.lower() if re.fullmatch(r"[A-Za-z0-9]+", orig) else h)
            slug = re.sub(r"-+", "-", "-".join(x for x in parts if x).lower()).strip("-")
    slug = re.sub(r"[^a-z0-9-]+", "-", str(slug).lower()).strip("-")
    slug = re.sub(r"-+", "-", slug)
    slug = re.sub(r"(?<=[a-z])-?\d{1,3}$", "", slug).strip("-")  # 末尾巻番号(stray5→stray)。rx等英字suffixは保持
    if len(slug) < 2:
        return None                             # ゴミslug(2026化)禁止=hold
    # ★無ハイフン連結ガード(2026-07-27 ユーザ発見=princeofghost): 題に語境界(空白/全角空白/
    #   中黒/&/×)があるのに slug が10字以上ハイフン0本 = 装置バグか題の異常。生成せずhold
    #   (旧装置期に全角スペース題が連結された型の再発防止)。
    #   ★2026-08-09 拡張(ココロメイクコスメティカ型): 題に見える区切りが無くても、**長いカタカナ連**は
    #   語境界が在るのに janome が1語(未知語)扱いして丸ごと連結する。辞書に載っていない長カタカナ題は
    #   自動で決められない ⇒ 生成せず hold して人に回す(偽hold > 偽採用)。短い一語(ツノカクシ等)は通す。
    _kata_run = max((len(m) for m in re.findall(r"[ァ-ヶー]+", str(base))), default=0)
    if len(slug) >= 10 and "-" not in slug and (re.search(r"[\s　・&×]", str(base)) or _kata_run >= 8):
        return None
    # ★長題は語境界で切る(2026-07-20: 機械70字cutが語中切断「tsukaretemashit」型を44件量産した対策)。
    #   切った後の尻に残る助詞トークンも剥がす(「-sekai-o」型)。完全slugは触らない。
    if len(slug) > 70:
        cut = slug[:70]
        if "-" in cut[1:]:
            cut = cut[:cut.rfind("-")]
        _PART = r"-(?:no|o|wa|ni|de|to|ga|e|mo|kara|made|niwa|noni|node|yori|toka|kedo)$"
        while re.search(_PART, cut):
            cut = re.sub(_PART, "", cut)
        slug = cut.rstrip("-")
        if len(slug) < 2:
            return None
    # ★ヨミ基点への自動是正(2026-08-08 新設。それまでは「誤読をflagするだけ」で直していなかった)
    #   根因= slug を **漢字題から**作っていた。確定ヨミ(楽天titleKana)を持っているのに、
    #   それは事後照合に使うだけで生成には渡していなかったため、装置の漢字誤読がそのまま出た。
    #   実害(2026-08-08 日次蒸留・28件をユーザ指摘後に手で直した):
    #     堕天使ちゃん→chan-(堕天使が丸ごと欠落) / 魔導士→ma-shirubeshi / 聖巡→kiyoshijun /
    #     包丁人味平→houchoujinmi-taira / 日の名残り→nichi- / 酔拳→yoiken / 転生剣豪→tensei-(テンショウが正)
    #   ★方針= 題基点を第一候補のまま残し(ラテン混じり題「BanG Dream!」等の綴りを活かすため)、
    #     **ゲートが不一致を出した時だけヨミ基点で作り直す**。ヨミは純カタカナで捏造ゲート済みなので
    #     誤読が構造的に起きない。作り直しても不一致なら従来どおり pending 簿に残す(fail-open)。
    if kana_raw:
        _k = _hira2kata(re.sub(r"[\s　]+", "", str(kana_raw)))
        if not slug_kana_gate(base, _k, slug):
            _fix = None
            try:
                from _slug_kana_lib import make_slug as _slug_impl2
                # ★カタカナ列は janome が1語(未知語)として扱い語境界が消える=slugが全部連結になる。
                #   題側に**ひらがなの助詞**が見えているので、その並び順でヨミを割って境界を復元する
                #   (ヒノナゴリ→ヒ ノ ナゴリ / ダテンシチャンハガンバレナイ→ダテンシチャン ハ ガンバレナイ)。
                #   左から順にマッチさせるので、ヨミ中に同じカナが複数あっても題の出現順に従う。
                _P = {"の": "ノ", "は": "ハ", "を": "ヲ", "に": "ニ", "と": "ト",
                      "で": "デ", "が": "ガ", "も": "モ", "へ": "ヘ"}
                _seq = [_P[c] for c in str(base) if c in _P]
                _seg, _rest = [], _k
                for _p in _seq:
                    _i = _rest.find(_p, 1)          # 先頭の1文字目は助詞にしない
                    if _i <= 0:
                        continue
                    _seg.append(_rest[:_i]); _seg.append(_p); _rest = _rest[_i + 1:]
                _seg.append(_rest)
                # ★題に漢字が無い時は助詞分割を使わない(2026-09-07 実踏 てくのぱにっくゆにばーす型)。
                #   この分割は「漢字題のどこが語境界か」をひらがな助詞の並びで復元する仕掛けなので、
                #   **全ひらがな表記の外来語題**では『の』が助詞でなく語の一部(テク|ノ ではなく テクノ)であり、
                #   逆に語を割ってしまう(→ teku-no-panikkuyuniba-su)。素のヨミをそのまま装置に渡せば
                #   janome が長カタカナ連を1語で保ち、貪欲辞書変換が効く(→ techno-panic-universe)。
                _has_kanji = bool(re.search(r"[一-鿿]", str(base)))
                _src = " ".join(x for x in _seg if x) if (len(_seg) > 1 and _has_kanji) else _k
                _fix = _slug_impl2(_src)
            except Exception:
                _fix = None
            if _fix:
                _fix = re.sub(r"[^a-z0-9-]+", "-", str(_fix).lower()).strip("-")
                _fix = re.sub(r"-+", "-", _fix)
                _fix = re.sub(r"(?<=[a-z])-?\d{1,3}$", "", _fix).strip("-")
                # ★助詞のヘボン標準化(CLAUDE.md slug規則2): は=wa / を=o / へ=e。
                #   ヨミ経由だと ハ→ha, ヲ→wo になるので綴りを揃える。
                _fix = re.sub(r"(^|-)ha(-|$)", r"\1wa\2", _fix)
                _fix = re.sub(r"(^|-)wo(-|$)", r"\1o\2", _fix)
                _fix = re.sub(r"(^|-)he(-|$)", r"\1e\2", _fix)
                # ★自動採用は「題にラテン文字が無い」時だけ(2026-08-08)。
                #   ラテン混じり題はヨミ経由で綴りが劣化する(「THE COMIC」→ザコミック→zakomikku /
                #   「BanG Dream!」→バンドリ…)。その場合は題基点を残し、候補は下の簿に併記して人が裁く。
                _has_latin = bool(re.search(r"[A-Za-z]", str(base)))
                # ★2026-08-24 根治(ユーザ発見SLUG_MUSH30件): _fix側にも題側と同じ長さガードを通す
                #   (それまでヨミ再構成slugは70字カット・語境界検査を素通りして80字塊が出荷されていた)。
                # ★2026-12-19 実踏(異世界では子どもができるとわかり、…してみた話 → slug「isekai-de」):
                #   助詞分割がずれて(では の ハ が「先頭1文字は助詞にしない」で飛ばされ、末尾ハナシの ハ まで飲み込む)
                #   60字の無分割塊ができ、下の70字カットが塊ごと捨てて2語だけ残った。後段の塊ガード(15字)は
                #   カット後に見るので素通りしていた。**カット前に**塊を見て、塊があればヨミ基点は採用しない。
                if max((len(x) for x in _fix.split("-")), default=0) >= 15:
                    _fix = None
            if _fix:
                if len(_fix) > 70:
                    _cut = _fix[:70]
                    if "-" in _cut[1:]:
                        _cut = _cut[:_cut.rfind("-")]
                    _fix = _cut.rstrip("-")
                if len(_fix) >= 2 and not _has_latin and (existing is None or _fix not in existing):
                    slug = _fix
                elif _fix != slug:
                    # 採用しない場合も**候補を簿に残す**=次に人が直す時の答えを添える
                    try:
                        import os as _os
                        _tsv = "docs/production-diagnostics/slug-kana-candidate.tsv"
                        _os.makedirs(_os.path.dirname(_tsv), exist_ok=True)
                        with open(_tsv, "a", encoding="utf-8") as _f:
                            _f.write(f"{slug}\t{_fix}\t{base}\t{_k}\n")
                    except Exception:
                        pass
    # ★無分割塊ガード最終形(2026-08-24 SLUG_MUSH根治): 全体無ハイフンだけでなく、
    #   **ハイフン無しrunが15字以上**なら語境界消失(janome未知語連結)=自動で決められない→hold。
    #   (isekairakurakumujintouraifu…型=先頭33字塊が後半のハイフンで旧ガードをすり抜けた)
    if max((len(x) for x in slug.split("-")), default=0) >= 15:
        return None
    if existing is not None and slug in existing:
        return None                             # 衝突=hold(-2026で誤魔化さない)
    return slug


def kana_is_title_copy(title_kana, title) -> bool:
    """★楽天がヨミ欄に題をそのまま写しただけ(=ヨミ未登録)かつ題にラテン文字がある(2026-12-08 新設)。
    Duel Masters Pure PLAY’S / デュエル・マスターズGT3 Glitch of The Twin / からぴちタウンへGO！！ のヨミが
    題の写し(ラテン混じり)のまま clean_kana を素通りし、読みとして頁に入りかけた。
    漢字の写しは clean_kana が既に落とす。カナだけの写し(スパークルトリガー)は正しい読みなので対象外。
    → True なら hold(NDL照合キューで後から確定)。楽天予約2,917件で発火7件。"""
    if not title_kana or not title:
        return False
    def _n(s):
        return re.sub(r"[\s　]+", "", unicodedata.normalize("NFKC", str(s)))
    k, t = _n(title_kana), _n(title)
    return k == t and bool(re.search(r"[A-Za-z]", t))
