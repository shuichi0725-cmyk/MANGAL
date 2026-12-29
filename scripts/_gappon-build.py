#!/usr/bin/env python3
"""合本コーナー②: 集めた合本をサイトの作品と結びつけ、一覧(/gappon)のデータを作る(2026-12-29 新設)。

合本の定義(ユーザ 2026-12-29)= 「合本」と**明記された物だけ**。愛蔵版・文庫版・1冊にまとめた版は合本ではない。
入力: .cache/kobo-gappon-raw.jsonl(_kobo-gappon-harvest.py)+ 本番の一覧索引 + data/manga.v2(元の巻数)
      data/seeds/gappon-rulings.yml(手で決めた物: 結びつけ・載せない・紙の合本)
      data/seeds/gappon-kindle.jsonl(Kindle の合本の商品番号 = --kindle で作り直す)
出力: public/data/gappon-editions.json(一覧のデータ・価格は入れない)
      docs/production-diagnostics/gappon-review.tsv(載せた理由・載せなかった理由)

使い方:
  python scripts/_gappon-build.py            # 作り直す(約6秒・外へは出ない)
  python scripts/_gappon-build.py --kindle   # Kindle の検索の控え(.cache/kindle-asin/raw)から合本の番号を引き直す(約45秒)

決まり:
  - 結びつけ = 題が同じ + 作者が重なる(同じ題の別の作品を拾わない)。題や作者の書き方が違う物は rulings の match に足す。
  - 何巻から何巻まで = 題と紹介文の「1〜5巻を収録」。1から途切れずに並ぶ時だけ使う(つじつまが合わない時は巻の範囲を出さない)。
  - 載せるのは、元の単行本 2巻ぶん以上が1冊に入っている物。1話ずつの配信をまとめ直しただけの合本(冊数が減らない)は載せない。
  - 同じ漫画に2社以上の合本が在る時は1つだけ出す(収録の広い順 → 冊数の少ない順)。
"""
import argparse
import collections
import glob
import gzip
import json
import re
import sys
import unicodedata
import zlib
from pathlib import Path

import yaml

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from _idx_authors import au_names  # noqa: E402

RAW = ROOT / ".cache" / "kobo-gappon-raw.jsonl"
RULES = ROOT / "data" / "seeds" / "gappon-rulings.yml"
KINDLE = ROOT / "data" / "seeds" / "gappon-kindle.jsonl"
OUT = ROOT / "public" / "data" / "gappon-editions.json"
REVIEW = ROOT / "docs" / "production-diagnostics" / "gappon-review.tsv"
Loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)


def nf(s):
    return unicodedata.normalize("NFKC", str(s or ""))


def norm(s):
    s = re.sub(r"\s+", "", nf(s))
    return re.sub(r"[〜~ー\-–—−‐‑‒・･。、．，,.:：;；!！?？'’\"”“「」『』【】\[\]［］（）()/／＋+＆&☆★♪〈〉《》<>≪≫=＝#＃|❤♥]", "", s).lower()


# ───────── 題と紹介文を読む ─────────
D = r"[~〜～ー\-‐–—−]"
FREE = re.compile(r"[【\[(][^【】\[\]()]*(?:無料|お?試し)[^【】\[\]()]*[】\])]|\s*(?:期間限定)?無料(?:お試し)?版")
WORD = (r"(?:一挙\s*)?(?:極!超|超極!|至極!|極!|スーパー\s*大|特大|新装SP超|新装SP|新装超|新装|フルカラー|カラー|電子|特典付き|超|大|新|名作)?"
        r"\s*合本(?:・TL版|版・番外編|版限定特典付き|版|編|シリーズ|集|Ver\.?)?!?")
BR = re.compile(r"[【\[(〈《≪<「]\s*(?P<in>[^【】\[\]()〈〉《》≪≫<>「」]*?" + WORD + r"[^【】\[\]()〈〉《》≪≫<>「」]*)[】\])〉》≫>」]")
BARE = re.compile(WORD)
NOTE = re.compile(r"[（(【\[][^（()）【】\[\]]*(?:描き?下ろし|かきおろし|特典|おまけ|オマケ|限定|TL版|R18|イラスト|付き|つき|電子|フルカラー"
                  r"|カラー版|単話|単行本|デジタル|セット|コミックス)[^（()）【】\[\]]*[)）】\]]")
SENT = re.compile(r"[^。\n!！?？]*(?:収録|まとめ|合本|合冊|セット|巻分|話分|ぶん)[^。\n!！?？]*")


