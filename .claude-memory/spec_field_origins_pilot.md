---
name: spec_field_origins_pilot
description: 仕様書の試作第1弾(頁の欄ごとの出どころ表)=docs/spec-page-field-origins.md。12/12 問題7・8を裁定どおり実施(状態=種3不使用/連載誌=根拠なしは空欄/アニメ化=根拠なし826頁false・季節データ結線151頁に印)
metadata:
  node_type: memory
  type: project
  originSessionId: 75064911-1e89-45ba-b5ad-c734776eb49d
  modified: 2026-12-06T05:03:02.135Z
---

2026-12-06、ユーザ「仕様書を作ると問題が出るか」→試作。promote本流を読み `docs/spec-page-field-origins.md` に欄ごとの優先順+seedキー約束表+問題10件。

2026-12-06 同日に提案1〜3を実装(promote: `_seed_keys`/`_sget`/`_sin`・alias展開・`_final_years_status_publisher`、検出器 `_audit-seed-key-reach.py`=月次#37)。dry-runで検証済・**本番反映はまだ**(反映して/週次で入る)。
⏳残り: カムイ外伝の volume-exclude 2件(一度も効いていなかった。効かせると頁のビッグコミックス1-20通しに2・17巻の穴)=ユーザ裁定待ち / SHADOWED 76件の片付け / 問題7・8・9 未着手。12/6: 問題6=dry-run実測で実害0(愛蔵版18頁とも巻は残る)。第2弾=予約頁合流経路(仕様書§5): 本流最終passから漏れ=著者ヨミ127頁179人・発売日精密化63頁70巻(Kindle充填も構造的に漏れ)。→12/6 Goで `_final_fill_page` に切り出し両経路から呼ぶ形に・141頁反映済(再測定0)。予約経路に status/年の最終passは未適用。★dry-runの出力先 data/manga.dryrun は git追跡=使ったら git checkout で戻す。花の慶次v20は別タブに正しく出ており実害ではなかった。
**Why:** seedごとにキー(SRC/公開slug)の引き方がばらばらで文書化されていない=改名頁で静かに死ぬ型。
**How to apply:** 直すなら全slugキーseedを両キーで引く共通関数へ([[edition_overrides_key_is_public_slug]] [[edition_canonical_key_is_src_slug]] [[skill_rule_without_implementation]])。仕様書の続き(予約頁合流経路・索引/ビルド側)は未着手。

**2026-12-07 フル作り直し済み(週次前・ユーザ「おすすめやって」)**: `intake.py --run --stages promote,edisup,special,volnumoverride,coverfill,isbnloss` を `_monthly-distill.py run custom` でデタッチ(14分)。変化334頁(年86/出版社76=最終passの設計どおり・書影 gif→jpg 89・あらすじ10等)・slug変化0・頁数不変。isbnloss の15件=12/6同名別作除去 → isbn-loss-acknowledged へ(1a6234c5ef)。控え `.cache/manga.v2-bak-20261207-prefull`。★Kindle収穫はフルpromote中に頁を読むので STOP→終了後に再起動した。次の週次(全量PUT週)で本番へ。

**2026-12-11**: カムイ外伝の volume-exclude 2件は 12/6 の1頁統合(f027f2824e)で退役済=裁定不要。SHADOWED 76→0(死にキー除去・3件は表示中キャッチが別作品→正しい文へ。台帳 data/seeds/seed-key-reach-changelog.jsonl)。問題9=promote で override title_kana/_kana_force からローマ字を作り直す形に・169頁反映(作者名ローマ字が残っていた)。⏳残り=問題7・8(種3=AI fill をどこまで信じるか=方針裁定マター)・UNREACHED 166/AMBIGUOUS 50(大半は drop 頁の残骸)。

**2026-12-11 問題8の実例(判断材料)**: 藤子・F・不二雄大全集の頁化で種3(AI fill)12件を見たら、あらすじが作り話(とびだせミクロ=「ドラえもんのスピンオフ」/初期少女・幼年作品=「水野英子の作品集」)、ジャンルに語彙外(sci_fi/anthology)、英題の誤訳(すすめロボケット=Susume Rocketman)、anime_adapted 誤り(ロケットけんちゃん=true)がそろっていた。頁が無い series の種3は誰の目も通っていない=頁化の時に全欄を一次情報で書き直す必要がある。⏳問題7・8の決めどころをユーザに整理して出す約束(12/11)。

**2026-12-12 問題7・8の決めどころを提出**(ユーザ「456やって」)= 仕様書 docs/spec-page-field-origins.md **6章**。全頁1パスの実測: 連載状態=種3が左右する頁約2,260(12〜24か月でAniListの答えが分かる1,212頁で種3の当たり60%・「全部完結」でも61%=種3は機械規則より良くない。種3=完結だとAniList連載中が効かない171頁)/連載誌=種3がそのまま出るのは2,083頁・裏付けなし698・当たり約5割/対象読者=種3そのまま61,978頁・確かめられる範囲で3件に2件/アニメ化=絞り込みは全部種3(4,438頁・AniList結線なし1,255)/出版社=種3に欄が無い(問題8の記述は誤り・訂正済)/ジャンル・英題・あらすじは裁定済み。案: 状態A(種3を見ない・24か月超のAniList保護もやめる)/連載誌A(698を空欄)/対象読者A(今のまま)/アニメ化A(先に機械で確かめる)。⏳**ユーザ裁定待ち**。★罠: 頁ymlの anilist_id は editions より後ろに在る=行読みを editions で打ち切ると数え落とす(12/12 一度「1頁だけ」と誤報→訂正)。

**2026-12-12 裁定「①A ②A ③A ④A」→ 実施**(仕様書 6.6):
- ①状態: promote で種3 status 不使用(新刊12か月内=連載中/12〜24か月は AniList 連載中だけ連載中/24か月超は完結・AniList 保護もやめた)。1,961頁反映=連載中→完結555・完結→連載中173。★種3の休載が消えるので Wikipedia で休載中確認の6作(NANA/美味しんぼ/バガボンド/X/BASTARD!!/HUNTER×HUNTER)を status-corrections に hiatus。
- ②連載誌: promote は種3誌名を根拠台帳(magazine-evidence)の強い根拠に同じ誌が在る時だけ使い、無ければ空欄(レーベル推定 BRAND_TO_MAGAZINE でも埋めない=20世紀少年がビッグコミックに化けた)。804頁が空欄。★台帳の Wikipedia 照合は「連載=」欄と表記ゆれを取りこぼす → 漫画記事冒頭に誌名の132頁を wiki-article.jsonl(via wiki-head-mention)に記録して残した。台帳 seed3-trust-changelog.jsonl(1,532行)。
- ③対象読者: 変更なし。
- ④アニメ化: 測定のみ。「あり」5,346頁=確認3,813(71%)/記事にアニメ記述なし161(実写のみ66)/著者不一致160/根拠なし1,212(4コマ・画集・スピンオフ多)。8/11 前例(anime-adapted-overrides false_slugs)あり。
- ★reflect の罠を直した: `slug変更検知` が SRC名=別頁の公開slug(rin)の時に別頁の索引と alias を消していた → slug-overrides の行き先は purge しない。
- ★promote --dry-run を --only-file で回すと、manga.dryrun(古い控え)に無い予約頁3,129頁が補充コピーされる(本番 manga.v2 では起きない)。使ったら git clean -f data/manga.dryrun + checkout。

**2026-12-12 ④実施**(ユーザ「④進めて」): ユーザ指摘「アニメイトの情報も元にしていた」→ アニメイトタイムズ(animatetimes-seasons.jsonl)も照合に追加。
- ★頁の印は**季節データ(anime-season-links.jsonl=アニメ化コーナーの結線)を読んでいなかった**→ promote に union 追加(本流+予約頁・override より後)。151頁に印(ラノベ原作の漫画版が主=AniListのアニメ関係が原作小説側)。★links の slug は **SRC stem**(join の map がファイル名)=照合は `_sin`。
- 誤結線3行を accepts の slug:null で止めた(ヴァイス・サヴァイヴ→『＆』/ハッスルパンチ1965→堀田あきお1993)。
- 多層ゲート(AniList直接/他関係/1hop・季節・Wiki・アニメイト題完全一致/題一部+著者・アニメ題一致)で根拠なし **826頁を false_slugs へ**(629→1,455)。題だけの部分一致は数えない(誤一致が混ざる)。台帳 anime-flag-changelog.jsonl(977行)。
- 未着手の論点: アニメ原作の漫画版(なのはA's THE COMICS 等)は AniList に関係が無いと false。意味の問題。
- ★**②の実装の誤りを同日是正**: 種3 の誌名が連載誌一覧のキーでない(生表記「週刊少年ジャンプ」・未登録キー)時まで「レーベル推定もしない」にしていた→19頁が空欄に化けた(ケロロ軍曹/D.Gray-man/おお振り/ヒストリエ/日常/BLUE DRAGON等)。対象を「有効キーで実際に表示されていた時」に絞り123頁作り直し=復元。検算=②前の索引比で連載誌の変化は空欄化793頁だけ・全て裁定どおり。★教訓: 「〜の時は推定しない」を足す時は、その値が元から表示されていたかを条件に入れる。索引の前後比較(全欄)で想定外の欄変化を必ず見る=アニメ化の反映で「他の欄が変わった9頁」から見つかった。
- 完結なのに完結年なし=元から532頁(①で+1)。未着手。

**2026-12-13 残務7件(ユーザ「3456789をよいと思う順番にやって」)**:
- 連載誌⑥: 台帳の Wikipedia 判定が古い Infobox の誌名欄「連載」(約400欄)を読んでいなかった → `_magazine-ledger.py` MAG_FIELDS・`sweep-wiki-dump --redo-no-field`。②A 空欄化793頁のうち強い根拠が1誌+誌の出版社=頁の出版社の46頁を magazine-corrections(source=ledger3)へ(18f6901b36)。★wiki一覧だけ/出張・移籍・読み切り注記/MADB目次1回 は数えない(課長バカ一代・微妙に優しいいじめっ子・キン肉マンII世で誤り確認)。保留23 = docs/production-diagnostics/magazine-blank-evidence-2026-12-13.tsv。
- 連載誌⑦測定: レーベル推定(BRAND_TO_MAGAZINE)で根拠なし表示 7,359頁。根拠ある頁での一致率=てんとう虫2%/エース30%/ビッグコミックス32%/マーガレット41%/ACTION44%/花ゆめ52%/ジャンプ55% ↔ YJ96%/チャンピオン97%/モーニング96%/りぼん・ちゃお・ヤンマガ92%。**12/13 裁定「そのままでよい」=推定を続ける**(空欄化の案は不採用。②Aの規則をこの経路へ広げるのは新たな指示がある時だけ・仕様書6.7)。食い違い一覧 magazine-brand-inference-mismatch-2026-12-13.tsv。
- 完結年⑧: ①通常版の巻に日付なし→全版で計算 ②年の計算時に日付ゼロ=開始年が仮の2000→最終充填の後に年・状態を再計算(ffed00693f・385頁)。★残り156頁は巻の日付がどこにも無い(NDLもnull=赤塚の電子版ISBN等)=開始年「2000」は promote の既定値(`src_yml.get("year_started", 2000)`)の既定値 → **12/13 裁定「そのままでよい」=表示を続ける**。明日へ奔れ 栄光への道の巻 は別要因でローマ字の空白が消える差分=未反映。
- seedキー⑨: 是正不要(移す候補3件はSKIP登録)。Blue Moon④=別作品キャッチを差替。台帳⑤=operations 分割。holes③=12/13 取り直し。
- 12/13 同裁定: 境界と同型の残り(特選コボちゃん型の再録選集6頁・ジャンプ放送局・りぼん新人まんが家デビュー作集)も掲載継続。★この3件(レーベル推定・2000年・同型の頁)を再び裁定に出さない。
