---
name: drop_page_redirect_chain
description: 頁をdropしたら、その頁を「指している」既存リダイレクトを最終行先へ張り替える
metadata:
  type: feedback
---

頁を統合・廃止する時、`public/_redirects` には **その頁を行き先にしている旧slugの行**が既に在ることが多い
(過去のslug是正の産物)。放置すると `旧slug → 廃止slug → (404)` の**死んだ連鎖**になる。
Cloudflare の `_redirects` は連鎖を辿らない。

**Why**: 2026-08-08 ワイルド7で `wild-7-1969` 等5頁を廃止した際、`/wairudo-7-1969 /wild-7-1969 301` が
5本残っていた。旧romaji slugから来たユーザが404に落ちる。

**How to apply**:
1. drop する slug ごとに `_redirects` を**行き先側でも**検索し、該当行を最終行先へ書き換える。
2. 新規行の重複チェックは **行頭一致**(`l.split()[0]`)で行う。単純な部分文字列判定は
   「行き先として出現している」行に誤ヒットして**追記がスキップされる**(実際に4本落とした)。
3. `data/slug-aliases.yml` にも old→new を追記。
4. R2上の実フォルダは残るので、次の週次蒸留で `_r2-sync.py --prune` を付ける([[r2_orphan_pages_prune_missing]])。

関連: [[reflect_protocol_fast]] [[slug_collision_year_rule]] [[wild7_franchise_state]]

## ★2026-10-08 追記: 正本は slug-aliases.yml だけ(public/_redirects は生成物)
- `public/_redirects` と KV の `redirects.json` は **`_gen-redirects.py` が `data/slug-aliases.yml` から毎回作り直す**。
  `_redirects` に手で足した行は、週次の `_kv-redirects-sync.py` の再生成で**黙って消え、KV にも入らない**。
- 実踏: ホロビート改名(horobiito→horobeat・6b4d956ec)は `_redirects` に1行足しただけ → 週次で消えた →
  `slug-aliases.yml` に `horobiito: horobeat` を足して KV 再投入(31,573件)。旧slugが本番未公開だったので実害なし。
- slug を改名したら **`slug-aliases.yml` に old: new を書く**(上の手順3)。`_redirects` を直接いじらない。

## ★2026-10-22 追記: 再生成は反映が自動で回す
- `_reflect-targeted.py` が毎回 `_gen-redirects.py` を呼ぶ(~1秒・冪等)。手でやるのは **slug-aliases.yml の追記と、既存の連鎖の張り替え(上の1)だけ**。
- 契機: 10/20 の drop 6件が alias だけ入って `_redirects` 未再生成のまま → 10/22 週次 preflight が「リダイレクト衛生 形状NG」で停止。

## ★2026-11-07 追記: 後継の無い drop は「張り替え」でなく alias 行の**削除**
- 非掲載 drop(アンソロジー20頁 5978f72cda・アメコミ4頁 f2c60259f0・すてきな結婚 fdd9fa1617、11/1〜2)で、
  その頁を**行き先にしていた古い alias 32件**が残り、次の週次 preflight が「リダイレクト衛生 死に転送32」で停止した。
- 行き先が無い(=掲載外)ので張り替え先も無い → その alias 行を消す(backup + `audit-fix-changelog.jsonl` op=alias_hygiene_sweep)→ `_gen-redirects.py`。
- ★**機械化済み(2026-11-07)**: `_reflect-targeted.py --drop` が、連鎖解決後の最終行先が今回 drop した slug(索引に無い)の alias 行を自動削除する(手順2.9・backup+changelog op=alias_drop_dead)。統合 drop(drop→後継 alias 在り)は後継へ解決するので消えない。★reflect を通さずに頁を消した時だけ手で同じことをする。

## ★2026-12-06 追記: 頁を外したら必ず page-dedup.yml にも登録する
- `_reflect-targeted.py --drop` は manga.v2 からファイルを消すだけ。**源頁(data/manga・source-pages)が残っているので、次のフル promote で頁が復活する**。
- 実害: ワイルド7の年別4頁(8/8 廃止)が12/6に本番へ戻っていた(U12 も 9/21 に同じ型)。検出器 #38 `_audit-subset-pages.py` の RESURRECTED がこの番人。
- 手順 = page-dedup.yml に `drop: <SRC stem> / canonical: <公開slug>` → slug-aliases.yml → reflect `--drop`。

## ★2026-12-11 追記: slug-aliases の追記は reflect --drop より**前**に
- `_reflect-targeted.py --drop` の alias_drop_dead は「最終行先が今回 drop した slug で、その slug 自体の alias が無い」行を**消す**。
  統合 drop なのに `drop→後継` の alias を書く前に reflect を回すと、旧romaji→drop頁 の alias が消える(ODESSEY: odyssey-senkyuhyaku…→odessey-1966-2005 が消えた → 手で odessey-1966-2003 に張替えて復元)。
- 順番 = page-dedup + slug-aliases(drop→後継)を書く → reflect --drop。
