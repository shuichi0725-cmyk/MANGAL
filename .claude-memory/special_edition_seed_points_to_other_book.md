---
name: special-edition-seed-points-to-other-book
description: 特装版の種(special-edition-fix*.yml の special_isbn→normal_isbn)の「通常版」が別の本を指していて、巻の番号が丸ごと別の本になる型。2026-12-26 に10組を是正(魔法使いの嫁10・ノラガミ9〜11・もやしもん11 ほか)。同じ巻に特装版が2種類ある時は also:true
metadata:
  type: project
---

2026-12-26、本番から消える番号の理由を調べていて見つけた。特装版→通常版の組を作った時(2026-06)に、**題の先頭が同じ別の本**(新装版・外伝・続編・合本)の番号を通常版として拾っていた。頁では「巻の番号・書影・発売日」が別の本になる。

是正した10組: 魔法使いの嫁10(入っていたのは『詩篇.108 魔術師の青』10巻)/ DEAR BOYS ACT3 8・もやしもん11・ノラガミ9〜11(新装版・デラックス版)/ citrus 6(続編『citrus +』6巻)/ SHAMAN KING THE SUPER STAR 1(『FAUST8』1巻)/ ろんぐらいだぁすとーりーず!1(1.5巻)/ ヘタリア3(合本3巻)。

**見つけ方**: `.cache/isbn-title-map.json` で特装版の題と通常版の題を引き、通常版の題が特装版の題に含まれない・巻の数が違う組を出す(6本の種で約1,600組 → 食い違い数十 → 目で確かめて10組)。一時の道具は `.cache/ua1225/spchk.py`(git外)。
**特装版が2種類ある巻**: promote は巻ごとに1つしか足さない作りだった。種の行に `also: true` を書くと、消さずに並べる(`_promote-bulk-v2.py` の `_special_also`。しゅごキャラ!11・おやすみプンプン6・ツバサ27)。

**Why:** 是正の種そのものが間違っていると、元の書誌が正しくても頁は直らない。
**How to apply:** 「巻の表紙や発売日が違う」と言われたら、まず special-edition-fix*.yml にその頁の行が無いかを見る。入れ替えで外れた本(新装版・合本・続編)は捨てずに、版として足すか自分の頁へ移す。[[special_edition_fix_state]] [[feedback_one_bug_means_a_class]]
