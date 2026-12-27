#!/usr/bin/env python3
"""よみ(フリガナ)の決まり。2026-12-27 新設(総点検で見つけた型を、頁を作る時に直す)。

1) 題のよみの助詞  fix_particles(題, よみ)
   助詞の「は・を」は「ワ・オ」と書く(2026-12-27 ユーザ裁定。国会図書館・楽天と同じ)。 取り込み元ごとに
   「ハ・ヲ」と混ざり、同じ書き出しの題が五十音順で離れていた。 題を単語に分け、助詞の「は」の所だけ直す
   (母=ハハ・はじめて=ハジメテ は触らない)。 助詞と言い切れない所・当てはめ方が1通りに決まらない題は、触らない。
2) 作者とよみの対応  pair_author_kana(作者の一覧, 元のよみ欄)
   楽天の「作者」と「作者のよみ」は / で区切った並び順でしか対応しない。 よみの無い人の所が空(「/タナカ」)でも、
   前は空を捨ててから番号で対応させていたので、**1人ずつずれて別の人のよみが付いた**(2026-12-27 実測: 約70人)。
   規則: 空を捨てる前の数が人数と同じ時だけ、並び順で対応させる。 かなだけの名前が自分の読みと合わなければ、
   ずれているとみなして全部捨てる。 data/seeds/author-yomi.yml に在る人は、その値を使う。
   捨てた人のよみは空のまま(作らない)。
"""
from __future__ import annotations
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_TK = None
_YOMI = None


def h2k(s: str) -> str:
    return "".join(chr(ord(c) + 96) if "ぁ" <= c <= "ゖ" else c for c in s or "")


def _tk():
    global _TK
    if _TK is None:
        from janome.tokenizer import Tokenizer
        _TK = Tokenizer()
    return _TK


def _is_wa(title: str, i: int) -> bool:
    """title[i] の「は」が助詞と言い切れるか(前後の字だけで見る)。"""
    if i == 0 or re.match("[ぁ-ゖーっ～〜~・]", title[i + 1:i + 2] or " "):
        return False                       # 先頭 / 後ろがひらがな・のばす印(冬はなび・はーと・お・は・よ)
    b = title[:i]
    if re.search("[^ぁ-ゖー・\\s]$", b):    # 前が漢字・カタカナ・英数字・閉じ括弧(私は / OKは / 「…」は)
        return True
    return bool(re.search("[^ぁ-ゖ](?:で|に|と|から|まで|より)$|[一-鿿][ぁ-ゖ]{0,2}[たるいうくすつむぐぶ](?:の|に|と)$|(?:これ|それ|あれ|わたし|あなた|ぼく|おれ|あたし|きみ)$", b))




def _title_pattern(title: str, lazy: bool):
    """題 → よみに当てる式。 助詞の「は」と言い切れる所だけ、名前つきの穴にする。
    言い切れる = 単語に分けた結果が係助詞の「は」(では・には・とは も)で、前後の字も助詞の形(_is_wa)。
    (「冬はなび」「団地っ子はらぺこ」「リリカルなのは」「このは」は、単語の分け方を間違えるので触らない)。"""
    q = "?" if lazy else ""
    out, n, pos = [], 0, 0
    for t in _tk().tokenize(title):
        s = t.surface
        end = pos + len(s)
        if re.fullmatch("[ぁ-ゖァ-ヺー]+", s):
            k = h2k(s)
            particle = t.part_of_speech.startswith("助詞,係助詞") or s in ("では", "には", "とは")
            for i, c in enumerate(k):
                if c == "ハ" and s[i] == "は" and particle and i == len(k) - 1 and _is_wa(title, pos + i):
                    out.append(f"(?P<p{n}>[ハワ])")
                    n += 1
                elif c in "ヲオ":
                    out.append("[ヲオ]")
                elif c in "ハワ":
                    out.append("[ハワ]" if s[i] == "は" else c)
                else:
                    out.append(re.escape(c))
        elif re.fullmatch(r"[\s\W_]+", s):
            out.append(".{0,3}" + q)
        else:
            out.append(".{1,%d}" % max(6, len(s) * 6) + q)
        pos = end
    return "".join(out), n


