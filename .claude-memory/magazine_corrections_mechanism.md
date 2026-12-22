---
name: magazine_corrections_mechanism
description: 掲載誌の上書き seed = magazine-corrections.yml(約1.83万件)と根拠台帳 magazine-evidence。12/13 に作者記事・雑誌の記事を強い根拠に追加し約1万頁を埋め・是正。道具=scripts/magazine-verify/ledger_apply3.py
metadata: 
  node_type: memory
  type: project
  originSessionId: 164c5cf9-b3fb-40f8-a19c-7cc4f6403843
  modified: 2026-11-14T03:57:50.114Z
---

2026-08-07 新設。夢幻の如く(スーパージャンプ連載)が `weekly-young-jump` になっていた件から。

## 機構
- **`data/seeds/magazine-corrections.yml`**(slug→{magazine, source, evidence, added_at})。
  promote が `_MAG_CORR` で読み、種3/brand推定より**最優先**で上書き。
- ★値は **`data/magazines.yml` のキー**であること。未登録キーは**警告を出して無視**する安全弁つき
  (誤キーが本番に漏れない)。スーパージャンプは雑誌マスターに無かったので `super-jump` を新規登録した。
- なぜ要るか= magazine は種3(series-supplement-v2.yml)のAI fill由来で根拠がない。
  種3は純粋追加only・既存key変更禁止(月次蒸留のabort条件)なので、種3を汚さずここで上書きする。
  **status が同じ理由で不信任され `status-corrections.yml` が作られたのと同型**。

## スーパージャンプ調査の結果(調査のみ・是正は未着手)
worklist = **`docs/production-diagnostics/magazine-super-jump.tsv`**
ja.wikipedia「スーパージャンプ」掲載作品一覧 **144作** × 本番の magazine:

| 判定 | 件数 |
|---|---|
| super-jump 済 | 1(夢幻の如く=是正済) |
| **magazine が空** | **90**(題+著者が完全一致) + 16(著者から引き当て) |
| **別の雑誌が入っている** | **20**(要per-case) |
| 本番に頁が見当たらない | 16 |

★**空欄のほうが圧倒的に多い**(106件)。「誤った雑誌」より「そもそも埋まっていない」が主症状。

## ★20件を一括上書きしてはいけない理由(実地で確認)
- **移籍**(両方とも事実): ふんどし刑事ケンちゃん・赤龍王・マーダーライセンス牙 = 週刊少年ジャンプ→スーパージャンプ。
  magazine は1つしか持てないのでどちらを出すかは判断マター。
- **頁の粒度違い**: 「コブラ〜聖なる騎士伝説」は本番 `cobra`(COBRA本編・WSJ)に含まれる。
  「世紀末リーダー伝たけし!完結編」も本編頁に吸われている。
- **同名別作の疑い**: `zero`(ビッグコミック)・`jin`(ヤングジャンプ)が本当に同じ作品か未確認。
- 明らかに直すべき分= GOLDEN BOY/世紀末博狼伝サガ/緋が走る/銀のアンカー/ふぐマン/トクボウ朝倉草平 等。

## 横展開の余地
雑誌記事の「掲載作品一覧」×本番magazine の突合は**どの雑誌でも同じ手順で回せる**。
手順= Wikipedia掲載作品一覧をWebFetch → `.cache/prod-title-mag.tsv`(全頁のslug/題/magazine/著者を1パス)と
題+著者で突合 → 空欄/別誌/未特定に3分類。題の表記差は**著者軸で引き直す**と拾える(JIN・バーテンダー等が
題の完全一致では落ちた)。

関連: [[data_assets_inventory]] [[feedback_accuracy_is_the_goal]]

## 2026-11-04 一括是正(忘却バッテリー=少年ジャンプ+ のユーザ報告「類似も探して修正して」)
- 原因: 雑誌マスタに少年ジャンプ+/ジャンプSQ/月刊少年ジャンプ等が**無く**、種3のAI埋めが集英社の少年漫画をまとめて `weekly-shonen-jump` にしていた(WSJ表示1,113頁のうち434頁が他誌)。他社でも ヤンジャン↔サンデー・マガジン↔チャンピオン の取り違えあり。
- 方法(機械→割れた分だけ人): ja.wikipedia 13記事(WSJ/マガジン/サンデー/チャンピオンの連載作品一覧+ジャンプ+/SQ/月ジャン/Vジャンプ/最強/フレッシュ/YJ/UJ/増刊)の wikitext を取り、
  「記事の1行(表なら1行分)に 題 と 著者名 が並ぶ」で所属判定。 自動 = 載る一覧が1誌だけ+開始年が合う(頁年が 一覧年-1〜+3)+出版社一致+移籍注記なし。
  残りは表の注記(「←『MJ』…より継続」=初出は月刊少年ジャンプ 等)を読んで1件ずつ。
