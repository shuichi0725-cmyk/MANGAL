#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""要素付与 (element-assign) の実行体 = 要素収集(_element-harvest.py)の束から「付与案」を作る。 2026-10-09 新設。

流れ(★AIは読んで選ぶだけ。 候補づくり・根拠の検査・表づくりは道具):
  1) 道具: AniList のタグを票で機械的に仕分ける(表に出す / 控え)。 信頼源のジャンルも機械で決める
  2) 道具: 今の語彙の語を材料から一字一句で拾い、候補にする(意味が違う物が混ざる = 「ドラマCD」「葉山グループ」)
  3) モデル: 候補ごとに 芯/在る/違う を判定し、材料の一節を根拠に抜く。 語彙に在る別の語・新しい語も根拠つきで挙げる
  4) 道具: 根拠が材料に一字一句あるか等を検査し、付与案(assign-proposal.md)を書く
  ★ここは「案」を作るだけ。 本番データ・seed には一切書かない(試行中)。

モデルの呼び方 = `claude -p` を道具なし・短いシステム文で1回(会話の土台を読まない。 実測: 土台 約7万 → 約700トークン)。

usage:
  python scripts/_element-assign.py run <stem> [--model claude-sonnet-5-5]   候補づくり→判定→検査→付与案
  python scripts/_element-assign.py prepare <stem>                          モデルに渡す文面だけ作る(呼ばない)
  python scripts/_element-assign.py check <stem> [--answer <json>]          保存済みの答えを検査し直して付与案を作る
  python scripts/_element-assign.py show <stem>                             付与案を表示
  python scripts/_element-assign.py apply <stem> --go "<ユーザのGo発話>"     「表に出す案」と足すジャンルを seed へ書く(反映は別)
"""
import argparse, ast, datetime, json, os, re, shutil, subprocess, sys, time, unicodedata

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VERSION = "v0.22"  # v0.22(2026-11-09): 検算が [C0](Wikipedia のカテゴリ)を材料の番号として引けるようにした(文面では見せているのに弾いていた) # v0.21(2026-10-30): たとえ・宣伝文句・評論の言い回しを「違う」と例つきで明記 / 芯は材料が作品の事実として述べる時だけ(Haiku の比べで 哲学・探偵・下剋上 が芯で出た)
# v0.20: v0.20(2026-10-30): 材料の段落に収集時の印「全体/一編」を見せ、全体の段落の語は巻ごとの紹介文に無くても認める・一編だけの語は違う(長期連載で全部落ちる型)
# v0.19: v0.19: AniList のネタバレ印でも序盤の材料に根拠がある語はネタバレにしない / 材料の語が訳語と同じなら英名で書く / plan_apply(一括と1頁の apply で同じ計算) # v0.18: 票が「平ら」なエントリ(既定値79/60/50/40/20のタグが6割以上 = 1人が付けただけ)に印 flat を付ける。 芯から下げるのはユーザ裁定で止めた(FLAT_DEMOTE) # v0.17: v0.17: 字が違うが意味が重なる語の組(OVERLAP)も、詳しい方だけ表に出す(見直しまとめて3回目: 漫画家+絵・漫画 47頁・タイムループ+やり直し 9頁) # v0.16: lift を {語: わけ} で受け、2回とも「在る」の語を先に、次に片方だけ「芯」の語を上げる # v0.15: 表が0語の頁は、2回判定で2回とも「在る」以上と読んだ語を強い順に最大3語まで表に上げる(lift)/ 否定文(「〜しない」)の中の語は「違う」(経路L 点検9回ぶんのまとめ) # v0.14: 語に付いて返った [要素] の印を外す(点検 L-20261013-0802: 猫村さんで2回の答えが食い違い扱いになった) # v0.13: ジャンルは作品全体をそう呼べる時だけ・ふつうの言い回しに1度出るだけの語は「違う」・表の語が別の表の語を含む時は詳しい方だけ出す・序盤の材料にも出る語はネタバレ扱いにしない(経路L 1,000件の点検) # v0.12: その巻だけの出来事・固有名の一部は「違う」(経路L 1回目の点検: ダイマジン=戦争・しずくちゃん=ミステリー・BUNGO=シニア) # v0.11: 語彙に無い新しい語も、隠し要素として持つ(付与案に載った=根拠の検査を通った語) # v0.10: ありふれた語(語ごとのユーザ裁定 rulings.yml word_rulings)は表に出さず隠して持つ  # v0.9: 関連作から引き継ぐのは本筋のエントリだけ(票は収集の道具 v0.5 が絞る。 ジャンルもそろえる)/ 使わなかったタグを付与案に見せる  # v0.8: 表に出すのは強い順に最大10語・語彙と訳が在る語だけ / AniList と材料が一致した語を先に / 隠して持つ語を欄に分ける  # v0.7: ネタバレ印は「その語を持つエントリの半分以上に付いている時だけ」有効 / 呼び出しは共通部品(_lean_claude)  # v0.6: 作品ごとのユーザ裁定(rulings.yml)を付与案より優先 / apply のジャンル追記を二重にしない  # v0.5: apply(表に出す案を seed へ書く口。ユーザの Go 発話の引用が必須)  # v0.4(2026-10-09 ユーザ裁定): ネタバレ印の語は表に出さない(控えへ)/ 控えはサイトに出さず記録だけ  # v0.2: 指示文から試金石の語の例を外す / タグ一覧の語を候補に / ありふれた名詞を候補から外す
ME = "python scripts/_element-assign.py"
TEST_ROOT = os.environ.get("EH_ROOT")
BASE = TEST_ROOT or os.path.join(ROOT, ".cache", "element-harvest")
LEDGER_DIR = TEST_ROOT or os.path.join(ROOT, "data", "element-harvest")
MODEL = "claude-sonnet-5-5"

# ── 方針(★ユーザ裁定待ちの物は案。 変える時はここだけ直す) ──
ANI_SHOW = {"Theme": 60, "Cast": 70, "Setting": 70}  # AniList の票がこの線以上 = 表に出す案(今の取り込みの足切りと同じ)
ANI_KEEP = 40                                         # この線以上 = 控えに残す
SPOILER_TO_SUB = True                                # ★ユーザ裁定 2026-10-09「いらない」= ネタバレ印の語は表に出さず控えへ
# ★ただし AniList の印は粗い(三角関係の印は関連7件中1件だけだった)。 その語を持つエントリの「半分以上」に印が在る時だけ有効にする
#   (俺ガイルの4語へのユーザの反応と全部合う: 三角関係1/7=出す・更生1/2=控え・片思い2/3=控え・悲劇1/1=控え)
MAX_SHOW = 10                                        # 1頁に出す要素の上限(強い順)。 あふれた語は「隠して持つ」へ
LIFT_MAX = 3                                         # 表が0語の頁に、2回とも「在る」の語を上げる上限(強い順)
HIDE_ALWAYS = {"Nudity"}                             # 票が高くても表には出さない AniList タグ(性的な描写の有無。 お色気はジャンルで足りる)
GENERIC = {"drama", "comedy", "romance", "slice-of-life", "action"}  # 汎用ジャンル = 信頼源(AniList)が言う時だけ。モデルには判定させない
A2M = {"Romance": "romance", "Comedy": "comedy", "Drama": "drama", "Action": "action", "Fantasy": "fantasy",
       "Slice of Life": "slice-of-life", "Adventure": "adventure", "Sci-Fi": "sci-fi", "Mystery": "mystery",
       "Horror": "horror", "Sports": "sports", "Mecha": "mecha", "Music": "music", "Thriller": "suspense",
       "Supernatural": "supernatural", "Ecchi": "ecchi", "Psychological": "mind-game", "Mahou Shoujo": "mahou-shoujo"}
# AniList タグの訳の読み替え案(直訳だと日本語の意味とずれる物)。 School Club=ユーザ「日本だと部活」/ Hikikomori=定義が「社会生活から身を引く人物」
JA_OVERRIDE = {"School Club": "部活", "Hikikomori": "ぼっち"}
# 対訳表(tag-i18n.yml)に訳が無い AniList タグの仮の訳。 付与案を読めるようにするためだけの物(正式な訳は対訳表に足す=ユーザ裁定)
JA_DRAFT = {"Chuunibyou": "中二病", "Femboy": "男の娘", "Bisexual": "バイセクシャル", "Urban": "都会", "Ensemble Cast": "群像劇",
            "Tomboy": "ボーイッシュ", "Teacher": "教師", "Gyaru": "ギャル"}
# どの学園もの・恋愛ものにも当てはまる名詞(語彙には在るが、付けても探す手がかりにならない)= 候補にしない
TOO_COMMON = {"高校生", "中学生", "小学生", "大学生", "少女", "少年", "美少女", "美少年", "女性", "男性", "ヒロイン", "主人公", "イケメン", "女子高生", "男子高校生", "青年"}

SCHEMA = {"type": "object", "required": ["judged", "added", "new_words"], "properties": {
    "judged": {"type": "array", "items": {"type": "object", "required": ["word", "tier", "pick", "quote", "why"], "properties": {
        "word": {"type": "string"}, "tier": {"type": "string", "enum": ["芯", "在る", "違う"]},
        "pick": {"type": "string"}, "quote": {"type": "string"}, "why": {"type": "string"}}}},
    "added": {"type": "array", "items": {"type": "object", "required": ["word", "tier", "pick", "quote", "why"], "properties": {
        "word": {"type": "string"}, "tier": {"type": "string", "enum": ["芯", "在る"]},
        "pick": {"type": "string"}, "quote": {"type": "string"}, "why": {"type": "string"}}}},
    "new_words": {"type": "array", "items": {"type": "object", "required": ["word", "tier", "pick", "quote", "why"], "properties": {
        "word": {"type": "string"}, "tier": {"type": "string", "enum": ["芯", "在る"]},
        "pick": {"type": "string"}, "quote": {"type": "string"}, "why": {"type": "string"}}}}}}

RULES = """あなたは漫画データベースの分類の助手。下の「材料」だけを根拠に、この漫画に付ける語を判定する。
自分の知識は使わない(この作品を知っていても、材料に書いていないことは根拠にしない)。

