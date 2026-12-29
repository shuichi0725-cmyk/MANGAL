---
name: feedback_site_changes_in_exp_env
description: ★サイト改修は実験環境(exp/site→exp-site.mangal-preview.pages.dev)で。合図は「テスト環境に移して」の言葉だけ(別の用件への「go」で移さない=12/28 に破った)。言われるまで作業ブランチに入れない=週次で出さない
metadata:
  type: feedback
---
2026-12-08 ユーザ裁定「以後、基本実験環境で改修を行う。テスト環境に移して、といわない限り修正中の機能は週次で上げないものとする。」
仕組み: ブランチ `exp/site` / worktree `C:\Users\chiba shuichi\code\mangal-site-exp` / push で `.github/workflows/deploy-preview.yml` が同じ Pages プロジェクトの別アドレス https://exp-site.mangal-preview.pages.dev へ出す(作品データは作業ブランチの最新を取り込む)。
**Why:** 旧=テスト環境に見せるための push が作業ブランチに入り、週次(作業ブランチから本番ビルド)で未確認の修正まで本番に出ていた。
**How to apply:** コード(app/components/lib/public 等の見た目・機能)の改修は worktree で。「テスト環境に移して」= exp/site を作業ブランチへ merge→push。データ修正・scripts は作業ブランチのまま。★日次蒸留も変わらずテスト環境(作業ブランチ)で(同日ユーザ指示)。「テスト環境に出して」(test-deploy=作品頁)と混同しない。関連 [[feedback_production_deploy_gate]] [[preview_deploy_github_actions]]
★★**2026-12-29 破った事と、ユーザの指示**: 12/28 15:57 に、実験環境の変更4つ(全巻そろう版から開く / 「読みたい話から」日替わり / ビルド短縮 / 転送の表の読み直し)をテスト環境へ送った。もらっていたのは、ページの作り直しなど3つの問いへの「go」だけ。移す話は1つ目の説明に1行混ぜただけで、転送の表の分は書いてもいなかった。前の晩に自分から「よければ『テスト環境に移して』と言ってください」とお願いしていた物だった。
ユーザ「戻さなくて良い。ただ今後このような事は止めてほしい。勿論日次蒸留でテスト環境にでるのは仕様通り問題ない。ただ週次蒸留で全出もしくはそれに近い数の更新になる物を勝手にテスト環境に出されると実験とテストと分けている意味がない。」
- 合図は「テスト環境に移して」(コピーして)の言葉だけ。「go」「よい」「まとめて」「全部」は合図ではない。1回の合図で送るのは1回。
- 移してほしい時は、それだけを別の問いで聞く。移す物を全部並べ、**次の週次で全ページの更新になるか**を添える。別の用件の説明に混ぜない。移したら報告の最初に書く。
- データや道具の直しでも、全ページかそれに近い数の更新になる物は、件数を書いて先に聞く。日次蒸留は今までどおり。
- 機械でも止める = git の pre-push `scripts/_guard-exp-to-test.py`(コードの入った push は、前に送った後の合図が会話の記録に無ければ止まる。12/28 の送信で試して止まる事を確認。データだけの push は素通り)。clone し直したら `--install`。

**2026-12-11 機械の番人を追加(ユーザ「すすめて」)**: PreToolUse フック `.claude/hooks/guard-site-code.py`(`.claude/settings.json`)が作業フォルダの app/components/lib/workers/worker.js/next.config/package*.json/tsconfig/wrangler/public手書き素材への Edit/Write を理由つきで拒否。生成物(public/data・_redirects・public/*.json)と data/scripts/docs は通す。実験フォルダは別パスなので通る。急ぎ = ユーザ確認→`.cache/allow-site-edit-main`(gitignore)を置く→終わったら消す。シェル経由は見ない。lib/ も対象(週次判定が lib/ を CODE 週に数えるため)。


**作業フォルダの準備(12/12実踏)**: exp worktree には node_modules が無い → `MANGAL/node_modules` へのジャンクションを張って使う(gitignore済み)。eslint は入っていないので lint は回せない(typecheck・ビルドで代替)。

**★2026-12-22 node_modules は実験側専用に変更(上の「ジャンクションで使う」は廃止)**: ジャンクションのまま npm install すると作業フォルダ(日次・週次で使用中)の依存まで変わるため、リンクを外して実体を置いた。exp/site は next 15.5.31 / fast-xml-parser 4.5.7(70bdd0fb78)。「テスト環境に移して」で合流したら**作業フォルダ側の node_modules も差し替えが要る**(合流だけでは旧 next のまま週次ビルドになる)。
★このPCでは素の `npm install` / `npm ci` が better-sqlite3 の組み立てで落ちる(Visual Studio 無し)。`--ignore-scripts` を付け、別フォルダで組み立ててから差し替える。better_sqlite3.node・wrangler dev(workerd)は 12/22 時点で起動できない(前者は Windows のアプリ制御が遮断・後者は spawn UNKNOWN=原因未確認)。
★ビルドと tsc を同時に流すと .next/types の作り直しで tsc が偽の失敗になる=tsc は単独で。
