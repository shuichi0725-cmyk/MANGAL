---
name: catch_sonnet_tool_state
description: "⏳キャッチ/詳細をSonnetで書く道具 _catch-sonnet.py。v2(12/2)=詳細(2巻以上)+Web材料+adult_us除外・対象6,030作・200作ずつ流して抜き取り点検→適用(batch-9801=176作適用済)"
metadata:
  node_type: memory
  type: project
  originSessionId: f6c96574-184b-47fd-9cde-e040a34698a8
  modified: 2026-11-13T21:17:23.899Z
---

2026-11-13 ユーザ「羅針盤に出せる作品を増やす。書くのは Sonnet でよい」。
道具 `scripts/_catch-sonnet.py`(stage / run / report / emit / hold)= 道具が Sonnet を1作ずつ直接呼び(_lean_claude)、検査は道具。seed にも頁にも書かない。回答 `.cache/catch-sonnet/answers.jsonl`(再開可)。

- 10月の「書ける3,226」は数えすぎだった: 2,497 は Kobo 紹介文(完全一致・60字以上)が在るのに未記入 = 10月の Sonnet 回が見送った分とみられる(見送りは台帳に残していなかった)。Kobo以外の材料(頁のあらすじ・楽天1〜2巻・巻の説明)で数え直すと 637作。
- 637作の結果(2026-11-14): 書けた 323 / Sonnet見送り 311 / Opus点検で除外 3 / 検査落ち 0。費用 $8.19・1作 約8秒。見送りは短編集の題名一覧・アンソロジー・資料集・宣伝文が大半。
- 適用: `emit 9800` → `_apply-enrich-batch.py 9800 --apply`(catch+323・missing 0・上書き 0)→ targeted反映 push(commit 807de23ac3)。本番は「差分反映して」か週次待ち。
- 見送り314作は `hold --apply` で enrich-hold.tsv へ理由つき追記(batch列 = catch-sonnet)。数え直すと対象 0。
- 点検の型: 材料と全文突き合わせ75作(先頭45+「材料に無い語」が事実に関わる30)、残りは文面の通読。作り話は無し。除外3 = 材料が頁と合わない2(テニスの王子様 完全版 season 3・キューティーハニー石川賢版)+埋め草1。
- ★道具が呼ぶ Sonnet は会話と同じ利用枠を食う(約320作で5時間上限に当たって止まった)。Kobo分は時間帯を分ける。
- ★`stage` は work.jsonl を上書きする。流し終えた回の材料を残したい時は先に退避する(11/14 に空で上書きした。書けた分の材料は `.cache/enrich-batches/batch-9800.json` に残る)。
- 残り: Kobo分は `stage --kobo`(約2,500作)。成年向けを書くかはユーザ未裁定。

関連 [[feedback_compass_reach_via_data_quality]] [[kobo_caption_catch_route]] [[feedback_sonnet_writes_opus_audits]]

## v2(2026-12-02 ユーザ「おすすめで」→「200件毎進めたい」)
- 同じ呼び出しでキャッチ+詳細(2巻以上・80〜110字)を書く。材料にWeb材料(.cache/web-material の物語・ネタバレ外・3巻〜で始まる節は外す)を追加。adult_us頁は対象外(251)。作業場 `.cache/catch-sonnet/v2/`(v1は直下に残る)。
- 対象6,030作(キャッチ3,275/詳細4,165)。1作 約$0.022・12秒 → 全件 約$130。
- ★運用=200作ずつ `run --limit 200` → 抜き取り点検(材料に無い漢字語3つ以上の印つき上位20+無作為10を読む)→ 外す作は answers に model=opus-audit の skip 行を追記 → `emit 98NN` → `_apply-enrich-batch.py 98NN --apply` → `hold --apply` → commit/push。利用枠が少ないので1回200作。
- 点検で出た誤りの型: 材料に無い筋の補完(365歩のユウキ)/選集(いいとこどりシリーズ)を本編として書く。率は約1%。
- batch-9801 = 176作(catch+94/syn+127)適用・commit 43b7ebd793。頁への反映は週次か「反映して」。
- 12/2 夜で一旦停止: 893/6,030作を流した(費用$19.61)。batch-9801〜9805 で catch+360・syn+568 を seed へ(全て純粋追加・本番頁は未反映=週次か「反映して」)。点検で外した型は上の2つ+派生本(荒岩流クッキングパパ)。再開は `run --limit 200` から(続きから流れる)。
- 12/2 22:30〜 batch-9806 = 200作を流した(1,110/6,030作・累計$24.44)。適用 catch+92・syn+159(純粋追加・commit 200294beb9/7254469506)。点検30作で除外なし。★emit は累計の合格分を全部出すが、適用器が既にある分を飛ばすので問題なし。★利用枠切れは run が何も書かずに exit 3 で止まる → 回復時刻の後に同じ run を流せばよい。
- 12/2 batch-9807 = 100作を流した(1,210/6,030作・累計$26.54)。点検は固有名詞・台詞を材料と機械突合(全件合致)。適用 catch+41・syn+65(純粋追加・commit 1110f6ff93)。見送り14。overlap 0.40-0.54 の WARN が17件(BLOCK無し)。
- 12/3 06:05〜 batch-9808 = 150作(1,360/6,030作・累計$29.87)。適用 catch+62・syn+98(純粋追加)。点検30作で除外なし。(9807 は別セッションが100作で適用済)
