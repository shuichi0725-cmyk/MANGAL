---
name: found-not-done-2026-12-26
description: ⏳12/26 に65作・78頁・24組を直す中で見つけ、まだ手を付けていない物の一覧(双葉社のコンビニ本約20・画集が漫画の頁に3・アンソロジー1・できるかなの続き3・AniList の結び違い3)。ユーザの返事待ち
metadata:
  type: project
---

2026-12-26 の仕事(「4のせて/5なおして/6…直して」)の途中で見つけた物。**どれも未処理・最終報告で聞いた**。→ **ユーザ 12/26 夜「ここはとりあえずいじらないでよい」= 手を付けない**(まとめて直す相談の結論が出るまで。[[bulk_check_consult_2026_12_26]])。

1. **双葉社のコンビニ本**: 番号 `9784575 99xxxx` の帯。レーベルは「Coinsアクションオリジナル」(元の書誌では ACTION COMICS とだけ出る物が多い)。
   1冊だけの頁 約16(握りの匠音やん・ドンキホーテのパチンココロシアム・男と女の事件ファイル・熱帯夜の怪談・不倫と復讐・特選!!俺たちの野郎めし! ほか)+ 普通の作品の頁に混ざった巻(闇鍵師2・幸せの時間2・奪還1・がきデカ3 ほか)+ `my-pure-lady-2024` 7冊。
   コンビニ限定は絶対に外す決まり([[scope_konbini_anthology_adult_drop]])だが、1つずつ確かめてから。⚠️ `9784575 96xxxx` は普通の本(映画クレヨンしんちゃん・ののちゃん・ドーナツブックス)。
2. **画集が漫画の頁に居る**: 岡崎武士 `exist`・`reboot-2010`、真島ヒロ `harvest`(FAIRY TAIL ILLUSTRATIONS 2)→ 画集の棚(`art-books.yml`)へ。
3. **アンソロジーらしい**: `crescent`『CRESCENT』20冊(岩尾収蔵 編)が「葉月しのぶ」の作品として出ている。
4. **同じ作品の続き**: `dekirukana`(できるかな)に `dekirukana-kuatoro`・`-googoo`・`-royale` をまとめる(表 = docs/production-diagnostics/same-work-two-pages-rulings-20261226.tsv の末尾)。
5. **AniList の結び違い**: `mobile-suit-z-gundam`→F90(39273)/ `persona-q-shadow-obu-za-labyrinth-side-p4`→P3(87063)/ `harvest`→La GIRL!!!(147781)。
6. canonical の検査で前から NG 2(`snoopy`=外した頁の残り・`astro-kyuudan`=外したコンビニ版1冊が種4に残る)。サイトに出る影響は無い。

関連 [[same_title_dedup_dropped_other_author]] [[commentator_listed_as_author]] [[feedback_confirm_merges_per_group]]
- (サイトの側・12/26 夜に見つけた・まだ直していない)PCで羅針盤を開いた直後、「準備中…」から本体に替わる時に画面が大きく動く(ずれの値 0.75。本番も同じ・スマホは無事)。訳 = 待つ間の姿がスマホの1段の形で、PCの右の柱が後から出る。直すなら、待つ間の姿をPCの形に合わせる。本棚の分(0.37)は 12/27 の作り直しで直った(0.000・実験環境)。測る道具 = `.cache/seo26/cls.py`。