■ 3段階
- 芯   = 材料が「この作品はそれを描いている/それが主軸・主な舞台・主人公を決定づける性質だ」と、作品についての事実として述べている。
         迷ったら 在る にする(芯の語だけが頁に出る。 誤って芯にすると頁に間違いが出る)
- 在る = 作中にくり返し出る要素や、主要人物(主人公・ヒロイン級)の属性として書かれているが、作品の中心ではない
- 違う = 語は材料に出るが、付ける根拠にならない。 次はすべて「違う」:
    ・別の語や名前の一部(「ドラマCD」のドラマ、「葉山グループ」のループ)
    ・人名・あだ名・題名・店名・他作品の題の中に出るだけ
    ・脇役1人だけの性質、1回きりの出来事、たとえ話、冗談、将来の夢
    ・否定の文の中の語(「〜しない」「〜ではない」と、それを描かないと書いてある)
    ・書誌・放送・商品の説明の中の語
    ・その巻だけの出来事(巻ごとの紹介文に1度だけ出る事件・行き先・敵・題材)。 作品全体を通して言えることだけを 芯・在る にする
    ・印が「一編」の材料(ある編・ある回だけの話)にしか出ない語
    ・団体名・大会名・店名などの固有名の一部(「○○シニア」のシニア)
    ・ふつうの言い回しの中に1度出るだけで、作品がそれを描いているとは書いていない(日々の動作・心がまえ・たとえとして出る語)
    ・宣伝のほめ言葉としてだけ出る語
    ・たとえの中の語(「まさに○○だ」「○○のような」「○○さながら」)。 例: 「美術を武器にした探偵だ」→ 探偵は違う(主人公は探偵ではない)
    ・宣伝文句・帯・キャッチコピーの中の語(「!!」の付いた煽り文句など)。 例: 「学園下克上のド真ん中!!」→ 下剋上は違う
    ・評論や感想の書き手の言い回し・抽象語(「勝敗を超えた“哲学”」の哲学)。 作品が題材として描いていると書いていなければ違う

■ 決まり
- 根拠(quote)は材料から一字一句で抜く(15〜70字。 言い換えない・足さない)。 pick には抜いた材料の番号(P3 や T9)を書く
- 「他サイトのタグ一覧」(番号が T で始まる材料)だけが根拠なら、最高でも「在る」
- 印が「全体」の材料は、作品全体に通じること(基本の設定・舞台・毎回の話の型・常連の人物)を述べた文。 そこで作品の設定・毎回の型・常連の人物の性質として
  述べられている語は、1度しか出なくても 在る 以上にしてよい(長く続く作品は巻ごとの紹介文が各編の話なので、全体の文が一番の根拠)
- 候補のうち[タグ一覧の語]は、他サイトの利用者がこの作品や主要人物に付けたタグ。 人物の性質・境遇を表す一般的な語なら「在る」、
  人名・あだ名・声優名・作品固有の名(部や学校の名)・その人物だけの言い回しは「違う」。 quote にはその語をそのまま書く
- ジャンルのうち ドラマ・コメディ・恋愛・日常・アクション は判定しない(別の仕組みで決める)。 それ以外のジャンルは、材料に明記がある時だけ
- ジャンルを 芯 にするのは、材料が作品全体をそのジャンルと呼んでいるか、全体の舞台・主題がそれだと述べている時だけ。
  作中にその出来事・場所・人物が出るだけ(登場人物が学校に通う・部に入る、物語の中で争いが起きる、脇役の趣味)は 芯 にしない
- added = 候補に無いが「使える語の一覧」に在る語で、材料がはっきり支えるもの(言い換えで支えていてもよい。 例: 材料「人として変わっていく姿を描く」→ 成長)。 迷う物は挙げない
- new_words = 「使える語の一覧」に無い語で、材料にその語が一字一句で出ており、他の漫画にも使える一般的な言葉(例: 社畜、毒親、余命)。
  この作品だけの固有名(部の名前・学校名・人名・技名)は挙げない。 quote にはその語を必ず含める
- why は判定の理由を20字以内で