def rng(s):
    """文の中の「何巻から何巻まで」。返り = (から, まで, 単位, 場所)"""
    m = re.search(r"第?\s*(\d{1,3})\s*巻?\s*(?:" + D + r"|から)\s*第?\s*(\d{1,3})\s*巻", s)
    if m and int(m[1]) < int(m[2]):
        return int(m[1]), int(m[2]), "巻", m.span()
    m = re.search(r"第?\s*(\d{1,3})\s*巻\s*\d+\s*話\s*" + D + r"\s*第?\s*(\d{1,3})\s*巻\s*\d+\s*話", s)  # 第1巻1話〜第6巻46話
    if m and int(m[1]) < int(m[2]):
        return int(m[1]), int(m[2]), "巻", m.span()
    m = re.search(r"第?\s*\d{1,3}\s*巻?(?:\s*[、,・&と+.]\s*第?\s*\d{1,3}\s*巻?)+", s)
    if m and "巻" in m[0]:
        n = [int(x) for x in re.findall(r"\d+", m[0])]
        if n == list(range(n[0], n[0] + len(n))):
            return n[0], n[-1], "巻", m.span()
    m = re.search(r"全\s*(\d{1,3})\s*[巻冊](?!目)", s)
    if m and int(m[1]) > 1:
        return 1, int(m[1]), "全", m.span()
    m = re.search(r"第?\s*(\d{1,3})\s*話?\s*(?:" + D + r"|から|・|、|と)\s*第?\s*(\d{1,3})\s*話", s)
    if m:
        return int(m[1]), int(m[2]), "話", m.span()


def read_title(t):
    """題 → 作品名 b / 何冊目か v / 題に書かれた範囲 r / 合本の言い方 mk / 無料版か free"""
    t = nf(t)
    free = bool(FREE.search(t))
    t = FREE.sub(" ", t)
    mk, r, v = "", None, None
    m = BR.search(t)
    if m:
        w = BARE.search(m["in"])
        mk = re.sub(r"\s", "", w[0])
        r = rng(m["in"])
        if not r and (q := re.match(r"\s*(\d{1,2})\s*[巻集]?\s*$", m["in"][w.end():])):  # 【合本版 2】
            v = int(q[1])
        if not r and (q := re.search(r"(\d{1,2})\s*冊", m["in"])):
            r = (0, int(q[1]), "冊", None)
        t = t[:m.start()] + " \x01 " + t[m.end():]
    elif m := BARE.search(t):
        mk = re.sub(r"\s", "", m[0])
        t = t[:m.start()] + " \x01 " + t[m.end():]
    x = rng(t)
    if x:
        r = r or x
        t = t[:x[3][0]] + " " + t[x[3][1]:]
    if re.search(r"全巻(?:収録|セット)?|上下巻", t):
        r = r or ((1, 2, "巻", None) if "上下巻" in t else (1, 0, "全", None))
        t = re.sub(r"全巻(?:収録|セット)?|上下巻", " ", t)
    t = NOTE.sub(" ", re.sub(r"(?:を)?(?:収録|まとめ)", " ", t))
    t = re.sub(r"\(\s*[|]?\s*\)|[|]", " ", t)
    m = re.search(r"\(?(\d{1,3})\)?\s*[~〜～]\s*\(?(\d{1,3})\)?\s*(?:セット)?\s*(?:\x01\s*)?$", t)  # (1〜3) / 1〜7 / (1)〜(5)セット
    if m and int(m[1]) < int(m[2]) and t[:m.start()].strip():
        r = r or (int(m[1]), int(m[2]), "巻", None)
        t = t[:m.start()]
    if v:
        return {"b": re.sub(r"\s+", " ", t.replace("\x01", " ")).strip(" 　-~〜:：|"), "v": v, "r": r[:3] if r else None, "mk": mk, "free": free}
    ud = False
    m = re.search(r"\x01\s*[（(]?\s*(?:第|vol\.?)?\s*(\d{1,3})\s*[)）]?\s*(?:巻|集|冊目?)?(?![\d話])", t, re.I)
    if m:
        v = int(m[1])
        t = t[:m.start()] if t[:m.start()].strip() else t[m.end():]
    else:
        t = re.sub(r"\s*\x01\s*", " ", t).strip()
        m = re.search(r"\s*[（(]?\s*(?:第|vol\.?|その)?\s*(\d{1,3})\s*[)）]?\s*(?:巻|集|冊目?)?\s*(?:[（(]?完[)）]?)?\s*$", t, re.I)
        if m and t[:m.start()].strip() and not re.match(r"0\d$", m[1]):  # 1分16秒08
            v = int(m[1])
            t = t[:m.start()]
        else:
            m = re.search(r"[（(\s]([上中下])\s*巻?\s*[)）]?\s*$", t)
            if m:
                v, ud = {"上": 1, "中": 2, "下": 3}[m[1]], True
                t = t[:m.start()]
    t = re.sub(r"\s+", " ", t.replace("\x01", " ")).strip(" 　-~〜:：|")
    return {"b": t, "v": v, "r": r[:3] if r else None, "mk": mk, "free": free, "ud": ud}


