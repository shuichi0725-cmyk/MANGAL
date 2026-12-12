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
