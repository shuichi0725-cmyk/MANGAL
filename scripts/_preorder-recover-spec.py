#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""途中の巻しか見つかっていない作品を、1巻から集めて _preorder-gen-from-spec.py の表の下書きにする (= 2026-12-29 新設)

なぜ: 途中の巻だけの作品(12/24=214冊・12/29=259冊)は、全巻の回収 → 題・よみ・役割の確認 → 頁、の順で進める。
  回収と「機械で決められる所」までをここで済ませ、人(AI)は食い違いとジャンルだけを見る。

使い方:
  1) 集める(楽天の題検索を1作1回・約1.3秒/件。長いので裏で流す・再開可)
     python scripts/_preorder-recover-spec.py fetch --tsv docs/production-diagnostics/preorder-midvol-holds.tsv --out .cache/preorders/hits.jsonl [--skip 9784…,…]
       tsv = isbn13<TAB>発売日<TAB>題<TAB>著者<TAB>出版社(1行目は見出し)
  2) 下書き(手元だけ・約20秒)
     python scripts/_preorder-recover-spec.py draft --hits .cache/preorders/hits.jsonl --out .cache/preorders/draft
       → draft.json(作品ごと) と draft.txt(目で読む用。★の行 = 人が決める所)
  3) 直し(patch.yml)を書いて表にする
     python scripts/_preorder-recover-spec.py merge --draft .cache/preorders/draft.json --patch patch.yml --out spec.yml
       patch.yml = {作品キー: {drop: 理由} または {slug:, title:, kana:, genres: [...], artist:, writer:, ...}}
       patch に無い作品は表に入れない(= 見ていない作品を黙って頁にしない)
  4) python scripts/_preorder-gen-from-spec.py spec.yml --hits <hits.jsonl> [--write]
