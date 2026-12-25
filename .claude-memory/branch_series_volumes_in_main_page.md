---
name: branch-series-volumes-in-main-page
description: 続編・外伝・小説版の巻が本編のページに混ざる型(元の書誌が同じシリーズとして束ねている)。2026-12-26 に35ページを是正。見つけ方=同じページの中で楽天の題の副題が割れる巻
metadata:
  type: project
---

2026-12-26 是正(『風雲児たち』と『幕末編』・『まじもじるるも』と『放課後の魔法中学生』・『デュラララ!!』と『ダラーズ編』・『ログ・ホライズン』と『西風の旅団』・『ロトの紋章』と『紋章を継ぐ者達へ』ほか計35)。本編の巻の番号の所に、枝の作品の本の番号・書影・発売日が入っていた。

**見つけ方**: ページの巻の番号を `.cache/isbn-title-map.json`(楽天の題)で引き、同じページの中で副題やシリーズ名が違う巻を出す。
**直し方**: 枝の番号は `volume-exclude.yml`(理由つき)で外し、枝のページに無ければ種4で足す。本編の巻は種4か `edition-canonical` で正しい番号へ。

**注意**
- 種4は同じ作品・同じ巻番号の行が前から在ると取り合いになる → 足す前に必ず既存の行を grep する(初夜編13〜16巻で実踏)。
- 正本(edition-canonical)のあるページに種4を足すと、反映の正本検査が「どのページにも無い」と止める(ページがまだ古いため)。試し書きの結果 `data/manga.dryrun/<名>.yml` を `data/manga.v2/` に置いてから反映すれば通る。
- 試し書き(`--dry-run`)は予約のページ約3,500本も `data/manga.dryrun` に未追跡で書く → 終わったら片づける。

**Why:** 元の書誌のシリーズの束ね方が粗いので、取り込みのたびに起きうる。
**How to apply:** 「巻の途中から表紙が違う作品になる」と言われたらこの型。[[special_edition_seed_points_to_other_book]] [[novel_volume_in_manga_edition]] [[subtitle_orphan_volume_split_sugar_spice]]
