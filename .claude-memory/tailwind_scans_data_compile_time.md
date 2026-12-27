---
name: tailwind-scans-data-compile-time
description: ⏳ビルドの最初の段(コンパイル12.8分)のうち約8分は、見た目の部品(Tailwind v4)が data/ の約8万ファイルを毎回読んでいるだけ。globals.css を「コードだけ見る」4行にすれば0.5秒(実測)・見た目が変わらない事は確認済。適用はユーザの Go 待ち(実験環境から)
metadata:
  type: project
---
2026-12-27 週次の後、ユーザ「改善や記憶しておくことある？」で調べて見つけた。**まだ直していない(Go 待ち)。**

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
- **確かめた事**(scratchpad で作って比べた・本物は触っていない): 作る時間 0.5秒。増える class 0・無くなる class 37(`h-1998`・`ring-2004`・`[genre:other=既知クラス…]` など、データの文字を class と間違えた物が中心)。
  無くなる37は、本番の3,000ページ(コーナー全部+作品700+作者300)と画面の JS のどれにも使われていない。
- **もう1つの得** = いまは**データの文字が CSS に入る**ので、データを直しただけで CSS の中身と名前が変わり、全ページのアップロードになりうる。それも止まる。
- **効く所** = 週次・差分反映・機能蒸留・テスト環境のビルド全部(テスト環境の短くなる分は未計測)。

**How to apply:** Go が出たら exp/site で直す(作業フォルダの app/ は触らない)→ 画面を見比べる → 「テスト環境に移して」→ 次の週次で `build_compile_min` が 12.8 → 4〜5分になるかを見る。
★直した後の約束 = class は必ずコード(app・components・lib)に書く。データ(JSON の HTML など)にだけ書いた class は効かなくなる。
関連 [[weekly_distill_improvements_2026_12_07]] [[r2_full_put_cause_webpack_runtime]]
