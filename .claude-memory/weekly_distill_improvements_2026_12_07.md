---
name: weekly_distill_improvements_2026_12_07
description: 週次蒸留の改善(12/6-7)=ラッパgit化・記録係・回ごとの記録・現在地・手順1短縮。⏳次の週次で効き目を測る(空きメモリ・全量PUTの内訳)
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
⏳次の週次で測る: 空きメモリの底(weekly-mem.log)・ビルド所要・300秒超過数(12/3=120件)・cover-refresh 所要。
⏳全量PUT問題: 12/3 = PUT 190,735 に対し本文が変わった頁 8,839+新規93(86,468頁は共通JSファイル名の指紋違いだけ)。R2 Class A 1M/月に5週月で肉薄。超過しても $4.50/100万。方針は記録が数週たまってから決める(ファイル名を固定する手は CDN キャッシュ設計に触るので慎重に)。
関連 [[build_routes_need_node_options]] [[cover_visual_judge_survey]] [[detached_job_dies_on_session_teardown]]
