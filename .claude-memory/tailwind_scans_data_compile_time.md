---
name: tailwind-scans-data-compile-time
description: ⏳ビルドの最初の段(コンパイル12.8分)の大半は、見た目の部品(Tailwind v4)が data/ の約8万ファイルを毎回読んでいただけ。globals.css を「コードだけ見る」形にして 1.8分(12/27 実験環境に実装済・見た目は同じ)=「テスト環境に移して」待ち。class は必ず app・components・lib に書く
metadata:
  type: project
---
2026-12-27 週次の後、ユーザ「改善や記憶しておくことある？」で調べて見つけた → 「やりやすい順番で直して」で **exp/site に実装(`258914b75f`)。テスト環境・本番へは「テスト環境に移して」待ち。**

- **証拠** = `.next/trace`(ビルドの区間ごとの時間が残る): `build-module-css app/globals.css` 493秒・その中の postcss 358秒。残りのコンパイルは約4分。
- **原因** = `app/globals.css` の `@import "tailwindcss";` は、プロジェクトの中を自動で全部読んで class らしい言葉を探す。外れるのは .gitignore に在る物だけ
  (data/manga と data/manga.v2 は外れる)= git に在る `data/manga.dryrun` 69,474・`data/seeds` 7,249・calendar・docs を毎回読む。
- **コンパイルの伸び** = 9/8 4.0分 → 11/15 6.9 → 12/9 9.2 → 12/15 7.3 → 12/26 13.6 → 12/27 12.8(データが増えるほど延びる)。
- **直し方**(1行目を4行に):
  ```
  @import "tailwindcss" source(none);
  @source "../app";
  @source "../components";
  @source "../lib";
  ```
- **確かめた事**: コンパイル 12.8分 → **1.8分**(実験フォルダ・控えなし。控えありでも2.1分)。本番の CSS 18本のうち17本は1バイトも同じ。残る1本は、使っている規則の中身と並び順が全部同じで、
  無くなるのは47の規則だけ(`h-1998`・`ring-2004`・`[genre:other=既知クラス…]` など、データの文字を class と間違えた物が中心)。本番の3,000ページ(コーナー全部+作品700+作者300)と画面の JS のどれにも使われていない。
- **もう1つの得** = いまは**データの文字が CSS に入る**ので、データを直しただけで CSS の中身と名前が変わり、全ページのアップロードになりうる。それも止まる。
- **効く所** = 週次・差分反映・機能蒸留・テスト環境のビルド全部(テスト環境の短くなる分は未計測)。

**How to apply:** 「テスト環境に移して」が出たら exp/site を合流 → 次の週次で `build_compile_min` が 12.8 → 2分前後になるかを見る(CSS の名前が1回変わるので、その週は全ページのアップロードになる=正常)。
★直した後の約束 = class は必ずコード(app・components・lib)に書く。データ(JSON の HTML など)にだけ書いた class は効かなくなる。
関連 [[weekly_distill_improvements_2026_12_07]] [[r2_full_put_cause_webpack_runtime]]
