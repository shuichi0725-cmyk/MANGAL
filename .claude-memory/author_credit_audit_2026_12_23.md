---
name: author-credit-audit-2026-12-23
description: 著者欄の全頁照合(NDL手元+楽天 27秒)= 描いた人が抜けて原作者だけの頁299・別人名の疑い75・Kindle食い違い165頁の裁き(直す89)・予約頁の読み末尾の巻番号168。案の表まで・未適用(裁定待ち)
metadata:
  type: project
---

2026-12-23 ユーザ「確認して」→ 案の表だけ作った(データ未変更)。
- **Kindle と食い違う165頁** = `docs/chosha-165-20261223.tsv`: 直す89(①別人名37 ②無関係・重複21 ③描いた人の抜け23 ④役割7 ⑤別作混在1=人間失格)/ 直さない76(筆名・書き方・共作)。
- **全頁へ広げた照合** = `docs/chosha-zentai-20261223.tsv`: C=頁に原作者しか居ず描いた人が抜け **299頁**(原作者が writer_artist になっている。例 はたらく細胞BLACK・万年Dランク…・ブルーストライカー)/ A=別人の疑い・著者不明 75(要1件ずつ)/ B=書き方違い45 / D=混在615(未精査。アドバイザー等も入る=件数は仕事量でない)。
- **原因(①の大半)** = NDL典拠ID8桁切りの合体([[ndla_8digit_author_merge]])の取りこぼし。組の表に無い名前(秦槙吾・さくらい・八朔…)が残る。C の原因は未調査。
- **予約頁の読み** = `docs/yomigana-an-20261223.tsv`: 168頁(読みを直す124・残りはローマ字だけ)。題に無い副題がくっついた19頁も外す案。slug に巻番号が残るのは kaigo-to-high-ena-ichi の1件(slug は別途裁定)。
**How to apply:** 直す先=`author-reparse-2026.json`(後勝ち)/予約頁は `preorder-pages/*.yml`。道具=`.cache/auswap.py`(全頁)・`.cache/mk.py`(表)。役割は NDL dc_creator の「漫画/原作/著」。NDL に「ほか」が在る本は対象から外した。[[feedback_confirm_merges_per_group]] [[kindle_harvest_round1_audit]]
