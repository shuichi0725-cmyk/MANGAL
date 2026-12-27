"""取りこぼし頁化 = 種2に在るのに頁が無い作品の**源頁(data/manga/*.yml)**を生成する。

promote は元頁駆動([[orphan_series_promote_is_srcpage_driven]])なので、源頁さえ作れば
巻/著者/出版社/書影は promote が種2+seedから組み立てる。 源頁に要るのは
  slug / title / _skey(series_key) / title_kana (+ segmented)
だけ(★db側の title_kana が NULL なので kana は必ず源頁に入れる)。

★順番固定([[new_manga_registration_order]]):
  1. **ISBN照合** = そのISBNが既に本番に在れば作らない(別頁の巻として収録済みの型を防ぐ。
     2026-07-25 ソーサリアン6巻を新規頁にしかけた実害)。
  2. **ヨミの確定** = NDL(dcndl:transcription = ★分かち書き)を優先、無ければ楽天titleKana。
     ★どちらも無ければ**作らない**(登録保留)。 捏造しない。
  3. **slug** = 確定ヨミから `_kana_romaji.kana2romaji`(単一ソース)で1度だけ生成。
     既存slug(本番+今回分)と衝突したら `-姓+年` でなく安全側に `-年` suffix、それでも衝突なら保留。
  4. 生成後は promote --only → preview で確認 → GO後に本番。

usage:
  python scripts/_torikoboshi-genpages.py --list                 # 対象と可否だけ出す
  python scripts/_torikoboshi-genpages.py --run [--limit N]      # 源頁を書く(NDL照会あり)
  対象の既定 = **最新の merge-manifest**(mtime)の新規series(=今月の新刊)。 --manifest <path> で指定可、
  --keys-file で任意のseries_keyリストも可。(旧=1.2.18固定で翌月以降は前月分を掴む罠 → 2026-09-02 是正)
"""
import argparse
import collections
import importlib.util
import json
import os
import re
import sqlite3
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from _kana_romaji import kana2romaji  # noqa: E402
from _kana_rules import pair_author_kana as _pair_kana  # noqa: E402
# ★slug決定は **_slug-gen-v2.decide()** が正本(CLAUDE.mdの7分岐: latin題/カタカナ外来語の
#   音写フィルタ/数字4分岐/ヘボン)。 2026-07-25: ここで自前のkana→ヘボン1本に済ませて
#   BEM→bemu / ヴァージン・キラー→vaajin-kiraa という誤slugを作りかけた(ユーザ指摘)。
#   ★slugはrename困難なので**既存の判定器を必ず通す**。

DB = ROOT / ".cache" / "db-v2.sqlite"
# ★源頁の置き場 = data/seeds/source-pages(★git追跡=恒久)。 data/manga は .gitignore なので
#   そこに書くと git clean/別PCで消える(2026-07-25)。 promote は両方をスキャンする。
SRC = ROOT / "data" / "seeds" / "source-pages"
SRC_LEGACY = ROOT / "data" / "manga"
MANIFEST_DIR = ROOT / ".cache" / "madb-distill"


def _latest_manifest():
    """既定 = 最新 mtime の merge-manifest(2026-09-02。旧=1.2.18固定)。"""
    c = sorted(MANIFEST_DIR.glob("merge-manifest-*.json"), key=lambda p: p.stat().st_mtime)
    return c[-1] if c else None
LIVE_ISBN = ROOT / ".cache" / "isbn-page-index.json"
HARVEST = ROOT / ".cache" / "torikoboshi" / "harvest.jsonl"
IDX = ROOT / "data" / "manga-list-index.json"
SLUG_OVR = ROOT / "data" / "seeds" / "source-slug-overrides.yml"
KANA_OK = re.compile(r"^[ァ-ヶーｦ-ﾟ\s　・]+$")
# ★NDL/楽天のヨミは **副題込み**で返ることが多い。 種2の題は主題だけなので、
#   主題部分(副題区切りより前)を取り出さないと「ヨミ無し」と誤判定する
#   (2026-07-26: 45件が全部これだった。「ツイホウ コウシャク … : コンヤクシャ ヲ …」)。
SUB_SEP = re.compile(r"\s*[:：]\s*|\s*[〜~]\s*|\s*[（(]")