- ★誤判定の型(次にやる時の注意): ①記事の**本文(沿革の文)**に題と著者が並ぶ行も当たる(ダンダダン等=正解だったが根拠としては弱い) ②スピンオフ/続編の行に**原作として**名前が出る(怪獣8号が最強ジャンプのRELAX行に当たり「複数誌」で漏れた) ③**賞の表**(|銅||3||題||)に他社作品が当たる ④箇条書きの**説明文中の別作品**(キャプテン行の「『キャプテン2』として復活」) ⑤同題の別作品(鳥山明○作劇場1983 vs Vジャンプ1992=年で弾く)。
- 結果: 雑誌マスタに7誌追加(shonen-jump-plus / jump-sq / monthly-shonen-jump / saikyo-jump(児童) / v-jump / fresh-jump / tonari-no-young-jump)。 magazine-corrections.yml に **736頁**(うち空欄→ジャンプ+ 255)。commit 456e5abd7e / f2f99e273a / 7d42a2cd00。記録 = data/seeds/magazine-fix-changelog.jsonl、退避 = .cache/magazine-fix-bak-*。
- 未解決 = `docs/production-diagnostics/magazine-unresolved-2026-11-04.tsv`(1,414頁): 要判断40(並行連載・移籍・同名・増刊)と、**どの一覧にも当たらない**頁(YJ374/マガジン311/チャンピオン267/サンデー235/WSJ185 = 正しいかもしれないし誤りかもしれない=未確認)。 空欄で一覧に載る頁(約1,170)はジャンプ+以外は埋めていない。
- 手元の道具は scratchpad(消える)だったので、やり直す時は上の方法を再実装する(記事は API action=parse&prop=wikitext・_wiki_host のロック・UA 必須)。

## ★連載誌の外部源(2026-11-04 実測)= MADB には在る・NDL には無い
- **NDL = 使えない**: MADB に入っている NDL 由来の巻 29,398 冊で「初出」記載 **0**。 live 5冊も国会図書館の記録は `type : book` だけ。 NDLサーチに混ざる**地域図書館の記録**にたまに「『週刊少年サンデー』…掲載作品」が有る(結界師)が、ばらばらで一括には使えない。
- **MADB ① 単行本の初出欄**(cm101 `schema:description`「初出：「週刊少年ジャンプ」2010年43～52号」): 約1.1万冊・**2000〜2019年刊**が中心(MADB自身の入力分。2020年以降=NDL由来で初出なし)。手元の `.cache/madb/metadata101.json` に既に在る。
  罠: 1巻の初出が**読切/前身の誌**(罪花罰=月ジャン・赤マル→本連載はSQ)/ MADB の誤記(BLUE DRAGON ST=「週刊少年ジャンプ」と書くが月ジャン。「2007015」の号表記で週刊/月刊の取り違えが分かる)/「週刊少年シャンプ」の誤字。
- **MADB ② 雑誌の目次**(★本命): **cm106 マンガ雑誌掲載履歴**(作品×連載=30,023) ← **metadata108 目次**(`ma:relatedCollectionOfManga`=cm106 / `ma:relatedCollectionOfMagazine`=cm102の号, genre「マンガ作品」27.9万件) → **cm102 雑誌各号**(`schema:isPartOf`=cm105誌)。 GitHub release `mediaarts-db/dataset` の metadata102/106/108 を `.cache/madb-extra/m10x/` に取得済み(1.2.21)。
  被覆= **約40誌だけ**(ジャンプ/マガジン/サンデー/チャンピオン/花とゆめ/なかよし/りぼん/ちゃお/ビッグコミック/漫画アクション/ガロ/COM/バンチ/SQ/グランドジャンプ等)、昭和〜2010年代。 **YJ・マーガレット・モーニング・スピリッツ・ジャンプ+・最強・月ジャン等は目次が無い**。
  罠: 目次の無い誌の作品は**本誌への出張掲載(1〜9回)だけが見える**(うちはサスケの写輪眼伝=最強ジャンプなのにWSJ9回) → 「その誌に5回以上かつ全掲載の半分以上」でも誤る。 目次の無い誌が本命の可能性を必ず見る。
