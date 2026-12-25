---
name: commentator-listed-as-author
description: ⏳文庫版の解説・エッセイを書いただけの人や表紙デザインの人が作者欄に並ぶ型=78頁(ポーの一族に小池修一郎・砂の城に中島みゆき 等)。北斗の拳だけ 2026-12-26 に是正済み。一覧=docs/production-diagnostics/kaisetsu-as-author-20261226.tsv。直すかはユーザの返事待ち
metadata:
  type: project
---

2026-12-26、『北斗の拳』の原作者に「佐竹雅昭」(集英社文庫版1巻の解説エッセイ)が並んでいて見つけた。元の書誌の役割が `[解説エッセイ]` `[エッセイ]` `[解説]` だけの人が、作者(writer_artist)として出ている頁が78(解説・エッセイのほか、表紙デザインの人も同じ形で並ぶ)。

**見つけ方**: 作者欄の名前ごとに、その頁の全巻の書誌の役割を集め、「解説・エッセイ・あとがき・対談…」しか無い人を出す。加工後の書誌(`-clean`)は役割の印を落とすので、加工前の `.cache/madb-isbn-creators-raw.json` で見る。
**直し方**: `data/seeds/author-overrides.json`(公開slug)に本当の作者だけを書き、解説の人は `credits` に `{"name":…,"role":"解説"}` で残す。

**How to apply:** 作者欄に畑違いの有名人(俳優・歌手・作家)が居たらこの型。⚠️作者として1冊でも書誌に載っている人は外さない(エッセイも描いた本人のことがある)。[[author_not_in_volumes_audit]] [[feedback_never_default_author_role]]
