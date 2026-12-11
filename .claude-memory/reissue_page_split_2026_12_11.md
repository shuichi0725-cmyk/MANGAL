---
name: reissue_page_split_2026_12_11
description: 新装版/完全版/愛蔵版が元作品と別頁に割れる型(7人のシェイクスピア型)。12/11 横断走査で候補49組→同一作の版違い約16組。是正=series-merge separate_editions+page-dedup。Go待ち
metadata:
  node_type: memory
  type: project
  originSessionId: bb75d538-9443-4431-8eab-e87098c4bc99
  modified: 2026-12-11T00:57:00.459Z
---

**⏳ 2026-12-11 ユーザ報告「七人のシェイクスピア新装版が分裂してる。同型もありそう」→ 調査済み・案を提示してGo待ち。**

## 型
新装版・完全版・愛蔵版などが種2で**別series**(多くは同qid・題に「第一部」「1972」「リアルガール」等が付く)になり、
頁を組むSRC stubもそれぞれに在るため、**元作品の頁とは別の頁**として出る。既存検出器は頁の中しか見ない(#7/#25/#26)か
ISBN一致(#38)なので見えない。
例: 7人のシェイクスピア(小学館6巻)⇔『新装版7人のシェイクスピア第一部』(講談社KCDX 3巻 2017)=別頁 `7-nin-no-shieikusupia`。

## 是正の形(7人で dry-run 実証済み)
- `data/seeds/series-merge.yml` に merge_keys(両series_key) + `separate_editions: true` → 1頁に2版タブ(原版/KCDX(2017))。
  ★separate_editions を付けないと同type(standard)合流で番号衝突=新装版が消える([[edition_typemerge_hides_volumes]])。
- 統合後は両SRC stubが同じ中身を出す → 新装版側SRCを page-dedup drop + slug-aliases + _redirects([[drop_page_redirect_chain]])。
- ★既に series-merge が在るのに割れている例 = ああっ女神さまっ(いいとこどり+新装版の頁 `aatsu-megamisamatsu` が SRC stub で別頁のまま)。

## 走査
道具は scratchpad の使い捨て(reissue_split.py: 頁の巻の楽天題の過半が○○版 × 同筆頭著者 × 題一致/前方一致)。
★英字題と和題の違い(DUEL MASTERS⇔デュエル・マスターズ愛蔵版)は拾えない=取りこぼし有り。常設検出器(#39)化はユーザに提案中。
7人の元頁slug `7nin-no-7-eikusupia` は壊れたローマ字(第二部は 7-nin-no-shakespeare-…)=改名はユーザ確認待ち。
関連: [[seed_rename_dead_keys_2026_12_11]](RiN 分割案も同日Go待ち)
