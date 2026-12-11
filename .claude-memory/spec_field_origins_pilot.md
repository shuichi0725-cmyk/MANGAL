---
name: spec_field_origins_pilot
description: 仕様書の試作第1弾(頁の欄ごとの出どころ表)=docs/spec-page-field-origins.md。seedキー約束の割れで届かないseedを発見・未修正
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
