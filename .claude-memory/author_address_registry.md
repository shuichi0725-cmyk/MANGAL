---
name: author-address-registry
description: ★作者の頁のアドレスは台帳 data/seeds/author-keys.json で固定(2026-12-27)。よみを直しても・同じよみの人が増えても動かない。台帳の行は消さない
metadata:
  type: project
---

サイト(`lib/authors.ts`)は作者の頁のアドレスを頁の `authors[].romaji` から毎回計算し、同じなら五十音順で -2,-3 を付ける。だから**よみを直すと公開済みのアドレスが動く**(12/27 に473人・うち71人は同じアドレスに別の人が来る所だった)。

- 台帳 = `data/seeds/author-keys.json`(名前 → アドレス・27,382人)。promote が頁を書き出す直前に romaji へ台帳の値を入れる(本流と予約頁の両方)。サイトのコードは変えていない。
- 道具 = `scripts/_author_keys.py`(引数なし=見るだけ / `--add [--out 一覧]`=新しい人を足し、作り直す頁の一覧を書く)。週次 step1 の `author-keys` が毎週やる。
- ★同じ人の書かれ方の違い(「新井 英樹」と「新井英樹」・ALICE SOFT とアリスソフト・「高瀬船（ツギクル）」・「矢立肇・富野由悠季」)は promote が書き出す直前に `tidy_authors`(scripts/_kana_rules.py)でそろえる。空白は自動・ほかは表 `data/seeds/author-name-variants.tsv` に1行足す。12/27 に新しい頁ができる所で357人が2つに割れかけた(本番に出る前に直した)。
- ★12/27 夜(ユーザ Go「まず2と3終わらせて。」)= 前から2つに割れていた19組を1つに・公開前の38組もそろえた。1組ずつ国会図書館の**作者見出し**で確かめると「明。/明」「さんかく。/さんかく」は別の人だった。
  ⏳残り = 旧字と新字の36組(竹宮恵子/竹宮惠子 ほか)と会社の略6組 = 裏付けは `docs/production-diagnostics/bulk-check-2026-12-27/same-author-candidates.tsv`。日次・週次の後にまとめる([[next-work-2026-12-27]])。
- ★サイトの検索は「・」「ー」空白と大文字小文字はそろえるが、**☆★。* と旧字/新字・ヶ/ケ はそろえない** → 名前をまとめる時は前の書き方を別名の索引へ(`other_spellings`・`_build-list-index.py` が自動で入れる)。
- 週次 step1 の `author-keys` が「★書かれ方だけ違う人」を出す(新しい人と、よみが無くて頁の無い人)。
- 規則: 台帳に在る人=その値のまま / 無い人=よみから / 同じ物が在れば次の番号 / 足すだけ。
- 名前の字を直した同じ人は、台帳の**名前の方だけ**書き換える(アドレスは引き継ぐ)。別表記の2頁を1人にした時は `data/seeds/url-moves.json` に /author/ の転送を入れる(本番に旧が無くなった時だけ転送表に出る)。

**Why:** [[feedback_no_slug_rename]] と同じで、公開したアドレスを動かさない。
**How to apply:** 作者のよみ・名前を直した後は `python scripts/_author_keys.py` で「頁の値が台帳と違う 0・重なり 0」を見る。関連 [[kana_rules_wa_o]] [[bulk-check-consult-2026-12-26]]