WHOLE = re.compile(r"合本(?:版|シリーズ)?\s*[（(]?\s*全\s*(\d+)\s*[巻冊]")


def read_caption(c):
    """紹介文の「何巻から何巻まで」。巻 → 何巻ぶん → 全○巻 → 話 の順に採る"""
    c = WHOLE.sub(" ", nf(c))  # 「合本版全8巻」は合本の冊数 = 元の巻数ではない
    if m := re.search(r"(?:分冊版|単話版?|単話売り)[】〉》」』)\s]*第?\s*(\d{1,3})\s*[巻話]?\s*" + D + r"\s*(\d{1,3})", c):
        return int(m[1]), int(m[2]), "話"
    found = [x for x in (rng(s) for s in SENT.findall(c)) if x]
    one = [x for x in (rng(s) for s in re.findall(r"^[☆◆●・※\s]*『[^』\n]+』([^\n]*巻[^\n]*)$", c, re.M)) if x and x[2] == "巻"]
    if len(one) == 1:  # 「収録タイトル」の下に『題』1〜4巻 と1行だけ
        found.append(one[0])
    if m := re.search(r"((?:「[^」\n]+」\s*){2,})を?\s*1冊にまとめた", c):  # 「題(1)」「題(2)」「題(3)」を1冊にまとめた
        found.append((1, m[1].count("「"), "巻", None))
    if m := re.search(r"以下\s*(\d)\s*タイトルを収録した電子書籍合本版", c):
        found.append((1, int(m[1]), "巻", None))
    if re.search(r"上下巻(?:収録|がいっぺんに|を収録)", c):
        found.append((1, 2, "巻", None))
    if m := re.search(r"(\d{1,2})\s*巻分(?:が|を)\s*(?:まとま|まとめ|収録)", c):
        found.append((0, int(m[1]), "分", None))
    for u in ("巻", "分", "全", "話"):
        for x in found:
            if x[2] == u:
                return x[:3]


def mk_class(mk):
    """同じ出版社が 超合本 と 合本 の2通りを出している時に分けるための型"""
    return re.sub(r"合本.*$", "", mk).replace("特典付き", "").replace("電子", "")


# ───────── サイトの作品 ─────────
def aset(names):
    return {norm(n) for n in names if norm(n)}


def same(a, b):
    return a == b or (len(a) >= 3 and len(b) >= 3 and (a in b or b in a))


class Site:
    def __init__(self):
        idx = json.loads((ROOT / "data" / "manga-list-index.json").read_text(encoding="utf-8"))
        x = {k: i for i, k in enumerate(idx["f"])}
        self.p, self.t1, self.t2 = {}, collections.defaultdict(set), collections.defaultdict(set)
        for d in idx["d"]:
            s, t = d[x["slug"]], str(d[x["title"]])
            ar, og = au_names(d[x["authors"]]), au_names(d[x["original_authors"]])
            self.p[s] = {"t": t, "k": d[x["title_kana"]] or "", "ar": ar, "og": og, "d": d[x["demographic"]], "st": d[x["status"]],
                         "n": d[x["max_edition_volumes"]] or 0, "y": d[x["year_started"]]}
            self.t1[norm(t)].add(s)
            if d[x["subtitle"]]:
                self.t1[norm(t + str(d[x["subtitle"]]))].add(s)
            t2 = re.sub(r"[（(][^（()）]{1,15}[)）]\s*$", "", t).strip()
            if t2 and t2 != t:
                self.t2[norm(t2)].add(s)
        for s, v in json.loads((ROOT / "data" / "manga-alt-index.json").read_text(encoding="utf-8")).items():
            for a in v if isinstance(v, list) else []:
                if isinstance(a, str) and a.strip() and s in self.p:
                    self.t2[norm(a)].add(s)
        ov = yaml.load((ROOT / "data" / "seeds" / "slug-overrides.yml").read_text(encoding="utf-8"), Loader=Loader) or {}
        rec = ov.pop("overrides", {}) or {}
        self.stem = {v: k for k, v in ov.items() if isinstance(v, str)}
        self.stem.update({(r or {}).get("slug"): k for k, r in rec.items() if isinstance(r, dict)})
        self._ed, self.last = {}, {}
        self.alias = {}
        for line in (ROOT / "data" / "slug-aliases.yml").read_text(encoding="utf-8").splitlines():
            a, sep, b = line.partition(": ")
            if sep and not line.startswith(("#", " ")):
                self.alias[a.strip("'\"")] = b.strip().strip("'\"")

    def now(self, slug):
        """手の対応表に書いた頁が、改名・統合された時の今の頁(無ければ None)"""
        for _ in range(8):
            if slug in self.p or slug is None:
                return slug
            slug = self.alias.get(slug)
        return None

    def editions(self, slug):
        """頁の版 = [(型, 冊数)]。通常版の冊数は std()"""
        if slug not in self._ed:
            f = ROOT / "data" / "manga.v2" / f"{self.stem.get(slug, slug)}.yml"
            if not f.exists():
                f = ROOT / "data" / "manga.v2" / f"{slug}.yml"
            d = yaml.load(f.read_text(encoding="utf-8"), Loader=Loader) if f.exists() else {}
            self._ed[slug] = [(e.get("type"), len(e.get("volumes") or [])) for e in (d or {}).get("editions") or []]
            self.last[slug] = max([int(v.get("number") or 0) for e in (d or {}).get("editions") or [] if e.get("type") == "standard" for v in e.get("volumes") or []] or [0])
        return self._ed[slug]

    def std(self, slug):
        e = self.editions(slug)
        return max([n for t, n in e if t == "standard"] or [n for _, n in e] or [0])

    def match(self, base, au):
        for q in names(base):
            for t in (self.t1, self.t2):
                c = [s for s in t.get(norm(q), ()) if any(same(a, z) for a in aset(self.p[s]["ar"]) | aset(self.p[s]["og"]) for z in au)]
                if c:  # 描いた人まで合う頁 → 巻数の多い頁
                    return sorted(c, key=lambda s: (-any(same(a, z) for a in aset(self.p[s]["ar"]) for z in au), -self.p[s]["n"], s))
        return []


