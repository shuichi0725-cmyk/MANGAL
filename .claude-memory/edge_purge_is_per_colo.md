---
name: edge_purge_is_per_colo
description: 【型】週次のedge purge(Worker /api/purge=cache.delete)は要求を受けた拠点だけ=日本の拠点に旧HTMLが最大24h残る(2026-10-04 ホームだけ旧)
metadata:
  type: project
---

2026-10-04 週次後、ユーザ(日本・ブラウザキャッシュ消去済)のホームだけ旧(69,463作品・羅針盤なし)、/browse は新。
こちらの curl(別拠点)では / も /?v= も新(69,514・/compass あり・Age 9065)。

- 原因(公算大): `workers/r2-serve.js` は `caches.default` に HTML を s-maxage=86400 で焼く。Cache API は**拠点(colo)ごと**で、
  `/api/purge` の `cache.delete` は**その要求を受けた拠点だけ**消す。finalize の purge は手元近くの拠点しか効かない
  → 日本の拠点に週次前のHTMLが最大24時間残る。ブラウザ側の max-age は60秒なので端末キャッシュは無関係。
- 切り分け: `?v=任意` を付けると別キャッシュキー=最新が出れば拠点キャッシュ。
- 全拠点を消すには Cloudflare の purge API(ゾーン単位)= ダッシュボード「キャッシュ → 設定 → すべてパージ」か、
  Zone.Cache Purge 権限の API トークン。手元の鍵は CF_ANALYTICS_API_TOKEN(解析読み取り)と wrangler OAuth のみ=未保有。
- ★**2026-12-26 裁定: 鍵(API トークン)は作らない=ユーザが自分で「すべてパージ」を押す**。週次の報告の最後に、押す場所を一言添える(skill weekly-distill 手順7に入れた)。
  公式の説明で確かめた: 「すべてパージ(Purge Everything)」は Cache API(`caches.default`)で置いた控えも全部の場所で消す。`cache.delete` は届いた場所だけ。
  URL 指定の purge が Cache API の控えに効くとは書かれていない(= 鍵を作っても URL 指定では確実でない)。https://developers.cloudflare.com/workers/reference/how-the-cache-works/
  ★端末のキャッシュを消しても直らない(配信側の控え)。押すのは finalize の後。
- ★2026-12-26 再確認: 週次(06:34)の7時間後に、国外の組み立て機(GitHub Actions)が本番の索引を取ったら前の回の物だった(70,130作のはずが 70,658作)。JSON も同じ=最長24時間。実験環境の組み立ては `?v=$GITHUB_RUN_ID` を付けて取る形に直した。
関連 [[deploy_cache_swr_hid_the_fix]] [[rsc_txt_browser_cache_stale_navigation]] [[index_json_browser_cache_stale]]
