---
name: r2_full_put_cause_webpack_runtime
description: 毎週の全頁PUTの主因=webpack起動ファイル名の指紋(中の番号の並び順がビルドごとに揺れる)が全HTMLに入る。名前固定で解消を実験確認(12/7)。⏳本番化は裁定待ち
metadata:
  type: project
---
2026-12-07 実験(git worktree C:\Users\chiba shuichi\code\mangal-exp・テスト用データ62頁・同じデータで2回ビルドして out を比較)。
- 組1 サーバー側だけの変更(968e5f860→今): 頁1,259 すべて同一・JS 203 同一 = 全量PUTは起きない。
- 組2 小さな部品変更(97edc866e2): 変わったJSは `webpack-<指紋>.js` の1つだけ → HTML 629件(全HTML)が**そのファイル名の違いだけ**で変化。RSC(.txt)は同一。
  起動ファイルの中身の違い = `{9460:0,1968:0}` と `{1968:0,9460:0}` の**並び順だけ**(意味は同じ)= ★コード無変更でもビルドごとに全HTMLが変わり得る。
- 名前固定(next.config の webpack: client本番だけ output.filename を chunk.name==="webpack" の時 "static/chunks/webpack.js")で組2を再ビルド → 頁1,259 同一・JS 203 同一。ヘッドレスEdgeで 頁→作品頁→about→戻る の client 遷移とエラー0を固定なしと同等に確認。
- 組3 共通ヘッダー変更(ac9c39e85a)は名前固定でも全頁が本当に変わる(HTMLにヘッダーが入る)= 避けられない全量。
12/3 本番: PUT 190,735 / 本文が変わった頁 8,839+新規93。
**How to apply:** 本番化には ①名前固定 ②Worker で webpack.js だけ immutable をやめ短期+再検証+デプロイ時purge ③R2同期で webpack.js を最後に上げる、が要る(①だけ入れると immutable 1年で古い起動ファイルが残り壊れる)。別案=ビルド後に起動ファイルの中身を並べ替えた指紋で名前を付け直す(immutable のまま・全HTMLの参照書換えが要る)。関連 [[weekly_distill_improvements_2026_12_07]]