■ 出力
judged = 「候補」の語すべてについて1件ずつ(違う も必ず書く)。 added と new_words は該当があるものだけ。"""



def _rel(p):  # 表示用。 置き場が別ドライブの時 relpath は ValueError になる
    try:
        return os.path.relpath(p, ROOT)
    except ValueError:
        return p

def now():
    return datetime.datetime.now().strftime("%Y-%m-%dT%H:%M:%S")


def die(msg):
    print("✖ " + msg)
    sys.exit(1)


def stop(msg):
    print("■ 中断: " + msg + "\n  ★何も記録していない。 繰り返し叩かず、このまま報告する。")
    sys.exit(2)


def squash(s):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", str(s or "")))


def wdir(stem):
    return os.path.join(BASE, stem)


def adir(stem):
    d = os.path.join(wdir(stem), "assign")
    os.makedirs(d, exist_ok=True)
    return d


# 字が違うが意味が重なる語の組 {広い語: 詳しい語}。 両方が表に出る時は詳しい方だけ出す(広い語は「重なり」で隠す)。
# ★見直しまとめて3回目(点検11本): 同じ一文から2語が表に出る型。 全頁で数えて 漫画家+絵・漫画 47頁・タイムループ+やり直し 9頁。
#   転生+悪役令嬢(99頁)・夫婦+結婚(78)・同居+同棲(29)・犯罪+逃亡(6)は別の要素なので入れない
OVERLAP = {"絵・漫画": "漫画家", "やり直し": "タイムループ"}


# ───────── 語彙 ─────────
def load_vocab():
    import yaml
    with open(os.path.join(ROOT, "data", "genres.yml"), encoding="utf-8") as f:
        gy = yaml.safe_load(f)
    genres = {k: (v.get("name") if isinstance(v, dict) else v) for k, v in gy.items()}
    with open(os.path.join(ROOT, "data", "enrich-out-2026-07", "theme-vocab-ja.json"), encoding="utf-8") as f:
        ai = set(json.load(f))  # 今までAIが選べた159語
    with open(os.path.join(ROOT, "data", "seeds", "tag-i18n.yml"), encoding="utf-8") as f:
        ti = yaml.safe_load(f)
    ti = ti.get("tags", ti)
    tag_ja = {n: (v.get("ja") if isinstance(v, dict) else v) for n, v in ti.items()}
    with open(os.path.join(ROOT, "scripts", "_build-list-index.py"), encoding="utf-8") as f:
        src = f.read()
    old = ast.literal_eval(re.search(r"ANILIST_TAG_JA = (\{.*?\n\})", src, re.S).group(1))
    noise = ast.literal_eval(re.search(r"NOISE_TAGS = (\{.*?\})", src, re.S).group(1))
    tag_ja = {**old, **{k: v for k, v in tag_ja.items() if v}}
    with open(os.path.join(ROOT, "data", "seeds", "wamei-tags.yml"), encoding="utf-8") as f:
        w = yaml.safe_load(f) or {}
    allow, alias = set(w.get("allow") or []), dict(w.get("alias") or {})
    gnames = set(genres.values())
    display = (set(tag_ja.values()) | allow) - gnames - {None, ""}
    display -= {tag_ja[n] for n in noise if tag_ja.get(n)} | TOO_COMMON  # 男性主人公・異性愛 など出さない決まりの語と、ありふれた名詞
    for en, ja in JA_OVERRIDE.items():  # 読み替え(学園クラブ→部活)は、旧い訳を別名にして1語にまとめる
        was = tag_ja.get(en)
        if was and was != ja:
            alias[was] = ja
            display.discard(was)
    return {"genres": genres, "ai": ai, "display": display, "alias": alias, "tag_ja": tag_ja, "noise": set(noise), "allow": allow}


def word_status(word, V):
    return "語彙内" if word in V["ai"] else "表示できる語" if word in V["display"] else "新しい語"


# ───────── 束を読む ─────────
def load_material(stem):
    p = os.path.join(wdir(stem), "material.json")
    if not os.path.exists(p):
        die(f"材料の束が無い: {_rel(p)}\n  先に要素収集を done まで: python scripts/_element-harvest.py status {stem}")
    with open(p, encoding="utf-8") as f:
        m = json.load(f)
    dom = {s["id"]: s for s in m["sources"]}
    for p_ in m["picks"]:
        s = dom.get(p_["src"], {})
        p_["pid"] = ("T" if p_["as"] == "タグ" else "P") + str(p_["id"])
        p_["domain"] = s.get("domain", "?")
    return m


# ───────── 1) AniList を票で仕分ける(機械) ─────────
# ★票の値が「平ら」なエントリ(v0.18・見直しまとめて4回目)。 AniList は誰も票を入れていない(付けた人だけの)タグに決まった値(79/60/50/40/20)を付ける。
#   登録の少ないエントリはタグがほぼ全部この値で揃う(1人が全部付けた)= 票79 でも票ではない。 点検 A・後 8本の型5(票だけで合わない語)の大半がこれ
#   (なのはViVid=メイド・サイボーグ・人工知能 / コハエース=吸血鬼・宇宙人 / 銀牙=弓道 / Fate/EXTRA=母系社会 / プリキュア=幽霊・ドラゴン)。
#   人気作でも後から足されたタグは79になるが、既定値の割合は5割前後(チェンソーマン23%・七つの大罪52%・BANANA FISH 50%)で、中身も妥当(BANANA FISH=復讐)。
#   → 既定値のタグが6割以上(3タグ以上)のエントリを「平ら」とし、既定値の票に印を付ける(点検の表示で「票79(平ら)」)。
#   ★芯から下げる(FLAT_DEMOTE)のは試して止めた(2026-10-27): 表の語 55,465→47,703 だが、外れた語の約半分は作品に合っていた
#     (はやて×ブレード=百合・瀬戸の花嫁=ヤクザ・あずみ=忍者)。 既定値タグの個数で絞っても分けられない。 ユーザ裁定「では2」= 誤りは残るが要素が一番出る方。
FLAT_RANKS = {20, 40, 50, 60, 79}   # 登録の少ないエントリ(popularity<100)の票の 98% がこの5値
FLAT_SHARE = 0.6
FLAT_DEMOTE = False  # ★2026-10-27 ユーザ裁定「では2」= 下げない(印だけ付ける)。 下げると表の語 55,465→47,703、 外れた語の抜き取り40は約半分が作品に合い・明らかな誤りは約1割だった
FLAT_CACHE = os.path.join(ROOT, ".cache", "element-harvest", "_local", "anilist-flat-ids.json")
ANI_DUMP = os.path.join(ROOT, ".cache", "anilist-manga-dump-v3.jsonl.gz")
_FLAT = None


def flat_ids():
    """票が平らなエントリの id の集合(dump から1回作ってキャッシュ。 dump が新しくなったら作り直す)。"""
    global _FLAT
    if _FLAT is not None:
        return _FLAT
    if os.path.exists(FLAT_CACHE) and (not os.path.exists(ANI_DUMP) or os.path.getmtime(FLAT_CACHE) >= os.path.getmtime(ANI_DUMP)):
        with open(FLAT_CACHE, encoding="utf-8") as f:
            _FLAT = set(json.load(f))
        return _FLAT
    import gzip
    _FLAT = set()
    if os.path.exists(ANI_DUMP):
        with gzip.open(ANI_DUMP, "rt", encoding="utf-8") as f:
            for line in f:
                e = json.loads(line)
                rs = [t.get("rank") or 0 for t in e.get("tags") or [] if isinstance(t, dict)]
                if len(rs) >= 3 and sum(r in FLAT_RANKS for r in rs) >= FLAT_SHARE * len(rs):
                    _FLAT.add(e["id"])
        os.makedirs(os.path.dirname(FLAT_CACHE), exist_ok=True)
        with open(FLAT_CACHE, "w", encoding="utf-8") as f:
            json.dump(sorted(_FLAT), f)
    return _FLAT


def anilist_part(m, V):
    items, skipped, weak = [], [], []
    mains = [e for e in m["anilist"]["entries"] if e.get("main", True) and e["group"] in ("自分", "小説", "アニメ")]
    all_flat = bool(mains) and all(e["id"] in flat_ids() for e in mains)  # 票を引き継ぐエントリが全部「平ら」
    for r in m["anilist"]["tags"]:
        best = max(r["self"], r["novel"], r["anime"])  # 自分・原作小説・アニメ(本筋のエントリ)から引き継ぐ(他の漫画=アンソロジー等は使わない)
        spoiler = (r["ns"] * 2 >= r["n"]) if r.get("n") else r["spoiler"]  # n/ns が無い古い束は従来どおり
        name, cat = r["name"], r["category"]
        base = cat.split("-")[0]
        if name in V["noise"] or name.startswith("Primarily ") or cat == "Demographic" or r["adult"] or base in ("Sexual Content", "Technical") or cat.startswith("Theme-Game-Sport"):
            skipped.append(name)
            continue
        if best < ANI_KEEP:
            if r.get("weak", 0) >= ANI_KEEP:  # 登録者の少ない関連作・おまけ映像にしか無い票 = 使わない(見えるようにだけする)
                weak.append(f"{JA_OVERRIDE.get(name) or V['tag_ja'].get(name) or name}{r['weak']}")
            continue
        ja = JA_OVERRIDE.get(name) or V["tag_ja"].get(name)
        draft = not ja and name in JA_DRAFT
        ja = ja or JA_DRAFT.get(name)
        if ja in set(V["genres"].values()):  # 学園 など = ジャンルと同じ語
            skipped.append(name)
            continue
        tier = "芯" if best >= ANI_SHOW.get(base, 999) else "在る"
        if tier == "芯" and spoiler and SPOILER_TO_SUB:
            tier = "在る"
        flat = all_flat and best in FLAT_RANKS
        if flat and FLAT_DEMOTE:
            tier = "在る"
        items.append({"word": ja or name, "en": name, "tier": tier, "votes": best, "flat": flat, "by": {"自分": r["self"], "小説": r["novel"], "アニメ": r["anime"]},
                      "spoiler": spoiler, "no_ja": not ja, "draft": draft, "reread": name in JA_OVERRIDE, "category": cat})
    fam = [e for e in m["anilist"]["entries"] if e.get("main", True) and (e["group"] in ("自分", "小説") or (e["group"] == "アニメ" and e.get("format") == "TV"))]
    gkeys = {}
    for e in fam:
        for g in e.get("genres") or []:
            k = A2M.get(g)
            if k:
                gkeys.setdefault(k, set()).add(e["group"])
    return items, gkeys, skipped, weak


# ───────── 2) 語彙の語を材料から機械で拾う ─────────
KATA = re.compile(r"[ァ-ヶー]")


def mask_titles(text, card):
    """この作品の題と『』の中(題名)は根拠にしないので、同じ長さの記号に置き換えてから探す。"""
    for t in sorted({card["title"], re.split(r"[-‐―—@~〜(\[【]", card["title"])[0]}, key=len, reverse=True):
        if len(t) >= 4:
            text = text.replace(t, "〓" * len(t))
    return re.sub(r"『[^』]{1,40}』", lambda mm: "〓" * len(mm.group(0)), text)


def sentence_at(text, i, j, width=44):
    a = max(text.rfind("。", 0, i), text.rfind("\n", 0, i)) + 1
    b = min([x for x in (text.find("。", j), text.find("\n", j)) if x != -1] or [len(text)])
    a, b = max(a, i - width), min(b + 1, j + width)
    return text[a:b].strip()


def find_candidates(m, V):
    words = {}
    for k, name in V["genres"].items():
        if k not in GENERIC and k != "other":
            words[name] = ("ジャンル", name)
    for w in V["display"]:
        words.setdefault(w, ("要素", w))
    for a, tgt in V["alias"].items():
        words.setdefault(a, ("要素", tgt))
    gname = set(V["genres"].values())
    have = {V["genres"].get(g, g) for g in m["card"]["genres"]}  # もう付いているジャンルは判定させない
    words = {w: ("ジャンル" if canon in gname else kind, canon) for w, (kind, canon) in words.items()
             if canon not in have and canon not in TOO_COMMON}
    cands = {}
    for p in m["picks"]:
        masked = mask_titles(p["text"], m["card"])
        for w, (kind, canon) in words.items():
            if len(w) < 2:
                continue
            for mm in re.finditer(re.escape(w), masked):
                i, j = mm.start(), mm.end()
                if KATA.fullmatch(w[0]) and KATA.fullmatch(w[-1]):  # カタカナ語は前後がカタカナ/英数なら別の語の一部
                    if (i > 0 and KATA.fullmatch(masked[i - 1])) or (j < len(masked) and (KATA.fullmatch(masked[j]) or masked[j].isascii() and masked[j].isalnum())):
                        continue
                c = cands.setdefault(canon, {"word": canon, "kind": kind, "hits": []})
                if len(c["hits"]) < 3 and not any(h["pick"] == p["pid"] for h in c["hits"]):
                    c["hits"].append({"pick": p["pid"], "sent": sentence_at(p["text"], i, j)})
    names = squash(m["card"]["title"] + "".join(m["card"]["authors"] + m["card"]["original_authors"]))
    for p in m["picks"]:  # タグ一覧(T)の語は、語彙に無くても1語ずつ候補にする
        if p["as"] != "タグ":
            continue
        for tok in p["text"].split():
            tok = V["alias"].get(tok, tok)
            if not (2 <= len(tok) <= 12) or tok in TOO_COMMON or tok in have or squash(tok) in names:
                continue
            c = cands.setdefault(tok, {"word": tok, "kind": "タグ一覧の語", "hits": []})
            for q in m["picks"]:
                if q["as"] != "タグ" and len(c["hits"]) < 2 and not any(h["pick"] == q["pid"] for h in c["hits"]):
                    i = mask_titles(q["text"], m["card"]).find(tok)
                    if i != -1:
                        c["hits"].append({"pick": q["pid"], "sent": sentence_at(q["text"], i, i + len(tok))})
            if not any(h["pick"] == p["pid"] for h in c["hits"]):
                c["hits"].append({"pick": p["pid"], "sent": tok})
    return sorted(cands.values(), key=lambda c: (c["kind"] != "ジャンル", c["kind"] == "タグ一覧の語", -len(c["hits"]), c["word"]))


# ───────── 3) モデルに渡す文面 ─────────
def build_prompt(m, V, cands):
    c = m["card"]
    gnow = "、".join(V["genres"].get(g, g) for g in c["genres"]) or "なし"
    L = [RULES, "", "■ 作品", f"題: {c['title']} / 著者: {'・'.join(c['authors'])} / 原作: {'・'.join(c['original_authors']) or '-'} / {c.get('publisher')} "
         f"/ {c.get('year_started')}年〜 / 全{c['volumes']}巻 / 今のジャンル: {gnow}", "", "■ 材料(番号で引く。 T で始まる番号は他サイトのタグ一覧)"]
    cats = (m.get("wikipedia") or {}).get("categories") or []
    for p in m["picks"]:
        L.append(f"[{p['pid']}] ({p['domain']} / {p['as']}{' / ' + p['scope'] if p.get('scope') else ''}{' / 終盤までの展開' if p['spoiler'] else ''}) {p['text']}")
    if cats:
        L.append(f"[C0] (Wikipedia のカテゴリ) {' / '.join(cats)}")
    L += ["", "■ 候補(道具が「使える語」を材料から機械で拾ったもの。 意味が違う物が混ざっている。 全部に判定を書く)"]
    for x in cands:
        L.append(f"- {x['word']}[{x['kind']}] " + " ／ ".join(f"{h['pick']}「…{h['sent']}…」" for h in x["hits"]))
    spec = [n for k, n in V["genres"].items() if k not in GENERIC and k != "other"]
    L += ["", "■ 使える語の一覧(added はここから選ぶ)", "ジャンル: " + "、".join(spec), "要素: " + "、".join(sorted(V["display"]))]
    return "\n".join(L)


def call_model(prompt, model):
    """道具なし・短いシステム文で1回だけ呼ぶ(会話の土台を読ませない)。 → (答え, 使用量)"""
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    import _lean_claude
    try:
        return _lean_claude.ask(prompt, SCHEMA, model, system="あなたは漫画データベースの分類の助手。指示された JSON の形だけで答える。")
    except _lean_claude.LeanError as e:
        stop(str(e))


# ───────── 4) 検査して付与案にする ─────────
def bare(w):
    """モデルが候補の見せ方ごと返した語(「家族[要素]」)から印を外す。 外さないと「候補に無い語」として全部弾かれる(経路L 1,138頁中11頁・95語で起きていた)。"""
    return re.sub(r"\s*[\[［](要素|ジャンル|タグ一覧の語)[\]］]\s*$", "", str(w or "").strip())


def verify(m, V, cands, ans):
    picks = {p["pid"]: p for p in m["picks"]}
    cats = (m.get("wikipedia") or {}).get("categories") or []
    if cats:  # ★文面で [C0](Wikipedia のカテゴリ)を見せているので、検算でも番号として引けるようにする(v0.22。 無いと C0 を根拠にした答えが全部「番号が無い」で弾かれていた = 2,001作で407件・芯210語)
        picks["C0"] = {"pid": "C0", "text": " / ".join(cats), "as": "カテゴリ", "domain": "ja.wikipedia.org", "spoiler": False}
    cmap = {c["word"]: c for c in cands}
    specific = {n: k for k, n in V["genres"].items() if k not in GENERIC and k != "other"}
    generic_names = {V["genres"][k] for k in GENERIC if k in V["genres"]}
    ok, bad = [], []

    def test(x, group):
        w, tier = bare(x.get("word", "")), x.get("tier")
        w = V["alias"].get(w, w)
        row = {"word": w, "tier": tier, "pick": x.get("pick"), "quote": str(x.get("quote", "")).strip(), "why": str(x.get("why", ""))[:40], "group": group}
        if not w:
            return bad.append({**row, "reject": "語が空"})
        if w in TOO_COMMON:
            return bad.append({**row, "reject": "ありふれた名詞(どの作品にも当てはまる)なので付けない"})
        if w in generic_names:
            return bad.append({**row, "reject": "汎用ジャンルはモデルに判定させない(信頼源で決める)"})
        if group == "judged" and w not in cmap:
            return bad.append({**row, "reject": "候補に無い語を judged に書いた"})
        if w in specific and specific[w] in m["card"]["genres"]:
            return  # もう付いているジャンル(判定は要らない)
        row["kind"] = "ジャンル" if w in specific else "要素"
        row["vocab"] = "ジャンル" if w in specific else word_status(w, V)
        if group == "added" and row["vocab"] == "新しい語":
            group = row["group"] = "new_words"
        if group == "new_words" and row["vocab"] != "新しい語":
            group = row["group"] = "added"
        if tier == "違う":
            return ok.append(row)
        p = picks.get(str(row["pick"]).strip("[] "))
        if not p:
            return bad.append({**row, "reject": f"材料の番号 {row['pick']} が無い"})
        if len(squash(row["quote"])) < {"タグ": 2, "カテゴリ": 4}.get(p["as"], 8) or squash(row["quote"]) not in squash(p["text"]):
            return bad.append({**row, "reject": "根拠の文が、その番号の材料に一字一句で無い"})
        if group == "new_words" or (group == "judged" and row["vocab"] == "新しい語"):
            if w not in row["quote"]:
                return bad.append({**row, "reject": "新しい語なのに、根拠の文にその語が出ていない"})
            if not (2 <= len(w) <= 12) or squash(w) in squash(m["card"]["title"]) or any(w in a for a in m["card"]["authors"] + m["card"]["original_authors"]):
                return bad.append({**row, "reject": "語の長さが範囲外、または題名・著者名の一部"})
        row["domain"], row["role"] = p["domain"], p["as"]
        row["spoiler"] = bool(p["spoiler"])
        if p["as"] == "タグ" and tier == "芯":
            row["tier"], row["note"] = "在る", "タグ一覧だけが根拠なので 芯→在る に下げた"
        ok.append(row)

    for g in ("judged", "added", "new_words"):
        for x in ans.get(g) or []:
            if isinstance(x, dict):
                test(x, g)
    missing = sorted(set(cmap) - {r["word"] for r in ok if r["group"] == "judged"} - {r["word"] for r in bad})
    return ok, bad, missing


def load_rulings(stem):
    """作品ごとのユーザ裁定(data/element-harvest/rulings.yml)。 付与案の仕分けより優先する。
    → ({表に出す語: 引用}, {出さない語: 引用})"""
    import yaml
    p = os.path.join(ROOT, "data", "element-harvest", "rulings.yml")
    show, hide = {}, {}
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            doc = yaml.safe_load(f) or {}
        for r in doc.get("rulings") or []:
            if stem in (r.get("stems") or []):
                for w in r.get("show") or []:
                    show[w] = r.get("quote") or ""
                    hide.pop(w, None)
                for w in r.get("hide") or []:
                    hide[w] = r.get("quote") or ""
                    show.pop(w, None)
    return show, hide


def load_word_rulings():
    """語ごとのユーザ裁定(rulings.yml の word_rulings)。 全作品に効く。
    → {ありふれた語: 引用} = 表には出さず隠して持つ語(2026-10-09 ユーザ裁定「見えない適用にする」)"""
    import yaml
    p = os.path.join(ROOT, "data", "element-harvest", "rulings.yml")
    common = {}
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            doc = yaml.safe_load(f) or {}
        for r in doc.get("word_rulings") or []:
            if r.get("kind") == "hide_common":
                for w in r.get("words") or []:
                    common[w] = r.get("quote") or ""
    return common


def make_proposal(stem, m, V, cands, ans, use, not_spoiler=(), lift=()):
    """lift = 2回判定で表0の頁に上げてよい語({語: わけ}。 2回とも「在る」以上 / 片方が「芯」でもう片方は挙げず)。 表が0語になる頁に限り、強い順に LIFT_MAX 語まで表に上げる。"""
    ani, gkeys, ani_skip, ani_weak = anilist_part(m, V)
    ok, bad, missing = verify(m, V, cands, ans)
    c = m["card"]
    early = [p["text"] for p in m["picks"] if not p.get("spoiler")]
    for r in ok:  # ★根拠の文が後ろの巻・終盤の材料でも、その語が序盤の材料に一字一句で出ていればネタバレではない(v0.13。 2回とも芯のギャンブルが、根拠が6巻目の紹介文というだけで隠れていた)
        if r.get("spoiler") and r["tier"] != "違う" and (r["word"] in not_spoiler or any(r["word"] in t for t in early)):
            r["spoiler"] = False
    merged = {}  # 語 → 1行(AniList と材料の根拠をまとめる)
    for a in ani:
        merged[a["word"]] = {"word": a["word"], "kind": "要素", "tier": a["tier"], "vocab": "訳の無いAniListタグ" if a["no_ja"] else word_status(a["word"], V),
                             "ani": a, "mat": [], "spoiler": a["spoiler"]}
    for r in ok:
        if r["tier"] == "違う":
            continue
        e = merged.setdefault(r["word"], {"word": r["word"], "kind": r["kind"], "tier": r["tier"], "vocab": r["vocab"], "ani": None, "mat": [], "spoiler": False})
        e["mat"].append(r)
        e["kind"] = r["kind"]
        if r["tier"] == "芯":
            e["tier"] = "芯"
        if not e["ani"]:
            e["spoiler"] = all(x["spoiler"] for x in e["mat"])
    for e in merged.values():  # ★AniList のネタバレ印でも、序盤の材料に根拠がある語はネタバレではない(v0.19。 見直しで494語:
        #   恋は雨上がりのように=年の差・刻刻=時間操作・魔導具師ダリヤ=転生。 印が粗く、作品の前提にも付いている)
        a = e["ani"]
        if a and e["spoiler"] and any(not x.get("spoiler") for x in e["mat"]):
            e["spoiler"] = False
            if a["votes"] >= ANI_SHOW.get(a.get("category", "").split("-")[0], 999) and not (a.get("flat") and FLAT_DEMOTE):
                e["tier"] = "芯"
    for e in merged.values():  # 根拠が終盤の展開だけの語も、表には出さない
        if e["spoiler"] and e["tier"] == "芯" and SPOILER_TO_SUB:
            e["tier"] = "在る"
    show, hide = load_rulings(stem)  # ★ユーザ裁定が最優先(票の線・ネタバレ印より上)
    unruled = []
    for w, q in show.items():
        if w in merged:
            merged[w]["tier"], merged[w]["ruled"] = "芯", f"ユーザ裁定で表に出す「{q}」"
        else:
            unruled.append(w)  # 根拠(AniList の票も材料も)が無い語は、裁定があっても付与案に載せられない
    for w, q in hide.items():
        if w in merged:
            merged[w]["tier"], merged[w]["ruled"] = "在る", f"ユーザ裁定で出さない「{q}」"
    def strength(e):
        """強さ: ユーザ裁定 > AniList と材料が一致(票順) > AniList だけ(票順) > 材料だけ(根拠の数)"""
        v = e["ani"]["votes"] if e["ani"] else 0
        return (0 if e.get("ruled") else 1, 0 if (e["ani"] and e["mat"]) else 1 if e["ani"] else 2, -v, -len(e["mat"]), e["word"])

    common = load_word_rulings()  # ありふれた語(語ごとのユーザ裁定)= 表には出さず隠して持つ
    n_show = 0
    for e in sorted(merged.values(), key=strength):
        if e["kind"] != "要素":
            continue
        a = e["ani"] or {}
        if e["tier"] != "芯":
            e["cls"], e["hid"] = "隠し", ("ネタバレ印" if e["spoiler"] and a.get("votes", 0) >= ANI_SHOW.get(a.get("category", "").split("-")[0], 999)
                                        else "票が平ら" if a.get("flat") and FLAT_DEMOTE and not e["mat"] else "在る")
        elif e["word"] in common and not e.get("ruled"):
            e["cls"], e["hid"] = "隠し", "ありふれた語"
        elif a.get("en") in HIDE_ALWAYS and not e.get("ruled"):
            e["cls"], e["hid"] = "隠し", "出さない語"
        elif e["vocab"] not in ("語彙内", "表示できる語") or a.get("no_ja") or a.get("draft"):
            e["cls"], e["hid"] = "隠し", "語彙か訳が無い"  # 強い語なのに出せない = 語ごとの裁定の候補
        elif n_show >= MAX_SHOW and not e.get("ruled"):
            e["cls"], e["hid"] = "隠し", "上限"
        else:
            e["cls"], e["hid"] = "表", ""
            n_show += 1
    if lift and not n_show:
        # ★表0の頁(経路L 材料あり頁の18.6%)は、2回とも「在る」と読んだ語を上げる。 点検9回ぶんで型6「表0で隠しの語のほうが芯に見える」が
        #   毎回4〜7頁出た(葬儀プランナーの葬儀・借金まみれの借金・同棲生活の同棲 など)。 短い材料ではモデルが「芯」をほとんど付けない。
        #   上げないもの: 材料の根拠が無い語(AniList の票だけ)・根拠が後ろの巻だけの語(ネタバレ扱い)・ありふれた語・語彙か訳が無い語・ユーザ裁定で出さない語
        #   r0.8(v0.16): lift が {語: わけ} の時は「片方が芯・もう片方は挙げず」の語も入る。 2回とも「在る」の語を先に上げる
        why = lift if isinstance(lift, dict) else dict.fromkeys(lift, "表0の頁で2回とも「在る」")
        for e in sorted(merged.values(), key=lambda e: ("片方" in why.get(e["word"], ""), strength(e))):
            if n_show >= LIFT_MAX:
                break
            a = e["ani"] or {}
            if (e["kind"] == "要素" and e.get("hid") == "在る" and e["word"] in why and e["mat"] and not e["spoiler"] and not e.get("ruled")
                    and e["word"] not in common and a.get("en") not in HIDE_ALWAYS and e["vocab"] in ("語彙内", "表示できる語") and not a.get("no_ja") and not a.get("draft")):
                e["cls"], e["hid"], e["lift"] = "表", "", why[e["word"]]
                n_show += 1
    shown = [e for e in merged.values() if e.get("cls") == "表"]
    for e in shown:  # 同じ意味の語を2つ並べない: 表の語が別の表の語にまるごと含まれる時は、詳しい方だけ出す(成長/成長物語、結婚/契約結婚)
        if not e.get("ruled") and any(o is not e and o.get("cls") == "表" and e["word"] != o["word"] and (e["word"] in o["word"] or OVERLAP.get(e["word"]) == o["word"]) for o in shown):
            e["cls"], e["hid"] = "隠し", "重なり"
    rows = sorted(merged.values(), key=lambda e: (e.get("cls") != "表", strength(e)))
    gnow = [V["genres"].get(g, g) for g in c["genres"]]
    gadd = [(V["genres"][k], sorted(v)) for k, v in sorted(gkeys.items()) if k not in c["genres"]]
    out = [f"# 付与案: {c['title']} ({stem})", f"道具 {VERSION} / 判定 {use.get('model')} / {now()} / 読み込み {use.get('in')}・出力 {use.get('out')} トークン / {use.get('sec')}秒", "",
           "★これは案。 データには何も書いていない。", "", "## ジャンル", f"- 今: {'・'.join(gnow)}"]
    out.append("- 足す案(信頼源): " + ("、".join(f"{n}(AniList の{'・'.join(v)})" for n, v in gadd) or "なし"))
    gm = [e for e in rows if e["kind"] == "ジャンル"]
    out.append("- 材料から(具体的なジャンル): " + ("、".join(f"{e['word']}({'主軸' if e['tier'] == '芯' else '在る'})" for e in gm) or "なし"))

    def ev(e):
        parts = []
        if e["ani"]:
            a = e["ani"]
            parts.append(f"AniList {a['en']} 票{a['votes']}" + ("・読み替え案" if a["reread"] else "") + ("・訳なし" if a["no_ja"] else "") + ("・仮の訳" if a.get("draft") else ""))
        for r in e["mat"][:2]:
            parts.append(f"{r['domain']}「{r['quote'][:60]}」" + (f"〔{r['note']}〕" if r.get("note") else ""))
        return " / ".join(parts)

    n = 0
    isnew = lambda e: e["vocab"] == "新しい語"  # noqa: E731
    hid = lambda e, *why: e.get("cls") == "隠し" and e.get("hid") in why  # noqa: E731
    for title, pick in ((f"表に出す案(強い順に最大{MAX_SHOW}語)= サイトに出すのはここだけ", lambda e: e.get("cls") == "表"),
                        ("隠して持つ: 強いが上限であふれた語・別の表の語と重なる語", lambda e: hid(e, "上限", "重なり")),
                        ("隠して持つ: 強いが語彙か訳が無くて出せない語(語ごとの裁定の候補)", lambda e: hid(e, "語彙か訳が無い")),
                        ("隠して持つ: ネタバレ印・ありふれた語・出さない決まりの語", lambda e: hid(e, "ネタバレ印", "ありふれた語", "出さない語")),
                        ("隠して持つ: 作中に在るが中心でない語", lambda e: hid(e, "在る") and not isnew(e)),
                        ("新しい語の候補(在る・付けずに貯めて、何作にも出た語だけ採否を決める)", lambda e: hid(e, "在る") and isnew(e))):
        out += ["", f"## {title}"]
        for e in [x for x in rows if pick(x) and x["kind"] == "要素"]:
            n += 1
            mark = "" if e["vocab"] == "語彙内" else f"〔{e['vocab']}〕"
            out.append(f"{n}. **{e['word']}**{mark}{'(ネタバレ印)' if e['spoiler'] else ''} — {ev(e)}"
                       + (f" 〔{e['ruled']}〕" if e.get("ruled") else "") + (f" 〔{e['lift']}〕" if e.get("lift") else ""))
    out += ["", "## 付けない(語は材料に在るが、根拠にならないとモデルが判定)"]
    for r in [x for x in ok if x["tier"] == "違う" and x["word"] not in merged]:
        out.append(f"- {r['word']}: {r['why']}")
    if bad:
        out += ["", "## 道具が弾いた答え"]
        for r in bad:
            out.append(f"- {r['word']}({r.get('tier')}): {r['reject']} / 「{r['quote'][:40]}」")
    if missing:
        out += ["", "## 判定が返らなかった候補", "- " + "、".join(missing)]
    if unruled:
        out += ["", "## ユーザ裁定で「表に出す」とされたが、根拠が無くて載せられなかった語", "- " + "、".join(unruled)]
    if ani_weak:
        out += ["", "## 使わなかった AniList の票(登録者の少ない関連作・おまけ映像にしか無い)", "- " + "、".join(ani_weak)]
    out += ["", f"(AniList で対象外にしたタグ: {'、'.join(ani_skip) or 'なし'} / 表に出す線: 主題60・人物70・舞台70 / 控えの線: {ANI_KEEP})"]
    d = adir(stem)
    with open(os.path.join(d, "assign-proposal.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")
    with open(os.path.join(d, "assign-proposal.json"), "w", encoding="utf-8") as f:
        json.dump({"stem": stem, "version": VERSION, "use": use, "genres_now": c["genres"], "genres_add": sorted(k for k in gkeys if k not in c["genres"]),
                   "rows": rows, "rejected": bad, "not": [x for x in ok if x["tier"] == "違う"], "missing": missing, "ani_weak": ani_weak}, f, ensure_ascii=False, indent=1)
    return out, rows, ok, bad, missing


def cmd_prepare(a):
    V = load_vocab()
    m = load_material(a.stem)
    cands = find_candidates(m, V)
    prompt = build_prompt(m, V, cands)
    d = adir(a.stem)
    with open(os.path.join(d, "assign-prompt.txt"), "w", encoding="utf-8") as f:
        f.write(prompt)
    with open(os.path.join(d, "assign-cands.json"), "w", encoding="utf-8") as f:
        json.dump(cands, f, ensure_ascii=False, indent=1)
    print(f"候補 {len(cands)}語(ジャンル {sum(1 for c in cands if c['kind'] == 'ジャンル')}・要素 {sum(1 for c in cands if c['kind'] == '要素')})"
          f" / モデルに渡す文面 {len(prompt)}字 → {_rel(os.path.join(d, 'assign-prompt.txt'))}")
    return V, m, cands, prompt


def finish(a, V, m, cands, ans, use, record=True):
    out, rows, ok, bad, missing = make_proposal(a.stem, m, V, cands, ans, use)
    core = [e["word"] for e in rows if e.get("cls") == "表"]
    sub = [e["word"] for e in rows if e.get("cls") == "隠し"]
    new = [e["word"] for e in rows if e["vocab"] == "新しい語"]
    print(f"== 要素付与の案 ({VERSION} / {use.get('model')}) ==\n作品: {m['card']['title']} ({a.stem})")
    print(f"表に出す案 {len(core)}: {'・'.join(core)}\n隠して持つ {len(sub)}: {'・'.join(sub)}\n新しい語 {len(new)}: {'・'.join(new) or 'なし'}")
    print(f"付けない {sum(1 for x in ok if x['tier'] == '違う')} / 道具が弾いた {len(bad)} / 判定なし {len(missing)}"
          f" / 読み込み {use.get('in')}・出力 {use.get('out')} トークン・{use.get('sec')}秒")
    print(f"付与案 → {_rel(os.path.join(adir(a.stem), 'assign-proposal.md'))}")
    if not record:
        return
    os.makedirs(LEDGER_DIR, exist_ok=True)
    with open(os.path.join(LEDGER_DIR, "assign-ledger.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps({"at": now(), "stem": a.stem, "title": m["card"]["title"], "version": VERSION, **use, "core": core, "sub": sub, "new": new,
                            "not": sum(1 for x in ok if x["tier"] == "違う"), "rejected": len(bad), "missing": len(missing)}, ensure_ascii=False) + "\n")
    with open(os.path.join(LEDGER_DIR, "word-candidates.jsonl"), "a", encoding="utf-8") as f:  # 新しい語の候補(付けずに貯める)
        for e in rows:
            if e["vocab"] == "新しい語":
                r = e["mat"][0] if e["mat"] else {}
                f.write(json.dumps({"word": e["word"], "stem": a.stem, "tier": e["tier"], "quote": r.get("quote"), "domain": r.get("domain"),
                                    "anilist": (e["ani"] or {}).get("en"), "at": now(), "model": use.get("model"), "version": VERSION}, ensure_ascii=False) + "\n")


def cmd_run(a):
    V, m, cands, prompt = cmd_prepare(a)
    ans, use = call_model(prompt, a.model)
    with open(os.path.join(adir(a.stem), "assign-answer.json"), "w", encoding="utf-8") as f:
        json.dump({"use": use, "answer": ans}, f, ensure_ascii=False, indent=1)
    finish(a, V, m, cands, ans, use, record=not a.no_record)


def cmd_check(a):
    V = load_vocab()
    m = load_material(a.stem)
    cands = find_candidates(m, V)
    p = a.answer or os.path.join(adir(a.stem), "assign-answer.json")
    if not os.path.exists(p):
        die(f"答えが無い: {p}")
    with open(p, encoding="utf-8") as f:
        d = json.load(f)
    finish(a, V, m, cands, d.get("answer", d), d.get("use") or {"model": "(保存済みの答え)"}, record=False)


# ───────── 5) 付与案を seed へ書く(★ユーザの Go が要る。 ここは seed に足すだけで、頁への反映は _reflect-targeted.py) ─────────
def _rw_same_newline(path, add_text):
    """既存ファイルの改行(CRLF/LF)に合わせて末尾へ追記する。"""
    with open(path, "rb") as f:
        raw = f.read()
    nl = b"\r\n" if b"\r\n" in raw else b"\n"
    body = add_text.replace("\r\n", "\n").encode("utf-8").replace(b"\n", nl)
    with open(path, "ab") as f:
        f.write((b"" if raw.endswith(nl) or not raw else nl) + body)


HIDDEN_SEED = os.path.join(ROOT, "data", "seeds", "element-hidden.json")


def hidden_keys(prop):
    """付与案の「隠して持つ」語 → 隠し要素の鍵(羅針盤の近さにだけ使う。 画面には出ない)。
    AniList のタグは ani:<英名>(訳は scripts/_build-compass-hidden.py が頁と同じ訳表で引く)、材料の語は和名のまま。
    ★語彙に無い新しい語も入れる(v0.11。 2026-10-12 ユーザ「隠したつもりで実は残らないものが問題」)。 根拠の文が材料に一字一句で在り、
      検査(2〜12字・題名や著者名の一部でない)を通った語だけが付与案に載っているので、そのまま鍵にする。
      1作にしか無い語は近さに効かないだけで害は無く、同じ語が別の作品に付いた時につながる。"""
    out = []
    for e in prop["rows"]:
        if e.get("kind") != "要素" or e.get("cls") != "隠し":
            continue
        ani = e.get("ani") or {}
        k = ("ani:" + ani["en"]) if ani.get("en") else e["word"]
        if k and k not in out:
            out.append(k)
    return out


def write_hidden(slug, keys, prop):
    """data/seeds/element-hidden.json(公開slug → 鍵)へ書く。 → 書く前の鍵"""
    doc = {}
    if os.path.exists(HIDDEN_SEED):
        with open(HIDDEN_SEED, encoding="utf-8") as f:
            doc = json.load(f)
    before = list((doc.get(slug) or {}).get("keys") or [])
    if before != keys:
        doc[slug] = {"keys": keys, "at": now(), "proposal_version": prop["version"]}
        tmp = HIDDEN_SEED + ".tmp"
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            json.dump(dict(sorted(doc.items())), f, ensure_ascii=False, indent=1)
            f.write("\n")
        os.replace(tmp, HIDDEN_SEED)
    return before


def cmd_hidden(a):
    """付与案の「隠して持つ」語だけを seed へ書く(頁の表示は変えない)。 もう apply 済みの頁に、後から隠し要素を持たせる時に使う。"""
    pj = os.path.join(adir(a.stem), "assign-proposal.json")
    if not os.path.exists(pj):
        die(f"付与案がまだ無い → {ME} run {a.stem}")
    if len((a.go or "").strip()) < 2:
        die('--go "<ユーザのGo発話の引用>" が要る')
    with open(pj, encoding="utf-8") as f:
        prop = json.load(f)
    cl = os.path.join(ROOT, "data", "seeds", "element-assign-changelog.jsonl")
    applied = False
    if os.path.exists(cl):
        with open(cl, encoding="utf-8") as f:
            applied = any(json.loads(ln).get("slug") == a.stem and json.loads(ln).get("op") == "element-assign apply" for ln in f if ln.strip())
    if not applied:
        die("この頁はまだ apply していない(表に出す語を付けていない頁に、隠し要素だけ先に持たせない)→ apply が隠し要素も書く")
    slug = load_material(a.stem)["card"]["slug"]
    keys = hidden_keys(prop)
    before = write_hidden(slug, keys, prop)
    if before == keys:
        print(f"{a.stem}: 隠し要素は既に付与案どおり(何も書かない・記録も足さない)")
        return
    line = {"slug": a.stem, "op": "element-assign hidden", "at": now(), "version": VERSION, "proposal_version": prop["version"], "go": a.go.strip(),
            "before": {"hidden": before}, "after": {"hidden": keys},
            "revert": "data/seeds/element-hidden.json からこの slug の項を消す(または before に戻す)→ python scripts/_build-compass-hidden.py"}
    with open(cl, "a", encoding="utf-8") as f:
        f.write(json.dumps(line, ensure_ascii=False) + "\n")
    print(f"隠し要素を seed に書いた: {slug} {len(before)} → {len(keys)}語\n  {'・'.join(keys)}")
    print("次: python scripts/_build-compass-hidden.py(羅針盤の隠し要素のファイルを作り直す)")


TAGS_HIDE_SEED = os.path.join(ROOT, "data", "seeds", "tags-hide.json")
# ★本番でも表示から外す「隠し」の理由(2026-10-28 ユーザ「隠す判定は本番でも隠したい。 ただ羅針盤の判定では使う」+「それでお願い」)。
#   「在る」(モデルが芯ではないと読んだ・票が線に届かない)は外さない = 今本番に出ている語を Haiku の読みだけで消さない
#   (見直し済み頁で のべ3,077語。 ヴァンガード=カードバトル・ARMS=超能力 のような芯の語も混ざる)。
#   外した語は羅針盤の近さには残る(element-hidden.json の鍵 + _build-compass-hidden.py が頁に出ない AniList の票40以上を拾う)。
# ★「ネタバレ印」は入れない(2026-10-28 ユーザ「語だけで判断出来ないのでは…ネタバレ的な三角関係と明らかに三角関係の作品がある」)。
#   AniList のネタバレ印は前提の語にも付く(School Days・青のフラッグ=三角関係)= 頁ごとに「前提か後の展開か」を見分けるまで、今出ている語は外さない。
HIDE_REASONS = {"重なり", "ありふれた語", "上限", "出さない語"}


def plan_apply(prop, V, page_tags):
    """付与案 → (足すタグ名, 語彙に無くて足せない語, 頁から外すタグ名, 隠し要素の鍵)。 本番には書かない(計算だけ)。
    page_tags = 今の頁(manga.v2)の tags。 外すのは今その頁に在るタグだけ(頁の表示と同じ訳し方で語と突き合わせる)。"""
    core = [e for e in prop["rows"] if (e.get("cls") == "表" if any("cls" in x for x in prop["rows"]) else e["tier"] == "芯" and e["kind"] == "要素")]
    names, blocked = [], []
    ja2en = {}
    for en, ja in sorted(V["tag_ja"].items()):
        ja2en.setdefault(ja, en)
    for e in core:
        ani = e.get("ani") or {}
        # 対訳表で表示できる AniList タグは英名で書く。 読み替え・仮の訳・材料由来の語は和名で書く(和名タグの allow に在る語だけ)
        if ani and not ani.get("reread") and not ani.get("no_ja") and not ani.get("draft") and V["tag_ja"].get(ani["en"]):
            names.append(ani["en"])
        elif e["word"] in V["allow"]:
            names.append(e["word"])
        elif ja2en.get(e["word"]):  # ★材料から拾った語が AniList タグの訳語と同じ = 英名で書く(タイムトラベル・成長物語・警察。 見直しの試運転で 813/6,000頁)
            names.append(ja2en[e["word"]])
        else:
            blocked.append(e["word"])
    shown = {e["word"] for e in core}
    hide_rows = [e for e in prop["rows"] if e.get("kind") == "要素" and e.get("cls") == "隠し" and e["word"] not in shown
                 and (e.get("hid") in HIDE_REASONS or str(e.get("ruled") or "").startswith("ユーザ裁定で出さない"))]
    hide = []
    for t in page_tags or []:
        n, cat = t.get("name"), t.get("category") or ""
        if not n or cat == "Demographic" or n in names:
            continue
        ja = V["tag_ja"].get(n) or V["alias"].get(n) or n
        if any(n == (e.get("ani") or {}).get("en") or ja == e["word"] or n == e["word"] for e in hide_rows) and n not in hide:
            hide.append(n)
    return names, blocked, hide, hidden_keys(prop)


def cmd_apply(a):
    V = load_vocab()
    pj = os.path.join(adir(a.stem), "assign-proposal.json")
    if not os.path.exists(pj):
        die(f"付与案がまだ無い → {ME} run {a.stem}")
    if len((a.go or "").strip()) < 2:
        die('--go "<ユーザのGo発話の引用>" が要る(案を本番の seed に書くのはユーザの承認があった時だけ)')
    with open(pj, encoding="utf-8") as f:
        prop = json.load(f)
    with open(os.path.join(ROOT, "data", "manga.v2", a.stem + ".yml"), encoding="utf-8") as f:
        import yaml as _y
        _page_tags = (_y.safe_load(f) or {}).get("tags") or []
    names, blocked, _hide, _ = plan_apply(prop, V, _page_tags)  # ★一括(_element-review.py apply)と同じ計算。 表示から外す語は一括の口だけが書く
    core = [e for e in prop["rows"] if e.get("cls") == "表"]
    if blocked:
        die("表に出す案のうち、まだ語彙(data/seeds/wamei-tags.yml の allow)に無い語がある: " + "・".join(blocked)
            + "\n  語彙に足すのはユーザ裁定。 足してから apply し直す(足さない語は付けない)")
    page = os.path.join(ROOT, "data", "manga.v2", a.stem + ".yml")
    if not os.path.exists(page):
        die(f"頁が無い: {page}")
    ts = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    bak = os.path.join(ROOT, ".cache", f"element-assign-bak-{ts}")
    os.makedirs(bak, exist_ok=True)
    shutil.copyfile(page, os.path.join(bak, a.stem + ".yml"))
    # 要素: tags-enrich-2425.json(slug → タグ名の配列。 promote が union する。 書式=1行・区切りに空白なし)
    tp = os.path.join(ROOT, "data", "seeds", "tags-enrich-2425.json")
    with open(tp, encoding="utf-8") as f:
        raw = f.read()
    tags = json.loads(raw)
    if json.dumps(tags, ensure_ascii=False, separators=(",", ":")) != raw:
        die("tags-enrich-2425.json の書式が想定と違う(書き戻すと全体が変わる)→ 何も書かずに止める")
    before = list(tags.get(a.stem) or [])
    after = names + [n for n in before if n not in names]  # 並びは付与案の順(票の高い順)。 前から在った語は後ろに残す
    # ジャンル: genre-append.yml(足すだけ・出所つき。 同じ slug に同じジャンルを二重に足さない)
    import yaml
    with open(os.path.join(ROOT, "data", "seeds", "genre-append.yml"), encoding="utf-8") as f:
        done = {g for e in (yaml.load(f, Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader)) or {}).get("additions") or [] if e.get("slug") == a.stem for g in e.get("add") or []}
    gadd = [g for g in prop.get("genres_add") or [] if g in V["genres"] and g not in (prop.get("genres_now") or []) and g not in done]
    hk = hidden_keys(prop)  # 隠して持つ語(羅針盤の近さにだけ使う)も同じ時に書く
    pub = load_material(a.stem)["card"]["slug"]
    hb = []
    if os.path.exists(HIDDEN_SEED):
        with open(HIDDEN_SEED, encoding="utf-8") as f:
            hb = list((json.load(f).get(pub) or {}).get("keys") or [])
    if after == before and not gadd and hb == hk:
        print(f"{a.stem}: seed は既に付与案どおり(何も書かない・記録も足さない)")
        return
    write_hidden(pub, hk, prop)
    tags[a.stem] = after
    with open(tp, "w", encoding="utf-8", newline="") as f:
        f.write(json.dumps(tags, ensure_ascii=False, separators=(",", ":")))
    if gadd:
        _rw_same_newline(os.path.join(ROOT, "data", "seeds", "genre-append.yml"),
                         f"  - slug: {a.stem}\n    add: [{', '.join(gadd)}]\n    source: \"element-assign:{prop['version']} anilist-family\"\n")
    line = {"slug": a.stem, "op": "element-assign apply", "at": now(), "version": VERSION, "proposal_version": prop["version"],
            "judge_model": (prop.get("use") or {}).get("model"), "go": a.go.strip(),
            "before": {"tags_enrich": before, "genres": prop.get("genres_now"), "hidden": hb},
            "after": {"tags_enrich": after, "genre_append": gadd, "hidden": hk},
            "shown_words": [e["word"] for e in core], "backup": os.path.relpath(os.path.join(bak, a.stem + ".yml"), ROOT).replace("\\", "/"),
            "revert": "tags-enrich-2425.json からこの slug の追加分を消し、genre-append.yml の source=element-assign の行を消して反映し直す"}
    with open(os.path.join(ROOT, "data", "seeds", "element-assign-changelog.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps(line, ensure_ascii=False) + "\n")
    print(f"seed に書いた: {a.stem}\n  要素 +{len(after) - len(before)}: {'・'.join(n for n in after if n not in before)}"
          f"\n  ジャンル +{len(gadd)}: {'・'.join(V['genres'][g] for g in gadd) or 'なし'}\n  退避: {line['backup']}")
    print(f"次: python scripts/_reflect-targeted.py --only {a.stem} --commit-only -m \"…\"(頁への反映。 テスト環境へは .preview-data へのコピーが要る)")


def cmd_show(a):
    p = os.path.join(adir(a.stem), "assign-proposal.md")
    if not os.path.exists(p):
        die(f"付与案がまだ無い → {ME} run {a.stem}")
    with open(p, encoding="utf-8") as f:
        print(f.read())


def main():
    ap = argparse.ArgumentParser(description="要素付与(付与案づくり)。 正本 = skill element-assign")
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("run"); p.add_argument("stem"); p.add_argument("--model", default=MODEL)
    p.add_argument("--no-record", action="store_true", help="台帳に書かない(道具の試し用)"); p.set_defaults(f=cmd_run)
    p = sp.add_parser("prepare"); p.add_argument("stem"); p.set_defaults(f=cmd_prepare)
    p = sp.add_parser("check"); p.add_argument("stem"); p.add_argument("--answer"); p.set_defaults(f=cmd_check)
    p = sp.add_parser("show"); p.add_argument("stem"); p.set_defaults(f=cmd_show)
    p = sp.add_parser("apply"); p.add_argument("stem"); p.add_argument("--go", default=""); p.set_defaults(f=cmd_apply)
    p = sp.add_parser("hidden"); p.add_argument("stem"); p.add_argument("--go", default=""); p.set_defaults(f=cmd_hidden)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
