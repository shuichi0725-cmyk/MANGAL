---
name: feedback_ndl_local_dump_first
description: NDLの書誌確認はまず手元の全件データ(.cache/ndl-dump/all.jsonl.gz)を引く。live照会は最後の手段
metadata:
  type: feedback
---
NDL で著者・叢書・巻を確かめる時は、**最初に手元の全件データ `.cache/ndl-dump/all.jsonl.gz`**(2026-11-07版・32.6万件・dc_creator に役割つき)を引く。`_lookup.py --live` の NDL 照会は最後の手段。

**Why:** 2026-12-06 ウルトラセブンの作者確認で live を連打し 429 で止まった。ユーザに「ndlはダウンロードしたデータがないか？」と指摘され、手元データで13冊全部を一発で確認できた(作画者の役割まで出る=楽天より詳しい: あきやま耕輝の例)。
**How to apply:** ISBN 群の照合は1パスで gzip を読み `"isbn": [...]` 行を正規表現で拾う(json.loads は該当行だけ)。手元データに無い時(1981年以前の ISBN なし本・最新刊)だけ楽天 live → NDL live の順。楽天 live は 429 と無関係に使える。[[ndl_dump_uses]] [[ndl_access_rate_method]] [[external-data-access]]