def _by_dictionary(title: str, kana: str) -> str | None:
    """単語の辞書の読みをつなげた物が、よみと同じ題 = 助詞の場所が確実に分かる。"""
    exp, wa, pos = "", [], 0
    for t in _tk().tokenize(title):
        s = t.surface
        r = h2k(s) if re.fullmatch("[ぁ-ゖァ-ヺー]+", s) else ("" if re.fullmatch(r"[\s\W_]+", s) else (t.reading if t.reading != "*" else "?"))
        if s.endswith("は") and r.endswith("ハ") and (t.part_of_speech.startswith("助詞,係助詞") or s in ("では", "には", "とは")) and _is_wa(title, pos + len(s) - 1):
            wa.append(len(exp) + len(r) - 1)
        exp += r
        pos += len(s)
    if not wa or exp.replace("ヲ", "オ") != kana.replace("ヲ", "オ"):
        return None
    a = list(kana)
    for i in wa:
        a[i] = "ワ"
    return "".join(a)


def fix_particles(title: str | None, kana: str | None) -> str | None:
    if not title or not kana:
        return kana
    t = unicodedata.normalize("NFKC", str(title))
    z = str(kana)
    if "ヲ" in z and "ヲ" not in t:
        z = z.replace("ヲ", "オ")
    if "は" in t and "ハ" in z:
        try:
            d = _by_dictionary(t, z)
            if d:
                return d
            p, n = _title_pattern(t, True)
            m = re.fullmatch(p, z) if n else None
            g = re.fullmatch(_title_pattern(t, False)[0], z) if m else None
        except ImportError:          # janome の無い環境では触らない
            return z
        # 前から詰めても後ろから詰めても同じ所に来る = 当てはめ方が1通り の時だけ直す
        if m and g and all(m.start(f"p{i}") == g.start(f"p{i}") for i in range(n)):
            a = list(z)
            for i in range(n):
                a[m.start(f"p{i}")] = "ワ"
            z = "".join(a)
    return z


def yomi_table() -> dict:
    """data/seeds/author-yomi.yml(空白を除いた名前 → よみ)。"""
    global _YOMI
    if _YOMI is None:
        import yaml
        p = ROOT / "data" / "seeds" / "author-yomi.yml"
        d = yaml.load(p.read_text(encoding="utf-8"), Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader)) if p.exists() else {}
        _YOMI = {re.sub(r"\s", "", str(k)): h2k(v) for k, v in ((d or {}).get("yomi") or {}).items() if v}
    return _YOMI


# よみ欄の末尾に付く肩書き(「スエツグユキ マンガカ」)。 国会図書館の同名区別の注記が混ざった物
_TITLE_TAIL = re.compile(r"[\s　(（]*(?:マンガカ|イラストレーター|ゲンサクシャ|ショウセツカ|サッカ)[)）]?$")


def strip_author_title(name: str | None, kana: str) -> str:
    """作者のよみの末尾に付いた肩書きを落とす(名前そのものに「漫画家」等が入っている人は触らない)。"""
    if not re.search("(?:マンガカ|イラストレーター|ゲンサクシャ|ショウセツカ)[)）]?$", kana or ""):
        return kana
    bare = re.sub("[（(][^（()）]*[)）]", "", str(name or ""))
    if re.search("漫画家|マンガ家|まんが家|マンガカ|まんがか|イラストレーター|原作者|小説家", bare):
        return kana
    return re.sub("[\\s　(（]*(?:マンガカ|イラストレーター|ゲンサクシャ|ショウセツカ)[)）]?$", "", kana) or kana


