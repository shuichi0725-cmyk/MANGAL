#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Kindle版ASIN 収穫(Creators API・作者名で一括)。2026-11-21 試行版。

流れ: 作者名で KindleStore を searchItems(1回10件・1検索最大100件=itemPage<=10)
      → 自サイトのその作者の頁の巻(isbn13あり)と 題+巻番号+発売日 で照合 → 候補を書く。
      ★seed(data/seeds/kindle-asin.jsonl)へは書かない(apply は別・ユーザGO後)。

使い方:
  python scripts/_kindle-asin-harvest.py trial [--n 10] [--seed 1121]   # 作者を50音・年代で散らして選び試行
  python scripts/_kindle-asin-harvest.py author "<作者名>"              # 1人だけ
  python scripts/_kindle-asin-harvest.py harvest [--max-pages N]        # ★本番収穫(全頁・続きから・予算/429で自然停止)
  python scripts/_kindle-asin-harvest.py status                         # 進み具合
出力: .cache/kindle-asin/<run>/ items.jsonl(取れたKindle版) / match.tsv(照合) / report.txt
鍵: .env の AMAZON_CREATORS_CLIENT_ID / AMAZON_CREATORS_SECRET。 ★12秒/回・24時間の回数上限なし(既定 KINDLE_ASIN_BUDGET=0)・200以外1回で即停止(2026-11-25 ユーザ指定を既定に)。 台帳 .cache/kindle-asin/calls.log
"""
import os, re, sys, json, time, random, argparse, unicodedata, datetime, urllib.request, urllib.error
from collections import defaultdict, Counter

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, ".cache", "kindle-asin")
os.makedirs(CACHE, exist_ok=True)
CALLS = Counter()


# ---------------- API ----------------
def _env():
    kv = {}
    for ln in open(os.path.join(ROOT, ".env"), encoding="utf-8"):
        if "=" in ln:
            k, v = ln.strip().split("=", 1)
            kv[k] = v.strip().strip('"').strip("'")
    return kv


def _post(url, body, h, with_headers=False):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", **h})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            out = (r.status, r.read().decode("utf-8", "replace"), dict(r.headers))
    except urllib.error.HTTPError as e:
        out = (e.code, e.read().decode("utf-8", "replace"), dict(e.headers or {}))
    return out if with_headers else out[:2]


_TOK = os.path.join(CACHE, "token.json")


def _token():
    try:
        d = json.load(open(_TOK))
        if d["exp"] > time.time() + 60:
            return d["t"]
    except Exception:
        pass
    kv = _env()
    st, t = _post("https://api.amazon.co.jp/auth/o2/token",
                  {"grant_type": "client_credentials", "client_id": kv["AMAZON_CREATORS_CLIENT_ID"],
                   "client_secret": kv["AMAZON_CREATORS_SECRET"], "scope": "creatorsapi::default"}, {})
    if st != 200:
        raise SystemExit(f"token HTTP {st}: {t[:200]}")
    d = json.loads(t)
    json.dump({"t": d["access_token"], "exp": time.time() + int(d.get("expires_in", 3600))}, open(_TOK, "w"))
    return d["access_token"]


_last = [0.0]
# ★2026-11-21 ユーザ「一番まずいのはやりすぎて使えなくなること」= 安全側に倒す3点:
#   ①間隔 2.0秒(公表上限 1TPS の半分) ②回数の台帳(直近24時間・プロセスをまたいで数える)で 1日の予算を超えたら止める
#     (2026-11-21 ユーザ裁定 8,000回=公表の初期上限 8,640/日の手前。 30日目以降は売上連動で下がり得る→429即停止で守る)
#   ③429 が1回でも出たら取り直さずに即停止(その日は終わり)・非200が5回続いたら停止。
# ★2026-11-21 実測で確定した枠の形(ユーザ指摘「8640/日=10秒に1回を24時間」):
#   枠は「10秒に1単位ずつ戻る」桶で、 getItems は**冊数ぶん**数える(10冊まとめ=10単位)。
#   15:40(冊数換算 約7,200で429)→ 18:18 再開 → 18:39 に約970単位で再び429 = 休んだ約3時間で戻った約1,070単位とほぼ一致。
#   → 叩く間隔を「単位×11秒」(戻りより少し遅く)にすれば、 1日中流しても桶は減らない。
# ★2026-11-23 見直し(ユーザ相談「止まる法則が謎」): 公式 api-rates = 「1回の呼び出し=1 transaction」(getItems は10冊でも1回)・
#   TPD は最初の30日 8,640、以後は直近30日の売上で毎日更新。 台帳9,700回の照合で 429 時点の「直近24時間の呼出数」が
#   11/22 約6,400 → 11/23 2,839〜2,893 に揃って下がっていた = 直近24時間の回数で切る TPD(売上連動で縮小中)。
#   上の「10秒に1単位戻る桶/getItemsは冊数」は誤り(休むと24時間前の分が抜けて空くだけ)。
#   → 間隔は呼び出し1回につき PACE 秒(ユーザ裁定 15秒で試す)+ 直近24時間の呼出数が予算に達したら 429 を待たずに休む。
PACE_PER_UNIT = float(os.environ.get("KINDLE_ASIN_PACE", "12"))  # ★2026-11-25 ユーザ指定 12秒(既定に焼いた)
PACE = PACE_PER_UNIT
# ★2026-11-21 ユーザ裁定 A: 24時間の予算チェックは既定で外す(0=無効)。 守りは「単位×11秒の間隔(=戻る速さより遅い)」+「429で即停止」。
#   使いたい時は KINDLE_ASIN_BUDGET=<単位> で有効化(単位=getItemsは冊数)。
DAILY_BUDGET = int(os.environ.get("KINDLE_ASIN_BUDGET", "0"))  # ★2026-11-25 ユーザ「総計をみて開始しないので修正して」= 既定は上限なし(0=無効)。
#   旧既定2700のまま起動すると直近24時間の総数だけ見て何時間も休み、始まらなかった。守りは間隔+200以外1回で即停止
_429LOG = os.path.join(CACHE, "throttle-429.jsonl")  # 429/403 の見出し・本文・その時の直近24時間回数(上限の推移を追う)
_LEDGER = os.path.join(CACHE, "calls.log")  # 1行1呼び出し: epoch秒 op status
_bad = [0]
_next_ok = [0.0]  # 次に叩いてよい時刻(前回の単位数 × PACE_PER_UNIT 後)
# ★2026-11-22 ユーザ裁定: 「429 が出るまで1秒間隔、出たら 10.2秒間隔で電子・紙問わず回す」。
#   FAST=1 の間は種別・冊数に関係なく1秒。 429 が出たら FAST=0 にして 10.2秒/回(冊数で掛けない)へ落とし、
#   その1件は少し待って取り直す。 落とした後にもう一度 429 が出たら、 従来どおり即停止。
MODE = {"fast": os.environ.get("KINDLE_ASIN_FAST", "0") == "1", "slow_pace": 10.2, "fast_pace": 1.0}


def _units(op, body):
    return 1  # 公式: getItems は10冊まとめても1 transaction


def _used_24h():
    now = time.time()
    try:
        tot = 0
        for ln in open(_LEDGER, encoding="utf-8"):
            p_ = ln.split()
            if len(p_) > 1 and p_[1] != "wait" and now - float(p_[0]) < 86400:
                tot += 1  # 呼び出し回数で数える(公式どおり。 旧4列目の冊数は使わない)
        return tot
    except FileNotFoundError:
        return 0


def _wait_budget():
    """直近24時間の呼出数が予算に達していたら、24時間前の分が抜けて空くまで休む(429を待たない)。 STOP札は休み中も見る。"""
    announced = False
    while True:
        now = time.time()
        ts = []
        try:
            for ln in open(_LEDGER, encoding="utf-8"):
                p_ = ln.split()
                if len(p_) > 1 and p_[1] != "wait" and now - float(p_[0]) < 86400:
                    ts.append(float(p_[0]))
        except FileNotFoundError:
            return
        if len(ts) < DAILY_BUDGET:
            return
        ts.sort()
        until = ts[len(ts) - DAILY_BUDGET] + 86400 + 5
        if not announced:
            print(f"[{time.strftime('%H:%M')}] 直近24時間 {len(ts)} 回 = 予算 {DAILY_BUDGET} → "
                  f"{time.strftime('%H:%M', time.localtime(until))} まで休む(429を待たない)", flush=True)
            announced = True
        if os.path.exists(os.path.join(CACHE, "harvest", "STOP")):
            raise SystemExit("休み中に STOP 札を見て停止")
        with open(_LEDGER, "a", encoding="utf-8") as f:  # 二重起動ガード用の生存印(回数には数えない)
            f.write(f"{now:.0f} wait 0 0\n")
        time.sleep(min(60, max(1, until - now)))


def call(op, body):
    if DAILY_BUDGET:
        _wait_budget()
    w = _next_ok[0] - time.time()
    if w > 0:
        time.sleep(w)
    u = _units(op, body)
    body = {"marketplace": "www.amazon.co.jp", "partnerTag": "mangal08-22", **body}
    _last[0] = time.time()
    hd = {}
    try:
        st, t, hd = _post(f"https://creatorsapi.amazon/catalog/v1/{op}", body,
                          {"Authorization": "Bearer " + _token(), "x-marketplace": "www.amazon.co.jp"}, with_headers=True)
    except Exception as e:  # 通信エラーも1回と数える
        st, t = 0, f"{type(e).__name__}: {getattr(e, 'reason', e)}"  # ★11/26: 理由も残す(旧=型名だけで原因が追えなかった)
    CALLS[op] += 1
    CALLS["units"] += u
    # ★2026-11-22 確定: 10.2秒/回(冊数で掛けない)で54分・126回目に429 = 冊数換算369単位 > 戻り約320単位。
    #   = getItems は冊数で数えられる。 既定(FAST=0)は「単位×11秒」(11/21夜〜16時間429なしの実績)に戻す。
    # ★2026-11-22 ユーザ裁定: 検索=10.2秒・紙照会(10冊)=101秒(=冊数×10.1秒)。
    _next_ok[0] = time.time() + (MODE["fast_pace"] if MODE["fast"] else u * PACE_PER_UNIT)  # ★11/22 16:26 10.2/101秒は3時間で429 → 実績のある 11秒/単位に戻す
    with open(_LEDGER, "a", encoding="utf-8") as f:
        f.write(f"{time.time():.0f} {op} {st} {u}\n")
    if st in (429, 403):
        with open(_429LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps({"at": time.strftime("%Y-%m-%d %H:%M:%S"), "status": st, "op": op,
                                "used_24h": _used_24h(), "pace": PACE_PER_UNIT, "headers": hd, "body": t[:2000]},
                               ensure_ascii=False) + "\n")
        ra = hd.get("Retry-After") or hd.get("retry-after")
        if ra:
            print(f"[{time.strftime('%H:%M:%S')}] 429 Retry-After={ra}", flush=True)
    if st == 429:
        if MODE["fast"] and os.environ.get("KINDLE_ASIN_STOP_ON_429") == "1":
            raise SystemExit(f"429(1秒間隔で枠切れ)= 即停止(KINDLE_ASIN_STOP_ON_429)。 本文: {t[:200]}")
        if MODE["fast"]:
            MODE["fast"] = False
            print(f"[{time.strftime('%H:%M:%S')}] 429 → 1秒間隔をやめて {MODE['slow_pace']}秒間隔へ(この1件は60秒待って取り直す)", flush=True)
            time.sleep(60)
            _next_ok[0] = 0.0
            return call(op, {k: v for k, v in body.items() if k not in ("marketplace", "partnerTag")})
        raise SystemExit(f"429 = 取り直さずに即停止(直近24時間 {_used_24h()} 回・記録 {_429LOG})。 本文: {t[:200]}")
    if st == 403:
        raise SystemExit(("403 AssociateNotEligible = 直近30日の売上条件(適格売上10件)を外れた=資格切れ。売上が戻れば数日で自動復旧"
                          if "AssociateNotEligible" in t else f"403 = 停止して調べる。 本文: {t[:200]}"))
    _bad[0] = 0 if st == 200 else _bad[0] + 1
    # ★2026-11-25 ユーザ裁定「エラー出たらすぐ止める」: KINDLE_ASIN_STOP_ON_ANY_ERROR=1 なら 200 以外(通信エラー含む)1回で停止
    if _bad[0] >= (1 if os.environ.get("KINDLE_ASIN_STOP_ON_ANY_ERROR", "1") == "1" else 5):  # ★既定=1(2026-11-25 焼いた)
        raise SystemExit(f"200 以外で停止(連続{_bad[0]}回・最後 HTTP {st}{'=通信エラー' if st == 0 else ''})= 停止して調べる。 {t[:200]}")
    try:
        return st, json.loads(t)
    except Exception:
        return st, {"raw": t[:300]}


RES = ["itemInfo.title", "itemInfo.byLineInfo", "itemInfo.contentInfo", "itemInfo.classifications"]
# ★2026-11-21 ユーザ「一緒に取れる情報を捨てて取り直すことがあった」→ 取得前に全項目を調査して、価格・在庫(offersV2=
#   静的表示禁止・規約上1時間)以外は全部取る。 成人判定(productInfo.isAdultProduct)・ジャンル売り場(browseNodes)・
#   役割つき著者(byLineInfo)・頁数/紙の発売日/電子の配信日(contentInfo/productInfo)・書影URL(images=手元だけ・公開しない)。
FULL = ["browseNodeInfo.browseNodes", "browseNodeInfo.browseNodes.ancestor", "browseNodeInfo.browseNodes.salesRank",
        "browseNodeInfo.websiteSalesRank", "images.primary.large", "images.variants.large",
        "itemInfo.byLineInfo", "itemInfo.classifications", "itemInfo.contentInfo", "itemInfo.contentRating",
        "itemInfo.externalIds", "itemInfo.features", "itemInfo.manufactureInfo", "itemInfo.productInfo",
        "itemInfo.technicalInfo", "itemInfo.title", "itemInfo.tradeInInfo", "parentASIN"]
RAW_DIR = os.path.join(CACHE, "raw")
os.makedirs(RAW_DIR, exist_ok=True)
_CAMPAIGN = re.compile(r"キャンペーン|ポイント|クーポン|セール|まとめ買い|まとめ|Custom Stores|Experiment|Mystery|Offer|"
                       r"CompMatch|スタンプ|チャレンジ|円以下|_delete|\d{4}年|manga \d", re.I)


def _chain(bn):
    out = []
    while bn:
        out.append(bn.get("displayName", ""))
        bn = bn.get("ancestor")
    return out


def strip_item(it):
    """生の応答から販促用の売り場分類(1件80KB の大半)だけ落とす。 他は全部残す。"""
    bi = it.get("browseNodeInfo") or {}
    if not bi:
        return it
    keep = [b for b in bi.get("browseNodes") or [] if not any(_CAMPAIGN.search(x) for x in _chain(b))]
    return {**it, "browseNodeInfo": {**bi, "browseNodes": keep}}


def save_raw(kind, req, st, d, slug=None):
    """生の応答を .cache/kindle-asin/raw/YYYYMM.jsonl.gz へ追記(取り直し防止の一次保存)。"""
    import gzip
    d2 = d
    if isinstance(d, dict):
        for key in ("searchResult", "itemsResult"):
            if isinstance(d.get(key), dict) and d[key].get("items"):
                d2 = {**d, key: {**d[key], "items": [strip_item(x) for x in d[key]["items"]]}}
    rec = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "kind": kind, "slug": slug, "req": req, "status": st, "resp": d2}
    with gzip.open(os.path.join(RAW_DIR, time.strftime("%Y%m") + ".jsonl.gz"), "at", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def kindle_by_author(name):
    """→ (items, total, capped)。 1検索最大100件。"""
    items, total = [], None
    for page in range(1, 11):
        st, d = call("searchItems", {"author": name, "searchIndex": "KindleStore", "itemCount": 10,
                                     "itemPage": page, "resources": RES})
        if st != 200:
            print(f"   searchItems HTTP {st} {str(d)[:160]}")
            break
        sr = d.get("searchResult") or {}
        total = sr.get("totalResultCount", total)
        its = sr.get("items") or []
        for it in its:
            ii = it.get("itemInfo") or {}
            items.append({
                "asin": it["asin"],
                "title": (ii.get("title") or {}).get("displayValue", ""),
                "date": ((ii.get("contentInfo") or {}).get("publicationDate") or {}).get("displayValue", "")[:10],
                "binding": ((ii.get("classifications") or {}).get("binding") or {}).get("displayValue", ""),
                "authors": [c.get("name") for c in ((ii.get("byLineInfo") or {}).get("contributors") or [])],
            })
        if len(its) < 10:
            break
    return items, total, (total or 0) > len(items)


# ---------------- 自サイト ----------------
_PAT_VOL = re.compile(r"- number: (\S+)\n(?:\s+\w+:.*\n)*?\s+isbn13: '?(\d{13})'?\n(?:\s+(?!- )\w+:.*\n)*?\s+release_date: '?([\d-]*)'?")


def load_pages():
    """作者名 → [{slug,title,vols:[(number,isbn13,date)]}]"""
    by = defaultdict(list)
    d = os.path.join(ROOT, "data", "manga.v2")
    for f in os.listdir(d):
        if not f.endswith(".yml"):
            continue
        s = open(os.path.join(d, f), encoding="utf-8").read()
        m = re.search(r"^title: (.*)$", s, re.M)
        yr = re.search(r"^year_started: (\d+)", s, re.M)
        names = re.findall(r"^- name: (.*)$", s.split("\noriginal_authors:")[0], re.M)
        vols = []
        for num, isbn, dt in _PAT_VOL.findall(s):
            try:
                vols.append((float(num), isbn, dt))
            except ValueError:
                pass
        if not vols or not m:
            continue
        rec = {"slug": f[:-4], "title": m.group(1).strip().strip("'\""), "year": int(yr.group(1)) if yr else None,
               "kana": (re.search(r"^title_kana: (.*)$", s, re.M) or [None, ""])[1], "vols": vols}
        for n in names:
            by[n.strip().strip("'\"")].append(rec)
    return by


# ---------------- 照合 ----------------
# ★2026-12-20 異体字(川﨑⇔川崎型で作者照合が外れていた)。 両側に同じく掛ける。
_ITAIJI = str.maketrans("﨑髙德邊邉濵澤齋齊槇櫻嶋冨黑條眞彌遙ヶヵ", "崎高徳辺辺浜沢斎斉槙桜島富黒条真弥遥ケカ")
# ★2026-12-23 題の中のふりがな=「2.5次元の誘惑(リリサ)」「しょせん他人事(ひとごと)ですから」(NDL/MADB の題の書き方)。
#   Amazon の題には無いので、検索も照合も外れて 205作のうち187作が Kindle 0 だった → 検索語と照合の両方から外す。
#   版や別の本を表す語のカッコは外さない。
_RUBY = re.compile(r"(?<=[^\s(（])[(（](?!(?:スペシャル|カラー|フルカラー|モノクロ|ワイド|デラックス|コミック|コミックス|マンガ|まんが|"
                   r"リメイク|セレクト|アンコール|ノベル|オフィシャルカードゲーム|プチ|ライト|リターンズ)[)）])[ぁ-ゖァ-ヺー・゛゜]+[)）]")


_STRIP_RUBY = [False]   # 照合で外すか。 judge_page が「なし」の巻だけ True で見直す
#   (常に外すと、Kindle の題にもカナが在る「Crying（クライング）フリーマン」型 30巻が逆に外れた)


def _no_ruby(s):
    return _RUBY.sub("", s or "")



def norm(s):
    s = (_no_ruby if _STRIP_RUBY[0] else str)(unicodedata.normalize("NFKC", s or "")).lower().translate(_ITAIJI)
    s = re.sub(r"【[^】]*】", "", s)  # ★【男女比1:100】型: 両側から同じく外す(Kindle 側だけ外すと題が合わなくなる)
    return re.sub(r"[\s・:：!！?？、。,.\-‐―ー~〜'\"「」『』【】\[\]()（）]", "", s)


_LABEL = re.compile(r"\s*[\(（][^()（）]*(コミックス|comics|文庫|digital|ＤＩＧＩＴＡＬ|ブックス|books|レーベル|シリーズ)[^()（）]*[\)）]\s*$", re.I)
_BAD = re.compile(r"分冊|【マイクロ|[\s　]\d+話(?:[\s　(（]|$)|単話|話売り|連載版|第\d+話|特装|限定版|試し読み|無料|お試し|合本|セット|画集|ファンブック|公式ガイド|小説|ノベル|ベストセレクション|傑作選|傑作集|総集編|名作選|アンソロジー|話販売|act\.\s*\d|\bstory\s*\d{1,3}\b|[\s　]#\d", re.I)  # ★12/20 話売り(act.N/storyNN/#N)


_UEGE = {"上": "U", "前編": "U", "前": "U", "中": "M", "下": "S", "後編": "S", "後": "S"}


_PAREN_TAIL = re.compile(r"\s*\((?!\d+\)$)[^()]*\)\s*$")
_MID_VOL = (re.compile(r"^(.+?)\s*\((\d{1,3})\)\s*\D.*$"),
            re.compile(r"^(.+?)\s*第?(\d{1,3})巻?\s*[~〜:：―—].*$"),
            re.compile(r"^(.+?)\s+第?(\d{1,3})巻?\s+\D.*$"))


def vol_of(t):
    """Kindle題 → (本体題, 巻番号)。 _vol_strict で番号が読めない時だけ ゆるい読み方(_vol_loose)を使う。"""
    b, n = _vol_strict(t)
    return (b, n) if n is not None else _vol_loose(t, b)


def _vol_loose(t, base):
    """★2026-12-22 「なし」の約半分がここだった(抜き取り 新しい24頁中 約12頁)。 読めなかった形:
    ①レーベル名に「コミックス」が無い =「野湯ガール(1) (やわらかスピリッツ)」「想幻の都 1巻 (HARTA COMIX)」
    ②番号の後ろに副題や題の繰り返し =「黒鳶の聖者 1 ~追放された…~」「モブサイコ100(7) モブサイコ100」
    ★ここで読んだ物は match_author が 発売日±62日の時だけ採る(ずれる物は見直し why=loose)。"""
    x = re.sub(r"[【\[][^】\]]*[】\]]", "", unicodedata.normalize("NFKC", t)).strip()
    for _ in range(3):
        y = _PAREN_TAIL.sub("", x).strip()
        if y == x or not y:
            break
        x = y
        b, n = _vol_strict(x)
        if n is not None:
            return b, n
    for rx in _MID_VOL:
        m = rx.match(x)
        if m:
            return m.group(1).strip(), int(m.group(2))
    return (x or base), None


def _vol_strict(t):
    """Kindle題 → (本体題, 巻番号 or None or "U"/"M"/"S"=上中下)。
    ★2026-11-21 「完全版 紳士協定を結ぼう! 上【電子特典付き】」を読めなかった → 【…】[…]を外し、上中下/前後編を読む。"""
    t = unicodedata.normalize("NFKC", t)
    t = _LABEL.sub("", t).strip()
    t = re.sub(r"[【\[][^】\]]*[】\]]", "", t).strip()
    t = _LABEL.sub("", t).strip()
    m = re.match(r"^(.*?)[\s]*(上|中|下|前編|後編)(巻)?$", t)
    if m and m.group(1):
        return m.group(1).strip(), _UEGE[m.group(2)]
    for p in (r"^(.*?)[\s　]*[\(（](\d+)[\)）]\s*$", r"^(.*?)[\s　]*第?(\d+)巻?\s*$", r"^(.*?)\s*(\d+)\s*[\(（]", r"^(.*?\D)(\d+)$"):
        m = re.match(p, t)
        if m:
            return m.group(1).strip(), int(m.group(2))
    return t, None


def days(a, b):
    try:
        da = datetime.date.fromisoformat(a[:10]) if len(a) >= 10 else datetime.date.fromisoformat(a[:7] + "-15")
        db = datetime.date.fromisoformat(b[:10]) if len(b) >= 10 else datetime.date.fromisoformat(b[:7] + "-15")
        return abs((da - db).days)
    except Exception:
        return None


def match_author(pages, items):
    """→ rows(巻ごと)。 grade = A(題+巻+日付±62日) / B(題+巻・日付ズレ/欠け) / -(なし)。"""
    kin = []
    for it in items:
        if it["binding"] and "Kindle" not in it["binding"]:
            continue
        if _BAD.search(it["title"]):
            continue
        base, n = vol_of(it["title"])
        kin.append({**it, "base": norm(base), "n": n, "loose": _vol_strict(it["title"]) != (base, n), "color": "カラー" in it["title"],
                    "colored": _is_color_ed(it["title"]), "notmanga": _not_manga(it.get("nodes")),
                    "au": [norm(a) for a in it.get("authors") or [] if a]})
    # 上中下 → 番号(同じ本体題に「中」があれば 下=3、無ければ 下=2)
    has_mid = {k["base"] for k in kin if k["n"] == "M"}
    for k in kin:
        if k["n"] in ("U", "M", "S"):
            k["n"] = {"U": 1, "M": 2, "S": 3 if k["base"] in has_mid else 2}[k["n"]]
    rows = []
    for pg in pages:
        nt = norm(pg["title"])
        pa = norm(pg.get("author") or "")
        single = len(pg["vols"]) == 1
        # ★12/22 題が数字で終わる作品(モブサイコ100): 「モブサイコ100(7) モブサイコ100」を 100巻 と読む → 頁の題を外した残りから番号を読む
        kin_pg, pt = kin, re.sub(r"\s+", "", unicodedata.normalize("NFKC", pg["title"])).lower()
        if pt and pt[-1].isdigit():
            kin_pg = []
            for k in kin:
                kt = re.sub(r"\s+", " ", re.sub(r"[【\[][^】\]]*[】\]]", "", unicodedata.normalize("NFKC", k["title"]))).strip().lower()
                m = re.match(r"\s*".join(re.escape(c) for c in pt) + r"\s*(?:\((\d{1,3})\)|\s第?(\d{1,3})巻?(?=\s|\(|:|$)|第?(\d{1,3})巻)", kt)
                n2 = int(next(x for x in m.groups() if x)) if m else None
                kin_pg.append({**k, "base": nt, "n": n2, "loose": True} if n2 is not None and n2 != k["n"] else k)
        for num, isbn, dt in pg["vols"]:
            cands = []
            for k in kin_pg:
                # ★Kindle題 ⊇ 自サイト題 のみ(「まんが版 〜」の前置きは許す)。 逆向き(自サイト題がKindle題を含む)は
                #   「〜対マイコン電児ラン」に「マイコン電児ラン(1)」が当たる誤りになる(2026-11-21 試行で実踏)。
                if not nt or nt not in k["base"]:
                    continue
                # ★作者は空白・中黒を抜いて照合(Amazon「こうじま 奈月」⇔ サイト「こうじま奈月」 2026-11-21)
                if pa and k["au"] and not any(pa in a or a in pa for a in k["au"]):
                    continue
                loose = k["loose"]
                if k["n"] is None and k["base"] != nt:  # 巻番号なしのKindle題は題が完全一致の時だけ
                    # ★12/22 例外 = 1冊だけの頁で「題+副題」・作者も一致(お多福来い来い~てんてんの落語案内~)。 日付が合う時だけ採る
                    if not (single and k["base"].startswith(nt) and pa and k["au"]):
                        continue
                    loose = True
                # ★2026-12-20 題の位置: exact / suffix(後ろに副題=「響〜小説家になる方法〜」) / prefix(前置き=新〜・もっと〜・〇〇全集) / infix
                pos = ("exact" if k["base"] == nt else "suffix" if k["base"].startswith(nt)
                       else "prefix" if k["base"].endswith(nt) else "infix")
                # 長さ上限は副題が後ろに付く形には掛けない(長い副題を捨てて 4,720巻を取り逃していた)
                if pos != "suffix" and len(k["base"]) > len(nt) * 2.2 + 6:  # 題が長すぎる=別作品(外伝・関連本)の疑い
                    continue
                # ★Kindle題が「別の頁の題」そのもの = 続編/新〜/外伝(死と彼女とぼく ゆかり・新のぞき屋型)→ この頁には当てない
                if pos != "exact" and TITLE_INDEX and (TITLE_INDEX.get(k["base"], set()) - {pg["slug"], pg.get("src")}):
                    continue
                if k["n"] is not None and k["n"] != int(num):
                    continue
                if k["n"] is None and not single and int(num) != 1:
                    continue
                dd = days(dt, k["date"]) if dt and k["date"] else None
                tier = 0 if (dd is not None and dd <= 62) else 1
                note = ""
                if k["notmanga"]:
                    note = "not_manga"
                elif k["colored"] and not _is_color_ed(str(pg.get("label") or "") + " " + str(pg.get("title") or "")):
                    note = "color"
                elif loose and tier:
                    note = "loose"
                elif pos == "infix":
                    note = "infix"
                elif pos == "prefix" and tier:
                    note = "prefix"
                # ★版の一致(文庫版の巻に通常版のKindleを当てない=巻の中身が違う)。 日付が合って(A)も通さない
                #   (12/20 実測: 文庫版にJC DIGITALがAで955巻=版の付け違いか偶然。 正確さ優先で見直しへ)
                if not note:
                    lab = str(pg.get("label") or "").lower()
                    kt = unicodedata.normalize("NFKC", k["title"]).lower()
                    w = next((ws for ws in _ED_WORDS if any(x in lab for x in ws)), None)
                    if w and not any(x in kt for x in w):
                        note = "edition"
                    elif not w and _REISSUE.search(kt):
                        note = "reissue"
                cands.append((tier, bool(note), k["color"], dd if dd is not None else 99999, k, note))
            cands.sort(key=lambda x: (x[0], x[1], x[2], x[3]))
            if cands:
                g = "A" if cands[0][0] == 0 else "B"
                k = cands[0][4]
                amb = len([c for c in cands if c[0] == cands[0][0] and c[1] == cands[0][1] and c[2] == cands[0][2]]) > 1
                note = cands[0][5]
                rows.append((pg["slug"], pg["title"], int(num), isbn, dt, g + ("?" if (amb or note) else ""), k["asin"], k["date"],
                             k["title"], cands[0][3], note or ("ambiguous" if amb else "")))
            else:
                rows.append((pg["slug"], pg["title"], int(num), isbn, dt, "-", "", "", "", "", ""))
    return rows


_ED_WORDS = [("文庫",), ("ワイド", "wide"), ("愛蔵",), ("完全",), ("新装",)]
_REISSUE = re.compile(r"新装版|完全版|愛蔵版|文庫版|ワイド版|文庫全集")
TITLE_INDEX = {}  # norm(題) → {slug,...}。 rejudge が埋める(収穫中は空=従来どおり)


# ---------------- 頁モード(題名+第1作者で Kindle 検索 + 紙ISBNを getItems) ----------------
def i10(s):
    s = str(s)
    if len(s) != 13 or not s.startswith("978"):
        return None
    b = s[3:12]
    c = (11 - sum((10 - i) * int(b[i]) for i in range(9)) % 11) % 11
    return b + ("X" if c == 10 else str(c))


def _item_brief(it):
    ii = it.get("itemInfo") or {}
    return {"asin": it["asin"], "title": (ii.get("title") or {}).get("displayValue", ""),
            "date": ((ii.get("contentInfo") or {}).get("publicationDate") or {}).get("displayValue", "")[:10],
            "binding": ((ii.get("classifications") or {}).get("binding") or {}).get("displayValue", ""),
            "authors": [c.get("name") for c in ((ii.get("byLineInfo") or {}).get("contributors") or [])],
            "nodes": sorted({x for b in ((it.get("browseNodeInfo") or {}).get("browseNodes") or [])
                             for x in _chain_all(b)})}


def _chain_all(bn):
    out = []
    while bn:
        out += [bn.get("displayName", ""), bn.get("contextFreeName", "")]
        bn = bn.get("ancestor")
    return out


# ★2026-12-22 ユーザ「カラー版と取り違え/漫画と思ったらラノベ、この二つは回避したい」。
#   ①Kindle題がカラー版そのもの(カラー版/フルカラー/セミカラー…)で、頁・版がカラー版でない → 見直し(why=color)。
#     おまけ表記(【電子限定描き下ろしカラーイラスト付き】【電子限定フルカラー漫画付き】)は版ではないので除いて見る。
#   ②Kindle側がマンガ/コミックの売り場に無く、小説・文芸・書籍の売り場に在る → 見直し(why=not_manga)。
#     売り場の分類が無い物(TL/BL/成人の漫画に多い)は判定しない(=従来どおり)。
_COLOR_ED = re.compile(r"カラー版|フルカラー|オールカラー|セミカラー|パートカラー|総カラー|full ?colou?r|極彩色|彩色版|着色版|カラー化|カラー単行本", re.I)
_COLOR_BONUS = re.compile(r"[【\[(（][^】\])）]*(?:イラスト|漫画|マンガ|ページ|口絵|特典)[^】\])）]*[】\])）]")
_MANGA_NODES = {"Amazonマンガ", "マンガ", "コミック", "BLマンガ", "TLマンガ", "少年マンガ", "青年マンガ", "少女マンガ",
                "女性マンガ", "アダルトマンガ"}
_BOOK_NODES = {"ライトノベル", "小説・文芸", "日本の小説・文芸", "文芸作品", "ボーイズラブノベルス", "小説・サブカルチャー",
               "アダルト小説・サブカルチャー", "小説", "英米の小説・文芸", "文学・評論", "趣味・実用", "ノンフィクション",
               "新書・文庫", "ビジネス・経済", "人文・思想", "歴史・地理", "社会・政治"}


def _is_color_ed(title):
    return bool(_COLOR_ED.search(_COLOR_BONUS.sub("", unicodedata.normalize("NFKC", title or ""))))


def _not_manga(nodes):
    ns = set(nodes or [])
    if not ns or ns & _MANGA_NODES:
        return False
    return bool(ns & _BOOK_NODES) or any(x.startswith("Kindle書籍タイトル") for x in ns)


def harvest_page(pg, author):
    """→ (kindle_items, paper_found{isbn13:asin}, paper_invalid[isbn13], calls)。 応答は全部 save_raw。"""
    c0 = (CALLS['searchItems'] + CALLS['getItems'])
    items = []
    for page in range(1, 11):
        req = {"title": pg["title"], "author": author, "searchIndex": "KindleStore", "itemCount": 10,
               "itemPage": page, "resources": FULL}
        st, d = call("searchItems", req)
        save_raw("kindle-search", req, st, d, pg["slug"])
        if st != 200:
            break
        its = (d.get("searchResult") or {}).get("items") or []
        items += [_item_brief(x) for x in its]
        if len(its) < 10:
            break
    found, invalid = {}, []
    ids = {}
    for _, isbn, _ in pg["vols"]:
        k = i10(isbn)
        if k:
            ids[k] = isbn
    keys = list(ids)
    for j in range(0, len(keys), 10):
        req = {"itemIds": keys[j:j + 10], "itemIdType": "ASIN", "resources": FULL}
        st, d = call("getItems", req)
        save_raw("paper-get", req, st, d, pg["slug"])
        if st != 200:
            continue
        for it in (d.get("itemsResult") or {}).get("items") or []:
            if it["asin"] in ids:
                found[ids[it["asin"]]] = it["asin"]
        for e in d.get("errors") or []:
            m = re.search(r"ItemIds (\S+) provided", e.get("message", ""))
            if m and m.group(1) in ids:
                invalid.append(ids[m.group(1)])
    return items, found, invalid, (CALLS['searchItems'] + CALLS['getItems']) - c0


def first_author(slug):
    s = open(os.path.join(ROOT, "data", "manga.v2", slug + ".yml"), encoding="utf-8").read()
    head = s.split("\noriginal_authors:")[0]
    ms = re.findall(r"^- name: (.*)\n\s+role: (\S+)", head, re.M)
    for n, r in ms:  # 作画・作画兼作者を優先(原作者名だと Kindle 側の著者表記とずれることがある)
        if r in ("writer_artist", "artist"):
            return n.strip().strip("'\"")
    return ms[0][0].strip().strip("'\"") if ms else ""


def run_pages(authors, by, tag, max_pages):
    od = os.path.join(CACHE, tag)
    os.makedirs(od, exist_ok=True)
    fm = open(os.path.join(od, "match.tsv"), "w", encoding="utf-8")
    fm.write("author\tslug\ttitle\tnumber\tisbn13\tour_date\tgrade\tkindle_asin\tkindle_date\tkindle_title\tdays\tpaper\n")
    seen, rep, tot = set(), [], Counter()
    pages = []
    for a in authors:
        for pg in by.get(a, []):
            if pg["slug"] in seen or first_author(pg["slug"]) != a:
                continue
            seen.add(pg["slug"])
            pages.append((a, pg))
    pages = pages[:max_pages]
    print(f"対象 {len(pages)}頁 / {sum(len(p['vols']) for _, p in pages)}巻", flush=True)
    for a, pg in pages:
        items, found, invalid, calls = harvest_page(pg, a)
        rows = match_author([pg], items)
        g = Counter(r[5][0] for r in rows)
        for r in rows:
            pap = "有" if r[3] in found else ("無" if r[3] in invalid else "?")
            fm.write(a + "\t" + "\t".join(str(x) for x in r) + "\t" + pap + "\n")
        line = (f"{pg['title'][:24]}({a}) 呼出{calls} Kindle{len(items)} / {len(rows)}巻 → A{g['A']} B{g['B']} なし{g['-']}"
                f" / 紙 有{len(found)} 無{len(invalid)}")
        print(" ", line, flush=True)
        rep.append(line)
        tot.update({"calls": calls, "vols": len(rows), "A": g["A"], "B": g["B"], "none": g["-"],
                    "paper_ok": len(found), "paper_ng": len(invalid), "kitems": len(items)})
    s = (f"\n計: {len(pages)}頁 呼出{tot['calls']} / Kindle {tot['kitems']}件 / 自サイト{tot['vols']}巻 → "
         f"A {tot['A']} ({tot['A'] / max(1, tot['vols']):.0%}) / B {tot['B']} / なし {tot['none']}"
         f" / 紙の商品頁 有{tot['paper_ok']} 無{tot['paper_ng']}")
    print(s)
    open(os.path.join(od, "report.txt"), "w", encoding="utf-8").write("\n".join(rep) + s + "\n")
    print("出力:", od, "/ 生の応答:", RAW_DIR)


# ---------------- 本番収穫(harvest): 全頁・再開可・紙照会は頁をまたいで10冊ずつ ----------------
# 判定(2026-11-21 ユーザ裁定「そろってれば取る」):
#   A  = 題+巻番号+発売日(±62日)一致 → 採る
#   B  = 題+巻番号は一致・日付ズレ(電子の復刊で Kindle の日付が配信日)→ その版の巻番号が Kindle 側で
#        **全部そろっている時だけ**採る(版が1冊なら、その1冊の題が完全一致で当たっていれば「そろっている」)
#   それ以外(版の一部だけ当たった B・同点の候補が複数)= 見直し行き(review)。 照合なし = none。
HV = os.path.join(CACHE, "harvest")
os.makedirs(HV, exist_ok=True)
DONE = os.path.join(HV, "done.txt")           # 済んだ頁(slug)
CAND = os.path.join(HV, "candidates.jsonl")   # 巻ごとの判定結果(採る/見直し/なし)
PAPER = os.path.join(HV, "paper.jsonl")       # 紙の商品頁 有/無(isbn13)


def page_info(path):
    import yaml
    d = yaml.load(open(path, encoding="utf-8"), Loader=yaml.CSafeLoader)
    if not isinstance(d, dict):
        return None
    au = ""
    for a in d.get("authors") or []:
        if a.get("role") in ("writer_artist", "artist"):
            au = a.get("name") or ""; break
    if not au and d.get("authors"):
        au = d["authors"][0].get("name") or ""
    eds = []
    for i, e in enumerate(d.get("editions") or []):
        vs = []
        for v in e.get("volumes") or []:
            if v.get("isbn13") and v.get("number") is not None:
                try:
                    vs.append((float(v["number"]), str(v["isbn13"]), str(v.get("release_date") or ""), v.get("kindle_asin")))
                except (TypeError, ValueError):
                    pass
        if vs:
            eds.append({"idx": i, "label": e.get("label") or e.get("type"), "vols": vs})
    if not eds or not d.get("title"):
        return None
    return {"slug": d.get("slug") or os.path.basename(path)[:-4], "src": os.path.basename(path)[:-4],
            "title": str(d["title"]), "author": au, "eds": eds,
            "authors": [str(a.get("name") or "") for k in ("authors", "original_authors") for a in (d.get(k) or []) if a.get("name")]}


def _alt_author_review(pi, items, out):
    """2人目以降の著者で題+巻が合う「なし」を見直しへ。 必ず一番最後に通す(ふりがな抜きの見直しより先に置くと、そちらで採れる14巻を潰した)。"""
    # ★2026-12-23 Hey!リキ型(ユーザ共有の画面): Kindle の著者が永田晃一だけ・頁の先頭は髙橋ヒロシ・Kindle の日付は配信日
    #   = 上の「日付±62日」に掛からず 4〜24巻が「なし」=「見つからない」と誤って報告していた。
    #   2人目以降の著者で題+巻が合う物は「なし」でなく見直し(why=author_alt_b)へ。 自動では採らない
    #   (実測122巻中16巻が、原作者だけ同じ別の漫画家の版・小説・同じ頁に混ざった別シリーズ=電車男/犬神家の一族/ストライクウィッチーズ)。
    for au in pi.get("authors") or []:
        left = {(o["edition"], o["number"], o["isbn13"]): i for i, o in enumerate(out) if o["verdict"] == "none"}
        if not left:
            break
        if not au or au == pi["author"]:
            continue
        used = {o["kindle_asin"] for o in out if o["verdict"] != "none"}
        for o in _judge_page_one({**pi, "author": au}, items):
            i = left.get((o["edition"], o["number"], o["isbn13"]))
            if i is not None and o["verdict"] != "none" and o["kindle_asin"] not in used:
                out[i] = {**o, "verdict": "review", "why": "author_alt_b"}
    return out


def judge_page(pi, items):
    return _alt_author_review(pi, items, _judge_page_ruby(pi, items))


def _judge_page_ruby(pi, items):
    """_judge_page_au の後、題にふりがなが在る頁(「2.5次元の誘惑(リリサ)」)だけ、「なし」の巻をふりがな抜きで見直す。"""
    out = _judge_page_au(pi, items)
    if not _RUBY.search(unicodedata.normalize("NFKC", pi["title"])) or all(o["verdict"] != "none" for o in out):
        return out
    _STRIP_RUBY[0] = True
    try:
        alt = {(o["edition"], o["number"], o["isbn13"]): o for o in _judge_page_au(pi, items)}
    finally:
        _STRIP_RUBY[0] = False
    used = {o["kindle_asin"] for o in out if o["kindle_asin"]}
    for i, o in enumerate(out):
        a = alt.get((o["edition"], o["number"], o["isbn13"]))
        if o["verdict"] == "none" and a and a["verdict"] != "none" and a["kindle_asin"] not in used:
            out[i] = a
    return out


def _judge_page_au(pi, items):
    """_judge_page_one(先頭の著者で照合)+ ★2026-12-23「なし」の巻だけ著者を外してもう一度見る。
    先頭の著者1人だけと比べていたため、原作/作画の片方だけが Kindle に載る頁・表記ゆれ(内田かおる/内田カヲル)・
    頁の著者欠け(ヤンキー君と科学ごはん=監修者だけ)で、題+巻+発売日が全部合う 1,387巻/419頁を「なし」にしていた。
    足すのは 題+巻+日付±62日(A・理由なし)の物だけ:
      頁の著者の誰か1人が合う → 採る(why=author_alt) / 誰とも合わない → 見直し(why=author・同題の別作が混ざる=Only you 型)"""
    out = _judge_page_one(pi, items)
    if not pi["author"] or all(o["verdict"] != "none" for o in out):
        return out
    used = {o["kindle_asin"] for o in out if o["verdict"] == "take"}
    alt = {(o["edition"], o["number"], o["isbn13"]): o for o in _judge_page_one({**pi, "author": ""}, items)
           if o["verdict"] == "take" and o["grade"] == "A" and o["kindle_asin"] not in used}
    au_of = {it["asin"]: [norm(a) for a in it.get("authors") or [] if a] for it in items}
    pa = [x for x in (norm(a) for a in pi.get("authors") or []) if x]
    for i, o in enumerate(out):
        a = alt.get((o["edition"], o["number"], o["isbn13"])) if o["verdict"] == "none" else None
        if a is None:
            continue
        hit = any(x in y or y in x for x in pa for y in au_of.get(a["kindle_asin"], []) if y)
        out[i] = {**a, "verdict": "take" if hit else "review", "why": "author_alt" if hit else "author"}
    return out


def _judge_page_one(pi, items):
    """→ [{isbn13, number, edition, verdict(take/review/none), grade, asin, ...}]"""
    out = []
    for ed in pi["eds"]:
        pg = {"slug": pi["slug"], "src": pi["src"], "title": pi["title"], "author": pi["author"], "label": ed["label"],
              "vols": [(n, i, dt) for n, i, dt, _ in ed["vols"]]}
        rows = match_author([pg], items)
        graded = [r for r in rows if r[5] != "-"]
        asins = [r[6] for r in graded]
        complete = (len(graded) == len(rows)) and len(set(asins)) == len(asins)
        for r, (_, _, _, cur) in zip(rows, ed["vols"]):
            g = r[5]
            if g == "-":
                v = "none"
            elif g.endswith("?"):
                v = "review"
            elif g == "A":
                v = "take"
            else:
                v = "take" if complete else "review"
            out.append({"src": pi["src"], "slug": pi["slug"], "edition": ed["label"], "number": r[2], "isbn13": r[3],
                        "our_date": r[4], "grade": g, "verdict": v, "kindle_asin": r[6], "kindle_date": r[7],
                        "kindle_title": r[8], "days": r[9], "already": cur or None, "why": r[10]})
    # ★2026-12-20 同じ頁の別の版に同じASIN(通常版6巻と文庫版6巻の両方に通常版Kindle6巻)= 1つの版だけに残す。
    #   残す順 = 理由なし > A > 日付差が小さい。 他は見直し(why=asin_dup_edition)。
    by = defaultdict(list)
    for o in out:
        if o["verdict"] == "take":
            by[o["kindle_asin"]].append(o)
    # ★2026-12-22 ゴルゴ13型: 本体(SPコミックス)は185巻以降の25巻が日付一致なのに、偶然1巻だけ日付の合ったコンパクト版が
    #   「全巻そろい」で本体の分まで取っていた。 日付の合う巻が5巻以上かつ他の版の3倍以上ある版 = 電子の元 → その版を先に。
    acnt = Counter(o["edition"] for o in out if o["verdict"] == "take" and o["grade"] == "A")
    top = acnt.most_common(2)
    main_ed = top[0][0] if top and top[0][1] >= 5 and top[0][1] >= 3 * (top[1][1] if len(top) > 1 else 0) else None
    if main_ed is not None:
        # 本体側の B は「全巻そろい」でなくても、同じ題の Kindle が同じ番号で日付一致している続き物なので採る(下の⑫〜⑮は従来どおり通す)
        dup = {a for a, l in by.items() if any(o["edition"] != main_ed for o in l)}
        abase = {norm(vol_of(o["kindle_title"])[0]) for o in out if o["edition"] == main_ed and o["verdict"] == "take" and o["grade"] == "A"}
        for o in out:
            if (o["edition"] == main_ed and o["grade"] == "B" and o["verdict"] == "review" and not o["why"]
                    and o["kindle_asin"] in dup and norm(vol_of(o["kindle_title"])[0]) in abase):
                o["verdict"] = "take"
                by[o["kindle_asin"]].append(o)
    for lst in by.values():
        if len({o["edition"] for o in lst}) < 2:
            continue
        lst.sort(key=lambda o: (main_ed is not None and o["edition"] != main_ed, o["grade"] != "A", o["days"] if isinstance(o["days"], int) else 99999))
        for o in lst[1:]:
            if o["edition"] != lst[0]["edition"]:
                o["verdict"], o["why"] = "review", "asin_dup_edition"
    # ★2026-12-22 冊数の違う版(ユーザ共有: Dr.スランプ= JC 全18巻・文庫 全9巻・Kindle は「JC DIGITAL」の名で全9巻=文庫の区切り)。
    #   Amazon は電子化の元になった版の発売日を Kindle 側に載せる。 ある版の全巻が Kindle と巻番号+日付±62日(A)で揃い、
    #   版の語(文庫/愛蔵…)が Kindle 題に無いだけで見直しになっていて、 Kindle 側にその版の冊数より先の巻が無いなら
    #   → その版に採る(why=date_edition)。 同じASINを日付のずれた別の版(B)に当てていた分は見直しへ(why=date_edition_other)。
    kmax = defaultdict(int)
    for it in items:
        b, n = vol_of(it.get("title") or "")
        if isinstance(n, int):
            kb = norm(b)
            kmax[kb] = max(kmax[kb], n)
    by_ed = defaultdict(list)
    for o in out:
        by_ed[o["edition"]].append(o)
    for ed, vs in by_ed.items():
        if not vs or not all(o["verdict"] == "review" and o["why"] == "edition" and str(o["grade"]).startswith("A") for o in vs):
            continue
        asins = [o["kindle_asin"] for o in vs]
        if len(set(asins)) != len(asins):
            continue
        nums = [o["number"] for o in vs]
        top = max(kmax.get(norm(vol_of(o["kindle_title"])[0]), 0) for o in vs)
        if top > max(nums):
            continue
        # 別の版でも日付が合って(A)採っているなら、どちらの版か決められない = 触らない
        if any(o["edition"] != ed and o["verdict"] == "take" and o["grade"] == "A" and o["kindle_asin"] in set(asins) for o in out):
            continue
        for o in vs:
            o["verdict"], o["grade"], o["why"] = "take", "A", "date_edition"
        aset = set(asins)
        for o in out:
            if o["edition"] != ed and o["verdict"] == "take" and o["kindle_asin"] in aset and o["grade"] != "A":
                o["verdict"], o["why"] = "review", "date_edition_other"
    # ★2026-12-22 最終チェックの4型(ユーザGO「1だけ進めて」)= 違う巻を開かせない側に倒して見直しへ。
    #   episode      = 雑誌掲載版/プチキス等の話売り・分冊(A でも外す)
    #   other_ed_date= B で、Kindle の日付が別の版の同じ巻に ±62日で合う(クロカン文庫版型)
    #   older_source = B で、Kindle の日付が 2010年より前かつ紙より2年以上早い(古い版が元= 巨人の星KCスペシャル型)
    #   kindle_more  = B で、Kindle の方がその版より巻が多い(冊数の違う版・話売りの連番)。 同じ版に日付一致(A)が在れば触らない
    n_max = defaultdict(int)
    for it in items:
        if _BAD.search(it.get("title") or ""):
            continue
        b, n = vol_of(it.get("title") or "")
        if isinstance(n, int) and n < 1000:
            n_max[norm(b)] = max(n_max[norm(b)], n)
    for ed, vs in by_ed.items():
        has_a = any(o["verdict"] == "take" and o["grade"] == "A" for o in vs)
        b_take = [o for o in vs if o["verdict"] == "take" and o["grade"] == "B"]
        more = max((n_max.get(norm(vol_of(o["kindle_title"])[0]), 0) for o in b_take), default=0) > max(o["number"] for o in vs)
        for o in vs:
            if o["verdict"] != "take":
                continue
            if _EPISODE.search(o["kindle_title"]):
                o["verdict"], o["why"] = "review", "episode"
                continue
            if o["grade"] != "B":
                continue
            kd, od = o["kindle_date"] or "", o["our_date"] or ""
            if kd and any(x["edition"] != ed and x["number"] == o["number"] and x["our_date"]
                          and (days(x["our_date"], kd) if days(x["our_date"], kd) is not None else 999) <= 62 for x in out):
                o["verdict"], o["why"] = "review", "other_ed_date"
            elif kd and od and kd[:4] < "2010" and int(od[:4]) - int(kd[:4]) >= 2:
                o["verdict"], o["why"] = "review", "older_source"
            elif more and not has_a:
                o["verdict"], o["why"] = "review", "kindle_more"
    return out


_EPISODE = re.compile(r"雑誌掲載版|プチキス|プチララ|【短編】")


def search_kindle(pi, with_author, kw=False):
    """kw=True = keywords 指定の検索(2026-12-20 追加)。 title 指定の検索は毎日一定で28%が NoResults を返す癖があり
    (時間帯の偏りなし=規制ではない)、 keywords なら出る(KAPPEI 若杉公徳= title 0件 → keywords 4件)。"""
    items = []
    pa, nt = norm(pi["author"]), norm(pi["title"])
    for page in range(1, 11):
        if kw:
            q = re.sub(r"[!！?？]+", " ", _no_ruby(pi["title"])).strip()
            if with_author:
                q = f"{q} {pi['author']}"
            req = {"keywords": q, "searchIndex": "KindleStore", "itemCount": 10, "itemPage": page, "resources": FULL}
        elif with_author:
            req = {"title": _no_ruby(pi["title"]), "author": pi["author"], "searchIndex": "KindleStore", "itemCount": 10,
                   "itemPage": page, "resources": FULL}
        else:
            q = re.sub(r"[!！?？]+", " ", _no_ruby(pi["title"])).strip()
            req = {"title": q, "searchIndex": "KindleStore", "itemCount": 10, "itemPage": page, "resources": FULL}
        st, resp = call("searchItems", req)
        save_raw("kindle-search" + ("-kw" if kw else "") + ("" if with_author else "-titleonly"), req, st, resp, pi["src"])
        if st != 200:
            break
        its = (resp.get("searchResult") or {}).get("items") or []
        br = [_item_brief(x) for x in its]
        items += br
        if len(its) < 10:
            break
        # 2頁目以降で「題も作者も合う物」が1件も無い頁が出たら、 その先は別作品ばかり = めくらない(回数の節約)
        if page >= 2 and not any(nt in norm(vol_of(b["title"])[0]) and
                                 (not pa or any(pa in norm(a) or norm(a) in pa for a in b["authors"] if a))
                                 for b in br):
            break
    return items


STOPF = os.path.join(HV, "STOP")              # ★これが在ると次の頁の前で止まる(skill「Kindle収穫止めて」)


def _another_running():
    """台帳(calls.log)の最終行が5分以内 = 別の収穫が走っている(二重起動は叩く速さが倍になる=禁止)。"""
    if not os.path.exists(_LEDGER):
        return False
    last = ""
    with open(_LEDGER, "rb") as f:
        f.seek(0, 2); n = f.tell(); f.seek(max(0, n - 200))
        ls = f.read().decode("utf-8", "ignore").strip().splitlines()
        last = ls[-1] if ls else ""
    try:
        return time.time() - float(last.split()[0]) < 300
    except (ValueError, IndexError):
        return False


def harvest(order_seed, max_pages, kindle_only=False):
    # ★2026-11-23 ユーザ裁定「まずは電子書籍を優先して落としたい」= --kindle-only は紙の照会(getItems・単位の約7割)をしない。
    #   紙は後で isbn13 ごとに paper.jsonl と突き合わせて未照会分だけ回せる(done.txt とは独立)。
    if _another_running():
        raise SystemExit("台帳に5分以内の呼出あり = 別の収穫が走っている。二重起動しない(止めるなら STOP ファイル)")
    if os.path.exists(STOPF):
        os.remove(STOPF)
    done = set()
    if os.path.exists(DONE):
        done = set(open(DONE, encoding="utf-8").read().split())
    d = os.path.join(ROOT, "data", "manga.v2")
    files = sorted(f for f in os.listdir(d) if f.endswith(".yml"))
    random.Random(order_seed).shuffle(files)  # ★人気順にしない(決まった種で混ぜた順=途中で止めても偏らない)
    todo = [f for f in files if f[:-4] not in done]
    print(f"全{len(files)}頁 / 済{len(done)} / 残{len(todo)} / 直近24時間 {_used_24h()} 単位", flush=True)
    queue = []  # 紙照会待ち (isbn10, isbn13, src)
    paper_known = set()
    if os.path.exists(PAPER):
        paper_known = {json.loads(ln)["isbn13"] for ln in open(PAPER, encoding="utf-8")}
    stat = Counter()
    t0 = time.time()

    def flush(force=False):
        while len(queue) >= 10 or (force and queue):
            chunk, queue[:] = queue[:10], queue[10:]
            ids = {a: (i13, src) for a, i13, src in chunk}
            req = {"itemIds": list(ids), "itemIdType": "ASIN", "resources": FULL}
            st, resp = call("getItems", req)
            save_raw("paper-get", req, st, resp, None)
            if st != 200:
                continue
            ok = {it["asin"] for it in (resp.get("itemsResult") or {}).get("items") or []}
            with open(PAPER, "a", encoding="utf-8") as f:
                for a, (i13, src) in ids.items():
                    f.write(json.dumps({"isbn13": i13, "isbn10": a, "src": src, "paper": a in ok,
                                        "at": time.strftime("%Y-%m-%d")}, ensure_ascii=False) + "\n")
                    stat["paper_ok" if a in ok else "paper_ng"] += 1

    n = 0
    try:
        for f in todo:
            if max_pages and n >= max_pages:
                break
            if os.path.exists(STOPF):
                print(f"[{time.strftime('%H:%M')}] STOP ファイルを見て停止", flush=True)
                os.remove(STOPF)
                break
            if not os.path.exists(os.path.join(d, f)):
                continue  # 頁の作り直し中などで一時的に無い = 記録せず次回に回す(落ちない)
            pi = page_info(os.path.join(d, f))
            if pi is not None and pi["author"] in ("(unknown)", "unknown", "不明"):
                pi["author"] = ""  # 作者不明 = 題名だけで検索(照合は題名一致で絞られる)
            if pi is None:
                with open(DONE, "a", encoding="utf-8") as fo:
                    fo.write(f[:-4] + "\n")
                stat["skip"] += 1
                continue
            # ★2段(2026-11-21 v3): ①題名+作者(精度が高い・短い題名でも埋もれない=シャッター型)
            #   ②①で1冊も当たらない時だけ題名だけ(作者表記の空白ゆれ=「こうじま 奈月」型の救済)。 作者は照合側で空白抜きで確かめる。
            items = search_kindle(pi, with_author=bool(pi["author"]))
            rows = judge_page(pi, items)
            if pi["author"] and not any(r["verdict"] != "none" for r in rows):
                items += search_kindle(pi, with_author=False)
                rows = judge_page(pi, items)
            with open(CAND, "a", encoding="utf-8") as fo:
                for r in rows:
                    fo.write(json.dumps({**r, "at": time.strftime("%Y-%m-%d")}, ensure_ascii=False) + "\n")
                    stat[r["verdict"]] += 1
            for ed in ([] if kindle_only else pi["eds"]):
                for _, i13, _, _ in ed["vols"]:
                    a10 = i10(i13)
                    if a10 and i13 not in paper_known:
                        queue.append((a10, i13, pi["src"]))
                        paper_known.add(i13)
            flush()
            with open(DONE, "a", encoding="utf-8") as fo:
                fo.write(pi["src"] + "\n")
            n += 1
            if n % 50 == 0:
                el = time.time() - t0
                print(f"[{time.strftime('%H:%M')}] {n}頁 / 巻 採る{stat['take']} 見直し{stat['review']} なし{stat['none']}"
                      f" / 紙 有{stat['paper_ok']} 無{stat['paper_ng']} / 呼出{(CALLS['searchItems'] + CALLS['getItems'])}"
                      f" / {el / n:.1f}秒/頁 / 24h {_used_24h()}単位", flush=True)
    except SystemExit as e:
        print(f"停止: {e}", flush=True)
        # ★紙照会待ちは done にした頁の分。 次回は該当頁を再走しないので、 ここで捨てずに保留ファイルへ。
        with open(os.path.join(HV, "paper-pending.jsonl"), "a", encoding="utf-8") as fo:
            for a, i13, src in queue:
                fo.write(json.dumps({"isbn10": a, "isbn13": i13, "src": src}, ensure_ascii=False) + "\n")
        queue.clear()
    else:
        try:
            flush(force=True)
        except SystemExit as e:
            print(f"停止(紙照会の最後): {e}", flush=True)
    print(f"\n今回 {n}頁 / 巻 採る{stat['take']} 見直し{stat['review']} なし{stat['none']} / 紙 有{stat['paper_ok']}"
          f" 無{stat['paper_ng']} / skip{stat['skip']} / 呼出{dict(CALLS)} / 24h {_used_24h()}単位", flush=True)


KW_TARGETS = os.path.join(HV, "kw-targets.txt")  # keywords で取り直す頁(title 検索が全部0件だった頁)
KW_DONE = os.path.join(HV, "kw-done.txt")        # keywords で済んだ頁


def kw_targets(order_seed):
    """生応答(raw/*.jsonl.gz)を1回なめて、 title 検索(作者つき・題だけ)が全部0件だった頁を kw-targets.txt に書く。 API は呼ばない。
    ★kw 検索の記録(kind=kindle-search-kw*)は数えない=取り直し後に作り直しても対象は変わらない(済みは kw-done.txt で飛ばす)。"""
    import gzip, glob
    hit, seen = set(), set()
    for f in sorted(glob.glob(os.path.join(RAW_DIR, "*.jsonl.gz"))):
        for ln in gzip.open(f, "rt", encoding="utf-8"):
            h = ln[:200]
            if '"kind": "kindle-search' not in h or '"kind": "kindle-search-kw' in h:
                continue
            o = json.loads(ln)
            s = o.get("slug")
            if not s or o.get("status") != 200:
                continue
            seen.add(s)
            if ((o.get("resp") or {}).get("searchResult") or {}).get("items"):
                hit.add(s)
    d = os.path.join(ROOT, "data", "manga.v2")
    live = {f[:-4] for f in os.listdir(d) if f.endswith(".yml")}
    tg = sorted((seen - hit) & live)
    random.Random(order_seed).shuffle(tg)  # ★人気順にしない
    with open(KW_TARGETS, "w", encoding="utf-8", newline="\n") as fo:
        fo.write("\n".join(tg) + "\n")
    print(f"title 検索した頁 {len(seen)} / うち全部0件 {len(seen - hit)} / 今ある頁に絞って {len(tg)} → {KW_TARGETS}")


def _fill_title_index():
    """★2026-12-20 TITLE_INDEX(norm(題) → {公開slug, SRC})を一覧索引から埋める(数秒)。 harvest-kw と rejudge で同じ物を使う
    = 取り直しも rejudge と同じ照合(Kindle題が別の頁の題そのもの=続編/新〜/外伝は当てない)で書く。"""
    o = json.load(open(os.path.join(ROOT, "data", "manga-list-index.json"), encoding="utf-8"))
    i_s, i_t = o["f"].index("slug"), o["f"].index("title")
    pub2src = {}
    try:
        for src, pub in json.load(open(os.path.join(ROOT, ".cache", "prod-page-slugs.json"), encoding="utf-8")).items():
            pub2src[pub] = src
    except Exception:
        pass
    TITLE_INDEX.clear()
    for r in o["d"]:
        if r[i_s] and r[i_t]:
            TITLE_INDEX.setdefault(norm(str(r[i_t])), set()).update({r[i_s], pub2src.get(r[i_s], r[i_s])})
    return len(TITLE_INDEX)


def harvest_kw(max_pages):
    """kw-targets.txt の頁を keywords 検索で取り直す。 間隔・二重起動ガード・STOP札・200以外で即停止は harvest と同じ(call() 経由)。
    結果は candidates.jsonl に追記(同じ巻は後の行が勝つ= status / 適用はそのまま読める)。 紙の照会はしない。"""
    if _another_running():
        raise SystemExit("台帳に5分以内の呼出あり = 別の収穫が走っている。二重起動しない(止めるなら STOP ファイル)")
    if not os.path.exists(KW_TARGETS):
        raise SystemExit("kw-targets.txt が無い。先に kw-targets を打つ(API は呼ばない)")
    if os.path.exists(STOPF):
        os.remove(STOPF)
    done = set(open(KW_DONE, encoding="utf-8").read().split()) if os.path.exists(KW_DONE) else set()
    tg = open(KW_TARGETS, encoding="utf-8").read().split()
    todo = [s for s in tg if s not in done]
    d = os.path.join(ROOT, "data", "manga.v2")
    print(f"keywords 取り直し: 対象{len(tg)}頁 / 済{len(tg) - len(todo)} / 残{len(todo)} / 直近24時間 {_used_24h()} 単位", flush=True)
    print(f"照合用の題索引 {_fill_title_index()}題(rejudge と同じ照合で判定する)", flush=True)
    stat, n, t0 = Counter(), 0, time.time()
    try:
        for s in todo:
            if max_pages and n >= max_pages:
                break
            if os.path.exists(STOPF):
                print(f"[{time.strftime('%H:%M')}] STOP ファイルを見て停止", flush=True)
                os.remove(STOPF)
                break
            p = os.path.join(d, s + ".yml")
            if not os.path.exists(p):
                continue
            pi = page_info(p)
            if pi is not None and pi["author"] in ("(unknown)", "unknown", "不明"):
                pi["author"] = ""
            if pi is None:
                with open(KW_DONE, "a", encoding="utf-8") as fo:
                    fo.write(s + "\n")
                stat["skip"] += 1
                continue
            # 1頁1検索が基本(題+作者の keywords)。 作者は照合側でも確かめる。
            items = search_kindle(pi, with_author=bool(pi["author"]), kw=True)
            rows = judge_page(pi, items)
            with open(CAND, "a", encoding="utf-8") as fo:
                for r in rows:
                    fo.write(json.dumps({**r, "at": time.strftime("%Y-%m-%d"), "via": "kw"}, ensure_ascii=False) + "\n")
                    stat[r["verdict"]] += 1
            with open(KW_DONE, "a", encoding="utf-8") as fo:
                fo.write(pi["src"] + "\n")
            n += 1
            stat["hitpage"] += bool(items)
            if n % 50 == 0:
                el = time.time() - t0
                print(f"[{time.strftime('%H:%M')}] {n}頁 (結果あり{stat['hitpage']}) / 巻 採る{stat['take']} 見直し{stat['review']}"
                      f" なし{stat['none']} / 呼出{CALLS['searchItems']} / {el / n:.1f}秒/頁 / 24h {_used_24h()}単位", flush=True)
    except SystemExit as e:
        print(f"停止: {e}", flush=True)
    print(f"\n今回 {n}頁 (結果あり{stat['hitpage']}) / 巻 採る{stat['take']} 見直し{stat['review']} なし{stat['none']}"
          f" / skip{stat['skip']} / 呼出{dict(CALLS)} / 24h {_used_24h()}単位", flush=True)


CAND2 = os.path.join(HV, "candidates-v2.jsonl")  # rejudge の出力(生応答から作り直す派生物・毎回上書き)


# ---------------- 穴埋め(2026-12-22 新設): 巻番号つきの検索 ----------------
GAP_TARGETS = os.path.join(HV, "gap-targets.jsonl")  # 1行1件 {key, src, mode(page/vol), number, type}
GAP_DONE = os.path.join(HV, "gap-done.txt")          # 済んだ key(1行1件)
GAP_LOG = os.path.join(HV, "gap-results.jsonl")      # 1件ごとの結果(記録用。 正の判定は rejudge)
_VOL_KIND = "kindle-search-kw-vol"                   # rejudge は kindle-search* を全部読む / kw-targets は kw* を数えない


def gap_targets(order_seed):
    """取り直す価値のある巻を選ぶ(API は呼ばない)。 candidates-v2.jsonl の「なし」のうち
    capped = 検索が100件(10頁)で打ち切られた頁の巻 / mid = 前後の巻は採れているのに抜けた巻 / released = 照会した後に発売された巻
    edge = 同じ版の別の巻は採れているのに、端(1巻側/最新側)だけ抜けた巻(2026-12-22 追加。 巻番号つきでは未照会だった)
    retry = 巻番号つきで一度引いて出なかった巻(前後の巻は採れている)を、作者名を外した別の言い方で1回だけ引き直す(form=2)
    skipped = 同じ版の別の巻は採れているのに、3回空振りの打ち切り(gave_up)で一度も引いていない巻(2026-12-23 追加。 題のふりがな・別名義の作者を
              「無関係」と数え、怪物事変/Hey!リキ/パタリロ! など 308巻/45頁が済みになっていた) → 作者なし(form=2)で1回だけ引く
    author = 照会の後に著者欄を直した頁で、Kindle が1巻も出ていない物を頁ごと引き直す(2026-12-23 追加)
    + new_page = まだ一度も照会していない頁。 発売前の巻は入れない(発売後に打ち直せば released で入る)。"""
    import gzip, glob
    if not os.path.exists(CAND2):
        raise SystemExit("candidates-v2.jsonl が無い。先に rejudge を打つ(API は呼ばない)")
    age = (time.time() - os.path.getmtime(CAND2)) / 86400
    if age > 3:
        print(f"★candidates-v2.jsonl が {age:.0f}日前の物。 先に rejudge を打つと正確になる", flush=True)
    capped, last, over = set(), {}, {}
    rx = re.compile(r'"at": "([^"]+)", "kind": "(kindle-search[^"]*)", "slug": "([^"]+)"')
    for f in sorted(glob.glob(os.path.join(RAW_DIR, "*.jsonl.gz"))):
        for ln in gzip.open(f, "rt", encoding="utf-8"):
            m = rx.search(ln[:400])
            if m and m.group(2) == _VOL_KIND and '"itemPage": 1,' in ln[:3000]:
                tot = re.search(r'"totalResultCount": (\d+)', ln)
                q = re.search(r'"keywords": "([^"]*)"', ln[:3000])
                if tot and int(tot.group(1)) > 10 and q:
                    k2 = re.search(r"（(\d+)）$", q.group(1))
                    k1 = None if k2 else re.search(r" (\d+)(?: \D+)?$", q.group(1))
                    if k2 or k1:
                        over[(m.group(3), int((k2 or k1).group(1)))] = 2 if k2 else 1
                continue
            if not m or m.group(2).startswith((_VOL_KIND, _AU_KIND)) or '"status": 200' not in ln[:3000]:
                continue
            at, _, src = m.groups()
            last[src] = max(last.get(src, ""), at[:10])
            if '"itemPage": 10,' in ln[:3000] and len(((json.loads(ln).get("resp") or {}).get("searchResult") or {}).get("items") or []) == 10:
                capped.add(src)
    today = time.strftime("%Y-%m-%d")
    d = os.path.join(ROOT, "data", "manga.v2")
    live = {f[:-4] for f in os.listdir(d) if f.endswith(".yml")}
    by = defaultdict(list)
    for ln in open(CAND2, encoding="utf-8"):
        r = json.loads(ln)
        if r["src"] in live:
            by[(r["src"], r["edition"])].append(r)
    units = {}
    # 巻番号つきで実際に引いて出なかった巻(gave_up=引いていない は含めない)
    asked, gave = set(), set()
    if os.path.exists(GAP_LOG):
        for ln in open(GAP_LOG, encoding="utf-8"):
            g = json.loads(ln)
            if g["mode"] == "vol" and g["result"] == "none":
                asked.add(f"{g['src']}|{g['number']}")
            elif g["mode"] == "vol" and g["result"] == "gave_up" and g.get("type") != "skipped":
                gave.add(f"{g['src']}|{g['number']}")
    gave -= asked
    for (src, _), vs in by.items():
        tk = [v["number"] for v in vs if v["verdict"] == "take"]
        for v in vs:
            od, q = v["our_date"] or "", last.get(src, "")
            if v["verdict"] != "none" or od[:len(od)] > today[:len(od)]:
                continue
            if src in capped:
                ty = "capped"
            elif tk and min(tk) < v["number"] < max(tk):
                ty = "mid"
            elif q and len(od) >= 7 and (od > q if len(od) >= 10 else od >= q[:7]):
                ty = "released"
            elif tk:
                ty = "edge"
            else:
                continue
            k = f"{src}|{int(v['number'])}" + (f"|{od}" if ty == "released" else "")
            u = {"key": k, "src": src, "mode": "vol", "number": int(v["number"]), "type": ty}
            if ty == "edge":  # 12/22 の試し=作者つきで出なかった4巻が、作者を外した form=2 では4巻とも出た → 端は最初から form=2
                u.update(key=f"{src}|{int(v['number'])}|f2", form=2)
            if tk and f"{src}|{int(v['number'])}" in asked:  # 一度引いた巻 = 言い方を変えて1回だけ(済みなら _gap_left が外す)
                u.update(key=f"{src}|{int(v['number'])}|f2", type="retry", form=2)
            elif tk and f"{src}|{int(v['number'])}" in gave:
                u.update(key=f"{src}|{int(v['number'])}|s2", type="skipped", form=2)
            units.setdefault((src, int(v["number"])), u)
    done = set(open(DONE, encoding="utf-8").read().split()) if os.path.exists(DONE) else set()
    def _released(s):  # 発売済みの巻が1つも無い予約だけの頁は引かない(2026-12-30: 976頁中159頁)。 日付の無い巻は引く側に倒す
        ds = re.findall(r"^\s*(?:- )?release_date: *['\"]?(\d{4}[-\d]*)?", open(os.path.join(d, s + ".yml"), encoding="utf-8").read(), re.M)
        return not ds or any(not x or x <= today[:len(x)] for x in ds)
    out = [{"key": f"{s}|page", "src": s, "mode": "page", "number": None, "type": "new_page"} for s in sorted(live - done) if _released(s)]
    out += list(units.values())
    # ruby = 題にふりがなが在り(「2.5次元の誘惑(リリサ)」)まだ1巻も採れていない頁。 検索語からふりがなを外して頁ごと1回だけ引き直す(2026-12-23)
    any_ok = {s for (s, _), vs in by.items() if any(v["verdict"] != "none" for v in vs)}
    slug_of = {s: vs[0]["slug"] for (s, _), vs in by.items()}
    ttl = {r[0]: r[1] for r in json.load(open(os.path.join(ROOT, "data", "manga-list-index.json"), encoding="utf-8"))["d"]}
    out += [{"key": f"{s}|page|ruby", "src": s, "mode": "page", "number": None, "type": "ruby"}
            for s in sorted({s for s, _ in by} - any_ok)
            if s in done and _RUBY.search(unicodedata.normalize("NFKC", ttl.get(slug_of[s], "")))]
    # author = 前回の照会の後(同じ日を含む)に著者欄へ名前を足した頁で、Kindle が1巻も出ていない物。 検索語に作者名を使うので、
    #   間違った/欠けた作者名で引いていた → 頁ごと1回だけ引き直す(key に是正日 = 同じ是正では二度引かない・2026-12-23)
    src_of, fixed = {v: k for k, v in slug_of.items()}, {}
    _nm = lambda x: {re.sub(r"\s", "", (a.get("name") if isinstance(a, dict) else a[0] if isinstance(a, list) and a else a) or "") for k in ("authors", "original_authors") for a in x.get(k) or []}
    for fn in ("author-overrides-changelog", "preorder-page-fix-changelog", "edition-fix-changelog"):
        for ln in open(os.path.join(ROOT, "data", "seeds", fn + ".jsonl"), encoding="utf-8"):
            r = json.loads(ln) if ln.strip() else {}
            bf, af = r.get("before"), r.get("after")
            if isinstance(bf, dict) and isinstance(af, dict) and "authors" in af and _nm(af) - _nm(bf):
                fixed[r.get("slug")] = str(r.get("at") or "")[:10]
    for sl, at in sorted((k, v) for k, v in fixed.items() if k and v):
        s = src_of.get(sl)
        if s and s in live and s not in any_ok and last.get(s) and last[s] <= at:
            out.append({"key": f"{s}|page|author-{at}", "src": s, "mode": "page", "number": None, "type": "author"})
    # deep = 巻番号つき検索が10件を超え、1頁目だけ見て「なし」にした巻(続きの頁を読む・2026-12-23)
    have = {json.loads(ln)["isbn13"] for ln in open(os.path.join(ROOT, "data", "seeds", "kindle-asin.jsonl"), encoding="utf-8") if ln.strip()}
    none = {(s, int(v["number"])): v for (s, _), vs in by.items() for v in vs if v["verdict"] == "none" and v["isbn13"] not in have}
    for (s, n) in sorted(over):
        if (s, n) in none:
            f2 = over[(s, n)]
            out = [u for u in out if not (u["src"] == s and u["number"] == n)]
            out.append({"key": f"{s}|{n}|deep", "src": s, "mode": "vol", "number": n, "type": "deep", "form": f2})
    # author_all = 発売済みの「なし」が残る頁の作者を、名前だけで全部取る(1人1回・題の言い方に左右されない・2026-12-23 ユーザ案)
    auth, rows_ = defaultdict(set), {r[0]: r for r in json.load(open(os.path.join(ROOT, "data", "manga-list-index.json"), encoding="utf-8"))["d"]}
    for (s, _), v in none.items():
        od = v["our_date"] or ""
        r = rows_.get(v["slug"])
        if not od or od > today[:len(od)] or not r or not (r[8] or r[9]):
            continue
        a = (r[8] or r[9])[0].split("\t")[0].strip()
        if len(norm(a)) >= 2 and a not in ("(unknown)", "unknown", "不明", "編著", "アンソロジー", "オムニバス"):
            auth[a].add(s)
    out += [{"key": f"@au|{a}", "src": f"@au:{a}", "mode": "author", "number": None, "type": "author_all", "author": a, "pages": len(ss)}
            for a, ss in sorted(auth.items())]
    pages = sorted({u["src"] for u in out})
    random.Random(order_seed).shuffle(pages)  # ★人気順にしない
    pages.sort(key=lambda s: s.startswith("@au:"))  # 名指しの巻を先に、作者まるごとを後に
    g = defaultdict(list)
    for u in out:
        g[u["src"]].append(u)
    with open(GAP_TARGETS, "w", encoding="utf-8", newline="\n") as fo:
        for s in pages:
            for u in sorted(g[s], key=lambda u: u["number"] or 0):
                fo.write(json.dumps(u, ensure_ascii=False) + "\n")
    c = Counter(u["type"] for u in out)
    print(f"穴埋めの対象 {len(out)}件 / {len(pages)}頁 {dict(c)} → {GAP_TARGETS}")
    if c["author_all"]:
        print(f"作者まるごと {c['author_all']}人 = 1人平均3.3回として 約{c['author_all'] * 3.3 * 12.4 / 3600:.0f}時間(下の時間には1人1回分しか入っていない)")
    print(f"最大 約{len(out) * 12.4 / 3600:.1f}時間(隣の巻が一緒に見つかった分・3回続けて何も出ない頁は飛ばすので、実際はこれより短い)")


def _gap_left():
    if not os.path.exists(GAP_TARGETS):
        return None, []
    tg = [json.loads(ln) for ln in open(GAP_TARGETS, encoding="utf-8") if ln.strip()]
    dn = set(open(GAP_DONE, encoding="utf-8").read().splitlines()) if os.path.exists(GAP_DONE) else set()
    return tg, [u for u in tg if u["key"] not in dn]


def search_vol(pi, number, form=1, q0=None):
    """巻番号つきの keywords 検索を1回。 form=1: 題+巻番号+作者 / form=2: 題+（巻番号）(作者なし) / form=3: 題+N巻(作者なし)。
    q0(対象の "q" 欄・2026-12-31): 言い方を丸ごと指定 = 隣の巻の Kindle の題の番号だけ替えた物。頁の題では出ない巻に使う。"""
    t = re.sub(r"[!！?？]+", " ", _no_ruby(pi["title"])).strip()
    q = f"{t}（{number}）" if form == 2 else f"{t} {number}巻" if form == 3 else " ".join(x for x in (t, str(number), pi["author"]) if x)
    q = q0 or q
    # ★2026-12-23 Re:ゼロ第四章4巻(ユーザ共有の画面): 「第四章 … 4」が166件に当たり、1頁目は14〜1巻で4巻が無い = 1頁目だけ見て「なし」にしていた。
    #   目当ての巻が出るまで続きの頁をめくる(最大10頁)。 題の合う物が1件も無い頁が出たら、その先は無関係なのでやめる。
    out, nt = [], norm(t)
    for page in range(1, 11):
        req = {"keywords": q, "searchIndex": "KindleStore", "itemCount": 10, "itemPage": page, "resources": FULL}
        st, resp = call("searchItems", req)
        save_raw(_VOL_KIND, req, st, resp, pi["src"])
        if st != 200:
            break
        br = [_item_brief(x) for x in ((resp.get("searchResult") or {}).get("items") or [])]
        out += br
        if len(br) < 10 or not any(nt in norm(b["title"]) for b in br):
            break
        if any(int(r["number"]) == number and r["kindle_asin"] for r in judge_page(pi, out)):
            break
    # ★2026-12-30 名探偵コナン(ユーザ共有の画面=全109巻在る): 当時の頁の作者が「太田勝」と誤っていて「名探偵コナン 70 太田勝」= 0件 →「無い」で済みにしていた。
    #   作者つきで1件も返らない時は、作者を外した言い方(form 2)でもう1回引く。
    if form == 1 and not q0 and not out and pi["author"]:
        return search_vol(pi, number, 2)
    return out


_AU_KIND = "kindle-search-author-all"


def search_author_all(name):
    """★2026-12-23 作者名だけで Kindle の本を全部取る(題も巻も付けない・最大100件)。 判定は rejudge(手元)。 → 件数。
    author 指定で0件なら keywords でもう1回(title/author 指定は時々0件を返す癖がある)。"""
    n = 0
    for field in ("author", "keywords"):
        for page in range(1, 11):
            req = {field: name, "searchIndex": "KindleStore", "itemCount": 10, "itemPage": page, "resources": FULL}
            st, resp = call("searchItems", req)
            save_raw(_AU_KIND, req, st, resp, "@au:" + name)
            if st != 200:
                return n
            its = (resp.get("searchResult") or {}).get("items") or []
            n += len(its)
            if len(its) < 10:
                break
            # keywords は作者と無関係な物も出るので、作者の合う物が無い頁でやめる
            if field == "keywords" and not any(norm(name) in norm(a) for x in its for a in _item_brief(x)["authors"] if a):
                break
        if n:
            break
    return n


def harvest_gap(max_calls):
    """gap-targets.jsonl を続きから回す。 間隔・二重起動ガード・STOP札・200以外で即停止は harvest と同じ(call() 経由)。
    頁の中は 最初→最後→真ん中→残り の順。 応答に入っていた隣の巻は検索せずに済みにする。
    3回引いて題と作者の合う物が1件も無い頁は、残りの巻を引かない(Kindle版が無い頁に何十回も使わない)。"""
    if _another_running():
        raise SystemExit("台帳に5分以内の呼出あり = 別の収穫が走っている。二重起動しない(止めるなら STOP ファイル)")
    tg, todo = _gap_left()
    if tg is None:
        raise SystemExit("gap-targets.jsonl が無い。先に gap-targets を打つ(API は呼ばない)")
    if os.path.exists(STOPF):
        os.remove(STOPF)
    print(f"穴埋め: 対象{len(tg)}件 / 済{len(tg) - len(todo)} / 残{len(todo)} / 直近24時間 {_used_24h()} 単位", flush=True)
    print(f"照合用の題索引 {_fill_title_index()}題", flush=True)
    g = defaultdict(list)
    for u in todo:
        g[u["src"]].append(u)
    stat, t0, npage = Counter(), time.time(), 0

    def finish(u, res):
        with open(GAP_LOG, "a", encoding="utf-8") as fo:
            fo.write(json.dumps({**u, "result": res, "at": time.strftime("%Y-%m-%d %H:%M:%S")}, ensure_ascii=False) + "\n")
        with open(GAP_DONE, "a", encoding="utf-8") as fo:
            fo.write(u["key"] + "\n")
        stat[res] += 1

    def stop_now():
        if os.path.exists(STOPF):
            print(f"[{time.strftime('%H:%M')}] STOP ファイルを見て停止", flush=True)
            os.remove(STOPF)
            return True
        return bool(max_calls) and CALLS["searchItems"] >= max_calls

    halted = False
    try:
        for src, us in g.items():
            if halted or stop_now():
                break
            if us[0]["mode"] == "author":
                n = search_author_all(us[0]["author"])
                finish(us[0], "author_ok" if n else "author_none")
                npage += 1
                if npage % 25 == 0:
                    print(f"[{time.strftime('%H:%M')}] {npage}/{len(g)} / {dict(stat)} / 呼出{CALLS['searchItems']}"
                          f" / {(time.time() - t0) / 60:.0f}分 / 24h {_used_24h()}単位", flush=True)
                continue
            p = os.path.join(ROOT, "data", "manga.v2", src + ".yml")
            if not os.path.exists(p):
                continue  # 作り直し中などで一時的に無い = 済みにせず次回へ
            pi = page_info(p)
            if pi is None:
                for u in us:
                    finish(u, "skip")
                if any(u["mode"] == "page" for u in us):
                    with open(DONE, "a", encoding="utf-8") as fo:
                        fo.write(src + "\n")
                continue
            if pi["author"] in ("(unknown)", "unknown", "不明"):
                pi["author"] = ""
            pg = [u for u in us if u["mode"] == "page"]
            if pg:  # 未照会の頁 = 1巡目と同じ2段の検索
                items = search_kindle(pi, with_author=bool(pi["author"]))
                if pi["author"] and not any(r["verdict"] != "none" for r in judge_page(pi, items)):
                    items += search_kindle(pi, with_author=False)
                hit = any(r["verdict"] != "none" for r in judge_page(pi, items))
                finish(pg[0], "hit" if hit else "none")
                with open(DONE, "a", encoding="utf-8") as fo:
                    fo.write(src + "\n")
            vs = [u for u in us if u["mode"] == "vol"]
            order = [vs[0], vs[-1], vs[len(vs) // 2]] + vs if vs else []
            # ★2026-12-23 ふりがな抜きの題・頁の著者の誰か でも「関係あり」と数える(先頭の著者と題の全文だけだと、在る頁まで3回で打ち切っていた)
            nts = {x for x in (norm(pi["title"]), norm(_no_ruby(unicodedata.normalize("NFKC", pi["title"])))) if x}
            pas = [x for x in (norm(a) for a in [pi["author"], *(pi.get("authors") or [])]) if x]
            seen, got, tried, related = set(), set(), 0, False
            for u in order:
                if u["key"] in seen:
                    continue
                if u["number"] in got:
                    finish(u, "hit_neighbor"); seen.add(u["key"])
                    continue
                if tried >= 3 and not related and u.get("type") != "series":  # series=打ち切りで引けていなかった巻を含むので全部引く
                    finish(u, "gave_up"); seen.add(u["key"])
                    continue
                if stop_now():
                    halted = True
                    break
                items = search_vol(pi, u["number"], u.get("form", 1), u.get("q"))
                tried += 1
                related = related or any(any(t in norm(vol_of(b["title"])[0]) for t in nts) and
                                         (not pas or any(p in norm(a) or norm(a) in p for p in pas for a in b["authors"] if norm(a))) for b in items)
                got |= {int(r["number"]) for r in judge_page(pi, items) if r["kindle_asin"]}
                related = related or bool(got)
                finish(u, "hit" if u["number"] in got else "none"); seen.add(u["key"])
            npage += 1
            if npage % 25 == 0:
                print(f"[{time.strftime('%H:%M')}] {npage}/{len(g)}頁 / {dict(stat)} / 呼出{CALLS['searchItems']}"
                      f" / {(time.time() - t0) / 60:.0f}分 / 24h {_used_24h()}単位", flush=True)
    except SystemExit as e:
        print(f"停止: {e}", flush=True)
    print(f"\n今回 {npage}頁 / {dict(stat)} / 呼出{dict(CALLS)} / 残{len(_gap_left()[1])}件 / 24h {_used_24h()}単位", flush=True)


def _catalog_fill(pages, items):
    """★2026-12-23 ユーザ「検索文言を緩くして全部取得して(手元で)判断」: 自分の頁の検索に出なかった本が、別の頁・作者まるごと(author_all)の
    応答に入っていることがある(チ。/DEAR BOYS ACT II/バキ外伝 など 12/23 実測 約490巻が検索ゼロ回で採れた)。
    全検索の商品を1つの一覧にして、「なし」の巻だけを同じ照合でもう一度見る。 既に採る/見直しの巻は変えない。
    ほかで採っている ASIN・漫画でない物は使わない。 著者違いの見直し(author/author_alt_b)は一覧が広い分ほぼ同題の別作品なので「なし」のまま。"""
    cat = {a: b for d in items.values() for a, b in d.items()}
    used = {o["kindle_asin"] for _, rows in pages for o in rows if o["verdict"] == "take"}
    head = defaultdict(list)
    for a, b in cat.items():
        if a in used or _not_manga(b["nodes"]):
            continue
        t = norm(b["title"])
        if len(t) >= 2:
            head[t[:3]].append((t, a))
    n = Counter()
    for pi, rows in pages:
        left = {(o["edition"], o["number"], o["isbn13"]): i for i, o in enumerate(rows) if o["verdict"] == "none"}
        nt = norm(pi["title"])
        if not left or not nt:
            continue
        pre = nt[:max(3, min(len(nt), 6))]
        its = [cat[a] for t, a in head.get(nt[:3], []) if t.startswith(pre)]
        if not its:
            continue
        for o in judge_page(pi, its):
            i = left.get((o["edition"], o["number"], o["isbn13"]))
            if i is None or o["verdict"] == "none" or o.get("why") in ("author", "author_alt_b"):
                continue
            rows[i] = {**o, "via": "catalog"}
            n[o["verdict"]] += 1
    return n


def rejudge():
    """★2026-12-20 API を呼ばずに、 保存した生応答(raw/*.jsonl.gz の全検索)で全頁を判定し直す → candidates-v2.jsonl。
    今の照合(副題の長さ上限なし・別頁題の除外・版の一致・同ASINの版重複・話売り・異体字)で作る。 収穫中でも走らせてよい
    (candidates.jsonl には触らない)。 頁をまたぐ同ASIN = Kindle題がその頁の題と完全一致する頁だけ残し、 他は見直し。"""
    import gzip, glob
    import yaml  # noqa
    t0 = time.time()
    items, seen = defaultdict(dict), set()
    for f in sorted(glob.glob(os.path.join(RAW_DIR, "*.jsonl.gz"))):
        for ln in gzip.open(f, "rt", encoding="utf-8"):
            if '"kind": "kindle-search' not in ln[:200]:
                continue
            o = json.loads(ln)
            s = o.get("slug")
            if not s or o.get("status") != 200:
                continue
            seen.add(s)
            for it in ((o.get("resp") or {}).get("searchResult") or {}).get("items") or []:
                b = _item_brief(it)
                items[s][b["asin"]] = b
    print(f"生応答: 検索した頁 {len(seen)} / 結果のある頁 {len(items)} ({time.time() - t0:.0f}秒)", flush=True)
    d = os.path.join(ROOT, "data", "manga.v2")
    pis = []
    for f in sorted(os.listdir(d)):
        if f.endswith(".yml") and f[:-4] in seen:
            pi = page_info(os.path.join(d, f))
            if pi is not None:
                if pi["author"] in ("(unknown)", "unknown", "不明"):
                    pi["author"] = ""
                pis.append(pi)
    _fill_title_index()
    for pi in pis:  # 頁ファイルの題(索引と表記が違う時の取りこぼし防止)も足す
        TITLE_INDEX.setdefault(norm(pi["title"]), set()).update({pi["slug"], pi["src"]})
    print(f"頁 {len(pis)} を読み込み ({time.time() - t0:.0f}秒)", flush=True)
    out = []
    pages = [(pi, judge_page(pi, list(items.get(pi["src"], {}).values()))) for pi in pis]
    n_cat = _catalog_fill(pages, items)
    print(f"全検索の商品一覧から補った巻: {dict(n_cat)} ({time.time() - t0:.0f}秒)", flush=True)
    for _, rows in pages:
        out += rows
    # 頁をまたぐ同ASIN
    title_of = {pi["src"]: norm(pi["title"]) for pi in pis}
    by = defaultdict(list)
    for o in out:
        if o["verdict"] == "take":
            by[o["kindle_asin"]].append(o)
    for lst in by.values():
        if len({o["src"] for o in lst}) < 2:
            continue
        kb = norm(vol_of(lst[0]["kindle_title"])[0])
        ex = {o["src"] for o in lst if title_of.get(o["src"]) == kb}
        # ★2026-12-22 題が完全一致する頁が無い時は、発売日の合う頁(A)が1つだけならその頁(「〜第8部 ジョジョリオン 25」=
        #   ジョジョリオンの頁はA・ジョジョ本編の頁はB。 以前は両方とも見直しに落ちて、正しい方まで外れていた)
        if len(ex) != 1:
            ex = {o["src"] for o in lst if o["grade"] == "A"}
        for o in lst:
            if len(ex) != 1 or o["src"] not in ex:
                o["verdict"], o["why"] = "review", "cross_page_asin"
    with open(CAND2, "w", encoding="utf-8", newline="\n") as fo:
        for o in out:
            fo.write(json.dumps({**o, "at": time.strftime("%Y-%m-%d")}, ensure_ascii=False) + "\n")
    # 旧判定(candidates.jsonl の最後の行)との比較
    old = {}
    if os.path.exists(CAND):
        for ln in open(CAND, encoding="utf-8"):
            r = json.loads(ln)
            old[(r["src"], r["edition"], r["number"], r["isbn13"])] = r["verdict"]
    tr, c, why = Counter(), Counter(), Counter()
    for o in out:
        c[o["verdict"]] += 1
        tr[(old.get((o["src"], o["edition"], o["number"], o["isbn13"]), "-"), o["verdict"])] += 1
        if o["verdict"] == "review":
            why[o.get("why") or "B(版の巻がそろわない)"] += 1
    print(f"新判定: 採る {c['take']} / 見直し {c['review']} / なし {c['none']}  → {CAND2} ({time.time() - t0:.0f}秒)")
    print("見直しの理由:", dict(why.most_common()))
    print("旧→新:", ", ".join(f"{a}→{b} {n}" for (a, b), n in tr.most_common()))


def summary():
    c, seen = Counter(), {}
    if os.path.exists(CAND):
        for ln in open(CAND, encoding="utf-8"):
            r = json.loads(ln)
            seen[(r["src"], r["edition"], r["number"], r["isbn13"])] = r
    for r in seen.values():
        c[r["verdict"]] += 1
    p = Counter()
    if os.path.exists(PAPER):
        for ln in open(PAPER, encoding="utf-8"):
            p["有" if json.loads(ln)["paper"] else "無"] += 1
    done = len(open(DONE, encoding="utf-8").read().split()) if os.path.exists(DONE) else 0
    total = sum(1 for f in os.listdir(os.path.join(ROOT, "data", "manga.v2")) if f.endswith(".yml"))
    run = "走っている" if _another_running() else "止まっている"
    print(f"[{run}] 全{total}頁中 済 {done}頁 (残{total - done}) / 巻: 採る {c['take']} / 見直し {c['review']} / なし {c['none']} / 紙の商品頁: {dict(p)}"
          f" / 直近24時間の呼出 {_used_24h()} / 予算 {DAILY_BUDGET}")
    if os.path.exists(KW_TARGETS):
        tg = open(KW_TARGETS, encoding="utf-8").read().split()
        kd = set(open(KW_DONE, encoding="utf-8").read().split()) if os.path.exists(KW_DONE) else set()
        print(f"keywords 取り直し: 対象 {len(tg)}頁 / 済 {sum(1 for s in tg if s in kd)} / 残 {sum(1 for s in tg if s not in kd)}")
    gt, gl = _gap_left()
    if gt is not None:
        print(f"穴埋め(巻番号つき): 対象 {len(gt)}件 / 済 {len(gt) - len(gl)} / 残 {len(gl)}")


# ---------------- 実行 ----------------
ROW = "アカサタナハマヤラワ"


def pick_authors(by, n, seed):
    """50音の行 × 年代が偏らないように(人気順にしない)。 巻3〜150冊の作者から。"""
    rnd = random.Random(seed)
    pool = defaultdict(list)
    for a, pgs in by.items():
        tot = sum(len(p["vols"]) for p in pgs)
        if not (3 <= tot <= 150) or len(a) < 2:
            continue
        yrs = [p["year"] for p in pgs if p["year"]]
        if not yrs:
            continue
        dec = (min(yrs) // 10) * 10
        pool[dec].append(a)
    decs = sorted(d for d in pool if d >= 1960)
    out = []
    i = 0
    while len(out) < n and i < 200:
        d = decs[i % len(decs)]
        c = rnd.choice(pool[d])
        if c not in out:
            out.append(c)
        i += 1
    return out


def run(authors, by, tag):
    od = os.path.join(CACHE, tag)
    os.makedirs(od, exist_ok=True)
    fi = open(os.path.join(od, "items.jsonl"), "w", encoding="utf-8")
    fm = open(os.path.join(od, "match.tsv"), "w", encoding="utf-8")
    fm.write("author\tslug\ttitle\tnumber\tisbn13\tour_date\tgrade\tkindle_asin\tkindle_date\tkindle_title\tdays\n")
    rep = []
    tot = Counter()
    for a in authors:
        c0 = (CALLS['searchItems'] + CALLS['getItems'])
        items, total, capped = kindle_by_author(a)
        for it in items:
            fi.write(json.dumps({"author_q": a, **it}, ensure_ascii=False) + "\n")
        rows = match_author(by.get(a, []), items)
        for r in rows:
            fm.write(a + "\t" + "\t".join(str(x) for x in r) + "\n")
        g = Counter(r[5][0] for r in rows)
        calls = (CALLS['searchItems'] + CALLS['getItems']) - c0
        line = (f"{a}: 呼出{calls} / Kindle {len(items)}件(総{total}{'・100件の壁' if capped else ''}) / "
                f"自サイト {len(by.get(a, []))}頁 {len(rows)}巻 → A {g['A']} / B {g['B']} / なし {g['-']}")
        print(line, flush=True)
        rep.append(line)
        tot.update({"calls": calls, "items": len(items), "vols": len(rows), "A": g["A"], "B": g["B"], "none": g["-"]})
    s = (f"\n計: 呼出{tot['calls']} / Kindle {tot['items']}件 / 自サイト{tot['vols']}巻 → "
         f"A {tot['A']} ({tot['A'] / max(1, tot['vols']):.0%}) / B {tot['B']} / なし {tot['none']}")
    print(s)
    open(os.path.join(od, "report.txt"), "w", encoding="utf-8").write("\n".join(rep) + s + "\n")
    print("出力:", od)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("trial"); t.add_argument("--n", type=int, default=10); t.add_argument("--seed", type=int, default=1121)
    o = sub.add_parser("author"); o.add_argument("name")
    pp = sub.add_parser("pages"); pp.add_argument("--n", type=int, default=10); pp.add_argument("--seed", type=int, default=2211)
    pp.add_argument("--max-pages", type=int, default=60)
    hv = sub.add_parser("harvest"); hv.add_argument("--max-pages", type=int, default=0); hv.add_argument("--seed", type=int, default=20261121)
    hv.add_argument("--kindle-only", action="store_true", help="紙の照会をしない(電子優先)")
    sub.add_parser("status")
    sub.add_parser("rejudge", help="保存した生応答で全頁を判定し直す(API不要)→ candidates-v2.jsonl")
    kt = sub.add_parser("kw-targets", help="title検索が全部0件だった頁を生応答から選ぶ(API不要)")
    kt.add_argument("--seed", type=int, default=20261220)
    hk = sub.add_parser("harvest-kw", help="kw-targets の頁を keywords 検索で取り直す(続きから)")
    hk.add_argument("--max-pages", type=int, default=0)
    gt = sub.add_parser("gap-targets", help="巻番号つきで取り直す巻を選ぶ(API不要)")
    gt.add_argument("--seed", type=int, default=20261222)
    hg = sub.add_parser("harvest-gap", help="gap-targets を巻番号つき検索で回す(続きから)")
    hg.add_argument("--max-calls", type=int, default=0)
    a = ap.parse_args()
    if a.cmd == "gap-targets":
        return gap_targets(a.seed)
    if a.cmd == "harvest-gap":
        return harvest_gap(a.max_calls)
    if a.cmd == "harvest":
        return harvest(a.seed, a.max_pages, a.kindle_only)
    if a.cmd == "rejudge":
        return rejudge()
    if a.cmd == "kw-targets":
        return kw_targets(a.seed)
    if a.cmd == "harvest-kw":
        return harvest_kw(a.max_pages)
    if a.cmd == "status":
        return summary()
    print("自サイトの頁を読み込み中…", flush=True)
    by = load_pages()
    if a.cmd == "trial":
        au = pick_authors(by, a.n, a.seed)
        print("選んだ作者:", " / ".join(au))
        run(au, by, f"trial-{time.strftime('%Y%m%d-%H%M')}")
    elif a.cmd == "pages":
        au = pick_authors(by, a.n, a.seed)
        print("選んだ作者:", " / ".join(au))
        run_pages(au, by, f"pages-{time.strftime('%Y%m%d-%H%M')}", a.max_pages)
    else:
        run([a.name], by, f"author-{time.strftime('%Y%m%d-%H%M')}")


if __name__ == "__main__":
    main()
