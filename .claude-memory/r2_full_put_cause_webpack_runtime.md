---
name: r2_full_put_cause_webpack_runtime
description: 毎週の全頁PUTの主因=webpack起動ファイル名の指紋の揺れ。12/7 中身指紋で付け直す方式を3経路結線。12/12 DATA週で名前が12/9と同じに揃うのを確認。⏳CODE週での効き目は未確認
metadata:
  node_type: memory
  type: project
  originSessionId: 0006b76e-a6fd-4bdc-90cb-d06045eed2ab
  modified: 2026-12-07T03:23:48.564Z
---

2026-12-07 実験(git worktree C:\Users\chiba shuichi\code\mangal-exp・テスト用データ62頁・同じデータで2回ビルドして out を比較)。
- 組1 サーバー側だけの変更(968e5f860→今): 頁1,259 すべて同一・JS 203 同一 = 全量PUTは起きない。
- 組2 小さな部品変更(97edc866e2): 変わったJSは `webpack-<指紋>.js` の1つだけ → HTML 629件(全HTML)が**そのファイル名の違いだけ**で変化。RSC(.txt)は同一。
  起動ファイルの中身の違い = `{9460:0,1968:0}` と `{1968:0,9460:0}` の**並び順だけ**(意味は同じ)= ★コード無変更でもビルドごとに全HTMLが変わり得る。
- 名前固定(next.config の webpack: client本番だけ output.filename を chunk.name==="webpack" の時 "static/chunks/webpack.js")で組2を再ビルド → 頁1,259 同一・JS 203 同一。ヘッドレスEdgeで 頁→作品頁→about→戻る の client 遷移とエラー0を固定なしと同等に確認。
- 組3 共通ヘッダー変更(ac9c39e85a)は名前固定でも全頁が本当に変わる(HTMLにヘッダーが入る)= 避けられない全量。
12/3 本番: PUT 190,735 / 本文が変わった頁 8,839+新規93。
**How to apply:** 本番化には ①名前固定 ②Worker で webpack.js だけ immutable をやめ短期+再検証+デプロイ時purge ③R2同期で webpack.js を最後に上げる、が要る(①だけ入れると immutable 1年で古い起動ファイルが残り壊れる)。別案=ビルド後に起動ファイルの中身を並べ替えた指紋で名前を付け直す(immutable のまま・全HTMLの参照書換えが要る)。関連 [[weekly_distill_improvements_2026_12_07]]

**12/7 実装(Go後)**: 名前固定(webpack.js)案は**捨てた** = 全頁が1つの起動ファイルを共有するため、作品頁を作り直さない部分デプロイ(機能蒸留・コード変更ありの差分反映)で古い頁に新しい起動ファイルが混ざる。
代わりに `scripts/_stable_runtime_name.py` = `{数字:0,...}` の並びを数字順にした中身の MD5 先頭16桁で `webpack-<それ>.js` に名前を付け直し、out/ の .html の参照を書換え(中身は書き換えない・新名の写し→書換え→旧名削除の順・1個でない/形が違えば何もしない)。immutable キャッシュも Worker もそのまま。
実験で組1・組2とも2ビルドが同じ名前 webpack-2362cfe208911d09.js → 頁1,259 全同一・ブラウザ遷移エラー0。結線 = `_weekly-postbuild.py` の最初・`_deploy-differential.py` と `_deploy-feature.py` の build OK 直後。
見込み: 導入後2回目の週次から PUT ≒ 本文が変わった頁×2(12/3 なら約1.8万)+共通部品を変えた週だけ全量。日次で本番に出しても無料枠(月100万)に収まる計算。
実験用 worktree(C:\Users\chiba shuichi\code\mangal-exp と -out / -data / -run*.ps1 / -patch.py)は不要になったら `git worktree remove` で消す。

**12/9 週次(導入後初回・CODE週)**: 起動ファイル名 webpack-73346cb905dc5afc.js → webpack-451b3137c6b0b2c3.js(HTML 95,380件書換え=想定どおりの初回全量)。R2 PUT **109,948**(12/3 は 190,735)・本文が変わった頁 14,456・ビルド56.5分・空きメモリ底5.9GB。⏳次の週次で PUT が「本文が変わった頁×2」程度に落ちるか確認。

**12/9 午後 週次リハーサル(アップ無し・ユーザ依頼)**: 日次だけの週 = DATA週(差分ルート)。PUT見込み 約640 = 頁277×2 + 索引6 + 事前圧縮4 + 巻の書影vc 63/64 + JSON面11。
★発見・是正(5d3c531fbb): 差分ルートの JSON面比較が manifest(r2-sync=64桁) と20桁の完全一致を見ていて**毎回 shinkan/data/idx 全215本を上げ直し**ていた(実差分11)。manifest への書込も20桁→次のフル同期で上げ直しの元。全長で記録・先頭20桁で比較に統一。
⏳次の CODE週で webpack 名前安定化の効き目(本文が変わった頁×2程度か)は未確認のまま。

**12/12 週次(DATA週・差分ルート)で確認**: 部分ビルドの素の名前 webpack-73346cb905dc5afc.js → 付け直し後 webpack-451b3137c6b0b2c3.js(HTML 2,261件の参照書換え)。★付け直し後の名前は12/9と**同じ**=名前の安定化は効いている(書換えは部分ビルドした頁の参照を揃えただけ・全頁PUTは起きていない。PUT 1,167=頁532×2+JSON面等)。報告で「揺れている」と言ったのは読み違い。⏳CODE週での効き目(本文が変わった頁×2程度か)は引き続き未確認。
