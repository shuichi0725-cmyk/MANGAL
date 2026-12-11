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

## 残り(未着手・報告済)
- ユリシーズ(藤子F頁): 中身が桂たろ1955の1冊だけ。藤子Fの本体は大全集の巻 → block が効かず(主sidの解決が別?)。頁の扱いは要裁定。
- 真田十勇士: 本宮版の頁に すがやみつる/石ノ森版(1975テレビまんが系)が日付で混ざる疑い(通常版/別版(1975))。ISBN無しで判別できず残置。
- 検出器化はしていない(走査スクリプトは使い捨て)。月次#40にするかは未提案。
関連: [[reissue_page_split_2026_12_11]] [[seed_rename_dead_keys_2026_12_11]]
