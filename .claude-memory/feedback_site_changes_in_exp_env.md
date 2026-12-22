---
name: feedback_site_changes_in_exp_env
description: ★サイト改修は実験環境(exp/site→exp-site.mangal-preview.pages.dev)で。「テスト環境に移して」と言われるまで作業ブランチに入れない=週次で出さない
metadata:
  type: feedback
---
2026-12-08 ユーザ裁定「以後、基本実験環境で改修を行う。テスト環境に移して、といわない限り修正中の機能は週次で上げないものとする。」
仕組み: ブランチ `exp/site` / worktree `C:\Users\chiba shuichi\code\mangal-site-exp` / push で `.github/workflows/deploy-preview.yml` が同じ Pages プロジェクトの別アドレス https://exp-site.mangal-preview.pages.dev へ出す(作品データは作業ブランチの最新を取り込む)。
**Why:** 旧=テスト環境に見せるための push が作業ブランチに入り、週次(作業ブランチから本番ビルド)で未確認の修正まで本番に出ていた。
**How to apply:** コード(app/components/lib/public 等の見た目・機能)の改修は worktree で。「テスト環境に移して」= exp/site を作業ブランチへ merge→push。データ修正・scripts は作業ブランチのまま。★日次蒸留も変わらずテスト環境(作業ブランチ)で(同日ユーザ指示)。「テスト環境に出して」(test-deploy=作品頁)と混同しない。関連 [[feedback_production_deploy_gate]] [[preview_deploy_github_actions]]
**2026-12-11 機械の番人を追加(ユーザ「すすめて」)**: PreToolUse フック `.claude/hooks/guard-site-code.py`(`.claude/settings.json`)が作業フォルダの app/components/lib/workers/worker.js/next.config/package*.json/tsconfig/wrangler/public手書き素材への Edit/Write を理由つきで拒否。生成物(public/data・_redirects・public/*.json)と data/scripts/docs は通す。実験フォルダは別パスなので通る。急ぎ = ユーザ確認→`.cache/allow-site-edit-main`(gitignore)を置く→終わったら消す。シェル経由は見ない。lib/ も対象(週次判定が lib/ を CODE 週に数えるため)。


**作業フォルダの準備(12/12実踏)**: exp worktree には node_modules が無い → `MANGAL/node_modules` へのジャンクションを張って使う(gitignore済み)。eslint は入っていないので lint は回せない(typecheck・ビルドで代替)。

**★2026-12-22 node_modules は実験側専用に変更(上の「ジャンクションで使う」は廃止)**: ジャンクションのまま npm install すると作業フォルダ(日次・週次で使用中)の依存まで変わるため、リンクを外して実体を置いた。exp/site は next 15.5.31 / fast-xml-parser 4.5.7(70bdd0fb78)。「テスト環境に移して」で合流したら**作業フォルダ側の node_modules も差し替えが要る**(合流だけでは旧 next のまま週次ビルドになる)。
★このPCでは素の `npm install` / `npm ci` が better-sqlite3 の組み立てで落ちる(Visual Studio 無し)。`--ignore-scripts` を付け、別フォルダで組み立ててから差し替える。better_sqlite3.node・wrangler dev(workerd)は 12/22 時点で起動できない(前者は Windows のアプリ制御が遮断・後者は spawn UNKNOWN=原因未確認)。
★ビルドと tsc を同時に流すと .next/types の作り直しで tsc が偽の失敗になる=tsc は単独で。
