---
name: same-title-dedup-dropped-other-author
description: ⏳2026-07 の重複の一括整理が「題が同じ」だけで作者の違う別作品を重複扱いにし、87作・193冊がどのページにも無い(載せる候補65作・154冊)。『Home』だけ 2026-12-26 に2作へ分けて是正済み。残りはユーザの返事待ち
metadata:
  type: project
---

2026-12-26、電子版の書影が違う本に付いている所を調べていて見つけた。中村明日美子『home』のページに、杉原マチコ『Home』(冬水社)の巻と作者名が入っていた。元は `data/seeds/page-dedup.yml` の 2026-07-07 の一括整理で、**同じ題・違う作者の2作を重複として片方を消していた**。消えた側の番号はどのページにも無い。

**一覧**: `docs/production-diagnostics/same-title-other-author-not-listed-20261226.tsv`(見立ての列つき。アメコミ・アンソロジー・英語版などは「載せない側」)。
**逆向きの型**: ページの元の作品が自分の巻を持っているのに、別の作者の巻だけが出ている28ページ = `own-volumes-not-shown-20261226.tsv`(1件ずつ見ないと、作者の表記違いも混ざる)。

**直し方(『Home』の例)**: page-dedup の drop の行を消す → 転送(`slug-aliases.yml`)を張り替える → 公開の名前が同じなら `slug-overrides.yml` で姓を付ける → 作者は `author-overrides.json` → 残す側の巻は `edition-canonical/<SRC名>.yml` に固定。

**Why:** 題の一致は同じ作品の証拠にならない。一括整理は作者を見ていなかった。
**How to apply:** 「この作家のこの作品が無い」と言われたら、まず page-dedup に drop で入っていないかを見る。ページの統合を作る時は作者の一致を必ず条件に入れる。[[merge_needs_external_proof]] [[dedup_without_seed_revives]] [[feedback_confirm_merges_per_group]]
