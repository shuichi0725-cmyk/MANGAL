---
name: slug_rename_plan_2026_12_24
description: "slug付け直しの全頁調査(12/24)=改名候補1,735頁・うち1,532頁はNDLの読みで裏付け・Go待ち(未実施)"
metadata:
  type: project
---
ユーザ「時間かかっても良いので調べられる限りまず調べて」(2026-12-24)→ 調査のみ・改名は未実施(Go待ち)。
- 表 = `docs/production-diagnostics/slug-rename-plan-20261224.tsv`(1,735頁: 旧→新・読み・根拠・同名14)/ `slug-survey-others-20261224.tsv`(フリガナ側が誤り17・改名先未定4・フリガナ疑い35・個別の読み違い疑い389・裏なし94・据え置き191)。道具の写し = `docs/tools-slug-survey/`(.cache 前提の使い捨て)。
- 旧リスト1,043頁に無かった型 = 恋愛→love・戦士→suit・暮らす→class・くらい→cry・社員→shine・翔→show・おっさん→otsu-san・人形→doll・魔人→mazin。
- 据え置きと決めた綴り = ガンダム(mobile-suit)・ルパン三世(lupin-iii)・アラサー=arasa・乙女ゲー=otomege・十兵衛=juubei・ヲタク=wotaku(オタクは otaku へ)。
- ★旧リストの「刑事→keiji」等を鵜呑みにしない: ちんぽ刑事/ブルジョワ刑事=デカ、金色のガッシュ=コンジキ、さよならの理由=ワケ(NDL)。これらは slug が正しく頁のフリガナが誤り。
- 実施時: slug-aliases は 512頁で新slugが「今の頁への転送元」になっている= その行を消してから逆向きを書く(循環防止)。改名後は [[seed_rename_dead_keys_2026_12_11]] の _seed-rekey-renamed.py。関連 [[drop_page_redirect_chain]]

**Why:** 生成器のバグ由来の誤りを一度で直すため。 **How to apply:** ユーザのGo後にこの表から適用。