def _main_kana(tk: str) -> str:
    """ヨミから**主題部分**だけ取り出す(副題・巻数・注記を落とす)。"""
    head = SUB_SEP.split(str(tk or ""), 1)[0].strip()
    head = re.sub(r"[\s　]+\d+$", "", head)          # 末尾の巻数
    return head


def _norm_t(s):
    import unicodedata
    s = unicodedata.normalize("NFKC", str(s or ""))
    s = re.sub(r"[（(].*?[)）]|[【\[].*?[\]】]", "", s)          # 巻表記・注記
    s = re.sub(r"[\s　・!！?？:：〜~\-＆&。、．.,'’\"]", "", s)
    return re.sub(r"\d+$", "", s).lower()


def _same_title(rakuten_title, s2_title):
    """楽天商品題と種2題が同一作品の題か(巻番号・記号差は無視)。 副題付きは不一致扱い。"""
    a, b = _norm_t(rakuten_title), _norm_t(s2_title)
    return bool(a) and bool(b) and a == b


def _rakuten_kana(it, s2_title):
    """楽天titleKanaから題ヨミを取る。 ★末尾の巻数トークンを落とす
    (「ニジュウヨジカン…カシマス　イチ」= 商品題『…。 1』の巻数がヨミにも入る 2026-07-25)。"""
    tk = (it.get("titleKana") or "").strip()
    if not tk:
        return None
    if re.search(r"[\s　]\d+$", str(it.get("title") or "")):
        tk = re.sub(r"[\s　]+[^\s　]+$", "", tk)      # 商品題が巻数で終わる → ヨミの末尾トークンも巻数
    return tk.strip()


def _authors_from(it, ndl_creators, ndl_ck):
    """種2に著者が無い時の補完。 楽天(著者/著者ヨミ)優先、無ければNDL典拠。
    ★役割は種2の既定と同じ writer_artist のみ(原作/作画の別は分からないので**推測しない**)。"""
    out = []
    names = [x.strip() for x in re.split(r"[/／]", str(it.get("author") or "")) if x.strip()]
    kanas = _pair_kana(names, re.split(r"[/／]", str(it.get("authorKana") or "")))   # ★よみが1人ずつずれる型を防ぐ(2026-12-27)
    for nm, ka in zip(names, kanas):
        out.append({"name": re.sub(r"[\s　]+", "", nm), "kana": re.sub(r"[\s　]+", "", ka)})
    if not out and ndl_creators:
        for i, c in enumerate(ndl_creators):
            parts = _ndl_name_parts(c)
            nm2 = re.sub(r"[\s　]+", "", "".join(parts[:2]))
            ka = ""
            if i < len(ndl_ck or []):
                ka = re.sub(r"[\s　、]+", "", "".join(_ndl_name_parts(ndl_ck[i])))
            out.append({"name": nm2, "kana": ka})
    return [a for a in out if a["name"]]


# NDL典拠の名前は「姓, 名」か「名前, 生年-」(例「ゆにこ, 1973-」)。 カンマの2つ目が生年の人もいるので、
#   年の部分を落としてから姓+名をつなぐ(2026-10-19 月次1.2.21 実踏: 「ゆにこ1973-」「なーゆ2003-」が著者名になった)
_NDL_YEAR = re.compile(r"(\d{3,4}\??-?(\d{3,4}\??)?|生没年不詳|生年不詳)")


def _ndl_name_parts(c):
    return [p for p in (x.strip() for x in str(c).split(",")) if p and not _NDL_YEAR.fullmatch(p)]


