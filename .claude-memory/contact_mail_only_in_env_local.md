---
name: contact-mail-only-in-env-local
description: お問い合わせの転送先メールは .env.local の CONTACT_FORWARD_TO だけに置く(公開リポジトリの設定・記憶・文書に書かない)。配信プログラムは必ず scripts/_deploy-worker.py で出す
metadata:
  type: project
---

2026-12-26、公開リポジトリの `wrangler-r2.jsonc` と記憶1本にメールアドレスが書いてあったのを消した(ユーザー「5良い」)。過去の commit の履歴には残っている(履歴の書き換えはしていない)。

**Why:** リポジトリは公開。設定に書くと誰でも読める。
**How to apply:** `workers/` か `wrangler-r2.jsonc` を変えたら `python scripts/_deploy-worker.py`(.env.local から差し込んで出す)。素の `wrangler deploy` で出すと転送先が付かず、お問い合わせのメールが届かなくなる。出した後は出力の `env.MAILER` の行と、お問い合わせの送信(smoke の contact)で確かめる。PC を移す時は `.env.local` にこの値を忘れず写す。
