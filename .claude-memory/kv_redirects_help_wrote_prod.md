---
name: kv-redirects-help-wrote-prod
description: 使い方を見るつもりの --help で本番KVへ転送表を書いた事故(2026-12-23)。引数を見ない道具は先に中身を読む
metadata:
  type: feedback
---

2026-12-23 18時台、`_kv-redirects-sync.py --help` を打つと引数を無視して本番KV(REDIRECTS)へ 31,271件を書いた(週次の外での実行は禁止の道具)。
影響: 新規/変更3件の飛び先は本番で200。12/15週次の表 31,582件にあった旧URL 313件(その後非掲載にした頁宛など)の転送が消えた。前の表= `.cache/redirects-prev-20261217.json`(コミット 0a6b88b329 の `public/_redirects` から復元)。戻すかはユーザに確認中(戻さなくても次の週次で同じ状態になる)。
**Why:** 本番に書く道具でも `--help` を知らない物があり、確認のつもりの1打が本番操作になる。
**How to apply:** 知らない script は `--help` でなく先頭を読む(sed -n)。特に sync / promote / deploy / put 系。この道具は引数付きなら止まるよう直した。[[promote-empty-only-wipe-accident]] と同じ型。