def _surname_romaji(rk, vv, ndl_ck=None):
    """従版suffix用の**姓ローマ字**([[slug_collision_year_rule]] -姓+発売年)。
    ①NDL典拠の著者ヨミ「サイトウ, ジュンイチロウ」= 姓と名がカンマで分かれる(最優先)
    ②楽天authorKana が空白で姓名に分かれている場合の先頭トークン
    どちらも取れなければ None = **推測せず保留**。"""
    for ck in (ndl_ck or []):
        if "," in ck or "、" in ck:
            sur = re.split(r"[,、]", ck)[0].strip()
            r = re.sub(r"[^a-z0-9]", "", kana2romaji(sur))
            if len(r) >= 2:
                return r
    for ib, _, _ in vv:
        ak = ((rk.get(ib) or {}).get("authorKana") or "").strip()
        if not ak:
            continue
        first = re.split(r"[/／,、]", ak)[0].strip()
        parts = re.split(r"[\s　]+", first)
        if len(parts) < 2:
            continue          # ★姓名が分かれていない読み = 姓を推測しない(保留にする)
        r = re.sub(r"[^a-z0-9]", "", kana2romaji(parts[0]))
        if len(r) >= 2:
            return r
    return None


def _slug_decider():
    """_slug-gen-v2.decide(title, seg, kana, a_rom, a_eng) → (slug, source, conf, ratio)。"""
    argv = sys.argv
    sys.argv = ["x"]
    try:
        spec = importlib.util.spec_from_file_location("sg2", ROOT / "scripts" / "_slug-gen-v2.py")
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        return m
    finally:
        sys.argv = argv


