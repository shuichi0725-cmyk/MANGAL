#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""版の割り当て表を作る(2026-12-28)。元の記録に在る本を1冊ずつ「どの版の本か」に分け、出さない本には理由を書く。

■ なぜ要るか(根本の原因)
  頁を作る道具(_promote-bulk-v2.py の get_editions_with_volumes)は、同じ種類(通常版どうし・文庫版どうし)の版を1つのタブに畳み、
  巻の番号1つにつき1冊だけを「頁の中で一番冊数の多い会社の本」から選ぶ。負けた本は記録も残さず捨てられる。
  そのため、元の版より後の出し直しの方が記録が多いと、元の版が丸ごと消えて「2000年 小学館」の漫画が「2007年 講談社」になる。
  番号(ISBN)の無い古い本(1980年ごろまで)は必ず負ける。2つの版の本が1つのタブに混ざることもある。
■ 決まり
  1. 同じ種類の本を「会社 + レーベル + 発売の流れ」で版に分ける(split → join)。途中で会社やレーベルの名前が変わっただけなら1つの版。
  2. 一番古い、1巻からそろう版を通常版にする。元の版が途中で止まり、別の会社が続きを出した時は「元の版 + 続きの巻」を通常版にし、
     出し直した前半は別のタブにする(1冊が2つのタブに出ない)。
  3. ほかの、そろっている版は「レーベル(年)」の別のタブにする。
  4. 出さない本には理由を書く: 廉価版 / 雑誌・別冊・英訳など / 特装版 / 描いた人がちがう / 題がちがう / 副題がちがう / 巻がそろわない ほか。
  5. 手で版を決めた頁(edition-canonical / edition-overrides / series-merge の separate・renumber)は触らない。
■ 使い方
  python scripts/_edition_runs.py scan      # 頁ごとに元の記録の本を集める(約2分・元の記録か頁の源が変わった時だけ)
  python scripts/_edition_runs.py scan --stems <頁の一覧>   # 頁をまとめた時など、書いた頁だけ集め直す(約20秒)
  python scripts/_edition_runs.py plan      # 表の案と間違いの一覧を .cache/edition-runs/ と docs/production-diagnostics/ に出す(約1分)
  python scripts/_edition_runs.py try       # 表の案で変わる頁を .cache/edition-runs/out1 に作る(本番には書かない)
  python scripts/_edition_runs.py check     # 試しに作った頁を今の頁と比べ、変になった頁(今出ている本が消える・同じ本が2か所 など)を表から外す
  python scripts/_edition_runs.py refresh   # 上の4つを続けて行う(約8分・月次で元の記録が変わった後)。--write を付けると表も書く
  python scripts/_edition_runs.py plan --write   # data/seeds/edition-runs.tsv に書く(★頁の作り方が変わる = ユーザの Go の後だけ)
  頁を作る道具は data/seeds/edition-runs.tsv が在る時だけこの表を使う(環境変数 MANGAL_EDITION_RUNS で別の表を試せる)。
  元の記録に無い本(1冊ずつ足すと決めた物)は data/seeds/outside-books.tsv に書く(scripts/_outside_books.py)。表では「R + ISBN」の番号で出る。
