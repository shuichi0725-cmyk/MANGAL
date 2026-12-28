#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""楽天仮ヨミのNDL照合ワーカー (= A裁定「漏れない仕組み」の実体。日次蒸留の定常工程)

data/seeds/rakuten-kana-pending.jsonl の status=pending を古い順に NDL SRU(by-ISBN)で照合:
  - NDLにタイトルヨミあり → 楽天仮ヨミと比較(正規化: 長音/中点/スペース差は同一視)
      一致   → status=confirmed (verified_at付与)
      不一致 → status=mismatch + docs/production-diagnostics/kana-mismatch.tsv へ(slug直し要否の人間判断)
  - NDL未収載 → pending のまま残る(=漏れない。納本まで毎日試行される)
使い方: python scripts/_verify-kana-pending.py [--limit 200]
レート: 1.2s/req・単発429は3→10→30→90s待って再試行・連続429(4回)で中断。
"""
import sys as _sys_h
if any(_a in ("-h", "--help") for _a in _sys_h.argv[1:]):   # ★--help で本体を走らせない(2026-10-03 apply-zokkan を誤実行し touched を空で上書き)
    print(__doc__ or "(no doc)"); _sys_h.exit(0)
import json, os, re, sys, time, html, unicodedata, urllib.request, urllib.parse, urllib.error, datetime
sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _rate_gate  # ★NDLプロセス間グローバル・レートゲート(_lookup等と共有)
PEND = os.path.join(ROOT, "data", "seeds", "rakuten-kana-pending.jsonl")
MISS = os.path.join(ROOT, "docs", "production-diagnostics", "kana-mismatch.tsv")
LIMIT = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else 200
TODAY = datetime.date.today().isoformat()
NDL_429_BACKOFF = (3, 10, 30, 90)  # _lookup.ndl_live_retry と同じ

def norm_kana(s):
    """比較用正規化: NFKC・ひら→カタ・スペース/中点/長音記号ゆらぎを吸収"""
    s = unicodedata.normalize("NFKC", str(s or ""))
    s = "".join(chr(ord(c) + 0x60) if "ぁ" <= c <= "ん" else c for c in s)
    # ★助詞と濁音の書き方の違い(ハ/ワ・ヲ/オ・ヅ/ズ)は不一致に数えない(2026-12-29: 国会は発音どおり「ワ・オ」で書く)
    return re.sub(r"[\s　・=・、。!！?？\-ーf~〜]", "", s).translate(str.maketrans("ハヘヲヅヂ", "ワエオズジ"))


_VOL_WORD = "イチ|ニ|サン|ヨン|シ|ゴ|ロク|ナナ|シチ|ハチ|キュウ|ジュウ"
_VOL_END = re.compile(r"(?:ダイ)?(?:[0-9]{1,3}|(?:ゼロ){0,2}(?:" + _VOL_WORD + r"){1,2})(?:カン|シュウ)?|\([0-9]{1,3}\)|[0-9]{0,3}(?:ジョウ|チュウ|ゲ)(?:カン)?|アット(?:マーク)?コミック(?:ダイ)?(?:[0-9]{1,3}|" + _VOL_WORD + r")?(?:カン)?")


def kana_match(mine, ndl):
    """題のよみが同じか。国会のよみは「題 : 副題」・巻番号・上下巻・レーベル(@COMIC)の読みまで続くので、題の所だけで比べる。
    2026-12-29: 副題つき・@COMIC・(001) の形がすべて「不一致」になり、本当の食い違い(約80件)が600件の中に埋もれていた。"""
    a = norm_kana(mine)
    if not a:
        return False
    for part in (ndl, re.split(r"\s*[:：]\s*", str(ndl or ""))[0]):
        b = norm_kana(part)
        if a == b:
            return True
        for x, y in ((a, b), (b, a)):
            if x and y.startswith(x) and _VOL_END.fullmatch(y[len(x):]):
                return True
    return False


def local_ndl_kana(isbns):
    """手元の国会図書館データ(全件)から題のよみを1回で引く(約3秒)。★2026-12-29: 国会の応答が遅い日でも進むように、先にこちらを見る。"""
    import gzip
    f = os.path.join(ROOT, ".cache", "ndl-dump", "all.jsonl.gz")
    out, pat = {}, re.compile(r"97[89]\d{10}")
    if not os.path.exists(f):
        return out
    for l in gzip.open(f, "rt", encoding="utf-8"):
        k = l.find('"isbn"')
        if k < 0:
            continue
        hit = set(pat.findall(l[k:k + 400])) & isbns
        if hit:
            kana = next((t.get("kana") for t in json.loads(l).get("title") or [] if t.get("kana")), None)
            for i in hit:
                if kana:
                    out.setdefault(i, kana)
    return out

def ndl_title_kana(isbn):
    """NDL SRUでISBN照会→タイトルヨミ(dc:title内のdcndl:transcription)。無ければNone。"""
    q = f'isbn="{isbn}"'
    p = {"operation": "searchRetrieve", "query": q, "recordSchema": "dcndl", "maximumRecords": "3"}
    req = urllib.request.Request("https://ndlsearch.ndl.go.jp/api/sru?" + urllib.parse.urlencode(p))
    req.add_header("User-Agent", "Mozilla/5.0")
    # ★HTTP 429 は汎用exceptに落とさない(2026-09-02: 旧は握られて規制中も全件叩き続けた)。
    # ★ただし単発429は規制ではない(2026-09-24 実測: 1件目429→後で5件通る→6件目429)。
    #   _lookup.ndl_live_retry と同じ待ち(3→10→30→90s)で吸収し、4回続けて429=連続429の時だけ中断。
    for i, w in enumerate(NDL_429_BACKOFF):
        _rate_gate.wait("ndl", 1.3)  # ★NDLグローバル間隔(_lookup.ndl_live等と共有=並走合算429を防ぐ)
        try:
            xml = html.unescape(urllib.request.urlopen(req, timeout=30).read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code != 429:
                raise
            xml = None
        if xml is not None and "Too Many Requests" not in xml:
            break
        if i == len(NDL_429_BACKOFF) - 1:
            print("★NDL連続429→中断(このバッチの確定分は書き戻す・時間を置いて再開)"); sys.exit(2)
        print(f"  429 → {w}s待って再試行 ({i + 1}/{len(NDL_429_BACKOFF)})", flush=True)
        time.sleep(w)
    m = re.search(r"<dc:title>.*?<dcndl:transcription>([^<]+)</dcndl:transcription>", xml, re.S)
    return m.group(1).strip() if m else None

if not os.path.exists(PEND):
    print("キュー無し"); sys.exit(0)
lines = [json.loads(l) for l in open(PEND, encoding="utf-8") if l.strip()]
pending_idx = [i for i, r in enumerate(lines) if r.get("status") == "pending"]
LOCAL = local_ndl_kana({lines[i].get("isbn") for i in pending_idx})
_loc = [i for i in pending_idx if lines[i].get("isbn") in LOCAL]
_live = [] if "--local-only" in sys.argv else [i for i in pending_idx if lines[i].get("isbn") not in LOCAL][:LIMIT]
targets = _loc + _live   # ★手元で決まる分を先に(件数の上限は国会へ聞く分だけに掛ける)
print(f"キュー総数 {len(lines)} / pending {len(pending_idx)} / 今回照合 {len(targets)}(手元の国会データ {len(_loc)} / 国会へ照会 {len(_live)})")

if "--recheck-mismatch" in sys.argv:   # 前に不一致とした行を今の比べ方で見直す(国会へは聞かない)
    n = 0
    for r in lines:
        if r.get("status") == "mismatch" and kana_match(r.get("title_kana"), r.get("ndl_kana")):
            r["status"] = "confirmed"; r["rechecked_at"] = TODAY; n += 1
    print(f"不一致の見直し: 確定へ {n} / 残り {sum(r.get('status') == 'mismatch' for r in lines)}")
confirmed = mismatched = still = failed = 0
aborted = False
mm_rows = []
for i in targets:
    r = lines[i]
    try:
        ndl = LOCAL.get(r["isbn"]) or ndl_title_kana(r["isbn"])
    except SystemExit:
        aborted = True   # ★429中断でもこのバッチの確定/不一致は捨てない(下で書き戻してから exit 2)
        break
    except Exception:
        # ★照会失敗(タイムアウト等)は「未収載」と別に数える(2026-10-13: NDLが遅い日に93件中約30件が30秒タイムアウトで
        #   落ちたが、表示は全部「NDL未収載」になり、本当に無いのか引けなかっただけなのかが読めなかった)。
        failed += 1
        continue
    # NDL間隔は ndl_title_kana内の _rate_gate が担保(ここでの追加sleepは二重=削除)
    if not ndl:
        still += 1
        continue  # NDL未収載=pendingのまま(漏れない)
    # ★NDLヨミは巻番号/上下巻を含む(ズレタ...ボクラ1 / セイデンジョウカン)→末尾の余分(数字/カン/ノ数字)を許容
    if kana_match(r.get("title_kana"), ndl):
        r["status"] = "confirmed"
        r["ndl_kana"] = ndl
        r["verified_at"] = TODAY
        confirmed += 1
    else:
        r["status"] = "mismatch"
        r["ndl_kana"] = ndl
        r["verified_at"] = TODAY
        mismatched += 1
        mm_rows.append((r.get("slug"), r.get("isbn"), r.get("title"), r.get("title_kana"), ndl))

# 全行書き戻し(atomic)
tmp = PEND + ".tmp"
with open(tmp, "w", encoding="utf-8") as f:
    for r in lines:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")
os.replace(tmp, PEND)
if mm_rows:
    new = not os.path.exists(MISS)
    # ★追記dedup(2026-09-05): 再照会のたびに同じ不一致が積み上がるのを止める。
    _seen = set()
    if not new:
        with open(MISS, encoding="utf-8") as _f:
            _seen = {ln.rstrip("\r\n") for ln in _f}
    with open(MISS, "a", encoding="utf-8") as f:
        if new:
            f.write("slug\tisbn\ttitle\trakuten_kana\tndl_kana\n")
        for row in mm_rows:
            _r = "\t".join(str(x) for x in row)
            if _r in _seen:
                continue
            _seen.add(_r)
            f.write(_r + "\n")
print(f"確定 {confirmed} / 不一致 {mismatched}(→kana-mismatch.tsv) / NDL未収載 {still}(pending継続)"
      + (f" / 照会失敗 {failed}(タイムアウト等=pending継続・時間を置いて再照会)" if failed else ""))
if aborted:
    sys.exit(2)
