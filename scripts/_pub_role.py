# -*- coding: utf-8 -*-
"""出版社の欄に「その本を出した会社(発行元)」を出すための部品(2026-12-25 テレクラの秘密型)。

元の書誌(.cache/madb/metadata101.json = 加工前)は schema:publisher を
  ["[発売]星雲社 ∥ セイウンシャ", "アルファポリス"]
の形で持ち、売る会社(印つき = 発売・頒布・販売)と出した会社(印なし)を書き分けている。
加工後の metadata101-clean.json は印を落とすので区別が消え、promote は配列の先頭(順番に意味は無い)を採っていた
= 載っている巻 11,526冊・4,426頁で、売る会社の名前だけが出ていた(アルファポリスの漫画が「星雲社」)。

使い方(promote から):
    import _pub_role
    name = _pub_role.resolve(isbn13, いま出す名前)
決まり(同じグループは置き換えない ほか) = data/seeds/publisher-seller-rulings.yml
加工前の書誌から作る表は .cache/madb/isbn-pub-role.json に置き、書誌が新しくなったら自動で作り直す(3〜5秒)。

    python scripts/_pub_role.py            # 表の件数と、置き換わる組を多い順に出す(読むだけ)
"""
import functools
import io
import json
import os
import re
import sys
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, ".cache", "madb", "metadata101.json")
OUT = os.path.join(ROOT, ".cache", "madb", "isbn-pub-role.json")
RULE = os.path.join(ROOT, "data", "seeds", "publisher-seller-rulings.yml")
VER = 3                                       # 表の作り方を変えたら上げる(= 作り直す)

_SELL = re.compile(r"^\[(?:発売|頒布|販売)[^\]]*\]")
_MARK = re.compile(r"^\[[^\]]*\]")
_ISSUE = re.compile(r"^\[(?:発行|出版)[^\]]*\]")
_TAIL = re.compile(r"\s*[(（\[［【]\s*(?:発売|頒布|販売|発行元|発行所)[^)）\]］】]{0,2}[)）\]］】]\s*$")
_ISSUE_TAIL = re.compile(r"[(（]\s*発行(?:元|所)\s*[)）]\s*$")     # 「秋水社 (発行元)」= 後ろに印を付ける書き方(2026-12-26)


def to13(s):
    d = re.sub(r"[^0-9Xx]", "", str(s or ""))
    if len(d) == 13:
        return d
    if len(d) != 10:
        return None
    b = "978" + d[:9]
    return b + str((10 - sum(int(c) * (3 if i % 2 else 1) for i, c in enumerate(b)) % 10) % 10)


@functools.lru_cache(maxsize=None)
def norm(s):
    """社名の突き合わせ用(空白・中黒・法人格・(発売) を落とす)"""
    s = unicodedata.normalize("NFKC", display(s) or "")
    s = re.sub(r"(株式会社|有限会社|合同会社|\(株\)|\(有\))", "", s)
    return re.sub(r"[\s・･,，.\-—–]", "", s).strip()


@functools.lru_cache(maxsize=None)
def display(s):
    """出す時の形: 読み(∥の後ろ)・頭の印([発売] や ●)・末尾の(発売)・(東京)を落とす"""
    s = re.sub(r"\s*∥.*$", "", str(s or "")).strip()
    s = _MARK.sub("", s) if _SELL.match(s) or _ISSUE.match(s) else s
    s = _TAIL.sub("", s.lstrip("●").strip())
    return re.sub(r"\s*[(（]東京[)）]$", "", s).strip()


def _build():
    raw = open(RAW, "rb").read()
    out = {}
    # 1冊ごとに、isbn の後ろ・次の本の頭("@type": "class:MangaBook")の手前までに在る出版社の欄を読む
    for m in re.finditer(rb'"schema:isbn":\s*(?:"([^"]*)"|\[\s*"([^"]*)")', raw):
        end = raw.find(b'"@type": "class:MangaBook"', m.end(), m.end() + 6000)
        seg = raw[m.end(): end if end > 0 else m.end() + 6000]
        p = re.search(rb'"schema:publisher":\s*\[((?:\s*"(?:[^"\\]|\\.)*"\s*,?)+)\s*\]', seg)
        if not p:
            continue
        names = [json.loads(b'"' + x + b'"') for x in re.findall(rb'"((?:[^"\\]|\\.)*)"', p.group(1))]
        sell = [display(x) for x in names if _SELL.match(x)]
        pub = [display(x) for x in names if not _MARK.match(x) or _ISSUE.match(x)]
        if not sell and pub:                  # 売る会社に印が無く、出した会社の側に「(発行元)」と書いてある本
            it = [bool(_ISSUE_TAIL.search(re.sub(r"\s*∥.*$", "", x))) for x in names]
            if any(it) and not all(it):
                sell = [display(x) for x, i in zip(names, it) if not i]
                pub = [display(x) for x, i in zip(names, it) if i]
        if not sell or not pub:
            continue
        k = to13((m.group(1) or m.group(2)).decode("utf-8", "ignore"))
        if k:
            out[k] = [list(dict.fromkeys(x for x in pub if x)), list(dict.fromkeys(x for x in sell if x))]
    return out


