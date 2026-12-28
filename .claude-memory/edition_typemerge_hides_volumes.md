---
name: edition_typemerge_hides_volumes
description: ⏳「元の版が出ていない」型(版を1つのタブに畳んで負けた本を捨てる)= 12/28 に全頁の候補・原因・直す道具まで完成。表を書いて約3,200頁を作り直すのは**ユーザの Go 待ち**
metadata:
  type: project
---

2026-12-28 ユーザ「直す前に機械的に一括で同じような間違えている候補を出して調べられないか? 根本原因の解決もしたい」で実施。
正本 = `docs/production-diagnostics/edition-runs/README.md`(数・当たり具合・原因・Go の後の手順・残りの一覧6本)。点検の本文 = `docs/monthly-sanity-detectors.md` #44。

**型:** 頁を作る道具が同じ種類(通常版どうし・文庫版どうし)の版を1つのタブに畳み、番号1つに1冊だけを「冊数の多い会社の本」から選ぶ。負けた本は記録なしで消える。番号は埋まるので巻抜けに見えない。
**数:** 元の版が出ていない 864頁 / 2つの版が混ざる 39頁 / ほかの版が出ていない 2,775頁(重なり無し 3,508頁)。ほかに手で版を決めた頁 343。

**How to apply(Go が出たら):**
1. `python scripts/_edition_runs.py refresh --write`(約5分)→ 表 `data/seeds/edition-runs.tsv`。表が無い間は頁を作る道具は従来と同じ(800頁で確かめ済み)。
2. `.cache/edition-runs/changed.txt` を `_reflect-targeted.py --only-file … --allow-loss` で反映(減るのは50頁: コンビニ版・アニメの絵の本・別の人の漫画)。
3. サイトの並び(短い元の版より全巻そろう版を先に開く = exp/site `5d8b472b27`)と**同時か後に**出す。
- 1頁だけ別扱い = `data/seeds/edition-runs-rulings.tsv`(同じ / 別 / 待ち / 抜く / 外す / 版 / そのまま + 理由)。「試し作り:」で始まる行は道具が自動で付け直す。
- ★手で `edition-canonical` に版を足す旧い直し方(隻眼の竜・夕陽よ昇れ!!)は、もう要らない(手で決めた頁は表の対象外になるだけ)。
- 分かった罠: 特装版の入れ替えの種が、犬夜叉のワイド版30冊を「特装版」とみなして通常版の番号に替えていた → 別のタブに入れ替え先が在る時は替えない。
- 種2に在るのにどの頁にも出ていない本 23,394冊は、全部「新しく出す / 出さない理由」に分けた(月次 #44 が毎回数える)。

関連 [[hidden_editions_pending]] [[monthly_distill_orchestrator]] [[scope_konbini_anthology_adult_drop]] [[next_work_2026_12_27]]