def _lookup():
    spec = importlib.util.spec_from_file_location("lookup", ROOT / "scripts" / "_lookup.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--keys-file", default=None)
    # ★2026-11-23: 保留を「調べて裁定した」keyだけ vol1不在/近似題 ゲートを通す(--keys-file 必須)。
    #   欠け巻は先に種4へ入れておくこと(頁化は種2の巻で判定するので、ここで通すだけでは巻は増えない)。
    #   ISBN既在・同じ_skeyの源頁 の重複防止ゲートは通さない(そのまま効く)。
    ap.add_argument("--approved", action="store_true", help="--keys-file の key は裁定済み=vol1不在/近似題ゲートを通す")
    ap.add_argument("--manifest", default=None, help="merge-manifest json(既定=最新mtime)")
    a = ap.parse_args()

    con = sqlite3.connect(DB)
    con.text_factory = lambda b: b.decode("utf-8", "replace")
    if a.keys_file:
        want = {l.strip() for l in open(a.keys_file, encoding="utf-8") if l.strip()}
        sids = [r[0] for r in con.execute("SELECT id, series_key FROM series") if r[1] in want]
    else:
        _mp = Path(a.manifest) if a.manifest else _latest_manifest()
        if not _mp or not _mp.exists():
            print("✗ merge-manifest が無い(--manifest か --keys-file を指定)"); sys.exit(2)
        _mj = json.loads(_mp.read_text(encoding="utf-8"))
        print(f"manifest: {_mp.name} (tag={_mj.get('tag')} at={_mj.get('at')}) "
              f"new_series_ids={len(_mj.get('new_series_ids') or [])}  ★取込先tagと一致するか確認")
        sids = _mj["new_series_ids"]
    sids = set(sids)

    meta = {i: (k, t) for i, k, t in con.execute("SELECT id, series_key, title FROM series") if i in sids}
    vols = collections.defaultdict(list)
    for sid, ib, num, rd in con.execute(
        "SELECT e.series_id, v.isbn13, v.number, v.release_date FROM volumes v "
            "JOIN editions e ON e.id=v.edition_id WHERE v.isbn13 IS NOT NULL AND v.isbn13!=''"):
        if sid in sids:
            vols[sid].append((ib, num, rd or ""))

    db_authors = collections.defaultdict(list)
    for sid_, nm in con.execute(
            "SELECT sa.series_id, m.name FROM series_authors sa JOIN mangaka m ON m.id=sa.mangaka_id"):
        if sid_ in sids:
            db_authors[sid_].append(nm)

    # ★索引が頁より古ければ作り直す(2026-12-19: 今日作った頁の ISBN が載っていない古い索引を読み、
    #   頁化済みの作品を「未掲載=頁化候補/保留」と出し直していた。 _audit-vol0-hidden-first と同じ型)
    _mv2 = ROOT / "data" / "manga.v2"
    _newest = max((e.stat().st_mtime for e in os.scandir(_mv2) if e.name.endswith(".yml")), default=0)
    if not LIVE_ISBN.exists() or LIVE_ISBN.stat().st_mtime < _newest:
        print("ISBN索引が頁より古い/無い → 作り直す(_exists.py --build)", flush=True)
        _sp = importlib.util.spec_from_file_location("_exists_mod", ROOT / "scripts" / "_exists.py")
        _em = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(_em)
        _em.build()
    live = json.loads(LIVE_ISBN.read_text(encoding="utf-8")) if LIVE_ISBN.exists() else {}
    rk = {}
    if HARVEST.exists():
        for ln in HARVEST.open(encoding="utf-8"):
            d = json.loads(ln)
            if d.get("item"):
                rk[d["isbn"]] = d["item"]

    idx = json.loads(IDX.read_text(encoding="utf-8"))
    _si, _yi = idx["f"].index("slug"), idx["f"].index("year_started")
    used = {r[_si] for r in idx["d"]}
    prod_year = {r[_si]: r[_yi] for r in idx["d"] if r[_yi]}
    # ★同著者ゲート用(2026-07-28 HxH事故): 本番slug→著者文字列(空白除去)。衝突時の同著者検査に使う
    _ai = idx["f"].index("authors")
    prod_authors = {r[_si]: re.sub(r"[\s　]", "", str(r[_ai] or "")) for r in idx["d"]}
    # ★自己衝突を避ける: 前回このスクリプトが作った源頁(=今回の対象と同じ _skey)は
    #   「既存slug」に数えない(再実行で自分の出力と衝突扱いになり保留が増える 2026-07-25)。
    _mine = set()
    for _p in SRC.glob("*.yml"):
        _m = re.search(r"^_skey: (.+)$", _p.read_text(encoding="utf-8"), re.M)
        if _m and _m.group(1).strip() in {v[0] for v in meta.values()}:
            _mine.add(_p.stem)
    used |= {p.stem for p in SRC.glob("*.yml")} | {p.stem for p in SRC_LEGACY.glob("*.yml")}
    # ★自分が前回作った頁は本番索引にも載っているので、**最後にまとめて除外**する
    #   (索引側から拾うと再実行のたびに自己衝突して保留が増える 2026-07-26)
    used -= _mine

    # ★既存の源頁が同じ series_key を持つなら **作らない**(重複頁の防止)。
    #   2026-07-26 実害: ISBN照合だけでは、既存源頁があっても種2側にISBNが無い/
    #   本番索引が古い場合に素通りし、同一作品の頁を2つ作ってしまった(48件)。
    #   例) デビルマンG = devilman-g(既存) と devilman-gurimowaaru(新) の二重頁。
    # ★SRC(source-pages自身)も必ず含める(2026-07-28 ハンター×ハンター事故の穴1):
    #   旧実装はSRC自身を見ておらず、やり直しでslug決定方式が変わると同じ_skeyの頁が
    #   新slugでもう1枚生成され、旧slug版が残骸として本番二重頁化した(145組)。
    #   同じ_skeyの源頁が既に在る=頁化済み。意図的な再生成は旧ファイルを消してから。
    existing_skey = set()
    for _d in (SRC, SRC_LEGACY, ROOT / "data" / "seeds" / "preorder-pages"):
        if not _d.is_dir():
            continue
        for _f in _d.glob("*.yml"):
            _m = re.search(r"^_skey: (.+)$", _f.read_text(encoding="utf-8", errors="replace"), re.M)
            if _m:
                existing_skey.add(_m.group(1).strip())

    # ★近似題ゲート用: 本番全題の正規化集合(2026-07-27 solo-truncated17件監査で新設。
    #   「ちちょっとだけかえってきた…」(MADB誤題typo) / 「サクラ大戦 第二部」vs「第2部」の
    #   分裂頁化を防ぐ。既存題の包含 or 漢数字/算用の揺れ一致 = 分裂疑いで保留)。
    # ★数字表記揺れ(ローマ数字Ⅱ/カナ数詞ツー/漢数字)も吸収する共有正規化
    #   (ロザリオとバンパイアseasonⅡ vs season2 分裂の恒久対策 2026-07-27)
    from _title_numnorm import numnorm as _sim_norm
    _ti = idx["f"].index("title")
    prod_titles = {}
    for r in idx["d"]:
        _n = _sim_norm(r[_ti])
        if _n:
            prod_titles.setdefault(_n, r[_si])

    todo, skip = [], collections.Counter()
    hold_gate = []
    # ★掲載対象外の台帳(non-manga-drop.yml)に載った series_key は頁の元を作らない(2026-12-19 実踏:
    #   劇場版アニメコミック/複数作家アンソロジーとして外した2件の源頁を、次の --run がまた作っていた)
    try:
        import yaml as _y0
        _nm = _y0.safe_load((ROOT / "data" / "seeds" / "non-manga-drop.yml").read_text(encoding="utf-8")) or {}
        _drop_keys = {str(e.get("series_key")) for e in (_nm.get("non_manga") or []) if isinstance(e, dict)}
    except Exception:
        _drop_keys = set()
    for sid, vv in sorted(vols.items()):
        if meta[sid][0] in _drop_keys:
            skip["掲載対象外(non-manga-drop)"] += 1
            continue
        if any(ib in live for ib, _, _ in vv):
            skip["既に本番に在る(ISBN一致)"] += 1
            continue
        if meta[sid][0] in existing_skey:
            skip["★既存源頁が同じseries_keyを持つ(重複防止)"] += 1
            continue
        # ★vol1不在ゲート(2026-07-27 solo-truncated17件監査で新設): 番号付き巻の最小が2以上の
        #   clusterは「途中巻だけの断片」= 大半が彼岸島型(残巻が別clusterに眠りdedup負け)か
        #   分裂cluster。頁化すると「5巻だけの頁」(Dr.Slump愛蔵5巻/サクラ大戦二部5巻/QP外伝4巻)
        #   ができる。★頁化せず保留リストに落とし、種2横断(_ledger/_exists --isbn)で裁定してから。
        _nums = [n for _, n, _ in vv if isinstance(n, int) and n > 0]
        _ok = bool(a.approved and a.keys_file)
        if _nums and min(_nums) > 1 and not _ok:
            skip["★vol1不在=途中巻断片(彼岸島型/分裂疑い→保留)"] += 1
            hold_gate.append((meta[sid][0], meta[sid][1], f"vol1不在(巻{sorted(set(_nums))})=彼岸島型/分裂疑い"))
            continue
        # ★近似題ゲート: 正規化題が既存頁題と包含関係(typo/表記揺れの分裂疑い)なら保留。
        #   完全一致は同名別作の可能性もあるが、新規頁化は人の裁定を先に(偽keep>偽drop)。
        _tn = _sim_norm(meta[sid][1])
        _hit = prod_titles.get(_tn)
        if not _hit and len(_tn) >= 4:
            for _pt, _ps in prod_titles.items():
                if len(_pt) >= 4 and abs(len(_pt) - len(_tn)) <= 2 and (_tn in _pt or _pt in _tn):
                    _hit = _ps
                    break
        if _hit and not _ok:
            skip["★近似題=既存頁と分裂疑い(→保留)"] += 1
            hold_gate.append((meta[sid][0], meta[sid][1], f"近似題: 既存頁 {_hit} と包含一致=分裂/誤題疑い"))
            continue
        todo.append((sid, vv))
    if hold_gate:
        print(f"\n★ゲート保留 {len(hold_gate)}件(頁化せず。種2横断で裁定してから):")
        for k, t, why in hold_gate:
            print(f"  - {t} | {why} | {k}")
    print(f"対象 {len(meta)} series / ISBN持ち {len(vols)} / 生成候補 {len(todo)}  (skip: {dict(skip)})")
    if a.limit:
        todo = todo[:a.limit]
    if a.list and not a.run:
        for sid, vv in todo[:20]:
            print(f"   {meta[sid][1][:34]:36s} {len(vv)}巻 {sorted(v[2] for v in vv)[0][:7]}")
        return

    L = _lookup()
    SG = _slug_decider()
    # ★slug判定フロー #1 = 手動override が最優先(数字題の4分岐など機械が確定できない題)
    import yaml as _yaml
    ovr = _yaml.safe_load(SLUG_OVR.read_text(encoding="utf-8")) if SLUG_OVR.exists() else {}
    ovr = {k: (v.get("slug") if isinstance(v, dict) else v) for k, v in (ovr or {}).items()}
    made, hold = [], []
    for n, (sid, vv) in enumerate(todo, 1):
        key, title = meta[sid]
        vv.sort(key=lambda x: (x[2] or "", x[1] or 0))
        kana = seg = None
        ndl_ck = []
        ndl_creators = []
        ndl_failed = False
        # ★ヨミ: NDL(分かち書き) → 楽天(連結) の順
        for ib, _, _ in vv[:2]:
            try:
                recs = L.ndl_live_retry(f'isbn="{ib}"', maximum=3, raise_on_error=True)
            except Exception:
                # ★NDLの失敗(時間切れ等・再試行後も)は「書誌なし」と区別する(2026-12-19): ヨミ不明の保留にすると
                #   本当に読みが無い作品と見分けがつかず、次の実行で拾い直す対象からも漏れる
                ndl_failed = True
                recs = []
            for r in recs:
                if r.get("creators_kana"):
                    ndl_ck = r["creators_kana"]
                if r.get("creators"):
                    ndl_creators = r["creators"]
                tk = _main_kana(r.get("title_kana"))
                if tk and KANA_OK.match(tk):
                    seg, kana = tk, tk.replace(" ", "").replace("　", "")
                    break
            if kana:
                break
        rk_item = None
        if not kana:
            # ★楽天titleKanaは**商品題(副題込み)のヨミ**なので、種2の題と一致する時だけ使う。
            #   (バクギャル → 楽天ヨミ「バクギャルレイワギャルガバクマツヲアゲル」= 副題混入。
            #    題と食い違うヨミを title_kana に入れるのは誤データ = 入れない)
            for ib, _, _ in vv:
                it = rk.get(ib) or {}
                tk = _main_kana(it.get("titleKana"))
                if not (tk and KANA_OK.match(tk)):
                    continue
                if _same_title(SUB_SEP.split(str(it.get("title") or ""), 1)[0], title):
                    tk2 = _rakuten_kana(it, title)
                    if tk2:
                        kana = tk2.replace(" ", "").replace("　", "")
                        rk_item = it
                    break
        if not kana:
            hold.append((key, title, "NDL照会失敗(時間切れ等)=次回 --run で取り直す" if ndl_failed
                         else "ヨミ不明(NDL/楽天とも無し)"))
            continue
        if key in ovr:
            base, src_kind, conf, _ratio = ovr[key], "manual-override", "high", ""
        else:
            base, src_kind, conf, _ratio = SG.decide(title, seg or "", kana, "", "")
        base = re.sub(r"[^a-z0-9-]", "", (base or "").lower()).strip("-")
        if len(base) < 2:
            hold.append((key, title, f"slug生成不可({src_kind})"))
            continue
        if conf != "high":
            # ★確度が high でないものは自動確定しない(= _slug-gen-v2 の設計「人がレビュー→GO」)。
            #   数字題の4分岐は未実装なので必ずここに落ちる。
            hold.append((key, title, f"slug要レビュー({src_kind}/{conf}: {base})"))
            continue
        slug = base
        if slug in used:
            # ★同著者ゲート(2026-07-28 ハンター×ハンター事故の穴2): slug衝突した既存頁が
            #   **同著者**なら同一作品の別クラスタ疑い(MADB別ID再登録型。真の同名別作品は
            #   著者が違うのが通例=中華一番型)。-姓+年 を付けて登録せず**保留=人の裁定**。
            #   著者が確認できない時も保留(検査せず登録しない)。
            _new_au = {re.sub(r"[\s　]", "", str(x)) for x in (db_authors.get(sid) or []) if x}
            if not _new_au:
                _it0 = rk_item or next((rk.get(ib) for ib, _, _ in vv if rk.get(ib)), None) or {}
                _new_au = {re.sub(r"[\s　]", "", au["name"]) for au in _authors_from(_it0, ndl_creators, ndl_ck)}
            _base_au = prod_authors.get(base, "")
            if not _new_au or not _base_au:
                hold.append((key, title, f"slug衝突(既存 {base}) 著者未確認=検査不能 → 登録せず保留"))
                continue
            if any(x and x in _base_au for x in _new_au):
                hold.append((key, title, f"slug衝突×同著者(既存 {base}) = 同一作品の別クラスタ疑い(HxH型) → 裁定待ち"))
                continue
            # ★衝突解決(2026-07-25 ユーザ裁定「基本は一番古いものを主版」):
            #   既存が古い → 既存が無印のまま / 新規に **-姓+発売年** を付ける。
            #   新規の方が古い場合は既存のrenameが要る=高コスト → 保留にして報告。
            #   ★裸の西暦suffixは禁止([[slug_collision_year_rule]])。
            yr = (sorted(v[2] for v in vv if v[2]) or [""])[0][:4]
            ex_year = prod_year.get(base)
            if ex_year and yr and int(yr) < int(ex_year):
                hold.append((key, title, f"slug衝突: 新規({yr})の方が既存({ex_year})より古い → 主版入替の裁定要"))
                continue
            sur = _surname_romaji(rk, vv, ndl_ck)
            if not (sur and yr):
                hold.append((key, title, f"slug衝突(既存 {base}) だが姓/年が確定できず保留"))
                continue
            slug = f"{base}-{sur}{yr}"
            if slug in used:
                hold.append((key, title, f"slug衝突(再: {slug})"))
                continue
        used.add(slug)
        if a.run:
            # ★2026-11-23 「#ギャルとギャルの百合」が YAML のコメント扱いで title=None → promote が落ちた。
            #   文字列は JSON 形式(=YAML の二重引用符)で書き、書いた後に読み戻して一致を確かめる。
            _q = lambda v: json.dumps(str(v), ensure_ascii=False)
            body = [f"slug: {slug}", f"title: {_q(title)}", f"_skey: {_q(key)}",
                    f"title_kana: {_q(kana)}"]
            if not db_authors.get(sid):
                it0 = rk_item or next((rk.get(ib) for ib, _, _ in vv if rk.get(ib)), None) or {}
                aus = _authors_from(it0, ndl_creators, ndl_ck)
                if aus:
                    body.append("authors:")
                    for au in aus:
                        body.append(f"- name: {_q(au['name'])}")
                        body.append("  role: writer_artist")
                        if au.get("kana"):
                            body.append(f"  kana: {au['kana']}")
            if seg:
                body.append(f"title_kana_segmented: {seg}")
            body.append(f"_note_origin: torikoboshi 2026-07-25 (種2新規series・ヨミ={'NDL' if seg else '楽天'})")
            SRC.mkdir(parents=True, exist_ok=True)
            (SRC / f"{slug}.yml").write_text("\n".join(body) + "\n", encoding="utf-8")
            import yaml as _yv
            _rd = _yv.safe_load((SRC / f"{slug}.yml").read_text(encoding="utf-8")) or {}
            if str(_rd.get("title")) != str(title) or str(_rd.get("_skey")) != str(key):
                raise SystemExit(f"✗ 源頁の読み戻し不一致(YAML記法の罠): {slug} title={_rd.get('title')!r}")
        made.append((slug, title, kana, "NDL" if seg else "楽天"))
        if n % 25 == 0:
            print(f"  ...{n}/{len(todo)} 生成{len(made)} 保留{len(hold)}", flush=True)

    print(f"\n★源頁 生成 {len(made)} / 保留 {len(hold)}")
    for s, t, k, src in made[:15]:
        print(f"   {s[:40]:42s} 「{t[:20]:22s}」 {k[:16]:18s} ({src})")
    if hold:
        print("\n保留(作らない):")
        for k, t, w in hold[:15]:
            print(f"   {t[:26]:28s} {w}")
    (ROOT / ".cache" / "torikoboshi" / "genpages-last.json").write_text(
        json.dumps({"made": [m[0] for m in made],
                    "hold": [{"key": h[0], "title": h[1], "why": h[2]} for h in hold]},
                   ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ .cache/torikoboshi/genpages-last.json (promote --only 用の slug 一覧)")


if __name__ == "__main__":
    main()
