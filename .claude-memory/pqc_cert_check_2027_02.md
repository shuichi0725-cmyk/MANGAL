---
name: pqc_cert_check_2027_02
description: ⏳2027年2月ごろ本番の証明書の発行元がECDSA P-256のCAから切り替わったか確認(Chrome/Edgeが2027-03-15にP-256 CAを不信任)
metadata:
  node_type: memory
  type: project
  originSessionId: 0006b76e-a6fd-4bdc-90cb-d06045eed2ab
  modified: 2026-12-09T02:35:02.883Z
---

⏳ **2027年2月ごろに1回確認する**(2026-12-09 ユーザ「記憶しといて」)。

- 背景: 窓の杜 2026-12-08 https://forest.watch.impress.co.jp/docs/news/2162825.html 。NSA勧告(12/2)を受け、**Chrome/Edge は 2027-03-15 から CA鍵が ECDSA P-256 の証明書チェーンを信頼しない**(全面警告頁)。Windows は P-256 ルートを 2027-02-23 に取り消し。Firefox は時期未定。
- mangal-db.com の証明書 = Cloudflare 自動発行(約90日更新)。2026-09時点の発行元 = Google Trust Services **WE1**(P-256 系と思われる=対象の可能性)/ WR1 / SSL.com「Cloudflare TLS Issuing ECC CA 4」。差し替えはCloudflare側の仕事で、こちらの操作は無い見込み。
- 量子耐性の鍵交換 X25519MLKEM768 は Cloudflare で既に有効(12/9 確認)。

**How to apply:** 2027年2月ごろの会話で思い出したら、`curl -s "https://crt.sh/?q=mangal-db.com&output=json"` で最新証明書の issuer を見て、P-256 の中間CA(WE1 等)のままなら Cloudflare の告知/設定(SSL/TLS → Edge Certificates の CA 選択)を確認してユーザに報告。★このPCは Norton が TLS を中継するので openssl s_client では本物のチェーンが見えない=crt.sh で見る。preview(mangal-preview.pages.dev)も同様。
