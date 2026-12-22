---
name: kindle_harvest_ends_silently_on_full_promote
description: フルpromote(月次intake等)と Kindle 収穫が重なると、収穫はエラー無しで「普通に終わる」=残り全頁を飛ばす
metadata:
  node_type: memory
  type: project
  originSessionId: 755047e6-7296-4808-a51c-66191261d420
  modified: 2026-12-19T01:17:12.878Z
---

2026-12-19 実踏: 月次1.2.23 の intake(フルpromote = manga.v2 を全消し→再生成)と Kindle 収穫(`_kindle-asin-harvest.py harvest --kindle-only`)が重なり、収穫が 40頁で通常終了した。ユーザには「429以外で止まった」ように見えた。

仕組み: 収穫ループは頁ファイルが無いと「作り直し中」として `continue`(done にも書かない)。フルpromote の全消し中は残り全部が無いので、全部飛ばしてループが尽き、まとめ行「今回 N頁…」だけ出して終わる。「停止: …」行が無い・calls.log の最後が 200 なのが見分け方。

**Why:** エラーでないので止まった理由がログに出ず、429/エラー停止と取り違えやすい。
**How to apply:** 「Kindle が止まった」と言われたら、ログ末尾に「停止:」が有るかを見て、無ければ manga.v2 のフル再生成(月次 intake / 週次)と時刻が重なっていないかを見る。重なりなら頁の再生成が済んでから `harvest --kindle-only` で再開するだけでよい(done は残っている)。月次・週次のフルpromote を流す時は、Kindle 収穫が走っていないか先に見る。関連 [[feedback_kindle_no_scheduled_start]] [[monthly_distill_orchestrator]]
