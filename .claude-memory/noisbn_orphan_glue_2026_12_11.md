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
- ★藤子・F・不二雄大全集 = 12/11 是正(ユーザ「藤子・F・不二雄大全集直して」): 種2 imprint「The complete works of Fujiko・F・Fujio」が英訳全集よけ(complete works)に当たっていた。promote に `JA_COMPLETE_WORKS_IMPRINTS`(例外+表示名和文)を入れ、英字/並列表記とも **kanzenban「藤子・F・不二雄大全集」の別タブ**に固定(standardのままだと本編の同番号巻を押しのける=左江内氏で実測)。canonical が同じ巻を持つ頁は自動タブを出さない。override頁(doraemon 20巻/daichouhen-doraemon 6巻)は手でタブ追加。26頁反映・ISBN+41・消失0。ユリシーズ頁=大全集『ユリシーズ／少年船長ほか』に。パーマン=大全集8巻が揃った(前は8巻だけ通常版8巻に化けていた)。
- 大全集の残り24冊も12/11是正(ユーザ「進めて」): 題違い2件はextra-editions(オバQ=大全集12巻/UTOPIA=中公1991+大全集)、大全集のみ13作品は頁化(SRC stubは data/manga に在ったが版ゼロで出ていなかった=source-pagesへ恒久化)。題/ヨミ=MADB+Wikipedia「藤子・F・不二雄大全集」収録表(書誌表に巻ごとの初出誌=対象読者の根拠)。種3は別作品のあらすじ/語彙外ジャンルの誤fillだった→書き直し。著者欄=解説者/装丁者→author-overrides。英字入り題は _kana_force(エスエフ/ジーメン)。NDL liveは429で未照会(手元NDL全件に大全集は無い)。
- ✅オバケのQ太郎頁 = 2026-12-12 是正(53601b4281・ユーザ「go」)。edition-overrides で 著者=藤子・F・不二雄+藤子不二雄Ⓐ(現行版名義・海の王子と同形)/てんとう虫2015全12巻(+12巻すごろく付き限定版variant・7/7 page-dedupでobake-no-qtarou-2009ごと消えていた)/虫コミックス12(ISBNなし)/FFランド新編集20(タブ名是正)/ヨミ オバケノキュータロウ/1964-1967。まんが文庫2冊(東京ムービー/上崎美恵子名義・ISBN日付なし)は外した。大全集はextra-editionsのまま。根拠=手元Wikipedia単行本節(全巻ISBN)+NDL+楽天。★ISBNの無い版はpromoteが出版社を引けない(edition_pub_nameはISBN由来)=タブに社名が出ない・コードは直していない。
- 検出器化はしていない(走査スクリプトは使い捨て)。
関連: [[reissue_page_split_2026_12_11]] [[seed_rename_dead_keys_2026_12_11]]