def names(b):
    """題の候補 = そのまま / 頭の囲みを外す / 尻の囲みを外す / 「シリーズ」「完全版」などを外す"""
    o = [b]
    for y in (re.sub(r"^\s*[【\[][^【】\[\]]{1,20}[】\]]\s*", "", b), re.sub(r"\s*[(（〔\[【〈][^()（）〔〕\[\]【】〈〉]{1,30}[)）〕\]】〉]\s*$", "", b),
              re.sub(r"\s*シリーズ$", "", b), re.sub(r"\s*(?:完全版|新装版|愛蔵版|文庫版|豪華版|電子版|原作版)\s*", " ", b).strip()):
        if y and y not in o:
            o.append(y)
    return o


# ───────── 売っている組(出版社 × 合本の言い方)に分ける ─────────
def make_sets(items):
    """1作ぶんの合本 → 組ごとに {pub, cls, ns 何冊目か, bk 本, raw 各冊の収録}"""
    g = collections.defaultdict(lambda: collections.defaultdict(list))
    for i in items:
        g[(i["pub"], mk_class(i["mk"]), i["grp"])][i["no"]].append(i)
    out = []
    for (pub, cls, grp), bk in g.items():
        got = [i for L in bk.values() for i in L]
        at = {(i["r"] or i["cap"] or (0,))[0] for i in got if i["v"] is None}
        if len(at) > 1 and 0 not in at and all(i["v"] is None for i in got):  # 何冊目かの番号が無く「1〜3巻」「4〜6巻」とだけ在る
            bk = {k + 1: [i for i in got if (i["r"] or i["cap"])[0] == a] for k, a in enumerate(sorted(at))}
        if set(bk) == {1, 3} and all(i.get("ud") for i in got):  # 上・下
            bk = {1: bk[1], 2: bk[3]}
        ns = sorted(bk)
        if len(ns) == 1 and grp != "":
            ns_ok = True  # 1冊だけの物は、番号が付いていても1冊目とみなす
        else:
            ns_ok = ns == list(range(1, len(ns) + 1))
        one = [sorted(bk[n], key=lambda i: (i["free"], i["pr"] == 0, -int(i["d"] or 0)))[0] for n in ns]  # 売り直しで2度在る時 = 無料版でない新しい物
        raw = []
        for n in ns:
            c = [i[k] for i in bk[n] for k in ("r", "cap") if i[k]]
            raw.append(next((x for u in ("巻", "分", "全", "話") for x in c if x[2] == u), None))
        out.append({"pub": pub, "cls": cls, "grp": grp, "ns": ns, "seq": ns_ok, "bk": one, "raw": raw, "to": one[0].get("to")})
    return out


def by_price(p, n, units):
    """値段が巻数に比例している組(5巻ぶん×7冊+3巻ぶん×1冊)から、1冊ごとの巻数を読む。合計が元の巻数とぴったり合う時だけ使う。
    返り = 合う / 合わないと言い切れる(出版社の1巻の値段で割り切れるのに合計が違う = 続編が入る・巻数が違う) / 分からない"""
    m = len(p)
    if not all(p):
        return None
    if m == 1:  # 1冊だけ = 出版社の1巻の値段で割り切れて、元の巻数と同じ
        return True if any(abs(p[0] / u - n) <= 0.12 for u in units) else None
    top = collections.Counter(p).most_common(1)[0][0]

    def fit(u):
        v = [x / u for x in p]
        return [round(x) for x in v] if all(abs(x - round(x)) <= 0.06 and round(x) >= 1 for x in v) else None
    for u in units:
        if (v := fit(u)) and max(v) <= 12:
            return sum(v) == n
    return True if any((v := fit(top / k)) and sum(v) == n and max(v) <= k + 1 for k in range(2, 11)) else None


