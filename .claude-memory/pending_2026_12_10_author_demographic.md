---
name: pending_2026_12_10_author_demographic
description: ⏳12/10 返事待ち2件=異世界メンタルクリニックの著者役割(原作ゆうきゆう/作画ソウで直してよいか)・対象読者A 24頁(空欄埋め・少年18/女性6)の適用GO
metadata:
  type: project
---

⏳ 2026-12-10 週次後に聞いて返事待ち。

1. **異世界メンタルクリニック**(予約頁・YKコミックス 2027-02-01): 楽天/NDLとも2人を「著」としか書かず、出版社頁も見つからない。根拠は同コンビの『マンガで分かる心療内科』=原作ゆうきゆう/作画ソウ・本番でソウは6頁すべて artist、だけ。**GOが出たら** seed `data/seeds/preorder-pages/isekai-mental-clinic.yml` の authors を writer/artist に → `_reflect-targeted.py --only isekai-mental-clinic`。[[feedback_never_default_author_role]]
2. **対象読者 確かさA 24頁**(全部「今が空」=上書きなし): 少年18(連載誌)・女性6(レーベル5=GUSH2/drap/アンダルシュ/モンスターf+出版社だけ1=溺愛わんこは逃がしてくれない)。GO後 = `python scripts/_demographic-worklist.py --seed-a` → `_reflect-targeted.py --only`。[[t0_holes_are_intentional_empties]]

済(同日): 復讐姫=原作 桃月とと/漫画 やちうお(楽天の並びは漫画家が先だった)。