"""
import argparse
import collections
import importlib.util
import json
import os
import pickle
import re
import sqlite3
import sys
import time
import unicodedata
from concurrent.futures import ProcessPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import _book_facts as BF  # noqa: E402
import _outside_books as OB  # noqa: E402

W = os.path.join(ROOT, ".cache", "edition-runs")
SEED = os.path.join(ROOT, "data", "seeds", "edition-runs.tsv")
nz = BF.nz


def _fast_yaml():
    import yaml
    if hasattr(yaml, "CSafeLoader"):                       # 種の表の読み込みを速く(値は yaml.safe_load と同じ)
        yaml.safe_load = lambda f: yaml.load(f, Loader=yaml.CSafeLoader)


def _load(name, path):
    _fast_yaml()
    a, sys.argv = sys.argv, [path]
    try:
        s = importlib.util.spec_from_file_location(name, path)
        m = importlib.util.module_from_spec(s)
        s.loader.exec_module(m)
    finally:
        sys.argv = a
    return m


def builder():
    return _load("_pm", os.path.join(ROOT, "scripts", "_promote-bulk-v2.py"))


# ================================================================ 1. 頁ごとに元の記録の本を集める
_M = None


def _init():
    global _M
    _M = builder()


def _scan(files):
    m = _M
    con = sqlite3.connect(m.DB)
    con.row_factory = None
    out, err = {}, []
    for f in files:
        try:
            src = m._yload(open(f, encoding="utf-8"))
            st = os.path.basename(f)[:-4]
            slug = str(src.get("slug") or "")
            if not slug:
                continue
            s = m.find_series(con, slug, src["title"], src.get("wikidata_qid"), m._skey_override(slug, src.get("_skey")))
            if not s:
                continue
            ms = dict(s)
            if not ms.get("title_kana") and src.get("title_kana"):
                ms["title_kana"] = src["title_kana"]
            ids = m.find_related_series_ids(con, ms)
            hand = bool((set(m.get_renumber_sids(con)) | set(m.get_separate_edition_sids(con))) & set(ids))
            out[st] = (s["id"], ids, hand, _rows(con, m, ids))
        except Exception as e:  # noqa: BLE001
            err.append((os.path.basename(f), repr(e)[:150]))
    return out, err


def _rows(con, m, ids):
    L = []
    ph = ",".join("?" * len(ids))
    for eid, sid, ty, lab, imp in con.execute(f"select id,series_id,type,label,imprint from editions where series_id in ({ph})", list(ids)).fetchall():
        ok = m.edition_passes_filter({"type": ty, "label": lab, "imprint": imp, "id": eid, "series_id": sid})
        for vid, n, vl, i, d, mb in con.execute("select id,number,volume_label,isbn13,release_date,madb_book_id from volumes where edition_id=?", (eid,)).fetchall():
            ni = m._norm_isbn(i) if i else ""
            dt = m.get_release_date_override().get(ni) or d or m.get_release_date_supplement().get(ni)
            L.append((eid, sid, ty, imp, ok, m._sanitize_volnum(n, d, vl), n, vl, ni, dt, mb or f"v{vid}"))
    return L


_GONE = None


def merged():
    """ほかの頁にまとめた頁(page-dedup.yml の drop)。まとめた後、作り直すまでは古い頁のファイルが残っているので、
    数えると「別の頁に出ている本」としてまとめた先の頁から外れてしまう(2026-12-28)"""
    global _GONE
    if _GONE is None:
        import yaml
        with open(os.path.join(ROOT, "data", "seeds", "page-dedup.yml"), encoding="utf-8") as f:
            _GONE = {str(e["drop"]) for e in yaml.load(f, Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))["dedup"] if e.get("drop")}
        _GONE -= {f[:-4] for f in os.listdir(os.path.join(ROOT, "data", "seeds", "preorder-pages"))}      # 予約から作る頁は残る(牙人 = 同じ名前の別の漫画)
    return _GONE


def pages():
    """今の頁 {stem: 中身}(ほかの頁にまとめた頁は除く)"""
    import _pages_fast as PF
    return {n[:-4]: d for n, d in PF.pages() if n[:-4] not in merged()}


def scan(only=None):
    import glob
    t0 = time.time()
    pub = {os.path.basename(p) for p in glob.glob(os.path.join(ROOT, "data", "manga.v2", "*.yml"))} - {x + ".yml" for x in merged()}
    if only:                                                 # 書いた頁だけ集め直し、ほかは前に集めた物を使う
        only = set(open(only, encoding="utf-8").read().split())
        pub &= {x + ".yml" for x in only}
    F = {}
    for d in ("data/seeds/source-pages", "data/manga"):
        for p in glob.glob(os.path.join(ROOT, d, "*.yml")):
            if os.path.basename(p) in pub:
                F[os.path.basename(p)] = p
    F = sorted(F.values())
    n = min(10, max(2, (os.cpu_count() or 4) - 2))
    R, E = {}, []
    if only:
        _init()
        m = _M
        R = {k: v for k, v in pickle.load(open(os.path.join(W, "src.pkl"), "rb"))["R"].items() if k not in only and k not in merged()}
        o, E = _scan(F)
        R.update(o)
        print("集め直した頁", sorted(o), "/ 元の記録の無い頁", sorted(only - set(o)))
    else:
        with ProcessPoolExecutor(n, initializer=_init) as ex:
            for o, e in ex.map(_scan, [F[i::n * 3] for i in range(n * 3)]):
                R.update(o)
                E += e
        m = builder()
    # どの頁にも使われていない記録(別の行に分かれた版)も、題で引けるように全部控える
    con = sqlite3.connect(m.DB)
    used = {x for _, ids, _, _ in R.values() for x in ids}
    drop = set(m._DROP_SERIES_KEYS or ()) if getattr(m, "_DROP_SERIES_KEYS", None) else set()
    orphan = collections.defaultdict(list)
    for sid, key, title, adult in con.execute("select id,series_key,title,adult_score from series"):
        if sid in used or (adult or 0) >= 3 or key in drop or not title:
            continue
        orphan[nz(title)].append((sid, key, title))
    os.makedirs(W, exist_ok=True)
    pickle.dump(dict(R=R, orphan=dict(orphan)), open(os.path.join(W, "src.pkl"), "wb"), protocol=5)
    print(f"集めた頁 {len(R)} / 失敗 {len(E)} {E[:3]} / どの頁にも使われていない記録 {sum(map(len, orphan.values()))} / {time.time() - t0:.0f}秒")


# ================================================================ 2. 1冊ごとの手がかり
SPX = re.compile("特装版|限定版|初回限定|同梱|小冊子|プレミアム版|特別版|DVD|ドラマCD|付き?特装")
# ★「梶原一騎原作漫画傑作選」「高橋葉介ベストセレクション」「講談社コミックス別冊フレンド」は叢書(レーベル)の名前 = 中身は1つの漫画の全巻。
#   だから、レーベルを見る言葉と題を見る言葉を分ける。抜き出しの言葉は題だけで見る。
ANIME = re.compile("バイリンガル|bilingual|アニメ・?コミック|フィルム・?コミック|anime ?comics?|film ?comics?|アニメ版|アニメグラフ|アニメ・?(シリーズ|名作|ブック|絵本|ムック)|sunday comics visual|サンデー.{0,6}ビジュアル|英語文庫|廉価|コンビニ", re.I)
MOOKL = re.compile("ムック|mook|増刊|特別編集|マガジン別冊|別冊宝島|スペシャルプライス|" + ANIME.pattern, re.I)
MOOKT = re.compile("ムック|増刊|特別編集|contents of the works|スペシャルプライス|" + ANIME.pattern, re.I)
EXC = re.compile("総集編|よりぬき|傑作選|ベスト・?セレクション|自選|名作選")
ODM = re.compile(r"オン・?デマンド|on・?demand|B\.O\.D", re.I)
# コンビニ版の名前は、記録の「2つ目のレーベル」や国会図書館の叢書名にだけ書いてあることが多い(「キングシリーズ / 漫画スーパーワイド」など)= 全部の欄を区切って見る。
#   小池書院の漫画デラックス・朝日新聞出版の AS スペシャルは Wikipedia「コンビニコミック」「小池書院」で確認。パーフェクト・メモワールは雑誌の大きさで本屋の記録が無い
KON2 = re.compile("^((劇画)?(キングシリーズ|king ?series)[ /]*)?(漫画スーパーワイド|小池書院漫画デラックス|ASスペシャル|パーフェクト・メモワール)$", re.I)
YEN = re.compile("大創産業|ダイソー")                       # 100円ショップの版 = コンビニ版と同じ扱い
# タブの名前に使う、本の題に書いてある版の名前。読者が本屋で見る名前(完全版・新装版など)なので、レーベルの名前より分かりやすい。
# 「新版」「特別版」「限定版」「文庫版」は、何の版か決まらないので使わない
NAMEW = re.compile("新装再編集?版|新装完全版|新装愛蔵版|完全復刻版|完全愛蔵版|完全版|新装版|愛蔵版|ワイド版|デラックス版|豪華版|復刻版|復刊版|ジュニア版|オリジナル版|決定版|保存版|"
                   "リマスター版|フルカラー版|オールカラー版|カラー版|普及版|再編集版|新編集版")
# 番号の付いた本の中に混ざる画集など(漫画の巻ではない)。題にこの言葉が在る本は巻として数えない(「イラスト集付き特装版」はおまけの話なので漫画の巻)
ILL = re.compile("イラスト集|イラストレーションズ?集?|(?<![漫劇])画集|原画集|ファンブック|設定資料|ポスト ?カード|カレンダー|illustrations?", re.I)
SEP = re.compile(r"\s*(?: / |/|\. |\s=\s| ; |;|；)\s*")
PAR = re.compile(r"[（(\[【<].*?[)）\]】>]")
GENERIC = re.compile(r"^(その他|(ホーム社)?(書籍扱い?)?(コミックス?)?(単行本)?(コミックス?)?|漫画|マンガ|\d+|none|-)$", re.I)
EDW = re.compile(r"(著者?再編集版|再編集版|新編集版|オーサーズ・?セレクション|[^\s　]{0,8}周年[^\s　]{0,6}版|記念版|スペシャル版|特別版|新装版|愛蔵版|完全版|決定版|復刻版|文庫版|ワイド版|新版|改訂版|デラックス版|デラックス|豪華版|新装|カラー版|完全復刻版|特装版|限定版|"
                 r"通常版|オリジナル版|普及版|合本版?|コミックス?版?|マンガ|まんが|漫画|新訂版?)")
NUMT = re.compile(r"(第?\s*\d+\s*巻?|上巻?|中巻?|下巻?|前[編篇]?|後[編篇]?|vol\.?\s*\d+|その\s*\d+|[ivx]+|[①-⑳]|全)\s*$", re.I)
ORIG = re.compile(r"(原作|原案|監修|脚本|構成|協力|シナリオ|キャラクター|解説|訳|編集|編|企画|文|原著|ストーリー|デザイン|イラスト|制作|闘牌|料理|医療|取材|法律|所作|指導)\]?$")
ROLE_ART = re.compile("作画|漫画|まんが|マンガ|画$|絵$|著$|^作$")


def cut(x):
    return re.split(r"\s*[;；]\s*", x or "")[0]


def ym(d):
    q = re.match(r"(\d{4})(?:-(\d{1,2}))?", str(d or ""))
    return int(q[1]) * 12 + (int(q[2]) if q[2] else 6) if q and 1900 < int(q[1]) < 2030 else None


def ymd(x):
    return f"{(x - 1) // 12}-{(x - 1) % 12 + 1:02d}" if x else ""


def bare(t):
    """題から版の言葉・巻の番号を落として比べる形に"""
    t = unicodedata.normalize("NFKC", t or "")
    t = re.sub(r"[（(\[【<].*?[)）\]】>]", "", t)
    t = EDW.sub("", t)
    for _ in range(3):
        t = NUMT.sub("", t.strip()) or t
    return nz(t)


class Facts:
    def __init__(self, S):
        self.RK, self.ND, self.MD, self._ro = BF.rakuten(), BF.ndl(), BF.madb(), {}
        c = collections.defaultdict(collections.Counter)      # 同じ会社のレーベルの書き方ちがい(英字と和文など)を、楽天の書き方に寄せる
        for v in S.values():
            for r in v[3]:
                i, w = r[8], self.MD.get(r[10])
                br = cut(w[1].split(" / ")[0]) if w else r[3]
                if i in self.RK and br and cut(self.RK[i][3]):
                    c[(i[4:8], nz(br))][nz(cut(self.RK[i][3]))] += 1
        self.alias = {k: x.most_common(1)[0][0] for k, x in c.items() if x.most_common(1)[0][1] >= .6 * sum(x.values())}

    def people(self, i, mb):
        s = set()
        if i in self.ND:
            s |= BF.ndl_names(self.ND[i])
        if i in self.RK:
            s |= BF.rakuten_names(self.RK[i])
        w = self.MD.get(mb)
        if w:
            for z in re.split(r" / |∥|\||／|、|,|・(?=.{2,}・)|\s{2,}", w[3]):
                z = BF.person(re.sub(BF._ROLE + r"+$", "", re.sub(r"^\[?(原作|作画|漫画|著|作|画|脚本|原案|監修|構成)\]?[:： ]*", "", z.strip())))
                if len(z) >= 2:
                    s.add(z)
        return {a for a in s if 2 <= len(a) <= 14 and not re.search("編集部|ぷろだくしょん|プロダクション|アンソロジ|じゃんぷ|まがじん|製作委員会", a)}

    def titles(self, i, mb):
        s = set()
        if i in self.RK:
            s |= {bare(self.RK[i][0]), bare(self.RK[i][0] + " " + self.RK[i][2])}
        if i in self.ND:
            t = self.ND[i][0]
            s |= {bare(t), bare(re.split(r"\s:\s", t)[0])} | {bare(x) for x in self.ND[i][3]}
        w = self.MD.get(mb)
        if w:
            s |= {bare(w[4]), bare(re.split(r"\s:\s", w[4])[0])}
        s.discard("")
        return s

    def roles(self, i):
        if i not in self._ro:
            self._ro[i] = ndl_roles(self.ND[i])
        return self._ro[i]

    def subs(self, b):
        i, w, s = b["i"], self.MD.get(b["mb"]), set()

        def f(t):
            t = unicodedata.normalize("NFKC", t or "")
            for _ in range(3):
                t = NUMT.sub("", EDW.sub("", t).strip())
            return nz(t)
        if i in self.RK and self.RK[i][2]:
            s.add(f(self.RK[i][2]))
        if i in self.ND:
            s |= {f(x) for x in self.ND[i][3]}
            if " : " in self.ND[i][0]:
                s.add(f(self.ND[i][0].split(" : ", 1)[1]))
        if w and " : " in w[4]:
            s.add(f(w[4].split(" : ", 1)[1]))
        return {x for x in s if len(x) >= 2}


def pubn(x):
    x = re.split(r" / |／|\[|（|\(", x or "")[0].replace("シュウエイシャ", "集英社").replace("シユウエイシヤ", "集英社")
    return nz(re.sub(r"(株式会社|有限会社|出版部|発売|発行)", "", x))


def books(L, F, env, non=None):
    """元の記録の行 → 本(1冊ずつ)。頁を作る道具と同じ決まりで番号を付ける。
    ほかの本に番号が在るのに番号の無い本は、1巻だけの漫画なら1巻(出し直しや元の版)。2巻以上の漫画なら巻が決められない(総集編・番外編など)ので non に集める"""
    by = collections.defaultdict(list)
    for r in L:
        if r[4] and not (r[8] and r[8] in env["ex"]):
            by[r[0]].append(r)
    top = max((r[5] or 0 for X in by.values() for r in X), default=0)
    out, seen = [], set()
    for X in by.values():
        numbered, k = any(r[5] for r in X), 0
        for r in sorted(X, key=lambda r: (str(r[9] or "9999"), str(r[8] or ""))):
            _, sid, ty, imp, _, num, _, vl, i, dt, mb = r
            if numbered:
                n = num or (0 if i in env["vol0"] else 1 if top <= 1 else None)
                if n is None and non is not None:
                    non.append(r)
            else:
                k += 1
                n = k
            if n is None or (i and i in seen):
                continue
            seen.add(i)
            w, rk, nd = F.MD.get(mb) or ("",) * 11, F.RK.get(i), F.ND.get(i)
            ys_ = [(ym(x) - 1) // 12 for x in (dt, rk[9] if rk else "", w[2]) if ym(x)]      # 出た年(コンビニ版は1999年から = それより前の本は同じレーベル名でも違う)
            yr = max(ys_) if ys_ else None                   # 日付の種が元の版の日付を貸していることがある(ミナミの帝王20巻)= いちばん新しい年で見る
            br = cut(w[1].split(" / ")[0]) or imp or ""
            pnm = w[0].split(" / ")[0] or (rk[7] if rk else "")
            labs = [imp or "", br, cut(rk[3]) if rk else "", cut(nd[4][0]) if nd and nd[4] else ""]
            ti = " ".join([w[4], (rk[0] + " " + rk[2]) if rk else "", str(nd[9]) if nd else ""])
            t2 = " ".join([w[4], PAR.sub("", rk[0]) if rk else "", nd[0] if nd else ""])      # 題だけ(かっこ書きの叢書名は除く)
            for x in labs:
                if len(x) >= 4:
                    t2 = t2.replace(x, " ")
            lk = nz(br) or nz(labs[2]) or nz(labs[3])
            if ty == "standard" and (imp or "").strip().lower() == "akita bunko":
                ty = "bunkobon"
            out.append(dict(i=i, mb=mb, mk=not numbered and len(X) >= 2, num=n, ym=ym(dt), dt=str(dt or ""), vl=vl or "", ty=ty, sid=sid,
                            pub=pubn(w[0]) or pubn(rk[7] if rk else "") or (pubn(nd[7][0]) if nd and nd[7] else ""),
                            pn=pnm, lab=F.alias.get((i[4:8], lk), lk) if i else lk,
                            ln=br or labs[2] or labs[3], au=F.people(i, mb), tt=F.titles(i, mb),
                            yo={x for x in (bare(rk[1]) if rk else "", bare(re.split(r"\s:\s", nd[1])[0]) if nd else "") if len(x) >= 2}, sp=bool(SPX.search(ti)),
                            ill=bool(ILL.search(t2) and not re.search("付|つき|同梱|特装|限定|特別版|セット", ti)), kon=bool(YEN.search(w[0] + " " + pnm)) or any(env["konbini"](y, yr) or KON2.match(y.strip()) for x in labs + [w[1]] + list(nd[4] if nd else ()) + [rk[3] if rk else ""] if x for y in [x] + SEP.split(x) if y),
                            pf=env["m"]._jp_pub_prefix(i) if i else "", xs=i in env["xs"], mook=bool(MOOKL.search(" ".join(labs) + " " + w[8]) or MOOKT.search(ti)), anime=bool(ANIME.search(" ".join(labs) + " " + ti)), fix=env["fix"].get(i, ""),
                            edw={NW for x in (w[4], w[1], rk[0] + " " + rk[2] + " " + rk[3] if rk else "", " ".join([nd[0], nd[9], *nd[4]]) if nd else "") for NW in NAMEW.findall(unicodedata.normalize("NFKC", x))},
                            out=mb[:1] == "R", own=bool(re.match(r"\[", w[0]) or "同人誌" in ti or pubn(w[0]) and BF.person(re.split(r" / |／", w[0])[0]) in F.people(i, mb)),
                            exc=bool(EXC.search(t2) or "総集編" in ti), odm=bool(ODM.search(" ".join(labs) + " " + ti) or w[0].startswith("ゴマブックス") or (ym(dt) or 0) >= 2000 * 12 and not rk and re.match(r"2[5-9]|30", w[7])), sub=None))
    return out


# ================================================================ 3. 版に分ける
def first(r):
    y = [x["ym"] for x in r["n"].values() if x["ym"]]
    return min(y) if y else None


def last(r):
    y = [x["ym"] for x in r["n"].values() if x["ym"]]
    return max(y) if y else None


def med(x):
    x = sorted(x)
    return x[len(x) // 2]


def samepub(a, b):
    """同じ会社か。社名が変わった会社(角川書店 → KADOKAWA など)は ISBN の出版社の番号で見る"""
    return a["pub"] == b["pub"] or bool({x["pf"] for x in a["b"] if x["pf"]} & {x["pf"] for x in b["b"] if x["pf"]})


def _isbn_order(r, b):
    """同じ会社の本で、ISBN の番号が巻の順に並んでいるか(日付の記録だけがおかしい時の見分け)"""
    X = {n: x["i"] for n, x in r["n"].items() if x["i"] and x["pf"] == b["pf"]}
    return bool(b["i"]) and len(X) == len(r["n"]) and all((n < b["num"]) == (i[:12] < b["i"][:12]) for n, i in X.items())


def _isbn_next(r, b):
    """同じ会社の本で、ISBN の番号がすぐ近く(±2)に在るか"""
    return bool(b["i"]) and any(x["i"] and x["i"][:7] == b["i"][:7] and abs(int(x["i"][3:12]) - int(b["i"][3:12])) <= 2 for x in r["n"].values())


def split(L):
    """同じ会社・同じレーベルの中で、同じ巻が時期を離れて2冊在れば別の版に分ける"""
    rs = []
    for b in sorted(L, key=lambda b: (b["ym"] or 99999, not b["i"], b["num"], b["i"])):
        for r in rs:
            if b["num"] in r["n"]:
                o = r["n"][b["num"]]
                if not b["ym"] or not o["ym"] or abs(b["ym"] - o["ym"]) <= 9:
                    r["b"].append(b)
                    break
                continue
            lo = [x["ym"] for n, x in r["n"].items() if n < b["num"] and x["ym"]]
            hi = [x["ym"] for n, x in r["n"].items() if n > b["num"] and x["ym"]]
            if b["ym"] and ((lo and b["ym"] < max(lo) - 14) or (hi and b["ym"] > min(hi) + 14)) and not _isbn_order(r, b) and not (_isbn_next(r, b) and abs(b["ym"] - min(lo + hi, key=lambda y: abs(y - b["ym"]))) <= 14):
                continue
            r["b"].append(b)
            r["n"][b["num"]] = b
            break
        else:
            rs.append({"b": [b], "n": {b["num"]: b}, "stray": []})
    return rs


def parts(X, F):
    """「鉄鳴きの麒麟児」と「鉄鳴きの麒麟児 歌舞伎町制圧編」のように、2巻以上に共通する言葉が題に付き、番号が1から振り直されている部を先に分ける"""
    tt = [t for b in X for t in b["tt"] if len(t) >= 2]
    if not tt:
        return [X]
    base, sb, by = min(tt, key=len), {}, collections.defaultdict(set)
    for b in X:
        sb[id(b)] = F.subs(b) | {t[len(base):] for t in b["tt"] if t.startswith(base) and len(t) >= len(base) + 2}
        for t in sb[id(b)]:
            by[t].add(b["num"])
    S = {t: n for t, n in by.items() if len(n) >= 2}
    if not S:
        return [X]
    g = collections.defaultdict(list)
    for b in X:
        g[max((t for t in sb[id(b)] if t in S), key=lambda t: (len(S[t]), t), default="")].append(b)
    G = sorted(g.values(), key=len, reverse=True)
    out = [G[0]]
    for y in G[1:]:                                          # 番号が1から振り直され、同じ番号の本が9か月より離れている時だけ別の部
        n1 = {b["num"]: b["ym"] for b in y if b["ym"]}
        for o in out:
            n0 = {b["num"]: b["ym"] for b in o if b["ym"]}
            d = [abs(n0[n] - n1[n]) for n in set(n0) & set(n1)]
            again = len(n0) >= 3 and len(n1) >= 3 and (med(d or [0]) >= 60 and abs(max(n0) - max(n1)) <= .2 * max(n0)      # 冊数が同じで何年も離れている、
                                                       or any((max(v.values()) - min(v.values())) / (len(v) - 1) <= 2 for v in (n0, n1)))      # または短い間に全巻出た = 出し直し
            if again or not (1 in n0 and 1 in n1 and d and med(d) > 9):
                o.extend(y)
                break
        else:
            out.append(y)
    return out


def _flows(a, b, na=None, nb=None):
    """巻が重ならず、発売の流れがつながる = 会社やレーベルの名前が途中で変わっただけ"""
    na, nb = na or a["n"], nb or b["n"]
    if not na or not nb:
        return False
    sp = samepub(a, b)
    if min(na) > min(nb):
        na, nb = nb, na
    if max(na) > min(nb) and not sp:
        return False
    q = sorted((n, x["ym"]) for r in (na, nb) for n, x in r.items() if x["ym"])
    ya, yb = [x["ym"] for x in na.values() if x["ym"]], [x["ym"] for x in nb.values() if x["ym"]]
    if not ya or not yb:
        return sp
    if any(q[i + 1][1] < q[i][1] - 14 for i in range(len(q) - 1)):
        return False
    nxt = min(nb) == max(na) + 1                             # 番号がちょうど続いている(同じ会社・同じレーベルなら、何年空いても続きの巻)
    return min(yb) - max(ya) <= (400 if sp and nxt and a["lab"] == b["lab"] else 120 if sp and nxt else 60 if sp else 40)


def join(R):
    """記録の重なり(同じころの同じ巻)と、名前が途中で変わっただけの版を1つにまとめる"""
    ch = True
    while ch:
        ch = False
        R.sort(key=lambda r: (-len(r["n"]), first(r) or 99999))
        for x in range(len(R)):
            for y in range(x + 1, len(R)):
                a, b = R[x], R[y]
                if any(z["kon"] for z in a["b"]) != any(z["kon"] for z in b["b"]) or (a["pub"], a["lab"]) == (b["pub"], b["lab"]) and a["part_"] != b["part_"]:
                    continue
                k = set(a["n"]) & set(b["n"])
                g = [abs(a["n"][n]["ym"] - b["n"][n]["ym"]) for n in k if a["n"][n]["ym"] and b["n"][n]["ym"]]
                ok, stray = False, []
                if k and g and med(g) <= 3 and samepub(a, b):
                    ok = True
                elif not k:
                    ok = _flows(a, b)
                elif len(k) <= max(1, .1 * min(len(a["n"]), len(b["n"]))) and min(len(a["n"]), len(b["n"])) >= 3 and a["pub"] and b["pub"]:
                    # 1〜2冊だけ番号がぶつかる(番外編に1巻の番号が付いている など)= その本を除けばつながるなら1つの版
                    nb = {n: v for n, v in b["n"].items() if n not in k}
                    if _flows(a, b, None, nb):
                        ok, stray = True, [n for n in k]
                if ok:
                    for n in stray:
                        p, q = a["n"][n], b["n"][n]
                        late = q if (q["ym"] or 99999) >= (p["ym"] or 99999) else p
                        a["n"][n] = p if late is q else q
                        a["stray"].append(late)
                    a["b"] += [z for z in b["b"]]
                    a["stray"] += b["stray"]
                    for n, v in b["n"].items():
                        a["n"].setdefault(n, v)
                    R.pop(y)
                    ch = True
                    break
            if ch:
                break
    for r in R:                                              # 番号のぶつかった本が、同じ会社のほかの版の流れにちょうど合うなら、その版の本
        for b in list(r["stray"]):
            for q in sorted(R, key=lambda q: -len(q["n"])):
                lo = [x["ym"] for n, x in q["n"].items() if n < b["num"] and x["ym"]]
                hi = [x["ym"] for n, x in q["n"].items() if n > b["num"] and x["ym"]]
                if q is not r and samepub(q, {"pub": b["pub"], "b": [b]}) and len(q["n"]) >= 3 and b["num"] not in q["n"] and b["ym"] and (lo or hi) \
                        and (not lo or max(lo) - 2 <= b["ym"] <= max(lo) + 60) and (not hi or b["ym"] <= min(hi) + 2):
                    q["n"][b["num"]] = b
                    q["b"].append(b)
                    r["b"], r["stray"] = [x for x in r["b"] if x is not b], [x for x in r["stray"] if x is not b]
                    break
    for r in R:                                              # 上(1)・下(3)= 上下2冊の「下」を3番と数えた記録
        lb = {n: re.sub(r"[巻編篇]", "", x["vl"]) for n, x in r["n"].items()}
        if set(r["n"]) == {1, 3} and lb[1] in ("上", "前") and lb[3] in ("下", "後"):
            r["n"] = {1: r["n"][1], 2: r["n"][3]}
        s = {id(x) for x in r["stray"]}
        r["b"] = [b for b in r["b"] if id(b) not in s]
    return R


def retail(R):
    """元の版 1〜k巻 と、出し直した版 1〜n巻 が同じ会社・同じレーベルだと、続き(k+1巻〜)が元の版の方につながってしまう。
    続きの巻は、時期が近い方(出し直した版)の本 = そちらへ移す"""
    ch = True
    while ch:
        ch = False
        for a in R:
            for b in R:
                if a is b or not a["n"] or not b["n"] or 1 not in b["n"] or (a["pub"], a["lab"]) == (b["pub"], b["lab"]) and a["part_"] != b["part_"]:
                    continue
                k = max(b["n"])
                up, lo = sorted(n for n in a["n"] if n > k), [n for n in a["n"] if n <= k]
                if not up or not lo or up[0] > k + 2 or len([n for n in b["n"] if n >= 1]) < .8 * k:
                    continue
                u, o, e = a["n"][up[0]], a["n"][max(lo)], b["n"][k]
                if not (u["ym"] and o["ym"] and e["ym"]) or not (u["pub"] == e["pub"] or u["pf"] and u["pf"] == e["pf"]) or u["lab"] == o["lab"] != e["lab"] and max(lo) == k or u["kon"] != e["kon"]:
                    continue
                if u["ym"] - e["ym"] < -2 or (u["ym"] - o["ym"]) - (u["ym"] - e["ym"]) < 18:
                    continue
                mv = set(up)
                b["n"].update({n: a["n"][n] for n in up})
                b["b"] += [x for x in a["b"] if x["num"] in mv]
                a["b"], a["n"] = [x for x in a["b"] if x["num"] not in mv], {n: x for n, x in a["n"].items() if n not in mv}
                ch = True
                break
            if ch:
                break
    return R


def runs(bk, F):
    g = collections.defaultdict(list)
    for b in bk:
        g[(b["pub"], b["lab"])].append(b)
    R = []
    for (p, lb), X in g.items():
        for i, Y in enumerate(parts(X, F)):
            for r in split(Y):
                r.update(pub=p, lab=lb, part_=i)
                R.append(r)
    return retail(join(R))


# ================================================================ 4. どれを出すかを決める
def bad(r, T=()):
    n = len(r["b"])
    nsp = sum(all(b["sp"] for b in r["b"] if b["num"] == k) for k in r["n"])       # その番号の本が全部特装版 = 特装版しか無い番号
    return ("廉価版" if any(b["kon"] for b in r["b"]) else "アニメの絵の本・英訳など" if sum(b["anime"] for b in r["b"]) >= .5 * n
            else "雑誌・ムックなど" if sum(b["mook"] for b in r["b"]) >= .5 * n and share(r, T) < .5
            else "注文してから刷る本・廉価版の疑い" if sum(b["odm"] for b in r["b"]) >= .5 * n
            else "作者が自分で出した本(同人誌)" if sum(b["own"] for b in r["b"]) >= .5 * n
            else "特装版" if nsp >= .6 * len(r["n"]) else "抜き出した本" if sum(b["exc"] for b in r["b"]) >= .5 * n else "")


def repair(R, F, porg):
    """番号の日付が後の巻より遅い本(後から出た刷り直しなど)を、ほかの版に在る、日付の合う同じ番号の本と取りかえる"""
    for a in sorted(R, key=lambda r: -len(r["n"])):
        for n in sorted(a["n"]) if len(a["n"]) >= 3 else []:
            x = a["n"][n]
            lo = max((y["ym"] for k, y in a["n"].items() if k < n and y["ym"]), default=None)
            hi = min((y["ym"] for k, y in a["n"].items() if k > n and y["ym"]), default=None)
            if not x["ym"] or hi is None or x["ym"] <= hi + 3:
                continue
            for r in R:
                y = r["n"].get(n)
                if r is a or not y or not y["ym"] or len(r["n"]) >= len(a["n"]) or y["ym"] > hi + 3 or hi - y["ym"] > 60 or lo and y["ym"] < lo - 3 or y["kon"] or y["anime"]:
                    continue
                if samework(r, a, F, porg) is False or titlecmp(r, a) == 0:
                    continue
                X, Y = [b for b in a["b"] if b["num"] == n], [b for b in r["b"] if b["num"] == n]
                a["b"], r["b"] = [b for b in a["b"] if b["num"] != n] + Y, [b for b in r["b"] if b["num"] != n] + X
                a["n"][n], r["n"][n] = y, x
                a["fixed"] = a.get("fixed", 0) + 1
                break
    return R


PEN = {}                                                    # 同じ人の別の名前(石森章太郎 = 石ノ森章太郎 など)


def pen():
    p = os.path.join(ROOT, "data", "seeds", "author-name-variants.tsv")
    L = [("石森章太郎", "石ノ森章太郎"), ("藤子・F・不二雄", "藤子不二雄"), ("藤子不二雄A", "藤子不二雄"), ("藤子不二雄Ⓐ", "藤子不二雄"),
         ("塀内真人", "塀内夏子"), ("長蔵啓丸", "長蔵ヒロコ"), ("漫F画太郎", "漫画太郎"), ("漫☆画太郎", "漫画太郎"), ("まん☆画太郎", "漫画太郎")]
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            L += [tuple(x.rstrip("\n").split("\t")[:2]) for x in f if "\t" in x and not x.startswith("#")]
    for a, b in L:
        a, b = BF.person(a), BF.person(b)
        if a != b:                                           # 空白だけの違いの行(藤子・F・ 不二雄 → 藤子・F・不二雄)は、名前を比べる形にすると同じ = 上の決まりを消さない
            PEN[a] = b


def near(a, b):
    a, b = PEN.get(a, a), PEN.get(b, b)
    if len(a) >= 2 and len(b) >= 2 and (a.startswith(b) or b.startswith(a)):      # 「叶精作」の「作」を役の言葉と読んだ途中切れなど
        return True
    return a == b or (len(a) > 2 and len(b) > 2 and (a in b or b in a)) or (len(a) >= 3 and len(a) == len(b) and sum(x != y for x, y in zip(a, b)) <= 1)


def ndl_roles(n):
    """国会図書館の責任表示から (描いた人, 原作など)。役の書いていない人は描いた人に入れる"""
    art, org = set(), set()
    for x in n[6]:
        for part in re.split(r"[;；]", x):
            y = re.sub(r"[\[\]\(\)（）]", " ", part).strip()
            q = re.match(r"^(.*?)[\s　]+([^\s　]{1,14})$", y)
            nm, role = (q[1], q[2]) if q else (y, "")
            t = org if ORIG.search(role) and not ROLE_ART.search(role) else art
            for z in re.split(r"[,，、/／]|\s・\s", nm):
                z = BF.person(z)
                if len(z) >= 2:
                    t.add(z)
    return art, org


def who(r, F, porg):
    """その版の (描いた人の候補, 名前の出る人)"""
    n = len(r["b"])
    c = collections.Counter(x for b in r["b"] for x in b["au"])
    org, art = set(porg), set()
    for b in r["b"]:
        if b["i"] in F.ND:
            a, o = F.roles(b["i"])
            org |= o - a
            art |= a
    al = {x for x, k in c.items() if k >= max(1, .34 * n)} or set(c)
    return {x for x in al if not any(near(x, o) for o in org) or any(near(x, y) for y in art)}, al


def samework(a, b, F, porg):
    """描いた人が同じか。True / False / None(分からない)。原作だけ同じで描いた人がちがう物は別の漫画"""
    x, ax = who(a, F, porg)
    y, ay = who(b, F, porg)
    if not ax or not ay:
        return None
    if any(near(p, q) for p in x for q in y):
        return True
    if x and y:                                              # 役の書き方が記録でちがうだけで、同じ顔ぶれ
        return all(any(near(p, q) for q in ay) for p in x) and all(any(near(p, q) for q in ax) for p in y)
    return None if any(near(p, q) for p in ax for q in ay) else False


def rtitles(r):
    return set().union(*[b["tt"] for b in r["b"]]) if r["b"] else set()


def titlecmp(a, b):
    """題が同じか: 2=同じ(書き方がちがっても、よみが同じなら同じ) / 1=片方がもう片方を含む(続編・番外編かもしれない) / 0=ちがう / None=資料なし"""
    x, y = rtitles(a), rtitles(b)
    if not x or not y:
        return None
    if x & y or {t for z in a["b"] for t in z["yo"]} & {t for z in b["b"] for t in z["yo"]}:
        return 2
    return 1 if any(min(len(p), len(q)) >= 3 and (p in q or q in p) for p in x for q in y) else 0


def subdiff(a, b, F):
    """同じ番号の本どうしで副題が両方に在り、食い違う割合が半分以上か"""
    n = d = 0
    for x in set(a["n"]) & set(b["n"]):
        p, q = F.subs(a["n"][x]), F.subs(b["n"][x])
        if p and q:
            n += 1
            d += not any(u == v or (min(len(u), len(v)) >= 3 and (u in v or v in u)) for u in p for v in q)
    return n > 0 and d >= .5 * n


NOSUB = re.compile("これくしょん|せれくしょん|せれくと|傑作|作品集|著作集|全集|叢書|版$|^[a-z0-9]+$")      # 副題ではない言葉(叢書の名前・英字の読みなど)


def subtitled(r, m):
    """同じ会社・同じレーベルで、相手の版に無い副題が付いているか(続編が1冊ずつ出た漫画 = 出し直しではない)"""
    if not samepub(r, m) or not (r["lab"] == m["lab"] or min(len(r["lab"]), len(m["lab"])) >= 3 and (r["lab"] in m["lab"] or m["lab"] in r["lab"])):
        return False
    x, y = rtitles(r), rtitles(m)
    base = min(x, key=len, default="")
    ex = {t[len(base):] for t in x if t.startswith(base) and len(t) >= len(base) + 2} if len(base) >= 2 else set()
    return any(not NOSUB.search(e) and not any(e in q or len(q) > len(base) and q[len(base):] in e for q in y) for e in ex)


HEN = re.compile("[編篇章]$|^[+＋]|^外伝|^番外|^その後|^after|^another", re.I)
AGAIN = re.compile("新装|愛蔵|完全版|文庫|復刻|改訂|作品集|選集|全集|傑作|名作|コレクション|セレクション|ワイド|デラックス|special|スペシャル|deluxe|dx|wide|リマスター|増補|増訂|普及版|第[2-9２-９]版|anniversary|complete|handy|新版|決定版|プロジェクトX", re.I)


HENW = re.compile("([^\\s　（(〔\\[）)〕\\]・:：~〜～-]{1,12}(?:編|篇|章|外伝|番外))")


def tags(b, F):
    """1冊の題に付く「人妻編」「新章」などの言葉(かっこの中も見る。前編・後編・総集編は除く)"""
    i, w, s = b["i"], F.MD.get(b["mb"]), set()
    for t in ([F.RK[i][0], F.RK[i][2]] if i in F.RK else []) + ([F.ND[i][0]] + list(F.ND[i][3]) if i in F.ND else []) + ([w[4]] if w else []):
        for z in HENW.findall(unicodedata.normalize("NFKC", t or "")):
            z = re.sub(r"^(第?\d+[巻集部]?|[上中下前後])", "", nz(z))
            if len(z) >= 2 and not re.search("総集|前編|後編|中編|短編|長編|再編|本編|続編$", z):
                s.add(z)
    return s


def other_part(a, b, F):
    """片方の巻の6割以上に同じ「○○編」が付き、もう片方のどの巻にも付かないか(「なんて素敵にジャパネスク 人妻編」= 続編)"""
    A, B = [tags(x, F) for x in a["n"].values()], [tags(x, F) for x in b["n"].values()]
    for p, q in ((A, B), (B, A)):
        al = set().union(*q) if q else set()
        for z in set().union(*p) if p else ():
            if sum(z in x for x in p) >= .6 * len(p) and not any(z in y or y in z for y in al):
                return True
    return False


def sequel(a, b):
    """片方の題だけに「続」「新」が付くか、「○○編」「+」などの副題が付くか(短い漫画の続編)"""
    x, y = rtitles(a), rtitles(b)
    for p, q in ((x, y), (y, x)):
        for t in p - q:
            if len(t) >= 3 and t[0] in "続新" and (t[1:] in q or t[2:] in q):
                return True
            if len(a["n"]) <= 2 and len(b["n"]) <= 3 and any(len(z) >= 2 and t.startswith(z) and HEN.search(t[len(z):]) for z in q) and not any(HEN.search(z) for z in q):
                return True
    return False


def soon(a, b, F):
    """1〜2冊の本どうしが同じ会社から3年以内に続けて出ていて、後の本に出し直しの手がかり(新装版・作品集など)が無いか = 続編かもしれない"""
    f, g = first(a), first(b)
    if not (len(a["n"]) <= 2 and len(b["n"]) <= 2 and samepub(a, b) and f and g and abs(f - g) <= 36):
        return False
    x = (a if f > g else b)["b"][0]
    i, w = x["i"], F.MD.get(x["mb"])
    t = [x["ln"]] + ([w[1], w[4]] if w else []) + ([F.RK[i][k] for k in (0, 2, 3)] if i in F.RK else []) + ([F.ND[i][0], str(F.ND[i][3]), str(F.ND[i][4])] if i in F.ND else [])
    return not AGAIN.search(" ".join(t))


# ---- 題に別の言葉が付く・連載と同じ間隔で出た・記号だけがちがう = 続きや別の本かもしれない印。
#   2026-12-28 に、新しく出す版のうち印の付く約600件を1件ずつ目で見た(続き・別の本は約80件)。見た結果は edition-runs-rulings.tsv に本の番号で控え、
#   控えの無い版に印が付いたら「確かめ待ち」にして出さない(月次の点検 #44 の一覧に出る)
VOLW = re.compile(r"(第?\s*[0-9０-９]+\s*(?:巻|集|部|冊|話|号)?|上巻?|中巻?|下巻?|前[編篇]|後[編篇]|vol(?:ume)?\.?\s*\d+|v\.?\s*\d+|その\s*\d+|act\.?\s*\d+|part\.?\s*\d+|[ivx]{1,4})", re.I)
VOLP = re.compile(r"[（(\[【<《〔]\s*(?:第|vol\.?|v\.?|part\.?|巻)?\s*[0-9０-９上中下前後ivx]+\s*(?:巻|集|編|篇)?\s*[)）\]】>》〕]", re.I)
NOTW = re.compile("新装|愛蔵|完全|文庫|復刻|復刊|改訂|改版|増補|新版|決定|特別|記念|限定|通常|初回|版|普及|合本|総集編?|作品集|選集|全集|傑作選?|名作選?|コレクション|セレクション|ワイド|デラックス|special|スペシャル|deluxe|dx|wide|リマスター|オリジナル|カラー|フル|"
                  "コミックス?|comics?|漫画|マンガ|まんが|全\\d*巻?|edition|series|シリーズ|the|再編集|集|シリ-ズ", re.I)


def words(b, ti, F):
    """1冊の題から、漫画の題(ti)・版の言葉・巻の番号を除いて残る言葉"""
    i, out = b["i"], []
    for t in (" ".join((F.RK.get(i) or ("", "", ""))[0:3:2]), (F.ND.get(i) or ("",))[0], (F.MD.get(b["mb"]) or ("",) * 5)[4]):
        if not t.strip():
            continue
        t = unicodedata.normalize("NFKC", t)
        yr = re.findall(r"[（(]\s*('\d\d|(?:19|20)\d\d)\s*年?[)）]", t)
        full = nz(VOLP.sub(" ", t))
        for p in ti:
            full = full.replace(p, "|")
        for w in (NOTW, VOLW):
            full = "|".join(w.sub("|", q) for q in full.split("|"))
        out += [q for q in full.split("|") if q] + yr
    return out


def extra(r, m, F, names, pau):
    """版 r の巻の6割以上に付き、版 m には無い言葉(作者・レーベルの名前は除く)"""
    ti = sorted({x for x in set(names) | (rtitles(m) & rtitles(r)) if len(x) >= 2}, key=len, reverse=True)
    au = set(pau) | {x for b in r["b"] for x in b["au"]}
    old = {w for b in m["b"] for w in words(b, ti, F)}
    c = collections.Counter(w for b in r["n"].values() for w in set(words(b, ti, F)))
    lab = {nz(b["ln"]) for b in r["b"]} | {r["lab"]}
    return [w for w, k in c.items() if k >= .6 * len(r["n"]) and not any(w in x or x in w for x in old if len(x) >= 2 or x == w)
            and not any(w == a or len(a) >= 2 and (a in w or w in a and len(w) >= 2) for a in au) and not any(w in x or x in w for x in lab if x)]


def signs(r, k, F):
    """題に付く「!」「★」などの記号(k = 0 楽天 / 1 国会図書館)"""
    s = set()
    for b in r["b"]:
        t = (F.RK.get(b["i"]) or ("",))[0] if k == 0 else (F.ND.get(b["i"]) or ("",))[0].split(" : ")[0]
        if t:
            t = re.sub(r"[（(\[【<《].*?[)）\]】>》]", "", unicodedata.normalize("NFKC", t))
            s.add(re.sub(r"[^!?★☆♥♡♪∞†]", "", t))
    return s


def doubt(r, m, F, names, pau):
    """出し直しと言い切れない印(無ければ空)"""
    if extra(r, m, F, names, pau):
        return "題に別の言葉が付く"
    b = r["b"][0]
    again = AGAIN.search(" ".join([b["ln"]] + list((F.RK.get(b["i"]) or ("",) * 4)[0:4]) + [(F.ND.get(b["i"]) or ("",))[0], (F.MD.get(b["mb"]) or ("",) * 5)[4]]))
    n = sorted(x["ym"] for x in r["n"].values() if x["ym"])
    if len(n) >= 2 and (n[-1] - n[0]) / (len(n) - 1) >= 4 and n[0] > (first(m) or 99999) and not again:
        return "連載と同じ間隔で出た"
    for k in (0, 1):
        x, y = signs(r, k, F), signs(m, k, F)
        if x and y:
            if not x & y:
                return "題の記号がちがう"
            break
    return "会社もレーベルも同じ1冊" if len(r["n"]) <= 1 and samepub(r, m) and r["lab"] == m["lab"] and not again else ""


def whole(r):
    n = sorted(x for x in r["n"] if x)
    return bool(n) and n[0] == 1 and len(n) >= .9 * n[-1]


# 目で見て決めたことの控え: 頁, 種別, 判定, 理由
#   頁ごと: 版=言い切れない理由の本も同じ漫画の版 / 外す=言い切れない理由の本は別の本・対象外なので外す / そのまま=この頁は触らない
#   置き場所(1冊ずつ): 主:M1=主の版の本 / 組:M1=M2=M2 と同じタブの本
#   本ごと(元の記録の番号を付ける): 出す:M123=巻がそろわなくても自分のタブに出す / 同じ:M123=その本の版は同じ漫画の出し直し / 別:M123=その本の版は続き・別の本なので出さない / 待ち:M123=資料を見ても言い切れないので出さない / 抜く:M123=その1冊だけ巻から外す(今出ていれば頁ごと見送る) / 消す:M123=今出ていても外す
RULED = os.path.join(ROOT, "data", "seeds", "edition-runs-rulings.tsv")


def rulings():
    d = {}
    if os.path.exists(RULED):
        with open(RULED, encoding="utf-8") as f:
            for ln in f:
                c = ln.rstrip("\n").split("\t")
                if len(c) >= 3 and not ln.startswith("#"):
                    if ":" in c[2]:
                        k, mb = c[2].split(":", 1)
                        d.setdefault((c[0], c[1], k), set()).add(mb)
                    else:
                        d[(c[0], c[1])] = c[2]
    return d


def marked(r, S):
    """版 r に、控えの番号 S の本が入っているか"""
    return bool(S) and any(b["mb"] in S for b in r["b"])


WEAK = ("題に付く言葉のちがう部(別の本)", "同じころの別の会社の本", "題がちがう", "副題がちがう(別の本)", "番号のぶつかる別の本", "抜き出した本")       # 機械だけでは言い切れない理由


def judge(R, F, porg, pau, T=(), ruled="", pt=(), same_=(), other_=(), wait_=(), names=(), show_=()):
    """→ dict(main=, cont=続きの巻{番号: 本}, stay=今出ていて主の版に無い番号の本, tabs=[(版, 確かさ)], out=[(版, 理由)], kind=決め方, y0=始まりの月)
    T = 今の頁の、版ごとの出ている本。今出ている本は、はっきりした理由が無ければ消さない"""
    out, ok, sp = [], [], []
    for r in R:
        w = "" if marked(r, same_) else bad(r, T)
        if marked(r, other_):
            out.append((r, "目で見て別の本と決めた"))
        elif w == "特装版":
            sp.append(r)
        elif w and not (w in ("雑誌・ムックなど", "注文してから刷る本・廉価版の疑い") and share(r, T) >= .5):
            out.append((r, w))
        else:
            ok.append(r)
        out += [({"b": [b], "n": {b["num"]: b}, "pub": r["pub"], "lab": r["lab"], "stray": []}, "番号のぶつかる別の本") for b in r["stray"]]

    def another(L):                                          # 頁の作者と1人も重ならない版は、作者の合う版が在る時だけ別の漫画とみなす
        if not pau or not L:
            return L
        org = {o for r in L for b in r["b"] if b["i"] in F.ND for o in F.roles(b["i"])[1] - F.roles(b["i"])[0]}
        pa = {p for p in pau - porg if not any(near(p, o) for o in org)} or pau - porg or pau
        al = {id(r): who(r, F, set())[1] for r in L}
        hit = {id(r) for r in L if any(near(p, q) for p in pa for q in al[id(r)])}
        if not hit or len(hit) == len(L):
            return L
        new = {id(r) for r in L if id(r) not in hit and any(not any(near(q, p) for p in pau) for q in al[id(r)])}      # 頁に居ない人の名前だけが出る版
        out.extend((r, "描いた人がちがう(別の漫画)") for r in L if id(r) in new)
        return [r for r in L if id(r) not in new]
    if ruled == "版":                                        # 「抜き出した本」と読んだ物も版として扱う
        ok += [r for r, w in out if w == "抜き出した本"]
        out = [(r, w) for r, w in out if w != "抜き出した本"]
    ok = another(ok)
    for r in sp:                                             # 特装版: 普通の本が在る番号だけ外す。特装版しか無い漫画・何年も後に全巻そろえて出た版は、版として扱う
        same = [x for x in ok if samework(x, r, F, porg) is not False]
        cov = {n for n, b in r["n"].items() if any(n in x["n"] and x["n"][n]["i"] and (not b["ym"] or not x["n"][n]["ym"] or abs(b["ym"] - x["n"][n]["ym"]) <= 24) for x in same)}
        if len(cov) < .6 * len(r["n"]) and not any(b["fix"] and b["sp"] for b in r["b"]):
            ok.append(r)
        else:
            out.append((r, "特装版"))
    pa = pau - porg or pau
    his = lambda L: any(near(p, q) for r in L for b in r["b"] for q in b["au"] for p in pa)  # noqa: E731
    if not ok or pa and not his(ok) and his([r for r, _ in out]):
        return None
    ok = another(ok)
    ok.sort(key=lambda r: (first(r) or 99999, -len(r["n"])))
    hit_ = lambda r: bool(set(pt) & (rtitles(r) | {t for b in r["b"] for t in b["yo"]}))  # noqa: E731
    named = [r for r in ok if hit_(r)]
    if not named and pt:                                     # 頁の題の本が「抜き出した本」などで外れ、題のちがう本だけが残った(階段宮殿 / 天花粉)= 頁の題の本の方がこの頁の本
        back = [r for r, w in out if w in ("抜き出した本", "作者が自分で出した本(同人誌)", "雑誌・ムックなど", "注文してから刷る本・廉価版の疑い") and hit_(r) and share(r, T) >= .5]
        if back:
            ok += back
            out = [(r, w) for r, w in out if not any(r is x for x in back)]
            ok.sort(key=lambda r: (first(r) or 99999, -len(r["n"])))
            named = back
    other = [r for r in ok if named and rtitles(r) and not any(r is x for x in named)] if ruled != "版" else []
    ok = [r for r in ok if not any(r is x for x in other)]
    L = max(ok, key=lambda r: (first(r) is not None, len(r["n"]), -(first(r) or 99999)))      # 日付の無い記録だけの版は、ほかに無い時だけ
    main, cont, kind, rest = L, {}, "一番そろう版", []
    for r in ok:
        if r is L:
            break
        if first(r) is None or not whole(r) or first(L) is None or samework(r, L, F, porg) is False or titlecmp(r, L) in (0, 1) or subdiff(r, L, F):
            continue
        k = max(r["n"])
        new = sorted((x["ym"], n) for n, x in L["n"].items() if n > k and x["ym"])
        old = [x["ym"] for n, x in L["n"].items() if 0 < n <= k and x["ym"]]
        if len(r["n"]) >= .9 * len(L["n"]) or not new:
            main, kind = r, "一番古い版"
            break
        gap = [new[i + 1][0] - new[i][0] for i in range(len(new) - 1)] or ([new[0][0] - max(old)] if old else [])
        if first(L) >= last(r) + 12 and gap and med(gap) <= 3:  # 後の版が短い間に全巻出た = 巻の割り方のちがう出し直しか、途中で止まった元の版の出し直し。
            continue                                         #   どちらかは言い切れないので、一番そろう版を通常版のまま、元の版は別のタブにする
        wide = {n for n, x in L["n"].items() if "ワイド版" in x["edw"]}
        if wide and new[0][0] >= last(r) - 2 and sum(n <= k for n in wide) >= .6 * sum(n <= k for n in L["n"]) and any(n > k and n not in wide for n in L["n"]):
            main, kind = r, "元の版 + 続きの巻"               # 大きい判の版が、元の版の続きと同じレーベルで並んで出ている(乙嫁語り・北北西に曇と往け)= ワイド版だけ別のタブにする
            cont = {n: x for n, x in L["n"].items() if n > k and n not in wide}
            re_ = {n: x for n, x in L["n"].items() if n <= k or n in wide}
            rest = [dict(b=[b for b in L["b"] if b["num"] in re_], n=re_, pub=L["pub"], lab=L["lab"], stray=[], part=True)]
            break
        if new[0][0] >= last(r) - 2 and sum(n in L["n"] for n in r["n"]) >= .9 * len(r["n"]):
            r["moved"] = True                                # 会社が変わって1巻から出し直した = 全部そろう新しい版が通常版。途中までの元の版は別のタブ(2つの版を1つのタブに混ぜない)
            continue
        if new[0][0] >= last(r) - 2 and (len(r["n"]) >= 2 or len(L["n"]) <= 3):   # 続きだけを別の会社・レーベルが出した(1巻からの出し直しが無い)
            main, kind = r, "元の版 + 続きの巻"
            cont = {n: x for n, x in L["n"].items() if n > k}
            re_ = {n: x for n, x in L["n"].items() if n <= k}
            rest = [dict(b=[b for b in L["b"] if b["num"] <= k], n=re_, pub=L["pub"], lab=L["lab"], stray=[], part=True)] if re_ else []
            break
    left = [x for x in ok + other if x is not main and not (cont and x is L)] + rest
    for r in sorted(left, key=lambda r: min(r["n"])):          # 主の版の最後の巻より後の番号だけの版 = 続きの巻(会社やレーベルが途中で変わった)
        have = {**main["n"], **cont}
        end = max((x["ym"] for x in have.values() if x["ym"]), default=None)
        if min(r["n"]) > max(have) and samework(r, main, F, porg) is not False and titlecmp(r, main) in (2, None) and (first(r) is None or end is None or first(r) >= end - 2):
            cont = {**cont, **r["n"]}
            left = [x for x in left if x is not r]
    tabs, stay = [], []
    have = {**main["n"], **cont}
    seen = lambda r: [b for b in r["b"] if only_here(b, T, taken(dict(main=main, cont=cont, tabs=tabs))) and b["num"] in have and not any(b is x for x in list(main["b"]) + list(cont.values()))]  # noqa: E731
    for r in left:
        w = samework(r, main, F, porg)
        lr, lm = len(r["n"]), len(have)
        k = set(r["n"]) & set(main["n"])
        g = [abs(r["n"][n]["ym"] - main["n"][n]["ym"]) for n in k if r["n"][n]["ym"] and main["n"][n]["ym"]]
        t = titlecmp(r, main)
        why = ("描いた人がちがう(別の漫画)" if w is False else "題に付く言葉のちがう部(別の本)" if (r["pub"], r["lab"]) == (main["pub"], main["lab"]) and r.get("part_", 0) != main.get("part_", 0) else "題がちがう" if t == 0 else "副題がちがう(別の本)" if subdiff(r, main, F)
               else ("同じころの別の記録" if samepub(r, main) or r["lab"] and r["lab"] == main["lab"] or not any(x["i"] for x in r["b"]) or not any(x["i"] for x in main["b"]) else "同じころの別の会社の本") if g and med(g) <= 9 else "")
        if (ruled == "版" or marked(r, same_)) and why in WEAK:      # 目で見て「同じ漫画の版」と決めた頁・本
            why = ""
        big = r.get("part") or r.get("moved") or lr >= .4 * lm and not (lr == 1 and lm >= 3) or lr >= 2 and ((first(r) or 99999) < (first(main) or 0) or share(r, T) >= .5)
        if not why and not (whole(r) and big):
            why = "巻がそろわない"
        if not why and first(r) is None:
            why = "日付なし"
        if why in ("巻がそろわない", "日付なし") and seen(r) and 1 in r["n"] and len(r["n"]) >= .6 * max(r["n"]):
            why = ""                                         # 今出ている本が消えるくらいなら、一部の巻だけでも別のタブに残す
        if why == "巻がそろわない" and marked(r, show_):      # 目で見て「出す」と決めた版(元の版は1冊きり など)
            why = ""
        if why:
            out.append((r, why))
        else:
            tabs.append((r, "確か" if ruled == "版" or marked(r, same_) or marked(r, show_) or r.get("moved") and w else "作者の裏づけなし" if w is None else "題が少しちがう" if t in (1, None) or lr <= 2 and lm <= 3 and subtitled(r, main) or sequel(r, main) or other_part(r, main, F) else
                         "同じ会社が続けて出した短い本" if soon(r, main, F) else
                         "目で見ても言い切れない" if marked(r, wait_) else doubt(r, main, F, names, pau) or "確か"))
    if T:                                                    # 今出ていて、主の版にその番号が無い本は、そのまま残す
        tk = taken(dict(main=main, cont=cont, tabs=tabs))
        for r, w in out + [(r, c) for r, c in tabs if c != "確か"]:
            if not w.startswith("描いた人") and w not in ("廉価版", "アニメの絵の本・英訳など"):
                stay += [b for b in r["b"] if (b["num"] not in have or w == "同じころの別の記録") and only_here(b, T, tk)]
    y = [first(r) for r in [main] + [r for r, c in tabs if c == "確か"] + [r for r, w in out if w in ("特装版", "巻がそろわない", "同じころの別の記録")
                                                                        and samework(r, main, F, porg) and titlecmp(r, main) == 2]]
    return dict(main=main, tabs=tabs, out=out, cont=cont, stay=stay, kind=kind, y0=min([x for x in y if x], default=None))


# ================================================================ 5. 全頁に当てて、表と間違いの一覧を出す
VEX = os.path.join(ROOT, "data", "seeds", "volume-exclude.yml")
TRYVEX = os.path.join(W, "volume-exclude.yml")
OTHERED = re.compile("^(激マン型混入|後の版の番号が元の版の巻の所に入っていた|別の版の番号)")


def moved_out(yaml):
    """通常版に混ざっていたので外した「別の版の本」(volume-exclude)→ (全部の行, {ISBN})。別の漫画・コンビニ版などの理由で外した本は入れない。
    ★表がこの本を見ないと、その版が「巻がそろわない」になって丸ごと出ない(激!!極虎一家・リングにかけろ のセレクション版。2026-12-28)"""
    L = (yaml.load(open(VEX, encoding="utf-8"), Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader)) or {}).get("excludes") or []
    soft, hard = set(), set()
    for e in L:
        (soft if OTHERED.match(str(e.get("reason") or e.get("note") or "")) else hard).add(re.sub(r"\D", "", str(e.get("isbn13") or "")))
    return L, soft - hard - {""}


def core(j):
    """主の版(続きの巻・残す本もふくむ)の本の番号"""
    return {b["mb"] for b in j["main"]["b"] + list(j["cont"].values()) + j["stay"]}


def cut_moved(R, keep):
    """外した本(xs)と主の版の本 keep が1つの版にまとまった所を、2つに分ける(ブレイクブレイド: 1〜10巻だけ出し直した新装版と、元の版の続きの11〜20巻が同じレーベル)"""
    out = []
    for r in R:
        a, c = [b for b in r["b"] if b["mb"] in keep], [b for b in r["b"] if b["mb"] not in keep]
        if not a or not any(b["xs"] for b in c):
            out.append(r)
            continue
        for X, kw in ((a, dict(stray=r["stray"])), (c, dict(stray=[], part=True))):
            n = {}
            for b in X:
                n[b["num"]] = r["n"][b["num"]] if any(r["n"].get(b["num"]) is x for x in X) else n.get(b["num"], b)
            out.append({**r, "b": X, "n": n, **kw})
    return out


def unexclude(rows, env, slug, write):
    """自分のタブに入った本は、もう「外す」と書いておかなくてよい(残すとタブからも消える)。write = 種を直す。それ以外は試し作り用の写しを作るだけ → 消した行 [(slug, ISBN)]"""
    import yaml
    con = sqlite3.connect(env["m"].DB)
    ids = {}
    for mb, i in con.execute("select madb_book_id, isbn13 from volumes where isbn13 is not null"):
        ids[mb] = re.sub(r"\D", "", i)
    P = {}
    for r in rows:
        if r[3] == "tab" and ids.get(r[0]) in env["xs"]:
            P.setdefault(ids[r[0]], set()).add(r[1])
    raw = open(VEX, encoding="utf-8", newline="").read()
    head, *blocks = re.split(r"(?m)^(?=- )", raw)
    out, gone = [], []
    for x in blocks:
        e = (yaml.safe_load(x) or [{}])[0]
        i = re.sub(r"\D", "", str(e.get("isbn13") or ""))
        if i in P and OTHERED.match(str(e.get("reason") or e.get("note") or "")) and (e.get("slug") in P[i] or slug.get(e.get("slug")) in P[i]):
            gone.append((e["slug"], i))
        else:
            out.append(x)
    if gone or not write:
        with open(VEX if write else TRYVEX, "w", encoding="utf-8", newline="") as f:
            f.write(head + "".join(out))
    if gone and write:
        with open(os.path.join(ROOT, "data", "seeds", "audit-fix-changelog.jsonl"), "a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps({"op": "volume_unexclude", "at": time.strftime("%Y-%m-%d"), "rows": gone, "why": "通常版に混ざっていたので外した別の版の本が、表で自分のタブに入った"}, ensure_ascii=False) + "\n")
    return gone


def environment():
    m = builder()
    kb = _load("_kb", os.path.join(ROOT, "scripts", "_audit-konbini-editions.py"))
    import yaml
    nm = os.path.join(ROOT, "data", "seeds", "non-manga-drop.yml")
    y = yaml.load(open(nm, encoding="utf-8"), Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader)) or {}
    dk = {e["series_key"] for e in y.get("non_manga", []) if e.get("series_key")} | set(m.load_art_books())
    xs = set(moved_out(yaml)[1])
    return dict(m=m, xs=xs, fix={k: str(v.get("normal_isbn") or "") for k, v in m._special_fix_map().items()}, ex=(m._all_excluded_isbns() - xs) | m.get_art_book_exclude_isbn(), vol0=m.get_vol0_show(), konbini=kb.is_konbini, drop=dk,
                xe=m.get_extra_editions(), ov=m._load_edition_overrides(), can={f[:-4] for f in os.listdir(os.path.join(ROOT, "data", "seeds", "edition-canonical"))},
                src={f[:-4] for p in (("manga",), ("seeds", "source-pages")) if os.path.isdir(os.path.join(ROOT, "data", *p)) for f in os.listdir(os.path.join(ROOT, "data", *p)) if f.endswith(".yml")})


ELSE = "別の頁に出ている"


def owners(P):
    """本の番号(ISBN)→ 今その本を巻として出している頁"""
    own = collections.defaultdict(set)
    for st, d in P.items():
        for e in d.get("editions") or []:
            for w in [e] + (e.get("versions") or []):
                for v in w.get("volumes") or []:
                    if v.get("isbn13"):
                        own[str(v["isbn13"])].add(st)
    return own


def shown_ids(e):
    s = set()
    for w in [e] + (e.get("versions") or []):
        for v in w.get("volumes") or []:
            s.add((v.get("number"), str(v.get("release_date") or "")[:7]))
            if v.get("isbn13"):
                s.add(str(v["isbn13"]))
            for x in v.get("variants") or []:
                s.add(str(x.get("isbn13")))
    return s


def by_hand(env, d, st):
    """手で足した版(extra-editions.yml)の本の番号。タブごとの集まり"""
    L = env["m"]._sget(env["xe"], d.get("slug") or st) or env["m"]._sget(env["xe"], st) or []
    return [{re.sub(r"\D", "", str(v.get("isbn13") or "")) for v in e.get("volumes") or []} - {""} | {(v.get("number"), str(v.get("release_date") or "")[:7]) for v in e.get("volumes") or [] if v.get("release_date")} for e in L]


def place(j, to_main, to_run):
    """目で決めた置き場所(控えの 主:M1 = 主の版の本 / 組:M1=M2 = M2 と同じタブの本)。年の離れた刷りの記録などで、機械が別の版に分けた本を戻す"""
    mv = {**{x: "" for x in to_main}, **dict(x.split("=", 1) for x in to_run)}
    got = {}
    if not mv:
        return

    def strip(r):
        got.update({b["mb"]: b for b in r["b"] if b["mb"] in mv})
        return {**r, "b": [b for b in r["b"] if b["mb"] not in mv], "n": {n: b for n, b in r["n"].items() if b["mb"] not in mv}}
    j["main"] = strip(j["main"])
    j["cont"] = strip({"b": list(j["cont"].values()), "n": j["cont"]})["n"]
    j["stay"] = strip({"b": j["stay"], "n": {}})["b"]
    for k in ("tabs", "out"):
        j[k] = [(r, c) for r, c in ((strip(r), c) for r, c in j[k]) if r["b"]]
    for x, to in mv.items():
        r = j["main"] if not to else next((r for r, _ in j["tabs"] if any(b["mb"] == to for b in r["b"])), None)
        if x in got and r:
            r["b"].append(got[x])
            r["n"][got[x]["num"]] = got[x]
    y = first(j["main"])
    j["y0"] = min((q for q in (j["y0"], y) if q), default=j["y0"])


TWICE = "同じ本の二重の記録"
ERASE = "目で見て、この漫画の巻ではないと決めた"


def twins(j, F):
    """同じ本が2つの番号で記録されている版(会社の番号が変わった・取次がちがう)は1つにする: レーベルが同じ(どちらも無ければ会社が同じ)で、巻と年月が全部同じ物"""
    L, no = [], []
    for r, c in j["tabs"]:
        k = {(n, b["ym"]) for n, b in r["n"].items()}
        a = next((i for i, (x, d) in enumerate(L) if c == d == "確か" and all(b["ym"] for b in r["n"].values()) and {(n, b["ym"]) for n, b in x["n"].items()} == k
                  and r["lab"] == x["lab"] and (r["lab"] or samepub(r, x))), None)
        if a is None:
            L.append((r, c))
            continue
        hit = lambda x: sum(b["i"] in F.RK for b in x["b"])      # noqa: E731  楽天に在る方を残す
        if hit(r) > hit(L[a][0]):
            no.append((L[a][0], TWICE))
            L[a] = (r, c)
        else:
            no.append((r, TWICE))
    j["tabs"], j["out"] = L, j["out"] + no


def on(b, T):
    key = b["i"] or (b["num"], b["dt"][:7])
    return [k for k, s in enumerate(T) if key in s]


def taken(j):
    """主の版・続きの巻・タブに入れた本の(巻, 年月)。番号(ISBN)の無い本は巻と年月でしか見分けられないので、これと同じ物は「もう出す本」とみなす
    (8マン 2巻 1968-02 は秋田書店と講談社の2つの記録が在り、頁に出ているのは秋田書店の方)"""
    return {(b["num"], b["dt"][:7]) for b in j["main"]["b"] + list(j["cont"].values()) + [b for r, c in j["tabs"] if c == "確か" for b in r["b"]]}


def only_here(b, T, tk):
    """今の頁に出ていて、しかも「もう出す本」に同じ物が無い"""
    return bool(on(b, T)) and (bool(b["i"]) or (b["num"], b["dt"][:7]) not in tk)


def share(r, T):
    return sum(1 for n, v in r["n"].items() if any(on(x, T) for x in [v] + [b for b in r["b"] if b["num"] == n])) / max(1, len(r["n"]))


def compute_all(n=4):
    """全頁の判定を n 個の処理に分けて同時に行う → (RES, env, P)"""
    MK.clear()
    NON.clear()
    t0 = time.time()
    P = pages()
    RES = {}
    with ProcessPoolExecutor(n) as ex:
        fs = [ex.submit(_compute_part, i, n) for i in range(n)]
        env = environment()
        for f in fs:
            o, mk, non = f.result()
            RES.update(o)
            MK.extend(mk)
            NON.extend(non)
    print(f"  判定 {time.time() - t0:.0f}秒({n}つに分けて同時)", flush=True)
    return dict(sorted(RES.items())), env, P


def _compute_part(i, n):
    return compute(part=(i, n))[0], list(MK), list(NON)


def rkdate(F, i):
    """楽天の発売日(月まで分かる時だけ) → 1991-08-22 / 1987-10 / None"""
    q = re.match(r"(\d{4})年(\d{1,2})月(?:(\d{1,2})日)?", (F.RK.get(i) or ("",) * 10)[9] or "")
    return "-".join([q[1]] + [f"{int(x):02d}" for x in q.groups()[1:] if x]) if q else None


def outside(L, st, F):
    """元の記録に無い本(outside-books.tsv)を、元の記録の行と同じ形で足す → (行, 足した本に置きかわる元の記録の番号)"""
    D = OB.load()
    have, nu = {r[8] for r in L if r[8]}, D["num"].get(st, {})
    A = [b for b in D["add"].get(st, []) if b["番号"] and b["ISBN"] not in have]      # 日付順に数える本は、頁を作る道具が足す(番号の無い本が並ぶ頁はこの表で触らない)
    gone = {x for b in A for x in b["元の記録"]}
    L = [r[:5] + (nu[r[8]], nu[r[8]]) + r[7:] if r[8] in nu else r for r in L if r[10] not in gone]
    if A:                                                    # 日付の無い本は、楽天の発売日(月まで分かる物だけ)でどの版の本かを見る。頁の日付は、頁を作る道具が同じ元(release-date-fill)から付ける
        L = [r[:9] + (rkdate(F, r[8]),) + r[10:] if r[8] and not r[9] else r for r in L]
    for b in A:
        mb = "R" + b["ISBN"]
        F.MD[mb] = (b["出版社"], b["レーベル"], b["日付"], b["作者"].replace("/", " / "), b["題"], str(b["番号"]), b["ISBN"], "", "マンガ単行本", "", "")
        L.append((f"R:{b['種別']}:{b['出版社']}:{b['レーベル']}", None, b["種別"], b["レーベル"], True, b["番号"], b["番号"], b["札"], b["ISBN"], b["日付"], mb))
    return L, gone


def compute(only=None, part=None):
    """→ {stem: dict(slug, title, hand, t={type: judge の結果 + runs})}, env, F, P"""
    t0 = time.time()
    src = pickle.load(open(os.path.join(W, "src.pkl"), "rb"))
    S, orphan = src["R"], src["orphan"]
    P = pages()
    own = owners(P)
    t1 = time.time()
    F = Facts(S)
    pen()
    RUL = rulings()
    t2 = time.time()
    env = environment()
    t3 = time.time()
    m = env["m"]
    con = sqlite3.connect(m.DB)
    con.row_factory = None
    RES = {}
    for k, (st, (sid, ids, sep, L)) in enumerate(S.items()):
        d = P.get(st)
        if not d or (only and st not in only) or (part and k % part[1] != part[0]):
            continue
        O, non = [], []
        L, gone_ = outside(L, st, F)
        added = any(r[10][:1] == "R" for r in L)             # 元の記録に無い本を足した頁は、1つの版だけでも表に書く
        for osid, key, _ in orphan.get(nz(d["title"]), []):
            if key not in env["drop"]:
                O += [r for r in _rows(con, m, [osid]) if r[10] not in gone_]
        if len(L) + len(O) < 2 and not added:
            continue
        bk = books(L, F, env, non)
        NON.extend((st, r[2], r[8], r[9], r[10]) for r in non)
        pau = {BF.person(x["name"]) for x in (d.get("authors") or []) + (d.get("original_authors") or []) if x.get("name")} - {""}
        porg = {BF.person(x["name"]) for x in d.get("original_authors") or [] if x.get("name")} - {BF.person(x["name"]) for x in d.get("authors") or [] if x.get("name")}
        have = {b["i"] for b in bk if b["i"]}
        for b in books(O, F, env) if O else []:              # 別の行に分かれた記録は、作者が頁と合う物だけ
            if b["i"] in have or not b["au"] or not any(near(p, q) for p in pau - porg or pau for q in b["au"]):
                continue
            b["other"] = True
            bk.append(b)
        have = {b["i"] for b in bk if b["i"]}
        for b in bk:
            if b["fix"]:
                b["sp"] = b["fix"] in have
        G = collections.defaultdict(list)
        for b in bk:
            G[b["ty"]].append(b)
        t = {}
        for ty, X in G.items():
            new_ = any(b["out"] for b in X)
            if len(X) < 2 and not new_:
                continue
            odd = [b for b in X if new_ and b["mk"] and b["au"] and pau and not any(near(p, q) for p in pau for q in b["au"])]      # 足す本の在る頁: 同じ題の、別の漫画家の番号の無い本(古い「孫悟空」など)は比べる相手にしない
            X = [b for b in X if not any(b is x for x in odd)]
            erase = RUL.get((st, ty, "消す"), ())
            pull = set(RUL.get((st, ty, "抜く"), ())) | set(erase)      # 巻として数えない本: 目で見て抜くと決めた本・画集など
            if any(b["mk"] for b in X if b["mb"] not in pull):          # 番号の記録が無い本が並ぶ頁は触らない(番号は日付順に付けただけ = 版の比べようが無い)
                MK.append((st, ty, len(X)))
                continue
            take = [b for b in X if b["mb"] in pull or b["ill"]]
            if len(take) == len(X):
                take = []
            gone = [b for b in X if b["i"] and own.get(b["i"]) and st not in own[b["i"]] and not any(b is x for x in take)]
            take += gone                                      # もう別の頁に出ていて、この頁には出ていない本(カラー版・続編・全集の1冊が独立した頁を持つ時)は足さない
            X = [b for b in X if not any(b is x for x in take)]
            if not X:
                continue
            tn = (bare(d["title"]), bare(d.get("title_kana") or ""))
            T = [shown_ids(e) for e in d.get("editions") or []]
            go = lambda R: judge(R, F, porg, pau, T, RUL.get((st, ty), ""), {x for x in tn if len(x) >= 2},  # noqa: E731
                                 RUL.get((st, ty, "同じ"), ()), RUL.get((st, ty, "別"), ()), RUL.get((st, ty, "待ち"), ()), {nz(d["title"]), *tn}, RUL.get((st, ty, "出す"), ()))
            R, j = None, None
            if any(b["xs"] for b in X) and not all(b["xs"] for b in X):      # 前に「別の版の番号」として外した本: 主の版は変えずに、その版がそろう時だけタブにする
                R0 = repair(runs([dict(b) for b in X if not b["xs"]], F), F, porg)
                j0 = go(R0)
                if j0:
                    R = cut_moved(repair(runs([dict(b) for b in X], F), F, porg), core(j0))
                    j = go(R)
                    if j and (core(j) != core(j0) or not any(b["xs"] for r, _ in j["tabs"] for b in r["b"])):
                        j = None
            if not j:
                R = repair(runs([b for b in X if not b["xs"]] or X, F), F, porg)
                j = go(R) if len(R) > 1 or R[0]["stray"] or take or new_ else None
            if j:
                place(j, RUL.get((st, ty, "主"), ()), RUL.get((st, ty, "組"), ()))
                twins(j, F)
                xe = by_hand(env, d, st)                      # 手で足した版と同じ本は、表で別のタブにしない(手で付けた名前と種類を残す)
                key = lambda b: b["i"] or (b["num"], b["dt"][:7])  # noqa: E731
                nums = lambda q: {x[0] for x in q if isinstance(x, tuple)}  # noqa: E731
                has = lambda r: any(all(key(b) in q for b in r["b"]) or sum(key(b) in q for b in r["n"].values()) >= .5 * len(r["n"]) and set(r["n"]) <= nums(q) for q in xe)  # noqa: E731
                j["out"] += [(r, "手で足したタブに在る") for r, c in j["tabs"] if has(r)]
                j["tabs"] = [(r, c) for r, c in j["tabs"] if not has(r)]
                lone = [{"b": [b], "n": {b["num"]: b}, "pub": b["pub"], "lab": b["lab"], "stray": []} for b in take]
                j["out"] += [({"b": [b], "n": {b["num"]: b}, "pub": b["pub"], "lab": b["lab"], "stray": []}, "描いた人がちがう(別の漫画)") for b in odd]
                j["out"] += [(r, ERASE if r["b"][0]["mb"] in erase else "目で見て別の本と決めた" if r["b"][0]["mb"] in pull else ELSE if any(r["b"][0] is b for b in gone) else "画集など") for r in lone]
                for r in lone:                                # 別の頁に出ている本でも、同じ漫画の元の本なら、始まりの年はその本から数える(ロマンシング サ・ガ2)
                    if any(r["b"][0] is b for b in gone) and r["b"][0]["ym"] and samework(r, j["main"], F, porg) and titlecmp(r, j["main"]) == 2:
                        j["y0"] = min(x for x in (j["y0"], r["b"][0]["ym"]) if x)
                j["R"], j["ruled"], j["xe"] = R + lone, RUL.get((st, ty), ""), set().union(*xe) if xe else set()
                t[ty] = j
        if t:
            pub = d.get("slug") or st
            # 固定の種の名前は源の頁の名前が先。公開の名前が別の源の頁と同じ時は、その頁の種なので見ない(promote の _seed_keys と同じ。desire)
            hand = "手で決めた版" if st in env["can"] or pub not in env["src"] and pub in env["can"] or (env["ov"].get(pub) or {}).get("editions") else "分ける・番号を付け直す指定" if sep else ""
            hand = hand or ("そのままと決めた頁" if any(RUL.get((st, ty)) == "そのまま" for ty in t) else "")
            rest = {ty: X for ty, X in G.items() if ty not in t and not any(b["i"] for b in X)} if added else {}      # 判定しない種別(1つの版だけ)で、番号(ISBN)の無い版 = 会社の名前だけ表に書く
            RES[st] = dict(slug=pub, title=d["title"], hand=hand, ys=d.get("year_started"), t=t, pau=pau, porg=porg, rest=rest)
    if not part:
        print(f"  読み込み: 頁 {t1 - t0:.0f}秒・書誌 {t2 - t1:.0f}秒・決まり {t3 - t2:.0f}秒 / 判定 {time.time() - t3:.0f}秒", flush=True)
    return RES, env, F, P


KINDS = ["元の版が出ていない", "2つの版が混ざっている", "ほかの版が出ていない", "別の漫画が隠れている", "題や副題のちがう本が隠れている", "巻がそろわない版が出ていない"]


def classify(RES, P):
    """今の頁と比べて、間違いの種類ごとに {種類: [(stem, 種別, 版, 相手の版, 確かさ)]}"""
    ALL = set()
    for d in P.values():
        for e in d.get("editions") or []:
            ALL |= {x for x in shown_ids(e) if isinstance(x, str)}
    CAT = collections.defaultdict(list)
    for st, o in RES.items():
        d = P[st]
        T = [shown_ids(e) for e in d.get("editions") or []]
        for ty, j in o["t"].items():
            main, tabs, out = j["main"], j["tabs"], j["out"]
            same = [main] + [r for r, _ in tabs] + [r for r, w in out if w in ("巻がそろわない", "日付なし")]
            for k, e in enumerate(d.get("editions") or []):
                num = {}
                for r in same:
                    for b in r["b"]:
                        if k in on(b, T) and b["ym"]:
                            num.setdefault(b["num"], (b["ym"], id(r)))
                q = [num[n] for n in sorted(x for x in num if x)]
                # 巻の順に見て、後の巻が前の巻より14か月を超えて古い所が在り、そこで版が変わる = 混ざっている
                if any(q[i + 1][0] < q[i][0] - 14 and q[i + 1][1] != q[i][1] for i in range(len(q) - 1)):
                    CAT["2つの版が混ざっている"].append((st, ty, main, next((r for r in same if r is not main and any(k in on(b, T) for b in r["b"])), None), "確か"))
                    break
            sure = [(main, "確か")] + list(tabs)
            seen = [first(r) for r in same if share(r, T) >= .5 and first(r)]
            for r, c in sure:
                if share(r, T) < .5:
                    old = first(r) and seen and first(r) < min(seen) - 6
                    CAT["元の版が出ていない" if old else "ほかの版が出ていない"].append((st, ty, r, next((x for x in same if x is not r and share(x, T) >= .5), None if r is main else main), c))
            for r, w in out:
                if share(r, T) >= .5 or any(b["i"] in ALL for b in r["b"] if b["i"]):
                    continue
                if w == "巻がそろわない":
                    CAT["巻がそろわない版が出ていない"].append((st, ty, r, main, "元の版より前" if (first(r) or 99999) < (first(main) or 0) else ""))
                elif w.startswith("描いた人"):
                    CAT["別の漫画が隠れている"].append((st, ty, r, main, ""))
                elif w in ("題がちがう", "副題がちがう(別の本)", "番号のぶつかる別の本", "題に付く言葉のちがう部(別の本)"):
                    CAT["題や副題のちがう本が隠れている"].append((st, ty, r, main, w))
    return CAT


def desc(r):
    if r is None:
        return ""
    b = r["b"][0]
    n = sorted(r["n"])
    vs = ",".join(map(str, n[:6])) + ("…" + str(n[-1]) if len(n) > 6 else "")
    return f"{ymd(first(r)) or '日付なし'}〜{ymd(last(r))} {b['pn'][:14]} / {b['ln'][:24]} / {vs}巻 / 番号{'あり' if any(x['i'] for x in r['b']) else 'なし'}"


def tidy(n):
    """レーベル名の書き方を整える: 「Bell comics = ベルコミックス」→ 日本語の方 / [CHUKO COMICS] → 角かっこを取る / 小学館 (発売) → 小学館 / fukkan.com → 復刊ドットコム"""
    n = re.sub(r"\s*[(（]発売[)）]\s*$", "", n.strip())
    a = re.split(r"\s+=\s+", n)
    if len(a) == 2:
        n = next((x for x in a if re.search("[ぁ-ヶ一-龥]", x)), a[0])
    n = re.sub(r"^\[([^\]]+)\]", r"\1", n)
    n = re.sub(r"(?<=.)株式会社.*$", "", n)                    # 駒草出版株式会社ダンク出版事業部 → 駒草出版
    return "復刊ドットコム" if unicodedata.normalize("NFKC", n).lower() == "fukkan.com" else n


def fixed():
    """元の記録のレーベルの欄が、レーベルの名前ではない本(「5」など)の、目で直した名前 {ISBN: 名前}(data/seeds/edition-label-fix.tsv)。
    ほかの理由の直しは、タブの本と別の版の名前だった物なので使わない(タブの名前は、そのタブの本の記録から付ける)"""
    if not hasattr(fixed, "d"):
        fixed.d, p = {}, os.path.join(ROOT, "data", "seeds", "edition-label-fix.tsv")
        if os.path.exists(p):
            with open(p, encoding="utf-8") as f:
                fixed.d = {c[0]: c[1].strip() for c in (x.rstrip("\n").split("\t") for x in f) if len(c) > 7 and c[7] == "レーベルでない名前"}
    return fixed.d


def label(r, ty, m, both=False):
    """タブの名前 = 版の名前(年)。版の名前 = 本の題に書いてある「完全版」「新装版」など(6割以上の巻に在る時)、無ければレーベル、それも無い・「その他」などの時は会社の名前。
    年は出始めの年だけ(本棚がタブの名前で版を覚えるので、続きの巻が出ても名前が変わらないように)。both = 同じ名前のタブが2つになる時、レーベルも付ける"""
    b = max(r["b"], key=lambda x: (not GENERIC.match(x["ln"].strip()), x["i"] != ""))
    nm = tidy(next((fixed()[x["i"]] for x in r["n"].values() if fixed().get(x["i"])), "") or b["ln"])      # レーベルの名前を目で直した本(edition-label-fix)が在れば、その名前
    if GENERIC.match(nm):
        nm = tidy(next((x["pn"].strip() for x in r["b"] if x["pn"].strip()), "")) + {"bunkobon": " 文庫版", "wideban": " ワイド版", "kanzenban": " 完全版",
                                                                             "shinsoban": " 新装版", "aizoban": " 愛蔵版", "deluxe": " デラックス版"}.get(ty, "")
    c = collections.Counter(w for n in r["n"] for w in {w for x in r["b"] if x["num"] == n for w in x["edw"]})
    w = max(c, key=lambda k: (c[k], len(k), k), default="")      # 同じ数なら決まった順(動かすたびに名前が変わらないように)
    if w and c[w] >= .6 * len(r["n"]) and w not in unicodedata.normalize("NFKC", nm):
        nm = ("文庫 " if ty == "bunkobon" else "") + w + ("・" + nm if both and nm else "")
    return m._sep_edition_label("", nm, ty, [{"release_date": min((x["dt"] for x in r["n"].values() if x["dt"]), default="")}]).strip() or "別の版"


def names(j_, m):
    """1つの頁の新しいタブの名前。同じ名前が2つになったら、レーベルも付けて分ける {(種別, 組の番号): 名前}"""
    L = {(ty, k): r for ty, j in j_.items() for k, r in enumerate((r for r, c in j["tabs"] if c == "確か"), 1)}
    N = {q: label(r, q[0], m) for q, r in L.items()}
    c = collections.Counter(N.values())
    return {q: label(L[q], q[0], m, True) if c[n] > 1 else n for q, n in N.items()}


def mine(r, o):
    """その版の人が、頁の作者(原作を除く)に居るか = 2人の漫画家の本が1つの頁に混ざっている"""
    pa = o["pau"] - o["porg"] or o["pau"]                    # noqa: E501
    return any(near(p, q) for p in pa for b in r["b"] for q in b["au"])


LABPUB = {"花とゆめ": "白泉社", "サンコミックス": "朝日ソノラマ"}      # 元の記録の会社が発売元(集英社など)になっている、番号の無い古い本


def table(RES, env, P):
    """頁を作る道具が読む表の行: 元の記録の番号, 頁, 種別, 扱い(tab/hide/add/year/pub), 組, タブ名か理由, 確かさ → (行, 見送った頁)"""
    rows, hold = [], []
    non = unnumbered(P)
    for st, o in sorted(RES.items()):
        if o["hand"]:
            continue
        T = [shown_ids(e) for e in P[st].get("editions") or []]
        ys, n0, nms = [], len(rows), names(o["t"], env["m"])
        for ty, j in o["t"].items():
            keep = {id(b) for b in j["main"]["b"]} | {id(b) for b in j["cont"].values()} | {id(b) for b in j["stay"]}
            unsure = [(r, c) for r, c in j["tabs"] if c != "確か"]
            tk = taken(j)
            strong = ("廉価版", "アニメの絵の本・英訳など", "特装版", "手で足したタブに在る", ELSE, TWICE, ERASE)
            weak = [] if j.get("ruled") == "外す" else [w for r, w in j["out"] + unsure if w not in strong and not (w.startswith("描いた人") and not mine(r, o) and set(r["n"]) <= set(j["main"]["n"]) | set(j["cont"])) and any(id(b) not in keep and only_here(b, T, tk) and (b["i"] or (b["num"], b["dt"][:7])) not in j["xe"] for b in r["b"])]
            if weak:                                         # 今出ている本を、言い切れない理由で消すことになる頁は触らない(目で確かめる)
                hold.append((st, ty, weak[0]))
                continue

            def pubrow(g, B, ty=ty):                                # 番号(ISBN)の無い版は、頁を作る道具が会社を引けないので、ここに書く
                if B and not any(b["i"] for b in B):
                    nm = collections.Counter(b["pn"].strip() for b in B if b["pn"].strip()).most_common(1)
                    lb = collections.Counter(nz(b["ln"]) for b in B).most_common(1)[0][0]
                    own_ = next((v for k, v in LABPUB.items() if lb.startswith(nz(k))), None)
                    if nm:
                        rows.append(("-", st, ty, "pub", g, own_ or nm[0][0].replace("シユウエイシヤ", "集英社").replace("シュウエイシャ", "集英社"), ""))
            pubrow("", j["main"]["b"] + list(j["cont"].values()) + j["stay"])
            k = 0
            for r, c in j["tabs"]:
                if c == "確か":
                    k += 1
                    nm = nms[(ty, k)]
                    rows += [(b["mb"], st, ty, "tab", f"{ty}{k}", nm, c) for b in r["b"] if id(b) not in keep]
                    pubrow(f"{ty}{k}", r["b"])
            for r, w in j["out"] + [(r, "確かめ待ち: " + c) for r, c in unsure]:
                rows += [(b["mb"], st, ty, "hide", "", w, "") for b in r["b"] if id(b) not in keep]
            rows += [(b["mb"], st, ty, "add", "", "別の行に分かれた記録", "") for b in j["main"]["b"] + list(j["cont"].values()) if b.get("other")]
            rows += [(b["mb"], st, ty, "add", "", "元の記録に無い本", "") for b in {id(b): b for b in j["main"]["b"] + list(j["cont"].values()) + j["stay"]}.values() if b["out"]]
            out_y = [x["ym"] for x in list(j["main"]["n"].values()) + [x for r, c in j["tabs"] if c == "確か" for x in r["n"].values()] if x["ym"]]
            if j["y0"] and out_y and (j["y0"] - 1) // 12 < (min(out_y) - 1) // 12:
                ys.append((j["y0"] - 1) // 12)
        if len(rows) > n0:
            for ty, X in o.get("rest", {}).items():
                pubrow("", X, ty)
        if ys:                                               # 出さない古い本(特装版だけの初版など)が、漫画の始まりの年
            rows.append(("-", st, "", "year", "", str(min(ys)), ""))
        if len(rows) > n0:                                   # 番号の無い本: 同じ行の本が別のタブへ移ると1巻に化けるので、出さないと書く
            rows += [(mb, st, ty, "hide", "", "番号の記録が無い本", "") for ty, _, _, mb in non.get(st, ())]
    return rows, hold


def unnumbered(P):
    """2巻以上の漫画の、番号の記録が無くて今も出ていない本 {頁: [(種別, ISBN, 日付, 元の記録の番号)]}"""
    d, T = collections.defaultdict(list), {}
    for st, ty, i, dt, mb in NON:
        if st not in T:
            T[st] = [shown_ids(e) for e in P[st].get("editions") or []]
        if not on({"i": i, "num": None, "dt": str(dt or "")}, T[st]):
            d[st].append((ty, i, dt, mb))
    return d


def ledger(RES, P, rows, hold):
    """元の記録に在るのに、今の頁に出ていない本を1冊ずつ「どう扱うか」に分けて数える。理由の無い本が残らないことを確かめる"""
    T = {(r[1], r[0]): (r[3], r[5]) for r in rows}
    held, c, why = {(st, ty) for st, ty, _ in hold}, collections.Counter(), collections.Counter()
    for st, o in RES.items():
        sh = [shown_ids(e) for e in P[st].get("editions") or []]
        for ty, j in o["t"].items():
            done, new = set(), {id(b) for b in list(j["main"]["n"].values()) + list(j["cont"].values())}
            for b in [b for r in j["R"] for b in r["b"] + r["stray"]]:
                if id(b) in done or on(b, sh):
                    continue
                done.add(id(b))
                t = T.get((st, b["mb"]))
                k = ("手で決めた頁" if o["hand"] else "確かめ待ちの頁" if (st, ty) in held else "表で新しく出す" if t and t[0] in ("tab", "add") or not t and id(b) in new
                     else "理由を書いて出さない" if t else "同じ巻の別の記録")
                c[k] += 1
                if k == "理由を書いて出さない":
                    why[t[1]] += 1
    n = sum(map(len, unnumbered(P).values()))
    if n:
        c["番号の記録が無い本(総集編・番外編など。巻が決められない)"] = n
    return c, why


AUDIT = os.path.join(ROOT, "docs", "production-diagnostics", "edition-runs-missing.tsv")


def lists(RES, P, CAT, hold):
    """間違いの候補を1つの一覧に書く(月次の点検 #44 と、直す前の確かめに使う)"""
    L = []
    for k in KINDS:
        for st, ty, r, m, c in CAT.get(k, []):
            L.append((k, st, RES[st]["title"], ty, desc(r), desc(m), c, RES[st]["hand"]))
    for st, ty, w in hold:
        L.append(("確かめ待ち(今出ている本が消えるので見送り)", st, RES[st]["title"], ty, "", "", w, ""))
    for st, ty, n in MK:
        L.append(("番号の記録が無い本が並ぶ頁(比べられない)", st, P[st]["title"], ty, f"{n}冊", "", "", ""))
    md = BF.madb()
    for st, v in unnumbered(P).items():
        for ty in sorted({x[0] for x in v}):
            q = [x for x in v if x[0] == ty]
            L.append(("番号の記録が無い本(総集編・番外編など。巻が決められない)", st, P[st]["title"], ty, f"{len(q)}冊 " + " / ".join(f"{str(d or '')[:7]} {(md.get(mb) or ('',) * 5)[4][:30]}" for _, _, d, mb in q[:3]), "", "", ""))
    L.sort(key=lambda x: (x[0], x[1], x[3], x[4]))
    with open(AUDIT, "w", encoding="utf-8", newline="\n") as f:
        f.write("種類\t頁\t題\t種別\t出ていない版\t今出ている版\t確かさ\t手で決めた頁\n")
        for x in L:
            f.write("\t".join(str(z or "").replace("\t", " ").replace("\n", " ") for z in x) + "\n")
    return len(L)


MK = []                                                     # 番号の記録が無い本が並ぶので、比べられなかった (頁, 種別, 冊数)
NON = []                                                    # 2巻以上の漫画の、番号の無い本(総集編・番外編・元の版の番号の書き落としなど) (頁, 種別, ISBN, 日付, 元の記録の番号)


def plan(a):
    t0 = time.time()
    RES, env, P = compute_all()
    pickle.dump(RES, open(os.path.join(W, "res.pkl"), "wb"), protocol=5)
    CAT = classify(RES, P)
    print(f"同じ種類の版が2つ以上ある頁 {len(RES)}(手で決めた頁 {sum(bool(o['hand']) for o in RES.values())})")
    for k in KINDS:
        v = CAT.get(k, [])
        w = [x for x in v if not RES[x[0]]["hand"]]
        c = collections.Counter(x[4] for x in w)
        print(f"  {k}: {len(w)}件 {len({x[0] for x in w})}頁 {dict(c.most_common(6))}(別に、手で決めた頁 {len({x[0] for x in v}) - len({x[0] for x in w})})")
    pickle.dump(dict(CAT), open(os.path.join(W, "cat.pkl"), "wb"), protocol=5)
    rows, hold = table(RES, env, P)
    c, why = ledger(RES, P, rows, hold)
    print(f"元の記録に在るのに今の頁に出ていない本 {sum(c.values())}冊 = {dict(c.most_common())}")
    print(f"  出さない理由 {dict(why.most_common())}")
    print(f"候補の一覧 {lists(RES, P, CAT, hold)}行 → {os.path.relpath(AUDIT, ROOT)}")
    pickle.dump(hold, open(os.path.join(W, "hold.pkl"), "wb"))
    old = open(SEED, encoding="utf-8").read().splitlines()[1:] if os.path.exists(SEED) else []
    p = SEED if a.write else os.path.join(W, "edition-runs.tsv")
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write("元の記録\t頁\t種別\t扱い\t組\tタブ名か理由\t確かさ\n")
        for r in rows:
            f.write("\t".join(str(x).replace("\t", " ") for x in r) + "\n")
    back = unexclude(rows, env, {o["slug"]: st for st, o in RES.items()}, a.write)
    print(f"前に「別の版の番号」として外した巻のうち、自分のタブに入った物 {len(back)}冊 {len({x for x, _ in back})}頁 → 外す一覧から{'消した' if a.write else '消す(試し作りの写しだけ)'}")
    new = {"\t".join(str(x).replace("\t", " ") for x in r) for r in rows}
    ch = sorted({x.split("\t")[1] for x in new ^ set(old)})     # 前の表と行のちがう頁 = 作り直す頁
    with open(os.path.join(W, "changed.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(ch) + "\n")
    print(f"今使っている表({len(old)}行)と行のちがう頁 {len(ch)} → {os.path.relpath(os.path.join(W, 'changed.txt'), ROOT)}")
    c = collections.Counter(r[3] for r in rows)
    print(f"表 {len(rows)}行 {dict(c)} → {os.path.relpath(p, ROOT)} / 今出ている本が消えるので見送った頁 {len({x[0] for x in hold})} {dict(collections.Counter(x[2] for x in hold))} / {time.time() - t0:.0f}秒")


# ================================================================ 6. 試しに作って、今の頁と比べる(本番のデータには書かない)
def _build(a):
    """頁を作る道具を、出力先だけ .cache の中に替えて動かす(1つの処理が受け持つ分)"""
    from pathlib import Path
    _fast_yaml()
    os.environ["MANGAL_EDITION_RUNS"] = a.table
    if os.path.exists(TRYVEX):
        os.environ["MANGAL_VOLUME_EXCLUDE"] = TRYVEX
    p = os.path.join(ROOT, "scripts", "_promote-bulk-v2.py")
    sys.argv = [p, "--only-file", a.stems]
    s = importlib.util.spec_from_file_location("_pmb", p)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    m.OUT_DIR = Path(a.out)
    t0 = time.time()
    m.main()
    print(f"作る所 {time.time() - t0:.0f}秒")
    print("表の使われた数", m._EDITION_RUNS_STAT, flush=True)
    sys.stderr.flush()
    os._exit(0)                                            # 作り終えた後に居座ることがある(Windows)ので、ここで終える


def trial(a):
    """表の案で変わる頁を .cache/edition-runs/out1 に作る。比べる相手は今の頁(data/manga.v2)= 表が無ければ同じ物ができる(人気の順位の数字だけは日々変わる)。
    ★1つの処理が約3GB使う = 同時に4つまで(8つで MemoryError になった)"""
    import subprocess
    t0 = time.time()
    tb = os.path.join(W, "edition-runs.tsv")
    with open(tb, encoding="utf-8") as f:
        next(f)
        stems = sorted({ln.split("\t")[1] for ln in f})
    if a.stems:
        stems = open(a.stems, encoding="utf-8").read().split()
    if a.limit:
        import random
        random.seed(a.limit)
        stems = sorted(random.sample(stems, min(a.limit, len(stems))))
    with open(os.path.join(W, "stems.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(stems) + "\n")
    d = os.path.join(W, "out1")
    os.makedirs(d, exist_ok=True)
    for x in stems:
        if os.path.exists(os.path.join(d, x + ".yml")):
            os.remove(os.path.join(d, x + ".yml"))
    ps, n = [], min(a.jobs, 4, len(stems))
    for i in range(n):
        sf = os.path.join(W, f"out1-{i}.txt")
        with open(sf, "w", encoding="utf-8") as f:
            f.write("\n".join(stems[i::n]) + "\n")
        lg = open(os.path.join(W, f"out1-{i}.log"), "w", encoding="utf-8")
        ps.append(subprocess.Popen([sys.executable, os.path.abspath(__file__), "_build", "--stems", sf, "--out", d, "--table", tb], stdout=lg, stderr=lg, cwd=ROOT))
    rc = [p.wait() for p in ps]
    print(f"作った頁 {sum(os.path.exists(os.path.join(d, x + '.yml')) for x in stems)}/{len(stems)} 終わり方{rc} {time.time() - t0:.0f}秒")


AUTO = "試し作り: "


def problems(x, y, o):
    """今の頁 x と試しに作った頁 y を比べて、変になった理由(無ければ空)"""
    vols = lambda d: [(e, v) for e in d.get("editions") or [] for w in [e] + (e.get("versions") or []) for v in w.get("volumes") or []]  # noqa: E731
    ids = lambda d: [str(v["isbn13"]) for _, v in vols(d) if v.get("isbn13")]  # noqa: E731
    al = lambda d: set(ids(d)) | {str(z.get("isbn13")) for _, v in vols(d) for z in v.get("variants") or []}  # noqa: E731
    nob = lambda d, k: {(v.get("number"), str(v.get("release_date") or "")[:7]) for _, v in vols(d) if k or not v.get("isbn13")}  # noqa: E731
    fine, fn = set(), set()
    for j in o["t"].values():
        for r, w in j["out"]:
            if w in ("廉価版", "アニメの絵の本・英訳など", TWICE, ERASE) or w.startswith("描いた人") and not mine(r, o) or j.get("ruled") == "外す" and w == "目で見て別の本と決めた":
                fine |= {b["i"] for b in r["b"]}
                fn |= {(b["num"], b["dt"][:7]) for b in r["b"]}
    out = []
    if set(ids(x)) - al(y) - fine or nob(x, False) - nob(y, True) - fn:
        out.append("今出ている本が消える")
    d = lambda p: {i for i, c in collections.Counter(ids(p)).items() if c > 1}  # noqa: E731
    if d(y) - d(x):
        out.append("同じ本が2か所に出る")
    if {e.get("type") for e in x["editions"]} - {e.get("type") for e in y["editions"]} - {"deluxe"}:
        out.append("版の種類が無くなる")
    nm = [e.get("label") for e in y["editions"]]
    if len(nm) != len(set(nm)) and len({e.get("label") for e in x["editions"]}) == len(x["editions"]):
        out.append("同じ名前のタブが2つ")

    def rev(p):                                              # 後の番号の本が、前の番号の本より14か月を超えて古い所の数
        n = 0
        for e in p["editions"]:
            q = [ym(v.get("release_date")) for v in sorted((v for v in e["volumes"] if isinstance(v.get("number"), (int, float))), key=lambda v: v["number"])]
            q = [z for z in q if z]
            n += sum(q[i + 1] < q[i] - 14 for i in range(len(q) - 1))
        return n
    if rev(y) > rev(x):
        out.append("番号の順と日付の順が合わない所が増える")
    if (y.get("year_started") or 9999) > (x.get("year_started") or 9999) and not (set(ids(x)) & fine or nob(x, False) & fn):
        out.append("始まりの年が後になる")
    dated = lambda e: any(v.get("release_date") for v in e.get("volumes") or [])  # noqa: E731
    if any(dated(e) for e in x["editions"]) and (not any(dated(e) for e in y["editions"]) or (y.get("year_started") or 0) > (x.get("year_started") or 0) and not dated(y["editions"][0])
                                                 or (y.get("year_started") or 0) > (x.get("year_started") or 0) and any(e.get("type") == "standard" and not dated(e) for e in y["editions"])):
        out.append("日付の分かる版が無くなって始まりの年が決まらない")
    who_ = lambda p: sorted(z["name"] for k in ("authors", "original_authors") for z in p.get(k) or [])  # noqa: E731
    if who_(x) != who_(y):
        out.append("作者の書き方が変わる")
    if x.get("status") != y.get("status"):
        out.append("完結か連載中かが変わる")
    if any(x.get(k) and not y.get(k) for k in ("magazine", "demographic", "publisher", "year_started", "genres")):
        out.append("連載誌などの情報が消える")
    return out


def check(a):
    """試しに作った頁(out1)を今の頁と比べ、変になった頁は「そのまま」として data/seeds/edition-runs-rulings.tsv に書く(次の plan から表に入らない)"""
    import _pages_fast as PF
    RES = pickle.load(open(os.path.join(W, "res.pkl"), "rb"))
    old = open(RULED, encoding="utf-8").read().splitlines() if os.path.exists(RULED) else ["# 頁\t種別\t判定\t理由"]
    if a.reset:
        old = [x for x in old if AUTO not in x]
    done, c, n = {tuple(x.split("\t")[:2]) for x in old if "\tそのまま\t" in x}, collections.Counter(), 0
    own, more = owners(pages()), collections.defaultdict(set)
    ids = lambda d: set(owners({"": d or {}}))  # noqa: E731
    now, new = (lambda st: PF._read(os.path.join(ROOT, "data", "manga.v2", st + ".yml"))), (lambda st: PF._read(os.path.join(W, "out1", st + ".yml")))
    stems = open(os.path.join(W, "stems.txt"), encoding="utf-8").read().split()
    for st in stems:
        for i in ids(new(st)) - ids(now(st)):
            more[i].add(st)
    for st in stems:
        x, y, o = now(st), new(st), RES.get(st)
        if not x or not o or o["hand"]:
            continue
        n += 1
        w = problems(x, y, o) if y else ["頁ができない"]
        if any((own.get(i, set()) | more[i]) - {st} for i in ids(y) - ids(x)):
            w.append("別の頁に出ている本が増える")
        c.update(w)
        if w:                                                # 目で「版」と決めた頁でも、作ってみて変になったら触らない(印は1つの種別に1行だけ)
            old = [z for z in old if z.split("\t")[0] != st or "\tそのまま\t" in z or ":" in (z.split("\t") + [""] * 3)[2]]      # 本ごとの判定(同じ:M… など)は残す
            old += [f"{st}\t{ty}\tそのまま\t{AUTO}{'・'.join(w)}" for ty in o["t"] if (st, ty) not in done]
    with open(RULED, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(old) + "\n")
    print(f"試しに作った {n}頁のうち、変になった頁 {len({x.split(chr(9))[0] for x in old if AUTO in x})} {dict(c.most_common())} → {os.path.relpath(RULED, ROOT)}")


def refresh(a):
    """元の記録が変わった後(月次)に、集め直し → 案 → 試し作り → 変になる頁を外す → 案、まで続けて行う。表は --write の時だけ書く"""
    class A:
        write, stems, limit, jobs, reset = False, None, 0, 4, True
    if not a.no_scan:
        scan()
    A.reset = True
    open(RULED, "a", encoding="utf-8").close()
    L = [x for x in open(RULED, encoding="utf-8").read().splitlines() if AUTO not in x]      # 前に止めた頁も、もう一度試す
    with open(RULED, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(L) + "\n")
    plan(A)
    trial(A)
    check(A)
    A.write = a.write
    plan(A)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["scan", "plan", "try", "check", "refresh", "_build"])
    ap.add_argument("--write", action="store_true", help="data/seeds/edition-runs.tsv に書く(ユーザの Go の後だけ)")
    ap.add_argument("--limit", type=int, default=0, help="try: 無作為に N 頁だけ")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--reset", action="store_true", help="check: 前の試し作りで止めた頁の印を消してから付け直す")
    ap.add_argument("--no-scan", action="store_true", help="refresh: 元の記録の集め直しをしない")
    ap.add_argument("--stems")
    ap.add_argument("--out")
    ap.add_argument("--table")
    a = ap.parse_args()
    {"scan": lambda: scan(a.stems), "plan": lambda: plan(a), "try": lambda: trial(a), "check": lambda: check(a), "refresh": lambda: refresh(a), "_build": lambda: _build(a)}[a.cmd]()


if __name__ == "__main__":
    main()