- 結果(本番69,807頁・連載誌が空55,341): MADB で言える頁 **4,073**(約6%)。 今日の736頁の検算=107頁で103一致・4食い違いは全部MADB側の限界(上の罠)。 未解決表1,414 → 142頁(一致44/直せる18/マスタに無い誌80)。 その他 → 空欄を埋められる936/食い違い158(マーガレット→別マ49・花とゆめ→LaLa27 等=AI埋めの同型誤り)/マスタに無い誌853(バンチ・ライバル・ちゅちゅ・コロコロ・シリウス…)。
  表 = `docs/production-diagnostics/magazine-madb-2026-11-04.tsv`(本番未変更)。

## 2026-11-04 検証(ユーザ「調べて」)= MADB候補2,030頁 × Wikipedia作品記事 × 楽天説明
- 結果: MADB と Wikipedia の一致 **95.7%(535/559)**。 今の値とMADBが食い違いWikiで確かめた135頁 = **MADBが正128・今の値が正0**・どちらでもない7(=今の値=種3のAI埋めはほぼ信用できない)。
  段階: A根拠2つ一致 マスタ有332(埋268/直64)・マスタ無210 / B MADBのみ強 685・638 / C弱 106・10 / D人が裁定 32 / E今の値で正14。 マスタに無い誌 **159誌・869頁**(10頁以上は25誌・625頁: バンチ68 ちゅちゅ50 ライバル48 コロコロ42 シリウス39 プリンセスGOLD38 ゲッサン30…)。
  表 = `docs/production-diagnostics/magazine-verify-2026-11-04.tsv`(本番未変更・適用はGo待ち)。
- ★罠(次にやる時): ①**Infobox は作画者で合う欄だけ**(原作者だけ合う欄=別の漫画版: 伝説の勇者の伝説) ②題の部分一致は**区切りで挟まれる時だけ**(ホクサイと飯⊂ホクサイと飯さえあれば=別作) ③`[[スーパージャンプ#増刊号|ガールズジャンプ]]`=表示名が誌 ④MADB目次の誌は**その号が実際に属する誌**(週刊少年マガジンの本誌の号を確認。 増刊を親誌に数えてはいない)。 Wikiと割れるのは**移籍**(マガジンSPECIAL→本誌の我妻さん等)= 初出誌かどうかで決める ⑤MADB初出欄の「初出一覧あり」「[記載なし]」を誌名と誤読しない。
- ★Wikipedia API は本文50件まとめ取りで**17回目に429**、 存在確認だけでも10回で再429(冷却60分×2)。 → **記事の有無は全題名ダンプ** `dumps.wikimedia.org/jawiki/latest/jawiki-latest-all-titles-in-ns0.gz`(16MB・`.cache/jawiki-dump/`、 空白→_ ・先頭英字は大文字)で手元判定し、 本文は在る分だけ10件ずつ3秒間隔。 MyAnimeList は robots.txt で Claude 名指し拒否=使わない(Jikan も不可)。

## 2026-11-04 適用(ユーザ「2たして。3たてて」)
- 段階 A・B・D の 1,646頁を magazine-corrections.yml へ(source = madb+wiki-verified / madb / manual)+ 雑誌マスタ25誌。 空欄 55,341→54,100。 道具 `scripts/magazine-verify/madb_apply.py`(表 TSV から組む)。
- ★適用直前に見つけた誤り: 誌名の**部分一致**で「同じ誌」とみなしていた(別冊コロコロ⊃コロコロ・Cookie BOX⊃Cookie)= A に3頁混入 → `same()` を完全一致に直し、 `madb_apply_fix3.py` で後始末。 表記ゆれは canon/ALIAS で吸収し、 部分一致に頼らない。
- 残りは [[inflight_state_2026_09_01]] の同日節。

