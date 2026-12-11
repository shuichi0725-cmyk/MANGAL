---
name: noisbn_orphan_glue_2026_12_11
description: "ISBNの無い古い同題本(別作者)が同じ題の頁すべてに貼り付く型。12/11 64頁是正(merge-exceptions+canonical焼き込み除去)。ユリシーズ・真田十勇士1975が残り"
metadata:
  type: project
---

**2026-12-11 是正済**(三国志の文庫版タブ=菅大作『三国志』集英社おもしろ漫画文庫1970頃 → ユーザ「文庫調べて」→案表→「go」)。

## 型
promote `find_related_series_ids` の「同題・qid無し孤児を束ねる」で、`pub_compatible` は候補にISBNが無いと**出版社不明=True**。homonym guard も巻番号0(=重複なし)で素通り。
→ 1950-70年代のISBN無し1冊もの(おもしろ漫画文庫/偉人伝文庫/モンキー文庫…)が**同題の頁全部**に版タブとして出る(田中久『平家物語』が4頁)。開始年も狂う(立原あゆみ『東京』1934)。
1冊外すと**裏から別の同題本が出る**(番号衝突で1冊しか見えていなかった)→ 出なくなるまで2巡した。
8/17 一括canonicalが焼き込んだ頁は merge-exceptions が効かない → canonical の extra_editions から除去(巌窟王7/真田十勇士3/スパイダーマン2)。姫(茶木ひろみ)は**主版まで川崎三枝子『姫』**だった → canonical 退役。

## 是正の形
merge-exceptions.yml blocks [頁の種2 sid(頁ISBNの逆引き), 孤児sid]。案表 = docs/production-diagnostics/noisbn-orphan-glue.tsv。台帳 unmerge-changelog op=noisbn-orphan-unglue。控え .cache/noisbn-glue-bak-20261211/。本物のISBN消失0(作業前索引と照合)。
同作で残置: チンタラ神ちゃん(藤子不二雄)/フランス窓便り(田渕)/中学生日記(QBB)/イガグリくん9巻(有川旭一=続き)。

## 12/11 追い(手元Wikipediaで)
- 真田十勇士: canonical主版7冊が すがやみつる/石森版(学研全8巻=Wiki「真田十勇士 (NHK人形劇)」書籍節)6冊+杉戸光史(ひばり書房1975)だった → 本宮版ジャンプテレビコミックス(Wiki全6巻・種2は1/2/3/5)を主版に。是正済。
- 姫: 主版まで川崎三枝子版 → canonical退役で茶木ひろみ2版に。スパイダーマン別版(1978)=光文社マーベル翻訳も除去。

## 残り(⏳)
- ★藤子・F・不二雄大全集の取りこぼし: 種2のimprint「The complete works of Fujiko・F・Fujio」(=無し)が promote DROP_IMPRINT_LOWER_PATTERNS_NO_EQ ["complete works"](英訳全集よけ)に当たり49冊中41冊が非掲載(ドラえもん14-20・大長編4-6・SF異色短編1-4・ユリシーズ/少年船長ほか…)。手塚 THE COMPLETE WORKS は31/31掲載済。直すなら例外を入れて各作品頁へ(フルpromote級の影響)=ユーザ裁定待ち。
- ユリシーズ頁: 本体=大全集「ユリシーズ／少年船長ほか」(2013・9784091435033)。上の取りこぼしで主sid 34129 が版ゼロ→桂たろ1955(中村書店)だけが残る。大全集を直せば [34129,86158] block で正しくなる。
- 検出器化はしていない(走査スクリプトは使い捨て)。
関連: [[reissue_page_split_2026_12_11]] [[seed_rename_dead_keys_2026_12_11]]
