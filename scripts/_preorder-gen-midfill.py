#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""予約④: 途中巻でページ無し(取りこぼし作品)のpreviewドラフト生成 (= 2026-07-06)

classified.json の ex_mid を、楽天キャッシュ(isbn-title-map)で全巻回収してから生成する
(=「単巻先行登録禁止・全巻回収が先」protocolの機械適用)。
ゲート: kana/author/ym必須 / 回収巻が1..Nの80%以上連続 / slug衝突なし。
キャッシュで揃わない作品は保留(worklist)=liveハーベストは別途。
"""
import sys as _sys_h
if any(_a in ("-h", "--help") for _a in _sys_h.argv[1:]):   # ★--help で本体を走らせない(2026-10-03 apply-zokkan を誤実行し touched を空で上書き)
    print(__doc__ or "(no doc)"); _sys_h.exit(0)
import glob, json, os, re, sys, datetime, unicodedata
sys.stdout.reconfigure(encoding="utf-8")
import yaml
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TODAY = datetime.date.today().isoformat()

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

# gen-previewのローマ字化/strip関数を流用(import)
import importlib.util
spec = importlib.util.spec_from_file_location("genprev", os.path.join(ROOT, "scripts", "_preorder-gen-preview.py"))
# ファイル実行を避けるため必要関数だけ再定義(軽量コピー)
exec(open(os.path.join(ROOT, "scripts", "_preorder-gen-preview.py"), encoding="utf-8").read().split("# 既存slug集合")[0])

def norm(t):
    t = unicodedata.normalize("NFKC", str(t or ""))
    return re.sub(r"[\s　・!！?？:：〜~\-＆&。、．.『』「」]", "", t).lower()

# ★VOLUME/VOL.N 形(痛覚探偵 通天寺ナツメ […] VOLUME 2 TWO 型 2026-09-14)を追加。
#   ここは _preorder_title_lib.split_title とは別の軽い逆引き用パターンで、
#   これが読めないと vol1 が by_base に載らず「全巻回収不成立」で hold になる(実踏)。
# ★巻ノN/巻之N/其ノN(漢数字可)・第N集/(N集)・(v.N)・(N(副題)) を追加(2026-09-24 当世幻想博物誌（巻ノ1）型)。
#   split_title(B0m)と対。ここが読めないと既刊巻が by_base に載らず「全巻回収不成立」で hold になる。
VOLP = re.compile(r"[（(]\s*(\d{1,3})\s*[)）]\s*$|[\[［]\s*(\d{1,3})\s*[\]］]\s*$|\s+(\d{1,3})\s*$|第\s*(\d{1,3})\s*巻\s*$|[\s　]*(?<![\d全既・〜~\-－,、.．+＋&＆])(\d{1,3})\s*巻\s*$"
                  r"|\s*(?:VOLUME|VOL\.?)\s*(\d{1,3})(?:\s+(?:ONE|TWO|THREE|FOUR|FIVE|SIX|SEVEN|EIGHT|NINE|TEN|ELEVEN|TWELVE))?\s*$"
                  r"|[\s　]*[（(]?\s*[巻其][ノの之]\s*(\d{1,3}|[一二三四五六七八九十]{1,4})\s*(?:[（(][^()（）]*[)）])?\s*[)）]?\s*$"
                  r"|[\s　]*[（(]\s*第?\s*(\d{1,3})\s*集\s*(?:[（(][^()（）]*[)）])?\s*[)）]?\s*$"
                  r"|\s+第\s*(\d{1,3}|[一二三四五六七八九十]{1,4})\s*集\s*$"
                  r"|[\s　]*[（(]\s*v\.\s*(\d{1,3})\s*[)）]\s*$"
                  r"|[\s　]*[（(]\s*第?\s*(\d{1,3})\s*巻?\s*[（(][^()（）]*[)）]\s*[)）]\s*$"
                  r"|[\s　]*(\d{1,3})\s*[（(]コミックス[)）]\s*$", re.I)   # ★N（コミックス）(2026-10-08 split_title B0c と対)
def split_vol(title):
    t = unicodedata.normalize("NFKC", str(title or "")).strip()
    # ★最終巻の印「(完)」を先に落とす(2026-10-13 宿屋の看板娘、公爵令嬢と入れかわる（2）(完) 型): 残すと VOLP が
    #   末尾の巻数を読めず、その巻だけ別の基底題になって「全巻回収不成立」で保留に落ちる。
    t = re.sub(r"[\s　]*[（(]完[)）]\s*$", "", t).strip()
    m = VOLP.search(t)
    if m:
        n = next((g for g in m.groups() if g), None)
        if n and not n.isdigit():
            from _preorder_title_lib import _kanji_int  # 漢数字(巻之五 等)
            v = _kanji_int(n)
        else:
            v = int(n) if n else None
        return norm(VOLP.sub("", t)), v
    # ★英字題+N+和文副題(MAMBA 2 特殊業務委託機関… 型 2026-10-22): split_title B'L と対。
    #   ここが読めないと1巻が by_base に載らず「全巻回収不成立」で保留に落ちる。
    from _preorder_title_lib import split_title as _st
    _r = _st(t)
    if _r.get("vol_suspect") and _r.get("subtitle") and re.search(r"[A-Za-z]$", _r.get("base") or ""):
        return norm(_r["base"]), _r["vol_suspect"]
    return norm(t), None

tm = json.load(open(f"{ROOT}/.cache/isbn-title-map.json", encoding="utf-8"))
import sqlite3, gzip
_DBV2 = sqlite3.connect(f"{ROOT}/.cache/db-v2.sqlite")   # ★回収先行巻の発売日引き当て(種2)
# ★書影の実URL源(構築禁止): covers seed → 楽天API
from _preorder_draft_lib import real_cover as _real_cover, norm_cover_ex as _norm_cover_ex, clean_caption as _clean_caption
from _preorder_draft_lib import real_cover_and_date as _real_cover_date
try:
    from _lookup import rakuten_live as _rk_live, _env as _rk_env
    _RKENV = _rk_env()
except Exception:
    _rk_live = _RKENV = None
_COVERS = {}
try:
    for _l in gzip.open(f"{ROOT}/data/seeds/covers.jsonl.gz", "rt", encoding="utf-8"):
        _r = json.loads(_l); _COVERS[_r.get("isbn13") or _r.get("isbn")] = _r.get("cover_url") or _r.get("url") or _r.get("cover")   # ★seedの列名は cover_url(2026-10-03 是正: 旧は url/cover を読み全件None=毎回live照会)
except Exception:
    pass
iidx = json.load(open(f"{ROOT}/.cache/isbn-page-index.json", encoding="utf-8"))
# 題base→ [(vol, isbn)] の逆引き(キャッシュ全巻回収)
by_base = {}
for ib, t in tm.items():
    if not ib.startswith("9784"):
        continue
    b, v = split_vol(t)
    if v is not None:
        by_base.setdefault(b, {}).setdefault(v, ib)

existing = set()
idx = json.load(open(f"{ROOT}/data/manga-list-index.json", encoding="utf-8"))
si = idx["f"].index("slug")
for r in idx["d"]:
    existing.add(r[si])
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
def _jp_registrant(isbn13):
    """ISBN の日本の出版者記号(9784+可変長)。_apply-subtitle-orphan-volume.py と同じ区切り。"""
    s = str(isbn13 or "")
    if not s.startswith("9784") or len(s) != 13:
        return s[:8]
    b = s[4:]
    ln = 2 if int(b[:2]) <= 19 else 3 if int(b[:3]) <= 699 else 4 if int(b[:4]) <= 8499 else 5 if int(b[:5]) <= 89999 else 6 if int(b[:6]) <= 949999 else 7
    return "9784" + b[:ln]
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

cls = json.load(open(f"{ROOT}/.cache/preorders/classified.json", encoding="utf-8"))
made, holds, pend = [], [], []
VOLSTRIP = re.compile(r"[\s　]*(?:[（(]\s*\d{1,3}\s*[)）]|第\s*\d{1,3}\s*巻|1)\s*$")  # ★裸数字は1のみ(N≥2を削ると「その6」の6等を破壊し誤1巻化=2026-07-06事故)
from _preorder_title_lib import split_title as _split_title, strip_kana_vol as _strip_kana_vol

def strip_vol_disp(t):
    """★分離器に委譲(2026-07-06 ユーザ裁定): タイトル/巻数/副題を正しく分解しclean題を返す"""
    r = _split_title(t)
    return r["clean"]

def _old_strip_vol_disp(t):
    t2 = VOLSTRIP.sub("", str(t or "").strip())
    return t2 if t2 else str(t or "").strip()

# ★2026-07-09 整形は _preorder_draft_lib に一本化(gen-previewと同じ規律=捏造回避)
from _preorder_draft_lib import strip_kana_known_vol as _strip_kana_known_vol
from _preorder_draft_lib import kana_is_title_copy as _kana_copy
from _preorder_draft_lib import clean_title as _clean_title, clean_kana as _clean_kana, make_slug as _make_slug, scope_out as _scope_out, looks_like_criticism as _criticism, looks_like_many_credits as _manycredits, author_is_anthology as _anthology, scope_out_rec as _scope_rec, scope_review as _scope_review
# ★既に他のドラフトの巻として入ったISBNは作らない(2026-10-03: gen-preview が同時発売の2巻以降を
#   1巻の新作頁へ取り込むようにした= 同じ巻から2つ目の頁を作らないためのガード)。
_DRAFTED_ISBN = set()
for _dd in (os.path.join(ROOT, ".cache", "preorders", "drafts"), os.path.join(ROOT, ".preview-data", "manga")):
    for _fp in glob.glob(os.path.join(_dd, "*.yml")):
        _DRAFTED_ISBN.update(re.findall(r"isbn13:\s*['\"]?(97[89]\d{10})", open(_fp, encoding="utf-8").read()))
# ★--isbn 指定時は requeue_hold(過去に見送って簿にだけ出している途中巻)からも拾う(2026-10-13: NDL新着で1巻が
#   見つかった 座頭市物語ノワール(2) を、保留から1件だけ出す道が無かった)。無指定の実行は従来どおり ex_mid だけ
#   = 過去の見送りを毎回ドラフト化して水増ししない(_preorder-increment.py の再投入の規則)。
_pool = cls["ex_mid"] + ([x for x in cls.get("requeue_hold", []) if x.get("_vol") is not None] if ONLY_ISBN is not None else [])
for r in [x for x in _pool if ONLY_ISBN is None or str(x.get("isbn")) in ONLY_ISBN]:
    if str(r.get("isbn")) in _DRAFTED_ISBN:
        holds.append((r.get("isbn"), r.get("title"), "既に他のドラフトの巻として生成済(同時発売の兄弟)")); continue
    if _scope_out(r.get("title")):
        holds.append((r.get("isbn"), r.get("title"), "scope外(非漫画)")); continue
    if _scope_review(r.get("title")):                             # ★大百科/大事典 等 = 言葉だけでは決めない(2026-12-25)
        holds.append((r.get("isbn"), r.get("title"), _scope_review(r.get("title")))); continue
    if _anthology(r):                                             # ★アンソロジー誌(2026-09-20 ねこぱんち型・偽陽性0)
        holds.append((r.get("isbn"), r.get("title"), "アンソロジー誌(楽天の著者欄が文字どおり『アンソロジー』)=掲載対象外")); continue
    if _criticism(r):                                             # ★評論/研究書疑い(2026-09-04 手塚SFの世界型)
        holds.append((r.get("isbn"), r.get("title"), "評論/研究書疑い(コミックレーベル無し+章立てcaption)→人裁定")); continue
    if _manycredits(r):                                           # ★書籍疑い(2026-09-19 ヤマト黎明篇=小説型)
        holds.append((r.get("isbn"), r.get("title"), "書籍疑い(コミックレーベル無し+著者5人以上=小説の挿絵陣/アンソロジー/翻訳コミック)→人裁定")); continue
    if _scope_rec(r):                                             # ★題以外に出るscope外(2026-10-03 GN/ムック/アニメコミック型)
        holds.append((r.get("isbn"), r.get("title"), _scope_rec(r))); continue
    _bt, _sub, _prov = _clean_title(r.get("title"))
    if _prov:
        holds.append((r.get("isbn"), r.get("title"), "(仮)題未確定")); continue
    title = _bt
    kana = _clean_kana(r.get("titleKana"), _sub, _bt)            # 楽天ヨミのみ・捏造(漢字/汚染)はNone=hold。base=長題32字誤hold回避
    if _kana_copy(r.get("titleKana"), r.get("title")):           # ★ヨミ欄=ラテン混じり題の写し(2026-12-08)=ヨミ無し扱い
        kana = None
    # ★巻番号が既知の時だけ末尾巻数読みを剥がす(2026-09-14 聖弁護士…バツ「イチ」型)。
    kana = _strip_kana_known_vol(kana, r.get("_vol"), None, _bt)
    ym = r.get("ym")
    auths = author_names(r.get("author"))
    akanas = _pair_kana(auths, r.get("authorKana"))   # ★1人ずつずれる型を防ぐ(2026-12-27)
    if kana is None:
        holds.append((r.get("isbn"), title, "楽天ヨミ無し/汚染=捏造回避hold")); continue
    if not (title and ym and auths):
        holds.append((r.get("isbn"), title, "必須欠け")); continue
    base = r.get("_base") or split_vol(r.get("title"))[0]
    vols_map = dict(by_base.get(base) or {})
    vols_map[r["_vol"]] = r["isbn"]  # 予約巻自身
    # 既に他頁で描画中のISBNが混ざる=別作品の可能性→その巻は除外
    vols_map = {v: ib for v, ib in vols_map.items() if ib not in iidx or ib == r["isbn"]}
    ns = sorted(vols_map)
    if not ns or ns[0] != 1 or len(ns) < 0.8 * ns[-1] or len(ns) < 2:
        holds.append((r.get("isbn"), title, f"全巻回収不成立 vols={ns[:6]}{'..' if len(ns)>6 else ''}")); continue
    # ★slugはclean済みkanaから作る(生titleKanaは末尾巻数読み「イチ」等が残る=channel-vampire-ichi型 2026-08-31)
    slug = MANUAL_SLUG.get(str(r.get("isbn"))) or _make_slug(base, kana)
    if not slug:
        holds.append((r.get("isbn"), title, "slug生成不可")); continue
    # ★手動slugの「-姓+年」suffix はローマ字題に持ち込まない(2026-10-22)
    romaji = re.sub(r"-[a-z]+(?:19|20)\d{2}$", "", slug).replace("-", " ")
    if slug in existing:
        # ★同名異作品の衝突=規則「-姓+発売年」(chuka-ichiban-manabe1993型)。裸の-西暦は禁止(shion-2026事故 2026-07-14)
        from _slug_kana_lib import kana2romaji as _k2r
        _sr = re.sub(r"[^a-z0-9]", "", _k2r(akanas[0].split()[0])) if akanas and akanas[0] else ""
        if not _sr:
            holds.append((r.get("isbn"), title, "slug衝突(著者ヨミ無し=姓suffix不可hold)")); continue
        slug = f"{slug}-{_sr}{ym[:4]}"
        if slug in existing:
            holds.append((r.get("isbn"), title, f"slug衝突 {slug}")); continue
    existing.add(slug)
    volumes = []
    for v in ns:
        ib = vols_map[v]
        db_rd = None
        if ib == r["isbn"]:                       # 予約巻自身=harvestから日付
            rd = ym + (f"-{r['day']:02d}" if r.get("day") else "")
        else:                                     # ★回収先行巻=種2から発売日を引く(捨てない・2026-07-09修正)
            _row = _DBV2.execute("SELECT release_date FROM volumes WHERE isbn13=? AND release_date IS NOT NULL", (ib,)).fetchone()
            db_rd = _row[0] if _row and _row[0] else None
            rd = None                             # ★柱は楽天(2027-01-01 裁定)= 下で楽天に聞き、無い時だけ種2(国会の奥付日)を使う
        # 書影=予約巻はharvest実URL、回収巻/harvest空は covers seed→楽天API 実URL(★構築禁止=推測不可)
        # ★日付が種2未収載の回収巻は、cover照会と同一の楽天応答からsalesDateも取る(捨てない 2026-07-11)
        cov = (r.get("cover") if ib == r["isbn"] and "noimage" not in str(r.get("cover") or "") else None)
        if not cov or rd is None:
            _c2, _d2 = _real_cover_date(ib, _COVERS, _rk_live, _RKENV, need_date=(rd is None))
            cov = cov or _c2
            if _d2 and _d2 >= "2030":             # 楽天の「未定」の仮の日付は使わない
                _d2 = None
            rd = rd or _d2 or db_rd
        # ★harvest の生coverは 200x200 で降ってくる= 300x300 へ引き上げる(2026-09-19。下げない裁定)
        volumes.append({"number": v, "asin": None, "isbn13": ib, "cover_url": _norm_cover_ex(cov), "release_date": rd})
    # ★同名の別作品の巻を回収していないか(2026-12-14 ネリヤカナヤ型: キリエ/KADOKAWA 2027 の2巻に、朱鱶マサムネ/メディアックス
    #   2008-09 の同名作の1・3巻が題の一致だけで回収され、別作品の混ざった頁が本番に出た)。題の完全一致は同名別作を区別できない。
    #   出版者記号の違いだけでは止めない(同じ社が記号を使い切って新記号に移るのは普通=ex_mid 785頁中84頁)。
    #   止めるのは ①記号の違う回収巻が予約巻より後の番号に居る(記号の移行ではあり得ない並び)
    #   ②記号の違う回収巻の最新年と予約巻の年が6年以上離れる ③巻順に発売年が2年以上さかのぼる、のどれか。
    _self_reg = _jp_registrant(r["isbn"])
    _yr = {x["number"]: int(str(x["release_date"])[:4]) for x in volumes if x.get("release_date") and str(x["release_date"])[:4].isdigit()}
    _foreign = sorted(x["number"] for x in volumes if x["isbn13"] != r["isbn"] and _jp_registrant(x["isbn13"]) != _self_reg)
    _why = None
    if _foreign and max(_foreign) > r["_vol"]:
        _why = f"記号の違う回収巻{_foreign[:6]}が予約巻{r['_vol']}より後"
    elif _foreign and any(v in _yr for v in _foreign) and int(ym[:4]) - max(_yr[v] for v in _foreign if v in _yr) >= 6:
        _why = f"記号の違う回収巻{_foreign[:6]}と予約巻の年が6年以上離れる"
    else:
        _ord = [_yr[v] for v in ns if v in _yr]
        if any(b <= a - 2 for a, b in zip(_ord, _ord[1:])):
            _why = f"巻順に発売年がさかのぼる {_ord[:8]}"
    if _why:
        existing.discard(slug)
        holds.append((r.get("isbn"), title, f"同名の別作品/別版を回収した疑い({_why})→人裁定")); continue
    authors = []
    for i2, name in enumerate(auths):
        a = {"name": name, "role": "writer_artist"}  # schema必須。共著の原作/作画分離はNDL照合時に是正
        if i2 < len(akanas) and akanas[i2]:
            a["kana"] = akanas[i2]
        authors.append(a)
    doc = {"slug": slug, "title": title,
           "title_kana": _fix_particles(title, kana.replace(" ", "").replace("　", "")),
           "title_romaji": romaji.replace("-", " "),
           "authors": authors, "publisher": (_pk if (_pk:=_pubkey(r.get("publisher"))) in _pubs else None), "publishers": ([_pk] if _pk in _pubs else []), "year_ended": None, "year_started": (min([int(str(_v["release_date"])[:4]) for _v in volumes if _v.get("release_date")] or [int(ym[:4])])), "status": "ongoing",  # ★巻1年=最古巻年(ひよこcomic型: 予約巻の年を拾う誤り是正 2026-07-21)
           "demographic": DEMO.get(r.get("subgenre")),  # ★不明はNone(旧"other"廃止2026-07-13。schemaはnullable化済み)
           "genres": [],   # ★2026-10-08: 旧はこのキーが上の行のコメントの中に入っていて出力されていなかった(schemaの既定[]で実害は無し)
           "editions": [{"type": "standard", "label": "通常版", "publisher": (_pubkey(r.get("publisher")) or r.get("publisher")),
                          "imprint": re.sub(r"　\d{1,3}$", "", r.get("seriesName") or ""), "volumes": volumes}],
           "_preorder_draft": {"class": "ex_mid", "added_at": TODAY, "source": "rakuten-preorder",
                               "rakuten_caption": _clean_caption(r.get("caption")),  # ★あらすじ捕捉(genre/catch/synopsis元 2026-07-09)。vol1あらすじはcover API時に上書き捕捉可
                               "note": f"取りこぼし作品(予約巻v{r['_vol']}発見→キャッシュ全巻回収{len(ns)}冊)。過去巻の日付/確証は本番化前にNDL等で要補完"}}
    yaml.dump(doc, open(f"{ROOT}/.preview-data/manga/{slug}.yml", "w", encoding="utf-8"),
              allow_unicode=True, sort_keys=False, width=200)
    # ★drafts台帳にも書く(2026-07-17 gen-previewと同修正): incrementの過去draft題網がdrafts*/を読むため
    os.makedirs(f"{ROOT}/.cache/preorders/drafts", exist_ok=True)
    yaml.dump(doc, open(f"{ROOT}/.cache/preorders/drafts/{slug}.yml", "w", encoding="utf-8"),
              allow_unicode=True, sort_keys=False, width=200)
    made.append(slug)
    pend.append(json.dumps({"isbn": r["isbn"], "slug": slug, "title": title, "title_kana": kana,
                            "authors": auths, "author_kanas": akanas, "added_at": TODAY,
                            "status": "pending"}, ensure_ascii=False))

with open(f"{ROOT}/data/seeds/rakuten-kana-pending.jsonl", "a", encoding="utf-8") as f:
    for ln in pend:
        f.write(ln + "\n")
with open(f"{ROOT}/docs/production-diagnostics/preorder-triage.tsv", "a", encoding="utf-8") as f:
    for isbn, title, why in holds:
        f.write(f"ex_mid_hold\t{isbn}\t\t{str(title)[:40]}\t\t\t\t{why}\n")  # ★8列に合わせる(2026-09-24: 理由が slug 列にずれていた)
# ★--isbn(保留分だけの再生成)では made 一覧を上書きせず足す(2026-10-13: 上書きすると最初の生成分が一覧から消え、
#   rename/昇格の道具が当日分を見失う)。
_made_path = f"{ROOT}/.cache/preorders/preview-made-exmid.json"
if ONLY_ISBN is not None and os.path.exists(_made_path):
    _prev_made = json.load(open(_made_path))
    made = _prev_made + [s for s in made if s not in _prev_made]
json.dump(made, open(_made_path, "w"))
print(f"ex_mid: 生成{len(made)} / 保留{len(holds)}(キャッシュで全巻揃わず等)")