## 2026-11-04 第2弾(ユーザ「残り約130誌を足して60頁と194頁を直して」)
- 242頁(誤り57・空欄185)+ 雑誌マスタ110誌(計209)。 誌の設定 = `scripts/magazine-verify/new_mags_2.py`。 読者層 = ja.wikipedia の誌の分類(API prop=categories・在る題はダンプで先に判定)/ 無い時は頁の多数 / 子ども向けは児童。
- ★MADBの誤字が誌名に出る: マーガーレット(=マーガレット)・週刊ヤングシャンプ・赤マルシャンプ・週刊少年シャンプ。 寄せる(MAP)。 号の名(りぼんスペシャルキュート/レモン)も親の誌へ寄せる。
- ★誌でないもの(EXCLUDE): 単行本の題(神秘家水木しげる伝・新MS戦記)/ 増刊の一号(スレイヤーズ・レジェンド)/ 貸本選集(魔像別冊書下し選集2)/ 初出欄が「」/ 判別できない「別冊コミック」/ 複数増刊の短編集。
- 雑誌の一覧頁は lib/hubs.ts の HUB_MIN.magazine=3 = 1〜2作の誌はマスタに足しても一覧頁は出来ない(作品頁の連載誌の表示だけ)。 → 小さい誌も気にせず足してよい。
- ★**雑誌マスタの publisher は空でも `''` と書く**(2026-11-04 実踏): `publisher:`(値なし)= YAML の null → `lib/schema.ts` MagazineSchema の `z.string()` で落ち、 **テスト環境の next build が失敗**(本番の週次でも同じく落ちる)。 マスタを足したら push 前に `MANGAL_DATA_DIR=.preview-data FULL=1 npx tsx scripts/magazine-verify/check-masters.ts` と本番(`npx tsx …check-masters.ts`)を通す。

## 2026-11-07 根拠台帳(ユーザ「漫画名・作者・原作・作画・根拠複数・最終確認日で、未調査と見つからずを分けたい」)
- 正本 = `data/seeds/magazine-evidence/`(README あり)。 道具 = `scripts/_magazine-ledger.py`(sweep-madb / sweep-rakuten / import-legacy / build)。
  表(写し) = `docs/production-diagnostics/magazine-ledger.tsv`(全69,903頁・18MB)+ `-summary.tsv`(誌×状態)。 build 約20秒・本番不変。
- ソース: MADB初出(巻ISBN結合)・MADB目次(題+著者+年)・楽天説明(弱)・Wiki一覧(11/4の当たりのみ=外れは未調査扱い)・Wiki記事・人の裁定。 **NDL は連載誌を持たない**のでソースにしない(著者の役割には使える)。
- 状態(11/7): 空欄でMADB/楽天に無くWiki未調査 52,848 / 値ありで根拠なし(AI埋め)Wiki未調査 10,041 / 一致2+ 2,537 / 一致1 2,461 / 空欄・根拠あり 925 / 食い違い 246 / 楽天だけ別誌 46。 → 次の手は Wikipedia(作品記事)。
- ★**11/4 の照合関数 `wiki_mag_lib.canon` の不具合**: 週刊/月刊・「+」・「プラス」を落とすので 月刊少年チャンピオン→週刊少年チャンピオン、 少年ジャンプ+/月刊少年ジャンプ→週刊少年ジャンプ、 花とゆめプラス→花とゆめ に黙って寄っていた(ident がマスタ先頭を返す)。 ident は完全一致優先+2誌以上は「?」に直した。 新しい照合は `_magazine-ledger.py resolve`(落とさない・明示の別名だけ・11/4 CONFIG は損失のない名にだけ使う)。
- ★これで誤って上書きした **6頁 = Go待ち**: drop / gokuman / hakaijuu / katteni-takahashi-hiroshi / worst-gaiden(正=月刊少年チャンピオン・マスタに無い)、 asa-ga-mata-kuru-kara(初出=花とゆめプラス→別冊花とゆめ)。 kaze-ga-gotoku は目次70回=週刊で正しい。

## 2026-11-07 調査(ユーザ「調査進めて」)= Wikipedia 作品記事を全頁に
- ★**Wikipedia API は 10件ずつ3秒でも約15回目で 429**(今回も再現)= 大量照合は **本文ダンプ**(jawiki-latest-pages-articles-multistream.xml.bz2 4.9GB・置き場は C: の .cache/jawiki-dump・約5MB/s で18分)。 `_magazine-ledger.py sweep-wiki-dump` が1回流し読み(約30分)で漫画Infobox記事 11,467本+転送を `.cache/jawiki-dump/` に抜き出し、全頁を判定。 他の柱(要素収集・外部エンリッチ)も手元で使える資産。
- 手元の既存本文も使った: 素材ハーベスト(QIDリンク 3,478)・Wiki蒸留(.cache/wiki-sweep 10,861)。 判定の精度 = MADB と両方ある頁で 手元分94%・ダンプ分88% 一致(割れの大半は移籍・別名不足)。
- 結果(全69,903頁): Wikiまで調べて根拠なし 空欄47,751 / 値あり7,935、 空欄だが根拠あり 3,101(マスタに在る誌=埋められる)、 マスタに無い誌の根拠 2,998頁、 **食い違い 1,533(ほぼ全部 AI埋めの誤り: ちゃお↔コロコロ・ビッグコミック↔スピリッツ・月刊少年エース↔コンプエース等)**。
- ★**雑誌マスタに主要誌が無い**: イブニング74頁・月刊少年チャンピオン51・きららMAX49・Kiss45・裏サンデー43・ヤングチャンピオン41・ヤングキング40・デザート36 … 計1,110誌 = `docs/production-diagnostics/magazine-ledger-missing-mags.tsv`。 マスタ追加・埋める・直すは**Go待ち**(本番の連載誌が変わる)。