_ROLE = _RULE = None


def roles():
    """ISBN → [[出した会社…], [売る会社…]](両方が書いてある本だけ)"""
    global _ROLE
    if _ROLE is not None:
        return _ROLE
    if not os.path.exists(RAW):
        if os.path.exists(OUT):
            _ROLE = json.load(io.open(OUT, encoding="utf-8"))["map"]
            return _ROLE
        print("  ★出版社: 加工前の書誌(metadata101.json)が無い = 発行元/発売元の区別ができない", file=sys.stderr)
        _ROLE = {}
        return _ROLE
    st = os.stat(RAW)
    sig = [VER, st.st_size, int(st.st_mtime)]
    if os.path.exists(OUT):
        d = json.load(io.open(OUT, encoding="utf-8"))
        if d.get("sig") == sig:
            _ROLE = d["map"]
            return _ROLE
    _ROLE = _build()
    tmp = OUT + ".tmp%d" % os.getpid()
    with io.open(tmp, "w", encoding="utf-8") as f:
        json.dump({"sig": sig, "map": _ROLE}, f, ensure_ascii=False)
    os.replace(tmp, OUT)
    return _ROLE


def rules():
    global _RULE
    if _RULE is None:
        import yaml
        d = yaml.safe_load(io.open(RULE, encoding="utf-8")) or {}
        g = {}
        for i, x in enumerate(d.get("same_group") or []):
            for n in x:
                g.setdefault(norm(n), set()).add(i)
        _RULE = {"group": g, "own": {norm(x) for x in d.get("own_name") or []},
                 "not": {norm(x) for x in d.get("not_company") or []},
                 "isbn": {str(k): v for k, v in (d.get("by_isbn") or {}).items()},
                 "spell": {re.sub(r"\s", "", k): v for k, v in (d.get("spelling") or {}).items()}}
    return _RULE


@functools.lru_cache(maxsize=None)
def spell(s):
    return rules()["spell"].get(re.sub(r"\s", "", s), s)


@functools.lru_cache(maxsize=None)
def keep(seller, pub):
    """この組は、売る会社の名前のままにするか"""
    r = rules()
    a, b = norm(spell(seller)), norm(spell(pub))
    if a == b or b in r["not"]:
        return True                           # 会社の名前ではない物(編集部・レーベル 等)には置き換えない
    if b in r["own"]:
        return False
    return bool(r["group"].get(a, set()) & r["group"].get(b, set()))


def resolve(isbn13, shown):
    """いま出す名前 → 出すべき名前。印の無い本・書誌に無い本は、書き方だけ整えて返す"""
    one = rules()["isbn"].get(str(isbn13 or ""))
    if one:
        return one                            # 1冊ずつ確かめて決めた物(書誌に記録の無い巻)
    now = spell(display(shown))
    r = roles().get(str(isbn13 or ""))
    if not r:
        return now
    pub, sell = r
    n = norm(now)
    if n in rules()["not"]:
        return spell(sell[0])                 # 編集部・レーベルの名前が出ていたら、売る会社の名前にそろえる
    if n in {norm(spell(x)) for x in pub} or n not in {norm(spell(x)) for x in sell}:
        return now                            # もう出した会社が出ている / どちらでもない(別の根拠で決まった名前)
    want = pub[0]
    return now if keep(now, want) else spell(want)


if __name__ == "__main__":
    import collections
    import time
    sys.stdout.reconfigure(encoding="utf-8")
    t = time.time()
    R = roles()
    print(f"発売元と発行元の両方が書いてある本 {len(R):,} 冊({time.time() - t:.1f}秒)")
    c = collections.Counter()
    for p, s in R.values():
        c[("そのまま" if keep(s[0], p[0]) else "直す", spell(s[0]), spell(p[0]))] += 1
    for a in ("直す", "そのまま"):
        print(f"■ {a}: 組 {sum(k[0] == a for k in c)} / 冊 {sum(v for k, v in c.items() if k[0] == a):,}")
        for (x, s, p), v in [z for z in c.most_common() if z[0][0] == a][: 400 if "-v" in sys.argv else 25]:
            print(f"   {v:>5}  {s} → {p}")