def clean_author_kana(kana: str | None) -> str:
    k = h2k(unicodedata.normalize("NFKC", str(kana or ""))).strip()
    k = _TITLE_TAIL.sub("", k)
    return re.sub(r"[\s　,、]+", "", k) if not re.search("[A-Za-z]", k) else k.strip()


def _kana_only(name: str) -> str:
    """名前がかなだけなら、その読み。"""
    n = re.sub(r"[\s　・･=＝\-‐]", "", unicodedata.normalize("NFKC", name))
    return h2k(n) if re.fullmatch("[ぁ-ゖァ-ヺー]+", n) else ""


def _cmp(s: str) -> str:
    s = re.sub("[^ァ-ヺー]", "", h2k(s))
    return s.replace("ヲ", "オ").replace("ヅ", "ズ").replace("ヂ", "ジ").replace("ー", "")


def pair_author_kana(names: list[str], raw_kana, split=None) -> list[str]:
    """names と同じ長さの、よみの一覧(分からない人は "")。 raw_kana = 楽天の authorKana そのまま(または既に分けた一覧)。"""
    if isinstance(raw_kana, str) or raw_kana is None:
        s = re.sub(r"[（(][^（()）]*刊[)）]", "", str(raw_kana or ""))
        cells = split(s) if split else re.split(r"[/／,、;；]", s)
    else:
        cells = list(raw_kana)
    cells = [clean_author_kana(c) for c in cells]
    if len(cells) != len(names):
        filled = [c for c in cells if c]
        cells = filled if len(filled) == len(names) else [""] * len(names)
    own = [_kana_only(n) for n in names]
    # 列がずれている印 = かなだけの名前(3字以上)に別の人のよみが付く / その人のよみが別の人の所に在る → 並び順の対応を全部捨てる
    def _off(i: int) -> bool:
        o, c = own[i], cells[i]
        if len(o) < 3:
            return False
        if c and _cmp(c)[:2] != _cmp(o)[:2]:
            return True
        return _cmp(c) != _cmp(o) and any(j != i and _cmp(x) == _cmp(o) for j, x in enumerate(cells))
    if any(_off(i) for i in range(len(names))):
        cells = [""] * len(names)
    tab = yomi_table()
    return [tab.get(re.sub(r"\s", "", n)) or c or o for n, c, o in zip(names, cells, own)]


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    assert fix_particles("私は彼を愛する", "ワタシハカレヲアイスル") == "ワタシワカレオアイスル"
    assert fix_particles("母は強し", "ハハハツヨシ") == "ハハワツヨシ"
    assert fix_particles("困った時には星に聞け", "コマッタトキニハホシニキケ") == "コマッタトキニワホシニキケ"
    for t_, k_ in (("はじめての恋", "ハジメテノコイ"), ("冬はなび", "フユハナビ"), ("はだかの林檎", "ハダカノリンゴ"),
                   ("団地っ子はらぺこだより", "ダンチッコハラペコダヨリ"), ("リリカルなのは The 1st", "リリカルナノハザファースト"),
                   ("木守のこのは", "コモリノコノハ"), ("よつのは", "ヨツノハ"), ("めがはーと", "メガハート"), ("遙は、このあと死ぬ", "ハルカワコノアトシヌ")):
        assert fix_particles(t_, k_) == k_, (t_, fix_particles(t_, k_))
    assert pair_author_kana(["甲乙丙丁", "さくらもも"], "/サクラモモ") == ["", "サクラモモ"]
    assert pair_author_kana(["甲乙丙丁", "さくらもも"], "サクラモモ/") == ["", "サクラモモ"]
    assert pair_author_kana(["甲乙丙丁", "戊己庚辛", "壬癸子丑"], "アアア/イイイ") == ["", "", ""]
    assert strip_author_title("亀（漫画家）", "カメマンガカ") == "カメ"
    assert strip_author_title("さすらいの漫画家", "サスライノマンガカ") == "サスライノマンガカ"
    assert pair_author_kana(["高橋留美子"], "タカハシ ルミコ マンガカ") == ["タカハシルミコ"]
    print("OK")
