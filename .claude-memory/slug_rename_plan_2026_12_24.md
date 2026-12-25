---
name: slug_rename_plan_2026_12_24
description: "slug一括付け直し=12/24 1,735頁を実施・2026-12-26 の週次で本番公開済(古い住所は転送)+フリガナ17頁是正。道具=_rename-slugs-bulk.py。以後の改名は打ち切り(ユーザ裁定)"
metadata:
  type: project
---
ユーザ「全部変えてok」(2026-12-24)で 1,735頁の公開slugを改名、フリガナ17頁(金色のガッシュ=コンジキ・〜刑事=デカ・理由=ワケ等)を是正。旧URLは slug-aliases で301。
- 表 = `docs/production-diagnostics/slug-rename-plan-20261224.tsv`(実施済み)/ `slug-survey-others-20261224.tsv`(残り)。台帳 = `data/seeds/slug-rename-changelog.jsonl`・控え = `.cache/slug-rename-bak-20261224-113000/`。
- 道具 = `scripts/_rename-slugs-bulk.py <表>`(試し → `--apply --reason` → reflect `--only-file .cache/slug-rename-stems.txt --commit-only` → `--purge-index` → `_gen-corner-auto.py` 全件 → `_build-anime-season-view.py` `_gen-corner-stocks.py` `_gen-titles-pages.py` `_build-compass-hidden.py`)。
- 実踏: 予約頁の AniList 結線は `.cache/anilist-enrich-map.json` の `preorder:<ファイル名>` = 改名で外れジャンルが消えた(道具に付け替えを追加済み)。
- 据え置きの綴り = ガンダム(mobile-suit)・ルパン三世(lupin-iii)・アラサー=arasa・乙女ゲー=otomege・十兵衛=juubei・ヲタク=wotaku。
- 改名先未定だった4頁も同日に実施(表=`slug-rename-plan-20261224b.tsv`)。女戦士の伝説はユーザ裁定で NDL の読み=ワルキューレ(valkyrie-no-densetsu・フリガナも)。
- ★以後の改名はしない([[feedback_no_slug_rename]])。未対応のまま据え置く物: 個別の読み違い疑い389頁(正しい物も混ざる=1件ずつ)。

**Why:** 生成器の辞書誤爆(恋愛→love・戦士→suit 等)を一度で直すため。
**How to apply:** 公開後1〜2か月は検索順位の揺れを見る時にこの改名を思い出す。機械の新slugは採用前に「読みとの差」を必ず検品する(竜伐=リュウバツを tatsu-ki と誤る等 20件余りを検品で直した)。関連 [[seed_rename_dead_keys_2026_12_11]] [[drop_page_redirect_chain]]
