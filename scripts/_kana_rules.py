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
        by_slash = re.split(r"[/／]", s)
        if len(cells) != len(names) == len(by_slash):   # 楽天の「姓,名」書き(シロイ,ウニ)= / で分けた数が人数と合う方を採る(2026-12-29)
            cells = by_slash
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


# ── 作者の名前の書かれ方 ─────────────────────────────────────────
# 楽天は同じ人を「新井英樹」とも「新井 英樹」とも書く。 そのままだと作者の頁が2つに割れる(2026-12-27 実測 357人)。
_NAME_SPACE = re.compile("[ぁ-ゖァ-ヺー一-鿿々ゝゞヽヾ〆・☆★]+[ \\u3000]+[ぁ-ゖァ-ヺー一-鿿々ゝゞヽヾ〆・☆★]+")
_VARIANTS: dict | None = None


def name_variants() -> dict:
    """data/seeds/author-name-variants.tsv(書かれ方 → サイトでの名前)。"""
    global _VARIANTS
    if _VARIANTS is None:
        p = ROOT / "data" / "seeds" / "author-name-variants.tsv"
        rows = [l.split("\t") for l in p.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")] if p.exists() else []
        _VARIANTS = {r[0]: r[1] for r in rows if len(r) > 1}
    return _VARIANTS


def tidy_author_name(name: str | None) -> str:
    """同じ人の書かれ方の違いをそろえた名前。 日本語だけの2語の間の空白は外す(英字や . の入る名前は触らない)。"""
    n = str(name or "").strip()
    v = name_variants()
    if n in v:
        return v[n]
    if _NAME_SPACE.fullmatch(n):
        n = re.sub(r"\s+", "", n)
    return v.get(n, n)


# 旧字体・異体字 → 今の字(同じ字の書き方の違いだけ)。 name_key が使う
_OLD_FORMS = """
亞亜 惡悪 壓圧 圍囲 醫医 爲為 壹壱 稻稲 飮飲 隱隠 營営 榮栄 衞衛 驛駅 悅悦 閱閲 圓円 緣縁 艷艶 應応 歐欧 櫻桜 奧奥 橫横 溫温 穩穏 假仮 價価 畫画 會会 繪絵 壞壊 懷懐 槪概 擴拡 殼殻
覺覚 學学 嶽岳 樂楽 渴渇 勸勧 卷巻 寬寛 歡歓 罐缶 觀観 關関 陷陥 顏顔 歸帰 氣気 龜亀 僞偽 戲戯 犧犠 舊旧 據拠 擧挙 虛虚 峽峡 狹狭 鄕郷 曉暁 區区 驅駆 勳勲 薰薫 徑径 惠恵 揭掲 溪渓
經経 繼継 莖茎 螢蛍 輕軽 鷄鶏 藝芸 擊撃 儉倹 劍剣 劒剣 圈圏 檢検 權権 獻献 硏研 縣県 險険 顯顕 驗験 嚴厳 效効 廣広 恆恒 鑛鉱 號号 國国 黑黒 濟済 齋斎 齊斉 劑剤 册冊 雜雑 參参 慘惨
棧桟 蠶蚕 贊賛 殘残 絲糸 齒歯 兒児 辭辞 濕湿 實実 舍舎 釋釈 壽寿 收収 從従 澁渋 獸獣 縱縦 肅粛 處処 緖緒 敍叙 奬奨 將将 涉渉 燒焼 稱称 證証 乘乗 剩剰 壤壌 孃嬢 條条 淨浄 狀状 疊畳
穰穣 讓譲 釀醸 觸触 寢寝 愼慎 眞真 盡尽 圖図 粹粋 醉酔 隨随 髓髄 數数 樞枢 瀨瀬 聲声 靜静 攝摂 專専 戰戦 淺浅 潛潜 纖繊 踐践 錢銭 禪禅 雙双 壯壮 搜捜 插挿 巢巣 爭争 瘦痩 總総 聰聡
莊荘 裝装 騷騒 增増 臟臓 藏蔵 卽即 屬属 續続 墮堕 體体 對対 帶帯 滯滞 臺台 瀧滝 擇択 澤沢 單単 擔担 膽胆 團団 彈弾 斷断 癡痴 遲遅 晝昼 蟲虫 鑄鋳 廳庁 徵徴 聽聴 鎭鎮 遞逓 鐵鉄 轉転
點点 傳伝 黨党 盜盗 燈灯 當当 鬪闘 德徳 獨独 讀読 屆届 繩縄 貳弐 惱悩 腦脳 霸覇 廢廃 拜拝 賣売 麥麦 發発 髮髪 拔抜 晚晩 蠻蛮 祕秘 濱浜 濵浜 甁瓶 拂払 佛仏 倂併 竝並 變変 邊辺 邉辺
步歩 舖舗 寶宝 萠萌 豐豊 沒没 飜翻 每毎 萬万 滿満 默黙 彌弥 藥薬 與与 豫予 餘余 譽誉 搖揺 樣様 謠謡 來来 賴頼 亂乱 覽覧 龍竜 兩両 獵猟 綠緑 壘塁 淚涙 勵励 禮礼 靈霊 齡齢 曆暦 歷歴
戀恋 鍊錬 爐炉 勞労 樓楼 郞郎 錄録 祿禄 亙亘 灣湾 瑤瑶 遙遥 槇槙 凜凛 嶋島 嶌島 冨富 﨑崎 髙高 渕淵 薮藪 桒桑 舘館 曾曽 鷗鴎 兔兎 頰頬 剝剥 塡填 峯峰 埜野 穗穂 鹽塩 瀆涜 彥彦 靑青
淸清 黃黄 靱靭 籠篭 檜桧 蘆芦 ヶケ ヵカ 薗園
"""
_OLD = str.maketrans({x[0]: x[1] for x in _OLD_FORMS.split()})


def name_key(name: str | None) -> str:
    """書かれ方の違い(記号・空白・大文字小文字・旧字体・「株式会社」)を除いた名前。 これが同じ2つの名前は、同じ人かもしれない。
    ★「かもしれない」だけ(kai と KAI は別の人のことが多い)= 自動ではまとめない。 国会図書館の作者見出しで確かめてから author-name-variants.tsv に書く。"""
    s = unicodedata.normalize("NFKC", re.sub("[\ufe00-\ufe0f\U000e0100-\U000e01ef]", "", str(name or ""))).translate(_OLD)
    return re.sub(r"[\W_]+", "", re.sub("株式会社|有限会社", "", s)).lower()


_SPELL: dict | None = None


def other_spellings(name: str | None) -> list:
    """その人の、ほかの書かれ方(表の左側)。 検索の別名に使う = 「漫☆画太郎」にそろえた後も「漫・画太郎」で見つかる。
    サイトの検索は「・」「-」「ー」と空白と大文字小文字の違いを自分でそろえる(lib/romaji.ts)ので、それだけの違いと、注記が付いただけの物は要らない。"""
    global _SPELL
    if _SPELL is None:
        nz = lambda s: re.sub(r"[\s・ー\-]", "", unicodedata.normalize("NFKC", s)).lower()
        _SPELL = {}
        for a, b in name_variants().items():
            if "|" not in b and nz(b) not in nz(a):
                _SPELL.setdefault(b, []).append(a)
    return _SPELL.get(str(name or "").strip(), [])


def _split_joined(lst: list) -> list:
    """表で「A|B」と書いた名前(2人がつながった物)を、同じ役の2人に分ける。 よみは表の値だけ(無ければ付けない)。"""
    out = []
    for a in lst:
        t = tidy_author_name(a.get("name")) if isinstance(a, dict) and isinstance(a.get("name"), str) else ""
        if "|" not in t:
            out.append(a)
            continue
        ns = t.split("|")
        ys = [yomi_table().get(re.sub(r"\s", "", n)) or _kana_only(n) for n in ns]
        whole = re.sub(r"[\s・]+", "", h2k(a.get("kana") or ""))
        if len(ns) == 2 and whole and bool(ys[0]) != bool(ys[1]):  # 片方だけ分かる → つながったよみから引き算
            if ys[0] and whole.startswith(ys[0]):
                ys[1] = re.sub("^アンド", "", whole[len(ys[0]):])
            elif ys[1] and whole.endswith(ys[1]):
                ys[0] = re.sub("アンド$", "", whole[:-len(ys[1])])
        for n, y in zip(ns, ys):
            b = {x: v for x, v in a.items() if x not in ("name", "kana", "romaji")}
            out.append({"name": n, **b, **({"kana": y} if y else {})})
    return out


def tidy_authors(doc: dict) -> bool:
    """頁の作者ぜんぶの名前をそろえる。 名前が変わった人のよみは表の値(無ければ空白を外した物)。 同じ欄に同じ人が2回になったら1つにする。"""
    ch = False
    for k in ("authors", "original_authors"):
        out: list = []
        at: dict = {}
        for a in _split_joined(doc.get(k) or []):
            if not isinstance(a, dict) or not isinstance(a.get("name"), str):
                out.append(a)
                continue
            nm = tidy_author_name(a["name"])
            y = a.get("kana")
            if nm != a["name"]:
                a["name"] = nm
                y = yomi_table().get(re.sub(r"\s", "", nm)) or y
                ch = True
            if isinstance(y, str) and not re.search(r"[\sA-Za-z]", nm):
                y = re.sub(r"\s+", "", y)
            if y and y != a.get("kana"):
                a["kana"] = y
                ch = True
            if nm in at:
                b = at[nm]
                if {a.get("role"), b.get("role")} == {"writer", "artist"}:
                    b["role"] = "writer_artist"
                if not b.get("kana") and a.get("kana"):
                    b["kana"] = a["kana"]
                ch = True
                continue
            at[nm] = a
            out.append(a)
        if doc.get(k) and [id(x) for x in out] != [id(x) for x in doc[k]]:
            doc[k] = out
            ch = True
    cr: list = []   # 監修・キャラクター原案などの欄も同じ書き方に(2026-12-28: 作者の頁と、同じ頁の別の欄で字が違って見える)
    for c in doc.get("credits") or []:
        if isinstance(c, dict) and isinstance(c.get("name"), str) and "|" not in tidy_author_name(c["name"]) and tidy_author_name(c["name"]) != c["name"]:
            c["name"] = tidy_author_name(c["name"])
            ch = True
        if c not in cr:
            cr.append(c)
    if len(cr) != len(doc.get("credits") or []):
        doc["credits"] = cr
        ch = True
    if ch:  # 名前をそろえた結果、原作の欄の人が著者の欄にも「原作だけ」で居る → 著者の欄から外す(著者が居なくなる時は残す)
        orig = {a.get("name") for a in doc.get("original_authors") or [] if isinstance(a, dict)}
        rest = [a for a in doc.get("authors") or [] if not (isinstance(a, dict) and a.get("role") == "writer" and a.get("name") in orig)]
        if rest and len(rest) != len(doc["authors"]):
            doc["authors"] = rest
    return ch


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    assert fix_particles("私は彼を愛する", "ワタシハカレヲアイスル") == "ワタシワカレオアイスル"
    assert fix_particles("母は強し", "ハハハツヨシ") == "ハハワツヨシ"
    assert tidy_author_name("新井　英樹") == "新井英樹" and tidy_author_name("J.R. ウォード") == "J.R. ウォード" and tidy_author_name("カズ 山本") == "カズ 山本"
    assert name_key("さいとう・プロ") == name_key("さいとうプロ") and name_key("竹宮惠子") == name_key("竹宮恵子") and name_key("楢󠄀崎ねねこ") == name_key("楢崎ねねこ") and name_key("明") != name_key("明石")
    assert other_spellings("髙田郁") == ["高田郁"] and other_spellings("OKAMA") == [] and other_spellings("新井英樹") == []
    assert tidy_author_name("高田 郁") == "髙田郁" and tidy_author_name("kai") == "kai" and tidy_author_name("KAI") == "KAI"
    d_ = {"authors": [{"name": "新井 英樹", "role": "writer", "kana": "アライ ヒデキ"}, {"name": "新井英樹", "role": "artist"}]}
    assert tidy_authors(d_) and d_["authors"] == [{"name": "新井英樹", "role": "writer_artist", "kana": "アライヒデキ"}], d_
    d_ = {"authors": [{"name": "鈴木大", "role": "artist"}], "credits": [{"name": "新井 英樹", "role": "監修"}, {"name": "新井英樹", "role": "監修"}, {"name": "新井英樹", "role": "原案"}]}
    assert tidy_authors(d_) and d_["credits"] == [{"name": "新井英樹", "role": "監修"}, {"name": "新井英樹", "role": "原案"}], d_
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