def judge(s, n, others, units):
    """組 s は元の単行本(n 巻)の何巻ぶんか。返り = {rg 各冊の範囲, n 入っている巻数(分からなければ None), m 冊数, r 1冊あたり, why}"""
    raw, m = s["raw"], len(s["ns"])
    rg = [(c[0], c[1]) if c and c[2] == "巻" else None for c in raw]
    if m == 1 and not rg[0] and raw[0] and raw[0][2] == "全":
        rg = [(1, raw[0][1] or n)]
    if all(c and c[2] == "分" for c in raw) and sum(c[1] for c in raw) in {n, *others}:  # 1冊に3巻ぶん × 6冊
        at, rg = 1, []
        for c in raw:
            rg.append((at, at + c[1] - 1))
            at += c[1]
    # 続編も入った組(1〜10巻の次が また1〜2巻)= 続編の前で切る
    cut = next((i for i in range(1, m) if rg[i] and rg[i - 1] and rg[i][0] <= rg[i - 1][0]), None)
    if cut and rg[cut - 1][1] >= n * 0.95 and rg[0] and rg[0][0] == 1:
        rg, raw, m = rg[:cut], raw[:cut], cut
    elif cut:
        return {"rg": None, "n": None, "m": m, "r": n / m, "why": "続編と混ざる"}
    for i in range(m):  # 前後から決まる冊を埋める
        if rg[i] is None and any(rg):
            a = 1 if i == 0 else (rg[i - 1][1] + 1 if rg[i - 1] else None)
            b = rg[i + 1][0] - 1 if i + 1 < m and rg[i + 1] else (n if i + 1 == m else None)
            if a and b and b >= a:
                rg[i] = (a, b)
    k = next((i for i, x in enumerate(rg) if not x), m)
    if 3 <= k < m and len({b - a for a, b in rg[:k]}) == 1 and len({i["pr"] for i in s["bk"][:m]}) == 1:  # 初めの冊が全部5巻ずつ・全部同じ値段 = 残りも5巻ずつ
        w = rg[0][1] - rg[0][0] + 1
        if m * w <= n:
            rg = [(j * w + 1, j * w + w) for j in range(m)]
    out = {"rg": None, "n": None, "m": m, "r": n / m, "more": len(s["ns"]) - m}
    if not s["split"]:
        for i in range(1, m):
            if rg[i] and rg[i - 1] and rg[i][0] == rg[i - 1][1] < rg[i][1]:
                rg[i] = (rg[i][0] + 1, rg[i][1])
    if s["seq"] and all(rg) and rg[0][0] in (0, 1) and all(q[0] - p[1] in (0, 1) for p, q in zip(rg, rg[1:])):
        to = rg[-1][1]
        cov = to - rg[0][0] + 1
        why = "ぴったり" if cov == n else "別の版と同じ巻数" if cov in others else "途中まで" if cov < n else "頁より多い" if cov <= n * 1.6 else None
        if why:
            return {**out, "rg": rg, "n": cov, "r": cov / m, "why": why, "part": why == "途中まで"}
        return {**out, "why": "1話ずつの配信の巻数"}
    if s["seq"] and m == len(s["ns"]):
        tot = {c[1] for c in raw if c and c[2] == "全" and c[1]}
        if tot and max(tot) in {n, *others}:
            return {**out, "n": max(tot), "r": max(tot) / m, "why": "全巻数の記載"}
        if m in s["whole"] and s["end"]:
            return {**out, "n": n, "why": "合本が全部そろう"}
        if s["all"] and m == 1 and s["end"]:
            return {**out, "n": n, "why": "題に全巻"}
        if any(c and c[2] == "話" for c in raw):
            return {**out, "why": "話のまとめ"}
        if by_price([i["pr"] for i in s["bk"]], n, units.get(s["pub"], ())):
            return {**out, "n": n, "why": "値段の比が巻数と合う"}
        if s["end"] and len(s["pp"]) == m and (150 if m == 1 else 170) <= sum(s["pp"]) / n <= (270 if m == 1 else 235):
            return {**out, "n": n, "why": "頁数が巻数と合う"}
    return {**out, "why": "記載なし" if not any(rg) else "記載が不ぞろい"}


# ───────── Kindle の合本 ─────────
def pubn(p):
    return norm(re.sub(r"株式会社|[（(].*", "", nf(p)))


