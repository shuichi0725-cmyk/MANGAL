---
name: weekly_distill_improvements_2026_12_07
description: 週次蒸留の改善(12/6-7)=ラッパgit化・記録係・回ごとの記録・現在地・手順1短縮。12/26・12/27 の実測と、削除の上限・黙って欠けるファイル・ホームの表紙選びの遅さの是正つき
metadata:
  type: project
---
2026-12-06〜07 ユーザ「週次蒸留の改善点、問題点を確かめて」→「あなたがよいと思う順番にすすめて」。
済:
- 起動ラッパを git 管理へ = `scripts/weekly/_wkbuild.ps1` `_r2sync.ps1`(パスは $PSScriptRoot)。旧 `.cache/_wkbuild.ps1` 等は EXIT=99 を書いて止まるスタブに。
- 空きメモリの記録係 `scripts/weekly/_memsampler.ps1`(30秒ごと・.exit で自停止)。★WMI起動の PS の中から Start-Job/Start-Process で子を起こすと親が返らない(2回実踏)→記録係は別に WMI 起動。★ps1 は UTF-8 BOM 必須(BOM無し=Shift-JIS 読みで日本語コメントが次行=param を飲んだ)。
- 回ごとの記録 `scripts/_weekly-record.py` → `docs/weekly-runs.jsonl`(git)+ `.cache/weekly-runs/<日付>/`。前後1日より古いログは読まない。12/3分を補記。
- 現在地 `scripts/_weekly-status.py`(読み取り専用・次のコマンド)。preflight/postbuild/finalize は `set -o pipefail; … | tee .cache/<名>.log`。
- 手順1短縮: author-qid-hide 256→50秒・placeholder-queue も C版YAML(全70,287頁で読込一致)/ cover-refresh は36h以内の日次予約収集を使い回し(1,063/2,638巻・57→34分見込み)。
- (前日)ワーカー8本+全作品前処理・書影の見た目判定。
実測(docs/weekly-runs.jsonl が正本): 12/15 CODE週 = 手順1 44分・ビルド55.6分・300秒超過0・空きメモリの底6.7GB / **12/26 CODE週 = 手順1 91分(日次の予約収集が36時間より古く使い回し0 = cover-refresh 66分)・ビルド72.1分(コンパイル13.6分)・300秒超過0・空きメモリの底3.1GB・アップロード190,555(全ページの作りを変えた週)・34分**。
★手順1を短くするには、週次の前日か当日に日次蒸留を回しておく(使い回しが効く)。
★2026-12-26 に見つけて直した穴: ①古いページの削除が上限(3,000件)で止まった回でも「前回何を上げたか」の台帳が上書きされ、案内どおり再実行しても候補0件=旧ページが200で残る → 台帳に残すように直し、`_r2sync.ps1 -PruneMax N` を足した ②画面の作りを変えた週に、一覧やコーナーのHTMLの古い控えが最長1日残る(旧い部品は削除済みなので崩れうる)→ finalize が約2,100ページ分も消す ③検索エンジンへの知らせが9.8万件の週は前面で終わらない → `scripts/weekly/_indexnow-drain.ps1` で切り離して流す。
**12/27 CODE週(2日続き)= 手順1 49分(日次の使い回し1,514巻で cover-refresh 23分・home-covers 10分)・ビルド62.6分(97,918ページ)・空きメモリの底2.8GB・アップロード195,977・削除4,684・32分・疎通17/0**。
★2026-12-27 に見つけて直した穴: ①ビルドの作業場所(.cache/proddata)に `vc/` と `manga-alt-index.json` が入っておらず、特装版の頁の通常版の表紙が 12/26 から 0/1,301・ホームの件数もずれていた → 入れて、`lib/*.ts` が読む名前を全部突き合わせる検査を preflight に足した([[build_input_wiring_three_places]]) ②消えるページの確かめを手で書いていた → `scripts/_prune-check.py`(同期の前に1回・付ける -PruneMax も出る = 止めずに1回で流せる) ③home-covers が使わない全作品を毎回読んでいた(1回2分 → 18秒)。
★転送の表は配信プログラムが6時間ごとに読み直す = 公開直後は同じ古いアドレスが301と404で揺れる(12/27 = 54件中5件・数分後の引き直しで揃い始めた)。6時間で揃うので異常ではない。
★アップの前に out/ を手元で開いて見る時は、手元のサーバの待ち行列を大きくする(既定の5だと部品が落ち、CSS なしの崩れた画面に見える = 本物の不具合と間違える)。
★検索エンジンへの知らせは `.exit` が EXIT=0 でも一部が断られている事がある(12/27 = 54,974件受理・500件は相手の一時的な不調 503)。log の最後の行の「失敗 N」を見て、`python scripts/_indexnow.py --drain --purge` をもう一度 = 残りだけ送る(500件・数秒)。
★ビルドのどこが遅いかは `.next/trace`(0.2MB・区間ごとの時間)を読めば一発で分かる = 推測で直さない。12/27 はこれで [[tailwind-scans-data-compile-time]] が見つかった。
★12/27「やりやすい順番で直して」= 3つとも実装: ①CSS はコードだけ見る(コンパイル 12.8分 → 1.8分・[[tailwind-scans-data-compile-time]]) ②転送の表 = 頁の404を返す直前に、控えが5分より古ければ読み直す(`workers/r2-serve.js` の recheckRedirect。`workers/r2-serve.test.js` で前の版は落ち・新しい版は通る) ③断られた知らせは30秒待って1回だけ自動で送り直し(残れば `--drain` が exit 1)・「サイトが読むファイルの抜け」の検査は `scripts/_site_inputs.py` に1本化して機能蒸留にも。
  ③は作業ブランチに入れて済み。⏳①②は exp/site(`258914b75f`)=「テスト環境に移して」待ち。**②は合流後の週次で `_deploy-worker.py` が要る**(R2 の同期だけでは配信プログラムは変わらない)。
  このPCでは wrangler の手元の実行(workerd)が `spawn UNKNOWN` で動かない = 配信プログラムの確かめは vitest(`cloudflare:email` は vi.mock)+ `wrangler deploy --dry-run` で。
⏳全量PUT問題: 12/3 = PUT 190,735 に対し本文が変わった頁 8,839+新規93(86,468頁は共通JSファイル名の指紋違いだけ)。R2 Class A 1M/月に5週月で肉薄。超過しても $4.50/100万。方針は記録が数週たまってから決める(ファイル名を固定する手は CDN キャッシュ設計に触るので慎重に)。
関連 [[build_routes_need_node_options]] [[cover_visual_judge_survey]] [[detached_job_dies_on_session_teardown]]