## 2026-11-07 適用(ユーザ「順番はまかせる」= 4項目すべてGo)
- ① 雑誌マスタ **+293誌(209→502)** = `scripts/magazine-verify/mag_master_3.py`(plan→apply)。 誌の ja.wikipedia 記事(本文ダンプ+索引で1記事ずつ)で 雑誌か/出版社/読者層 を確認、 キー=Wikidata英語名(QLever)→英文誌名→ヘボン、 人が直す表 KEY/ALIAS_OVERRIDE/ALIAS_HOLD/DEMO_OVERRIDE を道具内に。 別名82 = `data/seeds/magazine-evidence/aliases.yml`(resolve が読む)。 計画表 `docs/production-diagnostics/magazine-master-plan-2026-11-07.tsv`(HOLD 905誌=記事なし564・雑誌でない122・増刊が親誌へ転送53・Web版/姉妹誌51 等)。
  ★罠: 誌の Infobox は「**基礎情報 雑誌**」(Infobox 雑誌 ではない)。 Web誌は Infobox Website の「運営者」。 **転送先が親誌の記事 = 改名とは限らない**(水曜日のシリウス・ヤンマガWeb・たのしい三年生→一年生 等は別の誌)= 転送で別名にするのは人が1件ずつ。 電子書籍ストア(シーモア・ピッコマ・めちゃコミ)は誌として足さない。 `.preview-data/magazines.yml` も同じにする(本番と同一ファイル)。 本番 `FULL=1 check-masters` は SRC(data/manga)を読むので全頁skipが正常=無視。
- ②〜④ `scripts/magazine-verify/ledger_apply.py`(plan→apply)= **埋め3,952・直し1,194・11/4照合誤り6 = 5,152頁**を magazine-corrections.yml(7,817件に)へ → `_reflect-targeted --only-file` で反映・push(22c91967cc)。 本番索引で5,152/5,152 一致を確認。 条件 = 強い根拠が1誌にそろう+誌と頁の出版社が合う(KADOKAWA系など同系列は同じ扱い)+今の誌が副次の記載に無い+楽天が別誌でない+Wiki一覧だけでない。 **HOLD 1,580**(Wiki一覧だけ434・割れる403・出版社不一致375・既に上書き282・今の誌も記載70・楽天別誌16)は計画表 `magazine-ledger-apply-2026-11-07.tsv` に理由つき。
- ★副作用: 再生成した頁のうち **109頁の公開slugが変わった**(6/11 承認のslug適用で alias 表に旧→新が既に在った105 + slug-overrides の魔法科4)= 古いslugのまま頁が残っていたのが揃っただけ。 魔法科4頁は alias が無い/誤り(2017-2→無印→steeplechase に飛ぶ)だったので slug-aliases.yml を直し _gen-redirects 済(683eb00d99)。 ★大量 targeted 反映の前に「slug変更検知」が出る頁を見る(alias 表と突き合わせる)。
- 本番R2へは次の週次(または差分反映)で出る。 是正後: 一致1つ7,621/2つ以上3,304、 空欄・根拠あり879(マスタに無い誌1,268)、 食い違い333。

## 2026-11-14 保留を解く第1回(ユーザ「掲載誌の誤りと空欄を埋める…これをお願い」)
- 道具 `scripts/magazine-verify/ledger_apply2.py`(先に `ledger_apply.py plan` → `ledger_apply2.py plan → apply`)。 **350頁(埋め319・直し31)** を magazine-corrections.yml(8,167件に)へ → targeted 反映・push(b1c38db397)。 索引で 350/350 一致。 計画表 `magazine-ledger-apply2-2026-11-14.tsv`。
- 型: F0=11/7 と同じ条件で新しく当たった16 / P1=出版社違い×MADB(初出欄が1誌か、1番目が2番目の3倍以上)14 / P2=出版社違い×Wiki記事×今は空欄×題が完全一致×頁の開始年1995以前 54 /
  L1=Wiki一覧だけ×行の先頭の欄がその題×移籍・出張・並行・読切の注記なし×出版社一致×誌の創刊より前でない 218 / S1=割れる→一覧の当たりを厳しく読み直すと1誌 31 / S2=割れる→2ソース以上が言う誌が1つだけ 17。
