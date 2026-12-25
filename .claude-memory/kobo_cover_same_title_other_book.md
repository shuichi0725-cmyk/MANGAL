---
name: kobo-cover-same-title-other-book
description: 電子版(楽天Kobo)の書影が、題が同じだけの別の本の物になっている型。2026-12-26 に同じ題で作者の違う185ページを目で確かめ、10ページ24冊を「書影なし」に戻した(武田信玄・宮本武蔵・カリスマ・Home ほか)
metadata:
  type: project
---

電子版の書影を題だけで当てた分に、同じ題の別作品の表紙が混ざっていた(武田信玄6冊・カリスマ2作で6冊・シャンバラ・お気に召すまま・Night walkers・花(台湾版の表紙)ほか)。

**見つけ方**: 書影の URL が `rakutenkobo-ebooks` の巻のうち、サイトの中に同じ題で作者の違うページが在る物だけを画像で並べて見る(185ページ・609枚で足りた。全部を見る必要はない)。
**直し方**: `data/seeds/cover-override.jsonl` に `cover_url` を空文字で足す = 「書影なしで確定」。promote はこの空文字を尊重する。

**How to apply:** 「表紙が別の漫画」と言われたら、URL が電子版かを見る。電子版の書影を足す道具を使う時は、題に加えて作者の一致を条件にする。[[kobo_cover_wrong_for_old_print]] [[volume_add_includes_cover]]