def read_kindle_title(t):
    """Kindle の題は末尾に「 (レーベル)」が付く"""
    t = nf(t)
    x = re.sub(r"\s*\([^()]*(?:\([^()]*\)[^()]*)*\)\s*$", "", t)
    return read_title(x if "合本" in x else t)


def harvest_kindle(keys):
    """Kindle の検索の控えから、サイトの作品の合本だけを抜いて git に入る表へ(API は呼ばない)"""
    got = {}
    def lines(f):
        with gzip.open(f, "rb") as h:
            try:
                yield from h
            except (EOFError, OSError, zlib.error) as e:  # 収穫が書いている最中 = 最後の数行だけ読めない
                print(f"  {Path(f).name}: 書いている途中の所まで読んだ({e.__class__.__name__})")

    for f in sorted(glob.glob(str(ROOT / ".cache" / "kindle-asin" / "raw" / "*.jsonl.gz"))):
        for line in lines(f):
            if "合本".encode() not in line and b"\\u5408\\u672c" not in line:
                continue
            for it in ((json.loads(line).get("resp") or {}).get("searchResult") or {}).get("items") or []:
                i = it.get("itemInfo") or {}
                t = ((i.get("title") or {}).get("displayValue")) or ""
                if "合本" not in t or "Kindle" not in (((i.get("classifications") or {}).get("binding") or {}).get("displayValue") or ""):
                    continue
                if norm(read_kindle_title(t)["b"]) in keys:
                    c = i.get("contentInfo") or {}
                    got[it["asin"]] = {"a": it["asin"], "t": t, "p": ((i.get("byLineInfo") or {}).get("manufacturer") or {}).get("displayValue") or "",
                                       **({"n": c["pagesCount"]["displayValue"]} if c.get("pagesCount") else {})}
    old = {x["a"]: x for x in map(json.loads, KINDLE.open(encoding="utf-8"))} if KINDLE.exists() else {}
    if len(got) < len(old) * 0.9:
        print(f"★ Kindle の控えが少ない({len(got)} < {len(old)})= 前の表に足すだけにする")
    old.update(got)
    KINDLE.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in sorted(old.values(), key=lambda x: (x["t"], x["a"]))), encoding="utf-8", newline="\n")
    print("Kindle の合本", len(old), "点 →", KINDLE.relative_to(ROOT))


def load_kindle():
    """(作品名, 合本の型, 出版社) → {何冊目: Kindle の本}"""
    out = collections.defaultdict(dict)
    for x in map(json.loads, KINDLE.open(encoding="utf-8")) if KINDLE.exists() else ():
        p = read_kindle_title(x["t"])
        if not p["free"]:
            out[(norm(p["b"]), mk_class(p["mk"]), pubn(x["p"]))].setdefault(p["v"] or 1, x)
    return out


# ───────── 本体 ─────────
def load_rules(site):
    y = yaml.load(RULES.read_text(encoding="utf-8"), Loader=Loader) or {}
    m = {}
    for k in ("match", "paper"):
        live = []
        for e in y.get(k) or []:
            to = [site.now(x) for x in (e["to"] if isinstance(e["to"], list) else [e["to"]])]
            if None in to:
                print(f"★ 頁が無い → 飛ばす: {e['to']}({k} {e.get('t') or e.get('q')})")
            else:
                live.append({**e, "to": list(dict.fromkeys(to))})
        y[k] = live
    for e in y["match"]:
        for at, t in enumerate(e["t"] if isinstance(e["t"], list) else [e["t"]]):
            m[norm(t)] = (e, at)
    return y, m


def collect(site, match):
    """集めた合本を作品ごとに分ける。返り = ({作品の頁(複数可): [合本]}, 頁の無い合本の数)"""
    by, none = collections.defaultdict(list), 0
    for line in RAW.open(encoding="utf-8"):
        r = json.loads(line)
        p = read_title(r["title"])
        i = {**p, "no": p["v"] or 1, "cap": read_caption(r["itemCaption"]), "pub": r["publisherName"], "pr": r["itemPrice"], "id": r["itemNumber"],
             "d": re.sub(r"\D", "", r["salesDate"] or ""), "t": nf(r["title"]), "grp": norm(p["b"]), "key": norm(p["b"]), "c": r["largeImageUrl"], "u": r["itemUrl"],
             "whole": {int(x) for x in WHOLE.findall(nf(r["itemCaption"]))}, "all": bool(re.search(r"全[巻話]", nf(r["title"]))),
             "split": bool(re.search(r"\d\s*巻\s*\d+\s*話", nf(r["itemCaption"])))}
        hit = match.get(norm(p["b"]))
        if hit:
            e, at = hit
            to = tuple(e["to"])
            i["rule"] = e
            i["grp"] = norm(str(e["t"]))
            if isinstance(e["t"], list):
                i["no"] = at * 100 + i["no"]
        else:
            c = site.match(p["b"], aset(re.split(r"[/,、／]", str(r["author"] or ""))))
            if not c:
                none += 1
                continue
            to = (c[0],)
        by[to].append(i)
    return by, none