"""
import argparse, csv, gzip, json, os, re, sys, unicodedata
sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
P = lambda *a: os.path.join(ROOT, *a)
nf = lambda s: unicodedata.normalize("NFKC", str(s or ""))
K = ("isbn", "title", "titleKana", "subTitle", "author", "authorKana", "publisherName", "salesDate", "seriesName", "size", "itemPrice", "booksGenreId", "itemCaption", "largeImageUrl")
SPECIAL = re.compile(r"特装版|限定版|付き|小冊子|冊子付|セット|BOX|ボックス版|アンソロジー|公式ガイド|ファンブック|画集|ノベライズ|小説版|合本|プライスパック|全巻")
KATA = {"上": 1, "中": 2, "下": 3}


def nt(s):
    """題の比較用(記号・空白・@COMIC 等の印を落とす)"""
    s = nf(s)
    s = re.sub(r"(?i)[@＠]\s*comic|the\s+comic|[（(]コミック[)）]|コミック版", "", s)
    return re.sub(r"[^0-9A-Za-zぁ-んァ-ヶー一-龥々〆♡♥Ω]", "", s).lower().replace("♥", "♡")


def vol_of(title):
    """題 → (題だけ, 巻, 上中下, 副題)"""
    from _preorder_title_lib import split_title
    t = re.sub(r"[\s　]*[（(]完[)）]\s*$", "", nf(title)).strip()
    t = re.sub(r"[（(]\s*(\d{1,3})\s*[)）]", r"(\1)", t)
    r = split_title(t)
    b, v, p = r.get("base") or t, r.get("vol"), r.get("part")
    if v is None and p is None:
        v = r.get("vol_suspect")
        if v is None:
            m = re.search(r"^(.+?[^\d\s.．・〜~\-－])\s*(\d{1,2})\s*(?:巻)?$", t) or re.search(r"^(.+?)\s+(\d{1,2})\s+[^\d\s].*$", t)
            if m:
                b, v = m[1], int(m[2])
        else:
            b = re.sub(r"[\s　]*\d{1,3}\s*$", "", b)
    if re.search(r"(?i)vol\.?\s*$", b):
        b = re.sub(r"(?i)[\s　]*vol\.?\s*$", "", b)
    return b, v, p, r.get("subtitle") or ""


def query_of(title):
    b = vol_of(title)[0]
    q = re.split(r"[〜~＜<【(（:：]\s*(?=\S{4,})| -|[\s　]\d{1,2}[\s　]", b)[0].strip() if len(b) > 14 else b
    return (q if len(q) >= 4 else b)[:40]


def fetch(a):
    from _lookup import _env, rakuten_live_retry
    skip = set((a.skip or "").split(","))
    rows = [r for r in list(csv.reader(open(a.tsv, encoding="utf-8"), delimiter="\t"))[1:] if r and r[0] not in skip]
    done = {json.loads(l)["isbn"] for l in open(a.out, encoding="utf-8")} if os.path.exists(a.out) else set()
    env, f, bad, memo = _env(), open(a.out, "a", encoding="utf-8"), 0, {}
    for r in rows:
        if r[0] in done:
            continue
        q = query_of(r[2])
        try:
            x = memo.get(q)
            if x is None:
                x = memo[q] = rakuten_live_retry(env, title=q)
            bad = 0
        except Exception as e:
            bad += 1
            print("ERR", r[0], q, str(e)[:80], flush=True)
            if bad >= 4:
                print("連続で失敗 = 中断"); sys.exit(2)
            continue
        f.write(json.dumps({"isbn": r[0], "title": r[2], "author": r[3] if len(r) > 3 else "", "pub": r[4] if len(r) > 4 else "", "date": r[1],
                            "q": q, "hits": [{k: i.get(k) for k in K} for i in x]}, ensure_ascii=False) + "\n"); f.flush()
    print("done", len(rows))


def ndl_rows(want):
    out, pat, dump = {}, re.compile(r"97[89]\d{10}"), P(".cache", "ndl-dump", "all.jsonl.gz")
    if os.path.exists(dump):
        for l in gzip.open(dump, "rt", encoding="utf-8"):
            k = l.find('"isbn"')
            if k < 0:
                continue
            s = set(pat.findall(l[k:k + 400])) & want
            if s:
                r = json.loads(l)
                for i in s:
                    out[i] = r
    return out


ROLE = [("credits", r"キャラクター\s*(?:原案|デザイン)|(?:イラスト|漫画|構成|脚本|ネーム)?\s*(?:原案|協力|監修)|編集協力|ネーム(?:構成)?|脚色|翻訳|訳|装丁|企画"),
        ("writer", r"原作(?:・脚本)?|シナリオ|脚本|原著"), ("artist", r"漫画|まんが|マンガ|作画|画|絵|コミカライズ|コミック"), ("both", r"著(?:者)?|作(?:・画)?|\[著\]")]


def roles_of(creators):
    """国会の作者欄 ["鈴華 漫画", "香月美夜 原作"] → {role: [名前]}"""
    out = {"both": [], "artist": [], "writer": [], "credits": {}}
    for c in creators or []:
        for part in re.split(r"\s*[,、]\s*", nf(c)):
            m = re.match(r"^(.+?)\s*\[?([^\s\]]+)\]?$", part.strip())
            if not m:
                continue
            n, r = re.sub(r"\s+", "" if not re.search("[A-Za-z]", m[1]) else " ", m[1]).strip(), m[2]
            for role, pat in ROLE:
                if re.fullmatch(pat, r):
                    if role == "credits":
                        out["credits"][n] = r
                    else:
                        out[role].append(n)
                    break
    return out


def draft(a):
    import _preorder_draft_lib as D
    D.kata_pending_log = lambda *x, **k: None          # 下書きの段階では保留簿に書かない
    a.hits, a.out = [os.path.abspath(h) for h in a.hits], os.path.abspath(a.out)
    import tempfile
    os.chdir(tempfile.mkdtemp())                       # make_slug の保留簿(相対パス)も本物に書かせない
    from _kana_rules import fix_particles
    rows = [json.loads(l) for h in a.hits for l in open(h, encoding="utf-8")]
    page = json.load(open(P(".cache", "isbn-page-index.json"), encoding="utf-8"))
    idx = json.load(open(P("data", "manga-list-index.json"), encoding="utf-8"))
    ti, si = idx["f"].index("title"), idx["f"].index("slug")
    by_title = {}
    for r in idx["d"]:
        by_title.setdefault(nt(r[ti]), []).append(r[si])
    works = {}
    for r in rows:
        b, v, p, sub = vol_of(r["title"])
        me = next((h for h in r["hits"] if h["isbn"] == r["isbn"]), None)
        works.setdefault(nt(b), {"rows": [], "hits": {}, "base": b})
        w = works[nt(b)]
        w["rows"].append(r); w["me"] = me or {"isbn": r["isbn"], "title": r["title"], "author": r["author"], "publisherName": r["pub"], "salesDate": r["date"]}
        for h in r["hits"]:
            w["hits"][h["isbn"]] = h
        w["hits"].setdefault(r["isbn"], w["me"])
    N = ndl_rows({i for w in works.values() for i in w["hits"]})
    out, txt = [], []
    for n, (key, w) in enumerate(works.items(), 1):
        me = w["me"]; pub = nf(me.get("publisherName"))
        vols, other = {}, []
        for i, h in sorted(w["hits"].items()):
            b, v, p, sub = vol_of(h["title"]); nb = nt(b)
            # 001029 はTLの売り場 = 001029001 は小説・001029002 が漫画(2026-12-29 実踏: 同じ題の小説が1巻に入った)
            comic = any(str(g).startswith(("001001", "001021", "001029002")) for g in str(h.get("booksGenreId") or "").split("/"))
            same = nb == key or (len(key) >= 5 and (nb.startswith(key) or key.startswith(nb) and len(nb) >= 5))
            if not i.startswith("9784") or not same:
                continue
            tag = "特装・セット等" if SPECIAL.search(nf(h["title"]).replace(nf(w["base"]), "")) else "漫画の棚でない" if not comic else "出版社ちがい" if nf(h.get("publisherName")) != pub else ""
            num = v if v is not None else KATA.get(p) if p else None
            if tag or num is None and len(w["hits"]) > 1 and num in vols:
                other.append((i, h, tag or "巻が読めない")); continue
            vols.setdefault(num if num is not None else 1, []).append((i, h, p, sub))
        parts = {p for l in vols.values() for _, _, p, _ in l if p}
        if parts and "中" not in parts and 3 in vols and 2 not in vols:
            vols[2] = vols.pop(3)
        ns = sorted(vols)
        flag = []
        if not ns or ns != list(range(1, len(ns) + 1)):
            flag.append(f"巻が揃わない {ns}")
        if any(len(l) > 1 for l in vols.values()):
            flag.append("同じ巻が2冊 " + str({v: [i for i, *_ in l] for v, l in vols.items() if len(l) > 1}))
        isbns = [vols[v][0][0] for v in ns]
        inpage = {i: page[i] for i in isbns if i in page}
        if inpage:
            flag.append(f"別の頁に在る {inpage}")
        h1 = vols[ns[0]][0][1] if ns else me
        t, sub, prov = D.clean_title(h1["title"])
        t = re.sub(r"\s*(?:THE COMIC|コミック版|[（(]コミック[)）])\s*$", "", t).strip() or t
        if by_title.get(nt(t)):
            flag.append(f"同じ題の頁 {by_title[nt(t)][:4]}")
        # よみ: 国会(題の区切りごと) → 楽天
        nd = N.get(isbns[0]) if isbns else None
        nd = nd or next((N[i] for i in isbns if i in N), None)
        kana, src = None, ""
        if nd:
            tv = (nd.get("title") or [{}])[0]
            vp, kp = nf(tv.get("value")).split(" : "), nf(tv.get("kana")).split(" : ")
            for m in range(min(len(vp), len(kp)), 0, -1):
                if nt("".join(vp[:m])) == nt(t):
                    if not re.search(r"[0-9A-Za-z]", "".join(kp[:m])):   # 数字・英字のままのよみは写しにならない(6ネンセイ)= 楽天を使う
                        kana, src = re.sub(r"[^ァ-ヶー]", "", "".join(kp[:m])), "国会"
                    break
        rk = D.clean_kana(h1.get("titleKana"), sub, t)
        rk = D.strip_kana_known_vol(rk, ns[0] if ns else None, None, t) if rk else rk
        if not kana and rk:
            kana, src = re.sub(r"[^ァ-ヶー]", "", rk), "楽天"
        if not kana:
            flag.append("よみが決まらない")
        slug = D.make_slug(t, kana) if kana else None
        ro = roles_of(nd.get("dc_creator")) if nd else {"both": [], "artist": [], "writer": [], "credits": {}}
        rkn = [re.sub(r"[ 　]+", "" if not re.search("[A-Za-z]", x) else " ", x) for x in D.split_credits(h1.get("author") or "")]
        if not nd or not (ro["both"] or ro["artist"]):
            if len(rkn) == 1:
                ro = {"both": rkn, "artist": [], "writer": [], "credits": {}}
            else:
                flag.append("役割が決まらない")
        elif ro["both"] and (ro["writer"] or ro["artist"]):
            if ro["writer"] and not ro["artist"]:
                ro["artist"], ro["both"] = ro["both"], []
            else:
                flag.append("役割を確かめる")
        elif len(ro["both"]) > 1:
            flag.append("著が2人以上")
        miss = [x for x in rkn if nt(x) not in {nt(y) for y in ro["both"] + ro["artist"] + ro["writer"] + list(ro["credits"])}]
        if miss and (ro["both"] or ro["artist"]):
            flag.append(f"楽天の著者に居て役割が無い {miss}")
        labels = {k + 1: vols[v][0][2] for k, v in enumerate(ns) if vols[v][0][2]}
        subs = {v: vols[v][0][3] for v in ns if vols[v][0][3]}
        d = {"key": f"{n:03d}", "isbns": isbns, "slug": slug, "title": t, "subtitle": sub, "kana": kana, "kana_from": src, **{k: v for k, v in ro.items() if v}, "labels": labels, "flag": flag}
        out.append(d)
        dt = lambda h: nf(h.get("salesDate")).replace("年", "-").replace("月", "-").replace("日", "").replace("頃", "")
        txt.append(f"## {d['key']} {t}{'｜副:' + sub if sub else ''} [{me.get('publisherName')}・{h1.get('seriesName') or '-'}・{str(h1.get('booksGenreId') or '')[:9]}] {'(仮)' if prov else ''}")
        txt.append(f"  巻 {' '.join(str(v) + ':' + vols[v][0][0][-6:-1] + '(' + dt(vols[v][0][1]) + ')' for v in ns)}{' 巻の副題 ' + str(subs) if subs else ''}")
        txt.append(f"  {slug} / {kana}({src})" + (f" ⇔楽天 {rk}" if rk and kana and nt(rk) != nt(kana) else ""))
        txt.append("  " + " ".join(f"{k}={'・'.join(v) if isinstance(v, list) else v}" for k, v in ro.items() if v) + (f" ⇐ {h1.get('author')} [{' / '.join((nd or {}).get('dc_creator') or [])}]" if flag or not nd else ""))
        for f in flag:
            txt.append("  ★" + f)
        for i, h, why in [x for x in other if x[2] != "漫画の棚でない"][:6]:   # 原作の小説は並べない
            txt.append(f"  - {why} {i} {nf(h['title'])[:60]} {dt(h)} {h.get('publisherName')} {h.get('seriesName') or ''}")
        cap = next((vols[v][0][1].get("itemCaption") for v in ns if vols[v][0][1].get("itemCaption")), "") or ""
        end = vols[ns[-1]][0][1].get("itemCaption") if ns else ""
        txt.append("  紹介 " + re.sub(r"\s+", " ", nf(cap))[:a.cap] + ("  ◆完結? " + nf(vols[ns[-1]][0][1]["title"])[-12:] if ns and re.search(r"完結|最終巻|(?<!未)堂々完|[（(]完[)）]", nf(end) + nf(vols[ns[-1]][0][1]["title"])) else ""))
    json.dump(out, open(a.out + ".json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    open(a.out + ".txt", "w", encoding="utf-8").write("\n".join(txt) + "\n")
    print(f"作品 {len(out)} / 人が決める所のある作品 {sum(bool(d['flag']) for d in out)} → {a.out}.json {a.out}.txt")


def merge(a):
    import yaml
    dr = {d["key"]: d for d in json.load(open(a.draft, encoding="utf-8"))}
    patch = yaml.safe_load(open(a.patch, encoding="utf-8")) or {}
    spec, drop, unseen = [], [], []
    for k, d in dr.items():
        p = patch.get(k)
        if p is None:
            unseen.append(f"{k} {d['title']}"); continue
        if p.get("drop"):
            drop.append((k, d["title"], p["drop"])); continue
        w = {x: d.get(x) for x in ("isbns", "slug", "title", "subtitle", "kana", "both", "artist", "writer", "credits", "labels") if d.get(x)}
        if any(x in p for x in ("both", "artist", "writer")):
            for x in ("both", "artist", "writer"):
                w.pop(x, None)
        w.update(p)
        for x in ("both", "artist", "writer"):
            if isinstance(w.get(x), list):
                w[x] = "、".join(w[x])
        spec.append({x: v for x, v in w.items() if v not in (None, "", [], {})})
    yaml.safe_dump(spec, open(a.out, "w", encoding="utf-8"), allow_unicode=True, sort_keys=False, width=1000)
    print(f"表 {len(spec)} / 外した {len(drop)} / 見ていない {len(unseen)}")
    for x in drop:
        print("  外", *x)
    for x in unseen:
        print("  ★見ていない", x)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    f = sp.add_parser("fetch"); f.add_argument("--tsv", required=True); f.add_argument("--out", required=True); f.add_argument("--skip")
    d = sp.add_parser("draft"); d.add_argument("--hits", action="append", required=True); d.add_argument("--out", required=True); d.add_argument("--cap", type=int, default=90)
    m = sp.add_parser("merge"); m.add_argument("--draft", required=True); m.add_argument("--patch", required=True); m.add_argument("--out", required=True)
    a = ap.parse_args()
    {"fetch": fetch, "draft": draft, "merge": merge}[a.cmd](a)