- ★読んで見つけた誤りの型(守りにした): ①**派生題の頁に元作品の記事が当たる**(スケバン刑事if→花とゆめ・エンジェル・ハート2nd→週刊バンチ・新土曜ワイド)= P2 は題の完全一致 ②**同じ題の別の漫画版**(まおゆう kadokawa頁→チャンピオンRED・To Heart)= 新しい作品の出版社違いは解かない(1995以前だけ)
  ③**移籍後の出版社の頁**(はやて×ブレード 集英社頁→電撃大王)= 頁の社が別の候補・今の誌の社と同じ時は触らない ④初出欄の並行連載(学年誌)・移籍(エムエム三太)= 3倍の線。
- ★`ledger_apply.py apply` は BUGFIX 6頁をもう一度書き換えに行く(fixed_note が重なる)= 11/7 以降は使わず apply2 を使う(F0 として FILL/FIX を取り込む)。
- 残り(11/14 数え直し・HOLD 1,290): 割れる354(うち約250は今の誌が候補の中 = 誤りではない)/ 出版社違い304(ほぼ新しい作品の Wiki記事だけ)/ Wiki一覧だけ216(出版社違い116+行の読み直しで落ちた分)/ 今の誌も記載71 / 楽天別誌16 / 上書き済み329(済)。 残りは1件ずつ読む作業。

## 2026-12-13 根拠を2つ足して約1万頁(ユーザ「ネットなどで調べられない？」→「すすめて」→「雑誌名のwikiに…」→「13,347をつかって」→「順番にすすめて」→「123進めて」)
- **新しい強い根拠**(台帳 SOURCES と promote `_MAG_STRONG_SOURCES` の両方): `wiki-author.jsonl`(作者記事の作品一覧・14,708頁・当たり率95.4%)/
  `wiki-magazine.jsonl`(全誌の誌の記事+「〜連載作品の一覧」・22,754頁・94.3%)。読み方と「読まない型」は `data/seeds/magazine-evidence/README.md`。
  取り直し = `python scripts/_magazine-ledger.py sweep-wiki-author`(約45分)/ `sweep-wiki-magazine`(30秒)。
- **promote は台帳の「?誌名」を今の別名表で引き直す**(clean_hits)= 誌・別名を足せば次の反映から効く。 雑誌マスタは 12/13 に +17誌(YOU・Kiss・デザート 等)・別名 +31。
- 当てた分: レーベル推定の是正 1,529 + 空欄埋め 約8,400 + 食い違い是正 約310 + 種3の誌が戻る 約120。 ★取り消し127頁(作者記事の読み取りを締めて根拠が消えた)→69は規則で戻り・15は manual・43は根拠なし。
- **道具(リポジトリ)**: `scripts/magazine-verify/ledger_apply3.py blank|conflict [--apply]`(規則=1誌にそろう・出版社一致・注記なし・根拠1つの時は誌ごとの当たり率90%以上)/
  `ledger_recheck_author.py`(作者記事を読み直したら今日の訂正の根拠が残るか確かめ・`--apply` で取り消し)/ `ledger_author_precision.py`(当たり率)。
  ★反映は `_reflect-targeted.py --only-file`(★`--push` を使わない=anniversaries.json を巻き込む)。 書いた件数と索引で変わった頁数を必ず照合(1件ずれ=YAML キーが数字の slug だった)。
- ★台帳を読み直したら、根拠が消えた頁は作り直すまで古い表示のまま(次のフルpromoteで黙って変わる)= 古い版の台帳と比べて作り直す。
- 残り(12/13 夕): 空欄・根拠あり 5,478(当たり率を測れない2,272・出版社不一致2,018・割れる764)/ マスタに無い誌 832 / 食い違い 783 / レーベル推定で出どころ無し 約4,100(Web)。
- 対象読者も連載誌に合わせる規則になった(⑤・[[spec_field_origins_pilot]])= 誌を直すと対象読者も変わる。
