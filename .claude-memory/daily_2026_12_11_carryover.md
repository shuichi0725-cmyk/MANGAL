---
name: daily_2026_12_11_carryover
description: 12/11 日次蒸留の持ち越し(NDL終日429で見送った3工程・新作保留7・魔王さまslugの-1-)と反映git add失敗の罠
metadata:
  type: project
---
12/11 日次: 新作28頁本番化・続巻81頁+保留から2冊救済。NDLが終日429(同日2回目)。

⏳持ち越し:
- NDLで見送り = 手順8 ヨミ照合の残り(待ちが+28) / 10.6 発売日ずれ芯15件(延期13・前倒し2)の適用 / B NDL新着。次の日次 or「ndl続き試して」で 8→10.6→B の順に1本ずつ。
- 新作保留7 = slug生成不可5(クズな常盤くんのえっちはメロすぎる/春宵シトロン/重婚なんてお断り！/下層スラムでガラクタ…/「後で追いつくから…」)+楽天ヨミ無し2。slug はヨミ基準で案→`preorder-slug-manual.tsv`→`--isbn` 再生成。
- 予約頁 `maousama-oishii-gohan-o-meshiagare-1-tsuihou-saretasue-oujo-wa-mazoku-no-kuni-de` の slug に「-1-」(題/ヨミは是正済)= 改名はユーザ確認待ち。
- テスト環境は日次swapで当日新作28頁のみ = 昼の是正頁(貼り付き64/藤子大全集/新装版統合)を見るなら「本番待ちテストに出して」。

★罠: `_reflect-targeted.py --commit-only` の git add が .git 書込拒否(Permission denied・exit 128)で落ちても「完了」と出て未commitが残った → 12/11 に exit 7 で止める修正済。反映後は git status を見る。
関連 [[noisbn_orphan_glue_2026_12_11]] [[spec_field_origins_pilot]]