def all_sets(site, by, kin):
    """作品ごとの、売っている組とその判定"""
    got, price = {}, collections.defaultdict(list)
    for to, items in by.items():
        ss = make_sets(items)
        for s in ss:
            e = next((i["rule"] for i in s["bk"] if i.get("rule")), {})
            if isinstance(e.get("t"), list):  # 部ごとに番号が1へ戻る組 = 並べた順に1組
                s["seq"] = True
            s["rule"] = e
            s["n"] = e.get("n") or sum(site.std(x) for x in to)
            s["others"] = {c for t, c in site.editions(to[0])} if len(to) == 1 else set()
            s["end"] = all(site.p[x]["st"] == "completed" for x in to)
            s["whole"] = set().union(*(i["whole"] for i in s["bk"]))
            s["all"] = any(i["all"] for i in s["bk"])
            s["split"] = any(i["split"] for i in s["bk"])
            s["kin"] = kin.get((s["bk"][0]["key"], s["cls"], pubn(s["pub"])), {})
            s["pp"] = [x["n"] for x in s["kin"].values() if x.get("n")]
        got[to] = ss
    for _ in range(2):  # 1回目 = 範囲の分かる組から、出版社ごとの1巻あたりの値段(よく在る物だけ)を取る
        unit = {k: [u for u, c in collections.Counter(v).most_common(4) if c >= 8] for k, v in price.items()}
        for to, ss in got.items():
            for s in ss:
                j = judge(s, s["n"], s["others"], unit)
                if (n := s["rule"].get("n")) is not None and not j["rg"]:
                    j = {**j, "rg": None, "n": n or None, "m": len(s["ns"]), "r": (n or s["n"]) / len(s["ns"]), "why": "手で確かめた", "part": False, "more": 0}
                elif len(to) > 1 and s["seq"]:
                    j = {**j, "rg": None, "n": s["n"], "m": len(s["ns"]), "r": s["n"] / len(s["ns"]), "why": "2作以上で1組", "part": False}
                if j.get("part") and len(to) == 1 and (s["rule"].get("whole") or j["rg"][-1][1] >= site.last[to[0]]):
                    j = {**j, "part": False, "why": "最後の巻まで"}  # 0巻だけ無い / 電子版の巻割りでは全部(手で確かめた)
                s["j"] = j
                if j["rg"] and not _:
                    price[s["pub"]] += [round(i["pr"] / (b - a + 1)) for i, (a, b) in zip(s["bk"], j["rg"]) if i["pr"]]
    return got


def best(ss):
    """1作につき1組: 番号がそろう → 元の巻数が分かる → 最後の巻まで入る → 冊数が少ない"""
    return sorted(ss, key=lambda s: (not s["seq"], all(i["free"] for i in s["bk"]), not s["j"]["n"], bool(s["j"].get("part")), s["j"]["m"], -int(s["bk"][0]["d"] or 0)))[0]


def label(mk):
    return re.sub(r"^一挙|!$", "", mk).replace("!", "！")


def base(site, to, name):
    """作品の側の情報(題・よみ・作者・分野・完結)。2作以上で1組の時は、1作目の題 + ほかの作品(w)"""
    a = site.p[to[0]]
    return {"s": to[0], "t": name or a["t"], "k": a["k"], "a": "・".join(dict.fromkeys(a["ar"] + a["og"])),
            **({"w": [[x, site.p[x]["t"]] for x in to[1:]]} if len(to) > 1 else {}),
            **({"d": a["d"]} if a["d"] else {}), **({"e": 1} if all(site.p[x]["st"] == "completed" for x in to) else {})}


