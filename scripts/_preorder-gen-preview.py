#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""予約②③: 新作1巻のpreviewドラフトページ生成 (= 2026-07-06 B裁定=テスト先行)

classified.json の new1a(②作者既知)/new1b(③作者新規) を .preview-data/manga/ に生成する。
本番(data/manga.v2)には書かない。ユーザ確認後の本番化は別工程。

ゲート(fail-closed・不備は保留worklist):
  titleKana有 / author有 / 発売月(ym)有 / ISBN13 / slug衝突なし
ヨミ: 楽天titleKana/authorKanaで仮確定し、data/seeds/rakuten-kana-pending.jsonl(git追跡)へ
  積む=日次蒸留がNDL照合を試み、確定/不一致を裁く(A裁定=漏れない仕組み)。
slug: ヨミの機械ローマ字化(長音保持・を=o・促音・スペース=hyphen)。衝突は-年suffix。
demographic: 楽天サブジャンル写像(少年/少女/青年/レディース)。genreは空(捏造しない)。
使い方: python scripts/_preorder-gen-preview.py new1a|new1b|both [--limit N]
"""
import sys as _sys_h
if any(_a in ("-h", "--help") for _a in _sys_h.argv[1:]):   # ★--help で本体を走らせない(2026-10-03 apply-zokkan を誤実行し touched を空で上書き)
    print(__doc__ or "(no doc)"); _sys_h.exit(0)
import json, os, re, sys, datetime, unicodedata
from _idx_authors import au_name  # ★索引v2 authorsパック対応(2026-07-14)
sys.stdout.reconfigure(encoding="utf-8")
import yaml
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TODAY = datetime.date.today().isoformat()
PEND = os.path.join(ROOT, "data", "seeds", "rakuten-kana-pending.jsonl")
TRIAGE = os.path.join(ROOT, "docs", "production-diagnostics", "preorder-triage.tsv")

WHICH = sys.argv[1] if len(sys.argv) > 1 else "both"
LIMIT = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else 10**9

# ★手動slug seed(2026-09-02): 装置が「自動で決められない」(slug生成不可)と保留した題を人がヨミ基準で裁いた答え。
#   data/seeds/preorder-slug-manual.tsv = isbn13<TAB>slug<TAB>根拠。make_slug の前に参照する。
MANUAL_SLUG = {}
try:
    for _l in open(os.path.join(ROOT, "data", "seeds", "preorder-slug-manual.tsv"), encoding="utf-8"):
        if _l.startswith("#") or not _l.strip():
            continue
        _p = _l.rstrip("\r\n").split("\t")
        if len(_p) >= 2 and _p[0].strip() and _p[1].strip():
            MANUAL_SLUG[_p[0].strip()] = _p[1].strip()
except FileNotFoundError:
    pass
# ★--isbn a,b,c = そのISBNだけ処理(保留分の再生成用。無指定の再実行は既生成と衝突するので使わない)
ONLY_ISBN = set(sys.argv[sys.argv.index("--isbn") + 1].split(",")) if "--isbn" in sys.argv else None

# --- カナ→ローマ字: ★正本は scripts/_kana_romaji.py(2026-07-25 切り出し。取りこぼし頁化と共用) ---
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _kana_romaji import kana2romaji, _K2R  # noqa: E402
# 既存slug集合(本番+preview)
existing = set()
idx = json.load(open(f"{ROOT}/data/manga-list-index.json", encoding="utf-8"))
si = idx["f"].index("slug")
for r in idx["d"]:
    existing.add(r[si])

# ★続編slug継承の親候補(2026-07-07 ユーザ指摘=byuutii-poppu-returns事故の恒久修正):
#   同著者の既存本番作の題ヨミが新作ヨミの真の接頭辞なら、親slugを継承し残部だけローマ字化
#   (= ビューティーポップ Returns → beauty-pop + returns)。カタカナ外来語の英語綴りslugを壊さない。
def _norm_kana_key(s):
    return re.sub(r"[\s　]+", "", unicodedata.normalize("NFKC", str(s or "")))
_ki = idx["f"].index("title_kana")
_ai = idx["f"].index("authors")
_parents = {}  # kana_norm -> list[(slug, author_name_set)]
for r in idx["d"]:
    k = _norm_kana_key(r[_ki])
    if len(k) >= 4:
        _parents.setdefault(k, []).append((r[si], {au_name(a) for a in (r[_ai] or []) if au_name(a)}))

def inherit_parent_slug(kana, auths):
    """新作ヨミ=既存本番題ヨミ+残部 かつ 著者一致 なら 親slug-残部romaji を返す(無ければNone)"""
    k = _norm_kana_key(kana)
    best = None  # (parent_kana, parent_slug)
    for pk, cands in _parents.items():
        if not (k.startswith(pk) and len(k) > len(pk)):
            continue
        hits = [slug for slug, names in cands if names & set(auths)]
        if len(hits) != 1:  # 著者不一致 or 同ヨミ同著者の曖昧は継承しない(安全側)
            continue
        if best is None or len(pk) > len(best[0]):
            best = (pk, hits[0])
    if not best:
        return None
    rest = kana2romaji(k[len(best[0]):])
    return f"{best[1]}-{rest}" if rest else None
import glob as _g
for p in _g.glob(f"{ROOT}/.preview-data/manga/*.yml"):
    existing.add(os.path.basename(p)[:-4])

DEMO = {"少年": "shounen", "少女": "shoujo", "青年": "seinen", "レディース": "josei", "TL": "josei"}

# ★publisher key正規化(2026-07-07 索引skip22事故の恒久修正): 生社名→publishers.ymlのkey。
import unicodedata as _ud
_pubs = yaml.safe_load(open(os.path.join(ROOT, "data", "publishers.yml"), encoding="utf-8")) or {}
_name2key = {}
for _k, _v in _pubs.items():
    if isinstance(_v, dict):
        if _v.get("name"): _name2key[_ud.normalize("NFKC", _v["name"])] = _k
        for _a in _v.get("aliases") or []: _name2key[_ud.normalize("NFKC", _a)] = _k
def _pubkey(name):
    return _name2key.get(_ud.normalize("NFKC", str(name or "")))

from _preorder_draft_lib import split_credits as _split_credits
from _kana_rules import pair_author_kana as _pair_kana, fix_particles as _fix_particles  # ★よみの対応と助詞(2026-12-27)
def author_names(s):
    out = []
    # ★著者欄の出版社注記「（GAノベル／SBクリエイティブ刊）」「(ファンタジア文庫/KADOKAWA刊)」を分割前に落とす(2026-11-14:
    #   中の「/」で割れて「東夷(ファンタジア文庫」「KADOKAWA刊)」の2人になっていた)。「伏（龍）」型の筆名は 刊) で終わらないので残る。
    s = re.sub(r"[（(][^（()）]*刊[)）]", "", str(s or ""))
    for x in _split_credits(s):
        x = re.sub(r"^キャラクター原案[:：]?", "", x.strip()).strip()
        if not x:
            continue
        # ★日本語のみの名前は姓名間の空白を除去(楽天「姓 名」形式→本番無空白慣行。蟹沢ちひろ分裂対策 2026-07-21)
        #   欧文を含む名前(Ark Performance等)の空白は公式表記なので保持
        if not re.search(r"[A-Za-z]", x):
            x = re.sub(r"[ 　]+", "", x)
        out.append(x)
    return out

# ★書影の実URL源(構築禁止 2026-07-09): covers seed → 楽天API
import gzip as _gzip
from _preorder_draft_lib import real_cover as _real_cover, norm_cover_ex as _norm_cover_ex, clean_caption as _clean_caption
try:
    from _lookup import rakuten_live as _rk_live, _env as _rk_env
    _RKENV = _rk_env()
except Exception:
    _rk_live = _RKENV = None
_COVERS = {}
try:
    for _l in _gzip.open(os.path.join(ROOT, "data", "seeds", "covers.jsonl.gz"), "rt", encoding="utf-8"):
        _r = json.loads(_l); _COVERS[_r.get("isbn13") or _r.get("isbn")] = _r.get("cover_url") or _r.get("url") or _r.get("cover")   # ★seedの列名は cover_url(2026-10-03 是正: 旧は url/cover を読み全件None=毎回live照会)
except Exception:
    pass

cls = json.load(open(f"{ROOT}/.cache/preorders/classified.json", encoding="utf-8"))
targets = []
if WHICH in ("new1a", "both"):
    targets += [("new1a", r) for r in cls["new1a"]]
if WHICH in ("new1b", "both"):
    targets += [("new1b", r) for r in cls["new1b"]]
if ONLY_ISBN is not None:
    # ★--isbn 指定時は requeue_hold(前回 slug生成不可 等で保留した新作)からも拾う(2026-12-14: 12/11 に slug生成不可で
    #   保留した新作5件に preorder-slug-manual.tsv で slug を与えても、翌日以降は分類が「再投入」になり new1a/new1b に
    #   載らないため出す道が無かった。midfill の --isbn と同じ形)。無指定の実行は従来どおり=過去の保留を毎回ドラフト化しない。
    for _r in cls.get("requeue_hold", []):
        _m = re.match(r"再投入=(new1a|new1b)", str(_r.get("reason") or ""))
        if _m and WHICH in (_m.group(1), "both") and str(_r.get("isbn")) in ONLY_ISBN:
            targets.append((_m.group(1), _r))
    targets = [(k, r) for k, r in targets if str(r.get("isbn")) in ONLY_ISBN]
if "--requeue" in sys.argv:
    # ★保留していた新作をまとめて出し直す(2026-12-27): 一度保留した新作は翌日から「再投入」に回り、毎日の new1a/new1b に
    #   二度と載らない= ゲートを直しても出てこず、約100作が溜まっていた。日次の手順5で毎回これも回す。
    targets = [(_m.group(1), _r) for _r in cls.get("requeue_hold", [])
               for _m in [re.match(r"再投入=(new1a|new1b)", str(_r.get("reason") or ""))]
               if _m and WHICH in (_m.group(1), "both")]
targets = targets[:LIMIT]

made = []
holds = []
pend_lines = []
VOLSTRIP = re.compile(r"[\s　]*(?:[（(]\s*\d{1,3}\s*[)）]|第\s*\d{1,3}\s*巻|1)\s*$")  # ★裸数字は1のみ(N≥2を削ると「その6」の6等を破壊し誤1巻化=2026-07-06事故)
from _preorder_title_lib import split_title as _split_title, strip_kana_vol as _strip_kana_vol, split_subtitle as _split_subtitle

def strip_vol_disp(t):
    """★分離器に委譲(2026-07-06 ユーザ裁定): タイトル/巻数/副題を正しく分解しclean題を返す"""
    r = _split_title(t)
    return r["clean"]

def _old_strip_vol_disp(t):
    """表示題/ヨミから末尾の巻表記を除去(作品題に正規化)。全部消える場合は元のまま"""
    t2 = VOLSTRIP.sub("", str(t or "").strip())
    return t2 if t2 else str(t or "").strip()

# ★2026-07-09 全面作り直し: 整形は _preorder_draft_lib に一本化(副題分離/kana=楽天のみ捏造hold/pykakasi slug/@COMIC/英語保持)
from _preorder_draft_lib import strip_kana_known_vol as _strip_kana_known_vol
from _preorder_draft_lib import kana_is_title_copy as _kana_copy
from _preorder_draft_lib import clean_title as _clean_title, clean_kana as _clean_kana, make_slug as _make_slug, scope_out as _scope_out, looks_like_criticism as _criticism, looks_like_many_credits as _manycredits, author_is_anthology as _anthology, scope_out_rec as _scope_rec, scope_review as _scope_review
from _preorder_draft_lib import new_work_hold_reason as _new_hold
# ★上下巻ペアの1頁統合(2026-09-04 ひみつー佐世保事件型)。skill A2-2 の規定だが実装が無く、
#   同日発売の上下巻が new1b(上=1巻の新作) と ex_mid(下=全巻回収不成立) に割れて散っていた。
#   兄弟は増加分の**全class**から集める(下は ex_mid/skip 側に落ちているため)。
_JOGE_ORDER = {"上": 1, "前編": 1, "中": 2, "下": 3, "後編": 2}
_JOGE_LABEL = {"上": "上巻", "中": "中巻", "下": "下巻", "前編": "前編", "後編": "後編"}
# ★直結の「上巻/中巻/下巻」と最終巻の印「(完)」も読む(2026-10-13 それゆけ!! 魔界学校上巻 / 同 下巻(完) 型。
#   split_title D2・_VOL_TAIL と対)。読めないと連番兄弟として1頁にはなるが、巻ラベル(上巻/下巻)が付かない。
_JOGE_RE = re.compile(r"(?:(?:[\s　]+|[\s　]*[（(])(上|中|下|前編|後編)(?:巻)?[)）]?"
                      r"|(?<=.{3})(?<![+＋&＆・/／])(上|中|下)巻)\s*(?:[（(]完[)）])?\s*$")


def _joge_mark(title):
    """題末尾の上/中/下・前後編マーカー(無ければ None)。"""
    m = _JOGE_RE.search(unicodedata.normalize("NFKC", str(title or "")).strip())
    return (m.group(1) or m.group(2)) if m else None


def _joge_key(r):
    """兄弟のグループキー = 巻表示を剥いだ題 + 著者 + 出版社。"""
    base, _sub, _p = _clean_title(r.get("title"))
    return (base, str(r.get("author") or ""), str(r.get("publisher") or ""))


_joge_sibs = {}
for _k in ("new1a", "new1b", "ex_mid", "skip"):
    for _r in cls.get(_k, []):
        _m = _joge_mark(_r.get("title"))
        if _m:
            _joge_sibs.setdefault(_joge_key(_r), {})[_m] = _r


# ★同時発売の連番兄弟(2026-10-03 イジめてイジられて型)。「1、2巻同時発売」の新作は 1巻=new1 / 2巻=ex_mid
#   (全巻回収不成立=1巻がまだ頁でもキャッシュでもない) に割れ、2巻だけが黙って保留に落ちていた(当日4作)。
#   1巻を生成する時に、増加分の同じ題+著者+出版社で 2,3,… と**途切れず続く巻だけ**を同じ頁に入れる。
_num_sibs = {}
for _k in ("new1a", "new1b", "ex_mid", "skip"):
    for _r in cls.get(_k, []):
        try:
            _v = int(_r.get("_vol"))
        except (TypeError, ValueError):
            continue
        if _v >= 2 and not _joge_mark(_r.get("title")):
            _num_sibs.setdefault(_joge_key(_r), {}).setdefault(_v, _r)


def num_siblings(r):
    """1巻rowの同時発売の後続巻 [row(2巻), row(3巻), …](連番が切れた所で止める)。"""
    if (r.get("_vol") or 1) != 1:
        return []
    sibs = _num_sibs.get(_joge_key(r)) or {}
    out, n = [], 2
    while n in sibs:
        out.append(sibs[n]); n += 1
    return out


def joge_volumes(r):
    """このrowが上下巻セットの一員なら [(number, label, row), ...] を返す。単独/非該当は None。
    ★上(前編)が揃っていなければ None=従来どおり保留(単巻先行登録禁止)。"""
    if not _joge_mark(r.get("title")):
        return None
    sibs = _joge_sibs.get(_joge_key(r)) or {}
    if len(sibs) < 2 or not ({"上", "前編"} & set(sibs)):
        return None
    order = sorted(sibs.items(), key=lambda kv: _JOGE_ORDER[kv[0]])
    return [(i + 1, _JOGE_LABEL[mk], rr) for i, (mk, rr) in enumerate(order)]


def _vol_entry(num, isbn_, rd_, cover_raw, label=None):
    o = {"number": num, "asin": None, "isbn13": isbn_,
         # ★harvest の生coverは 200x200 で降ってくる= 300x300 へ引き上げる(2026-09-19。下げない裁定)
         "cover_url": _norm_cover_ex((cover_raw if "noimage" not in str(cover_raw or "") else None) or _real_cover(isbn_, _COVERS, _rk_live, _RKENV)),
         "release_date": rd_}
    if label:
        o["volume_label"] = label      # ★上下巻の表示名(lib/schema.ts 対応済・promoteが搬送)
    return o


def _volumes_for(r, isbn, rd):
    """★上下巻セットなら兄弟を1頁にまとめる(2026-09-04)。単独なら従来どおり1巻。"""
    js = joge_volumes(r)
    if not js:
        out = [_vol_entry(r.get("_vol") or 1, isbn, rd, r.get("cover"))]
        for rr in num_siblings(r):          # ★同時発売の2巻以降(2026-10-03)
            _ym = str(rr.get("ym") or "")
            _rd = (_ym + (f"-{rr['day']:02d}" if rr.get("day") else "")) or None
            out.append(_vol_entry(int(rr.get("_vol")), str(rr.get("isbn")), _rd, rr.get("cover")))
        return out
    out = []
    for num, label, rr in js:
        _ym = str(rr.get("ym") or "")
        _rd = (_ym + (f"-{rr['day']:02d}" if rr.get("day") else "")) or None
        out.append(_vol_entry(num, str(rr.get("isbn")), _rd, rr.get("cover"), label))
    return out


# ★除外簿(preorder-deny.jsonl)の本は作らない(2026-12-29): 除外は増加分の段で効くが、その日の分類の後に除外簿へ
#   入れた本(金田一 パーフェクトブック)と、保留の出し直し(--requeue)で戻る本(アメコミ翻訳)は素通りしていた。
_DENY = set()
_dp = os.path.join(ROOT, "data", "seeds", "preorder-deny.jsonl")
if os.path.exists(_dp):
    _DENY = set(re.findall(r"97[89]\d{10}", open(_dp, encoding="utf-8").read()))
# ★同じ本の下書きを2つ作らない(2026-12-29): slug を直した後にもう一度回すと、古い slug でもう1頁できていた。
_DRAFTED = set()
for _p in _g.glob(os.path.join(ROOT, ".preview-data", "manga", "*.yml")):
    _x = open(_p, encoding="utf-8").read()
    if "_preorder_draft" in _x:
        _DRAFTED |= set(re.findall(r"97[89]\d{10}", _x))
# ★漫画を描いた人でなく配信会社の名前が著者欄に入る型(約束をしたのは私じゃない=RIDI)= 著者不明として保留(2026-12-29)
_COMPANY_AUTHOR = {"ridi", "リディ"}

_joge_done = set()
for klass, r in targets:
    raw_title = r.get("title")
    if str(r.get("isbn")) in _DENY:
        print(f"  除外簿: {r.get('isbn')} {raw_title}"); continue
    if str(r.get("isbn")) in _DRAFTED:
        print(f"  下書き済み: {r.get('isbn')} {raw_title}"); continue
    if re.match(r"\s*[【\[(（]\s*POD\s*[】\])）]", unicodedata.normalize("NFKC", str(raw_title or "")), re.I):
        holds.append((klass, r.get("isbn"), raw_title, "POD(注文印刷の自費出版)=掲載対象外 → preorder-deny.jsonl へ")); continue
    # ★上下セットは代表行(上/前編)だけ生成する。他の兄弟は同じ頁の巻として入るのでskip(2026-09-04)
    _js = joge_volumes(r)
    if _js:
        _gk = _joge_key(r)
        if _gk in _joge_done or str(r.get("isbn")) != str(_js[0][2].get("isbn")):
            continue
        _joge_done.add(_gk)
    ym = r.get("ym")
    isbn = r.get("isbn")
    auths = author_names(r.get("author"))
    # ★よみ欄の空(「/タナカ」)を捨ててから番号で対応させると1人ずつずれる(2026-12-27)→ 対応は _kana_rules に任せる
    akanas = _pair_kana(auths, r.get("authorKana"))
    if _scope_out(raw_title):                                     # カレンダー/画集/グッズ=掲載外
        holds.append((klass, isbn, raw_title, "scope外(非漫画)")); continue
    if _scope_review(raw_title):                                  # ★大百科/大事典 等 = 言葉だけでは決めない(2026-12-25)
        holds.append((klass, isbn, raw_title, _scope_review(raw_title))); continue
    if _anthology(r):                                             # ★アンソロジー誌(2026-09-20 ねこぱんち型・偽陽性0)
        holds.append((klass, isbn, raw_title, "アンソロジー誌(楽天の著者欄が文字どおり『アンソロジー』)=掲載対象外")); continue
    if _criticism(r):                                             # ★評論/研究書疑い(2026-09-04 手塚SFの世界型)
        holds.append((klass, isbn, raw_title, "評論/研究書疑い(コミックレーベル無し+章立てcaption)→人裁定")); continue
    if _manycredits(r):                                           # ★書籍疑い(2026-09-19 ヤマト黎明篇=小説型)
        holds.append((klass, isbn, raw_title, "書籍疑い(コミックレーベル無し+著者5人以上=小説の挿絵陣/アンソロジー/翻訳コミック)→人裁定")); continue
    if _scope_rec(r):                                             # ★題以外に出るscope外(2026-10-03 GN/ムック/アニメコミック型)
        holds.append((klass, isbn, raw_title, _scope_rec(r))); continue
    if _new_hold(r):                                              # ★アンソロジー疑い/シリーズ第N弾(2026-10-08)
        holds.append((klass, isbn, raw_title, _new_hold(r))); continue
    base, subtitle, prov = _clean_title(raw_title)
    if prov:                                                      # (仮)=題未確定
        holds.append((klass, isbn, raw_title, "(仮)題未確定")); continue
    title = base
    kana = _clean_kana(r.get("titleKana"), subtitle, base)        # 楽天ヨミのみ・捏造(漢字/汚染)はNone=hold。base=長題32字誤hold回避
    if _kana_copy(r.get("titleKana"), raw_title):                 # ★ヨミ欄=ラテン混じり題の写し(2026-12-08)=ヨミ無し扱い
        kana = None
    # ★巻番号が既知の時だけ末尾巻数読みを剥がす(2026-09-14 聖弁護士…バツ「イチ」型)。題の読み自体が
    #   その尾で終わる場合(ケンイチ型)は触らない。
    # ★題から末尾の裸数字を剥がした時は、その数字を巻番号としてヨミ尾も剥がす(2026-10-13 「BRAIN ALIVE　1」→
    #   ブレインアライブ「イチ」)。ラテン題+空白+1 は分離器が巻と確定しない(_vol=None)ので、題側 _VOL_TAIL が
    #   剥がした数字をここで拾う。題の読み自体がその尾で終わる時は strip 側のガードで触らない。
    _volk = r.get("_vol")
    if _volk is None:
        _tn = re.search(r"(\d{1,3})\s*[)）]?\s*$", unicodedata.normalize("NFKC", str(raw_title or "")).strip())
        if _tn and not re.search(r"\d\s*[)）]?\s*$", str(base or "")):
            _volk = int(_tn.group(1))
    kana = _strip_kana_known_vol(kana, _volk, (r.get("_part") or None), base)
    if kana is None:
        holds.append((klass, isbn, base, "楽天ヨミ無し/汚染=捏造回避hold(NDL照合キューへ)")); continue
    if not (title and ym and isbn and len(isbn) == 13 and auths):
        holds.append((klass, isbn, title, "必須欠け(author/ym)")); continue
    # ★著者=出版社名(2026-09-02 みにくい小鳥の婚約=楽天 author「小学館」型): 楽天が著者未登録時に出版社名を入れてくる。
    #   著者不明=捏造せず hold(発売後の楽天再訪/NDLで埋まってから通す)。
    _pubn = _ud.normalize("NFKC", str(r.get("publisher") or "")).replace(" ", "")
    if all(_ud.normalize("NFKC", a).replace(" ", "").lower() in _COMPANY_AUTHOR for a in auths):
        holds.append((klass, isbn, title, f"著者=配信会社名({'/'.join(auths)})=描いた人が分からない→保留")); continue
    if all(_pubkey(a) or _ud.normalize("NFKC", a).replace(" ", "") == _pubn for a in auths):
        holds.append((klass, isbn, title, f"著者=出版社名({'/'.join(auths)})=著者不明(楽天placeholder)→保留")); continue
    # ★slugはclean済みkanaから作る(生titleKanaは末尾に巻数読み「イチ」等が残りslug汚染=channel-vampire-ichi型 2026-08-31)
    slug = MANUAL_SLUG.get(str(isbn)) or _make_slug(base, kana, existing)
    if MANUAL_SLUG.get(str(isbn)) and slug in existing:
        holds.append((klass, isbn, title, f"手動slug衝突 {slug}")); continue
    if not slug:
        slug = _make_slug(base, kana)
        if not slug:
            holds.append((klass, isbn, title, "slug生成不可(→ data/seeds/preorder-slug-manual.tsv に人が裁いたslugを置いて --isbn 再生成)")); continue
        # ★同名異作品の衝突=規則「-姓+発売年」(chuka-ichiban-manabe1993型)。裸の-西暦は禁止(shion-2026事故 2026-07-14)
        _ak = author_names(r.get("authorKana"))
        _sr = re.sub(r"[^a-z0-9]", "", kana2romaji(_ak[0].split()[0])) if _ak else ""
        if not _sr:
            holds.append((klass, isbn, title, "slug衝突(著者ヨミ無し=姓suffix不可hold)")); continue
        slug = f"{slug}-{_sr}{ym[:4]}"
        if slug in existing:
            holds.append((klass, isbn, title, f"slug衝突 {slug}")); continue
    existing.add(slug)
    # ★同名衝突の「-姓+年」suffix はslug専用=ローマ字題に持ち込まない(sugar shimada2026型 2026-10-22)
    romaji = re.sub(r"-[a-z]+(?:19|20)\d{2}$", "", slug).replace("-", " ")
    rd = ym + (f"-{r['day']:02d}" if r.get("day") else "")
    authors = []
    for i2, name in enumerate(auths):
        a = {"name": name, "role": "writer_artist"}  # schema必須。共著の原作/作画分離はNDL照合時に是正
        if i2 < len(akanas) and akanas[i2]:
            a["kana"] = akanas[i2]
        authors.append(a)
    doc = {
        "slug": slug,
        "title": title,
        "title_kana": _fix_particles(title, kana.replace(" ", "").replace("　", "")),
        "title_romaji": romaji.replace("-", " "),
        "authors": authors,
        # ★トップレベルpublisher=edition社キー(2026-07-09 索引skip恒久修正: Noneだと表示ガードでskip)。未登録キーなら None のまま(=skipは正=publisher未整備signal)
        "publisher": (_pubkey(r.get("publisher")) if _pubkey(r.get("publisher")) in _pubs else None),
        "publishers": ([_pubkey(r.get("publisher"))] if _pubkey(r.get("publisher")) in _pubs else []),
        "year_ended": None, "year_started": int(ym[:4]),
        "status": "ongoing",
        "demographic": DEMO.get(r.get("subgenre")),  # ★不明はNone(旧"other"廃止2026-07-13。schemaはnullable化済み)
        "genres": [],
        "editions": [{
            "type": "standard", "label": "通常版", "publisher": (_pubkey(r.get("publisher")) or r.get("publisher")), "imprint": re.sub(r"　\d{1,3}$", "", r.get("seriesName") or ""),
            "volumes": _volumes_for(r, isbn, rd),
        }],
        "_preorder_draft": {"class": klass, "added_at": TODAY, "source": "rakuten-preorder",
                            "rakuten_caption": _clean_caption(r.get("caption")),  # ★あらすじ捕捉(genre/catch/synopsis元・書影と同じharvestで取れる=捨てない 2026-07-09)
                            "note": "予約②③previewドラフト。本番化はユーザ確認後。ヨミ=楽天仮(NDL照合待ち)。genre=captionからprovisional付与"},
    }
    yaml.dump(doc, open(f"{ROOT}/.preview-data/manga/{slug}.yml", "w", encoding="utf-8"),
              allow_unicode=True, sort_keys=False, width=200)
    # ★drafts台帳にも書く(2026-07-17): incrementの「過去draft題」網は .cache/preorders/drafts*/ を読む。
    #   A系(gen-preview)はpreview-made-*.jsonにしか記録せず、後続巻の新ISBNで同作が再登場した時に
    #   網から漏れていた(B系_distill_dailyだけがdrafts/を書く片肺)。同じdocをそのまま複製。
    os.makedirs(f"{ROOT}/.cache/preorders/drafts", exist_ok=True)
    yaml.dump(doc, open(f"{ROOT}/.cache/preorders/drafts/{slug}.yml", "w", encoding="utf-8"),
              allow_unicode=True, sort_keys=False, width=200)
    made.append(slug)
    pend_lines.append(json.dumps({"isbn": isbn, "slug": slug, "title": title, "title_kana": kana,
                                  "authors": auths, "author_kanas": akanas, "added_at": TODAY,
                                  "status": "pending"}, ensure_ascii=False))

with open(PEND, "a", encoding="utf-8") as f:
    for ln in pend_lines:
        f.write(ln + "\n")
with open(TRIAGE, "a", encoding="utf-8") as f:
    for klass, isbn, title, why in holds:
        # ★列を合わせる(2026-09-24): 見出し8列(class isbn ym title author publisher slug reason)に対し7列しか書かず、
        #   理由が slug 列に入っていた(= reason 列が空で、保留理由を読む側が拾えなかった)
        f.write(f"{klass}_hold\t{isbn}\t\t{str(title)[:40]}\t\t\t\t{why}\n")
# ★--isbn(保留分だけの再生成)では made 一覧を上書きせず足す(2026-10-13: 上書きすると最初の生成分が一覧から消え、
#   rename/昇格の道具が当日分を見失う)。
_made_path = f"{ROOT}/.cache/preorders/preview-made-{WHICH}.json"
if ONLY_ISBN is not None and os.path.exists(_made_path):
    _prev_made = json.load(open(_made_path))
    made = _prev_made + [s for s in made if s not in _prev_made]
json.dump(made, open(_made_path, "w"))
print(f"{WHICH}: 生成{len(made)} / 保留{len(holds)} / NDL照合キュー+{len(pend_lines)}")