def row(site, to, s):
    j, one = s["j"], s["bk"][0]
    r = {**base(site, to, s["rule"].get("name")), "p": one["pub"].split("(")[0], "l": label(one["mk"]), "m": j["m"]}
    if j["n"]:
        r["n"] = j["n"]
    if j["rg"]:
        r["b"] = [b for _, b in j["rg"]]  # 各冊の終わりの巻(1冊目は1巻から)
        if j["rg"][0][0] == 0:
            r["z"] = 1  # 0巻から
        if s["split"] and any(p[1] == q[0] for p, q in zip(j["rg"], j["rg"][1:])):
            r["x"] = 1  # 巻の途中で次の冊へ
    if j.get("part"):
        r["u"] = site.std(to[0])  # 途中の巻まで = 元の単行本はこの冊数まで出ている
    r |= {"c": one["c"], "q": f"{one['b']} {one['mk']}"}
    if k := s["kin"].get(1) or (s["kin"].get(s["ns"][0]) if s["ns"][0] != 1 else None):
        r["i"] = k["a"]
    return {**r, "o": one["u"].rstrip("/").split("/")[-1]}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--kindle", action="store_true", help="Kindle の検索の控えから合本の番号を引き直す(約45秒)")
    ap.add_argument("--out", type=Path, default=OUT, help="書き出し先(既定 = public/data/gappon-editions.json)")
    a = ap.parse_args()
    if not RAW.exists() or sum(1 for _ in RAW.open(encoding="utf-8")) < 5000:
        print("★ 合本の控えが無い/少ない → 一覧は前のまま。 python scripts/_kobo-gappon-harvest.py で集め直す")
        return
    site = Site()
    y, match = load_rules(site)
    by, none = collect(site, match)
    if a.kindle:
        harvest_kindle({i["key"] for L in by.values() for i in L})
    got = all_sets(site, by, load_kindle())
    pick = {to: best(ss) for to, ss in got.items()}
    why = {}
    drop = y.get("drop") or {}
    for to, s in pick.items():
        j = s["j"]
        if to[0] in drop:
            why[to] = "外す: " + drop[to[0]]
        elif j["why"] == "話のまとめ":
            why[to] = "外す: 1話ずつの配信のまとめ"
        elif j["r"] < 1.5:
            why[to] = "外す: 冊数がほとんど減らない"
        elif j["why"] == "記載なし" and j["m"] == 1 and s["bk"][0]["v"] == 1:
            why[to] = "外す: 1冊目だけ(何巻ぶんか分からない)"
    ok = {to for to in pick if to not in why}
    for to in [t for t in ok if len(t) > 1]:  # 2作で1組と、1作だけの組が両方在る = 全部の作品に1作だけの組が在る時は、そちら
        alone = [(x,) for x in to if (x,) in ok]
        if len(alone) == len(to) and all(pick[x]["j"]["n"] for x in alone):
            why[to] = "外す: 1作ずつの組が在る"
        else:
            why.update({x: "外す: 2作で1組の方に入る" for x in alone})
    ok = {to for to in pick if to not in why}
    rows = [row(site, to, pick[to]) for to in ok]
    paper = y["paper"]
    for e in paper:  # 紙で「合本」と明記された本
        to = e["to"]
        n = sum(site.std(x) for x in to)
        rows.append({**base(site, to, e.get("name")), "p": e["pub"], "l": e["l"], "m": e["m"], "n": n, **({"b": [n]} if e["m"] == 1 else {}),
                     "c": e["c"], "q": e["q"], "y": str(e["isbn"]), **{k: e[k] for k in "io" if e.get(k)}})
    rows.sort(key=lambda r: (-(r["n"] - r["m"]) if r.get("n") else 1, r["m"], r["k"] or r["t"], r["s"]))
    old = len(json.loads(a.out.read_text(encoding="utf-8"))) if a.out.exists() else 0
    if len(rows) < old * 0.9:
        print(f"★ {old} → {len(rows)}作 に減る = 書かない(減ってよい時は {a.out.name} を消してから)")
        return
    a.out.write_text(json.dumps(rows, ensure_ascii=False, separators=(",", ":")), encoding="utf-8", newline="\n")
    with REVIEW.open("w", encoding="utf-8", newline="\n") as f:
        f.write("頁\t題\t判定\t元の巻数\t冊数\t入っている巻数\t各冊の終わり\t決め手\t出版社\t言い方\t合本の題\tKindle\tほかの組\n")
        for to, s in sorted(pick.items(), key=lambda x: (x[0] in why, why.get(x[0], ""), x[0])):
            j = s["j"]
            f.write("\t".join(str(v) for v in ("+".join(to), "・".join(site.p[x]["t"] for x in to), why.get(to, "載せる"), s["n"], j["m"], j["n"] or "", ",".join(str(b) for _, b in j["rg"]) if j["rg"] else "",
                    j["why"], s["pub"], s["bk"][0]["mk"], s["bk"][0]["t"], (s["kin"].get(1) or {}).get("a", ""),
                    " / ".join(f"{o['pub']} {o['bk'][0]['mk']} {o['j']['m']}冊" for o in got[to] if o is not s))) + "\n")
    print(f"合本コーナー {len(rows)}作(紙 {len(paper)})・巻数が分かる {sum(1 for r in rows if r.get('n'))}・範囲つき {sum(1 for r in rows if r.get('b'))}"
          f"・Kindle の番号 {sum(1 for r in rows if r.get('i'))} / 載せない {len(why)}作 / 頁の無い合本 {none}冊 → {a.out}")
    for k, n in collections.Counter(why.values()).most_common():
        print("  ", k, n)


if __name__ == "__main__":
    main()
