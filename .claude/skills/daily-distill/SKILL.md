---
name: daily-distill
description: 日次蒸留 — 2本立て: A=楽天予約ハーベスト(未来の新刊・カレンダーの餌)/B=NDL新着回収(過去の納本)。+NDL照合キュー消化+カレンダー更新。トリガー「日次蒸留して」。
---

# 日次蒸留 (= 2026-07-06 全面改訂: 楽天予約が主柱に)

**2本立て**: A=楽天予約ハーベスト(未来〜当月の新刊。カレンダー/新刊棚の唯一の未来供給源) /
B=NDL新着回収(納本済み過去分)。毎日でなくてよい(間隔が空いても窓が自動で広がり取りこぼさない)。
理想運用: 日次蒸留して(新作もその日に本番データへ=確認待ちのドラフトは作らない)→週次蒸留して=週1本番公開。
★**2026-10-08 ユーザ裁定**: ①**ドラフト廃止**(新作②③④は出荷前レビューと生成後チェックを通したらその日のうちに本番化。確認待ちにしない)
②**途中経過の報告をしない**(作業中に状況を書かない。終わったら結果だけ) ③**最終報告は「結果」から書く**(「終わりました/pushしました/テスト環境に反映されるまで…/本番公開は週次で」等の前置きを書かない)。

## NEVER(禁止) ★2026-07-09 ハードニング: 下記4つは今日全部踏んだ実害。飛ばすな

- ★**フルharvest処理禁止=必ず増加分だけ**: `preorders-latest.jsonl` を丸ごとclassifyするな。**必ず `preorders-prev.jsonl` との差分(新ISBN=fresh)に絞ってから**classify/生成する(下A0)。フル処理=昨日以前のbacklogを全部「新規」に水増しする(実害2934件)。
- ★**過去ドラフト再カウント禁止**: 増加分(ISBN fresh)でも、**前回previewドラフト化したが未promoteの作品**が後続巻の新ISBNで再登場する。`.cache/preorders/drafts*`(過去draft)の**題(base正規化)と突合して除外**してから生成(下A0)。[[daily_distill_classifier_gate]]。
- ★**ヨミ捏造禁止(厳守)**: title_kana=**楽天titleKanaのみ**。楽天に無ければ**題流用/生成読み/巻番号混入で捏造するな→hold**(NDL照合キュー行き)。**title_kanaに漢字が1字でも入る=捏造=即hold**(gen-midfillはゲート済、生成物は必ず漢字混入チェック)。
- ★**中間pushしない=最後に1回だけpush**(2026-07-20 ユーザ裁定): 日次蒸留は①続巻反映も索引もBも、途中は**全部ローカルcommit止め**(`_reflect-targeted.py --commit-only`/索引は`git commit`のみ)。全工程完了後に**`git push`を1回だけ**。中間pushを重ねると Cloudflare Pages のpreviewビルドが次々cancelされ「反映されない/36のまま」になる([[reflect_protocol_fast]] NEVER=追いpush禁止)。
- **連続429=即中断**(NDL・楽天とも1.1〜1.3s/req厳守。リトライ連打禁止)。★**単発429は規制ではない**: 3→10→30→90秒待って再試行で吸収し、4回続けて429の時だけ中断する(2026-09-24 実測= 1件目429→後で5件通る→また429、の「通る/弾かれるが混ざる」状態がある。`_verify-kana-pending.py` / `_ndl-discovery.py` はこの形。`_distill_daily.py` は子の終了コード2で判定=出力中の「429」文字列では止めない)。
- **捏造禁止**: ヨミ/著者/genreを推測で埋めない。ヨミ=楽天仮確定+NDL照合キュー(下記)が正規ルート。
- **単巻先行登録禁止**: 途中巻でページ無し(④)は全巻回収が成立した作品だけドラフト化。
- ~~②③④は必ずpreview先行(B裁定)~~ → ★**2026-10-08 ユーザ裁定「ドラフト廃止」**: 確認待ちのドラフトは作らない。②③④は**出荷前レビュー(ゲート)と生成後チェックリストを
  通したらその日のうちに本番化**(手順10.9 `_preorder-productionize.py --keep-preview`)。品質の守りは「人の確認」でなく**ゲートと検査**が担う=
  ゲートを飛ばして本番化しない。previewは当日分の**閲覧用**(確認待ちではない)。**previewは"今回のみ"**(増加分−過去draft−捏造kana)に絞る。
  ★2026-08-11 機械化: 手順4.5の `_preorder-preview-swap.py` が**previewの現掲示物を黙って退場**させる(=追加でなく入れ替え。ユーザ裁定「何も言わないでも入れ替えを行ってほしい」)。飛ばすと前回分が混ざる。
  ★2026-08-15 是正(ユーザ指摘「入れ替えるようにskillしたはずだけどなってない?」): 旧実装は退場条件を
  「日次ドラフトである AND data/manga.v2 に居ない」にしていたため**手作業でpreviewに入れた確認用コピーが1頁も退場せず**、
  2026-08-14に巻抜けセット155頁が残ったまま日次102頁が足され preview 257頁で新旧が混ざった。
  現在は**由来を問わず全部退場**(例外= 復元手段が無い頁[安全弁] と `data/seeds/preview-keep.txt` に明示した頁のみ)。
- ★**1回のAPIで全フィールド捕捉**(2026-07-09 ユーザ指摘 [[acquire_all_obtainable_info]]): 楽天API/harvestは書影だけでなく **itemCaption(あらすじ=genre/catch/synopsis元)/booksGenreId/itemPrice/subTitle/affiliateUrl** を返す。**書影だけ取って捨てるな**。captionを`_preorder_draft.rakuten_caption`に保存→genre(master32・provisional)/catch/synopsisを生成(caption有れば発売前でも付く)。書影のためにAPIを叩くなら同じ応答からcaptionも必ず取る。
- genre=closed vocabulary(master32)のみ+provisional。catch/synopsis=skill enrich-catch-synopsis の規律。
- ★★**「壊れているから」で deny しない**(2026-08-08 実害=熱愛プリンス全68巻を誤って消した)。
  deny してよいのは ①**書籍でない**(isbn13が978/979始まりでない特典・グッズ) ②**掲載scope外**(画集/アメコミ翻訳/非漫画)
  ③**実体が別頁へ移った** の3つだけ。**同一発売日/publisher未登録/索引skip は「異常」ではなく「未整備」**=
  調べれば理由がある(同日一斉刊行・マスター追加漏れ)。壊れているだけのものは**保留**にして台帳に残す。
  [[never_delete_because_broken]]
- ★**改善は即興でなくskill/scriptに焼く**: 実行中に穴を見つけたら手動で継ぎ足すな。scriptにゲート追加→commitしてから進む(即興は次回消える+報告が水増しでブレる)。
- ★**出荷前レビュー(`_preorder-review.py`)を通すまでpush禁止**(2026-07-20 実害=86ドラフト中49件をユーザ指摘後に総直し。
  検知は`slug-*-pending.tsv`に出ていたのに簿を消化せずpushした=プロセス漏れ。判断力でなく決定的ワークリストで塞ぐ):
  - **exit 0(ブロッキング0)を確認してから手順13のpush**。件数チェックでなく**ゲート**(exit 1=push禁止)。
  - `docs/production-diagnostics/preorder-review.tsv` の各行をAIが1行ずつ裁定:
    - **CONTINUATION**(最優先)=既存作の続巻を誤ってドラフト化。`_lookup.py --creator`で新シリーズ(第二章/龍を継ぐ男型=別頁が正)か
      続巻(千年狐十四/KATANA23型=種4転送)かを確認→種4転送 or 「新シリーズなので正」でpending該当行削除。
      ★続巻確定時は**NDLで全巻を見る**(Xinobi型 2026-08-22: 新刊4巻の裏で既存頁に2-3巻も欠けていた=1巻だけ転送して終わらない)。
      ★同名別コミカライズ(佐々木とピーちゃん型)は別頁が正=衝突slugは`-姓+年`suffix。
    - **SLUG_MUSH**(2026-08-23新設・ブロッキング)=無分割塊(ハイフン無しrun15字超)/78字超の語中切り。
      根因=短縮前のフル楽天題からslug生成。**題(短縮後)の意味の切れ目でrename**(本編句まで。副題は捨てる:
      isekai-rakuraku-mujintou-life / fushi-no-dungeon-master 型)。誤読(星間=seikan)・辞書語(exorcist/daily-mission/try)も同時に正す。
    - **NONMANGA**(最優先)=図鑑/写真集/再編集本。deny台帳(preorder-deny.jsonl)へ+ドラフト除去(preview+drafts両方)。
    - **MISREAD**=漢字誤読疑い。題を読んでslug綴りが読みと合うか確認。誤りはrename(preview+drafts両方)、
      正しければ`slug-gate-pending.tsv`の該当行を消す(nidaime/shinzou型=既に正=偽陽性)。
    - **KATA_UNCONV**=未変換カタカナ。辞書語(マージャン→mahjong型)はrename+`katakana-english.yml`に追加、
      造語/固有名(ヒトナー/オダロク=英語綴り無しが正)は`slug-katakana-pending.tsv`の該当行を消す。
    - **LONG_CHECK**(情報・非ブロッキング)=長題。語境界cut済だが意味の切れ目か1件だけ目視。
  - rename時は**preview(.preview-data/manga)とドラフト保管(.cache/preorders/drafts)の両方**を付け替える(衝突チェック=本番stem+alias+preview)。

## ★毎日の実行手順 (= runbook・この順で回す。2026-07-09 確立。ツール把握用)

前提: `git status` clean。楽天/NDL認証env有り。

| # | やること | ツール(コマンド) |
|---|---|---|
| 0 | ★**Wikipedia の新版確認**(2026-11-07〜・裏で流す) | `python scripts/_wiki_local.py update` を **run_in_background** で起動して他の手順へ進む。 版が同じなら問い合わせ1回で終わる。 新版(毎月1日・20日ごろ)が出ていれば落として作り直す(約1時間・置き場は C: の `.cache/jawiki-dump`・git に何も書かない)。 ★**D: は使わない**。 終わりを待たずに push してよい(関係しない) |
| 0b | ★**私のバックアップの鮮度**(2026-11-07〜) | `python scripts/_backup-self.py status` ← ★が出たら(最後の写しが8日より古い/失敗)報告に1行書く。 D: が外れていたら「挿し直してください」と伝え、 戻ったら `python scripts/_backup-self.py run`(週1回 日曜4:00 にタスクスケジューラが自動で回している。 手順・中身 = docs/restore-claude.md) |
| 1 | 予約harvest | `python scripts/_rakuten-preorder-harvest.py` ← ★**最後の行を読む**: 「★★ 取りこぼし警告」が出たら進めない(楽天は1クエリ最大100頁=3,000件。頁上限で打ち切られると当月〜近い未来の新刊が**毎回同じ所で黙って落ちる**)。★上限にかかったジャンルは**自動で細分して取り直す**(子ジャンル→判型→在庫状況・2026-09-24〜。分けた先の総数合計が親に届くかを毎回検算し、届かなければ次の分け方でも取る)ので、★★が出るのは細分しても取り切れない時だけ=分け方(出版社別など)の追加が要る。「自動細分」行が出ても★★が無ければ進めてよい。「★ 取りこぼし注意」=在庫状況で分けた(品切れ本は在庫状況が空でどの値でも引けない=当月発売済みの品切れ本が漏れうるが、発売前の日次で取れていれば実害なし)=対応不要。「(情報)上限まで余裕が少ない」も対応不要。状態= `.cache/preorders/harvest-status.json`。2026-09-24 実測=その他 71/100頁 |
| 2 | ★**増加分に絞る**(必須) | `python scripts/_preorder-increment.py`  ← prev差分+過去draft除外。飛ばすと水増し |
| 3 | 分類 | `python scripts/_preorder-classify.py` |
| 4 | ①続巻→種4+反映 | `python scripts/_preorder-apply-zokkan.py` → `python scripts/_reflect-targeted.py --only <touched> --commit-only` ★**--push禁止**=commit止め(最後にまとめて1回push) |
| 4b | ★**兄弟巻の掃引**(2026-12-24新設) | `python scripts/_exists.py --build` → `python scripts/_preorder-sibling-sweep.py`(約5秒・読むだけ) ← 分類器で拾えず埋もれた続巻の候補表。**必ず手順4の反映の後**(前だと当日分も並ぶ)。下「2026-12-24 の恒久修正」1 |
| 4.5 | ★**preview入れ替え**(2026-08-11 ユーザ裁定=「追加でなく黙って入れ替え」/ 2026-08-15 範囲是正) | `python scripts/_preorder-preview-swap.py` ← **preview の現掲示物を由来を問わず全部退場**(日次ドラフト・手作業の確認用コピーとも)。データは消えない= ドラフトは `.cache/preorders/drafts/`、手作業コピーは `data/manga.v2` が実体。残したいセットは `data/seeds/preview-keep.txt` に1行1slugで明示。**確認を取らず毎回実行** |
| 5 | ②③新作ドラフト | `python scripts/_preorder-gen-preview.py new1a` ; `new1b` |
| 6 | ④途中巻ドラフト | `python scripts/_preorder-gen-midfill.py` |
| 7 | genre付与(★worksheet化 2026-07-10) | `python scripts/_preorder-genre-worksheet.py --emit` → AIがworksheetのgenres[]にmaster32キー記入(確信なければ空) → `--apply`(master32外=abort・純粋追加・provisional自動)。caption無し頁は先に `_preorder-capture-captions.py` |
| 8 | Cヨミ照合 | `python scripts/_verify-kana-pending.py --limit 200` |
| 9 | **検査**(下記チェックリスト) | 欠け>0なら原因調査 |
| 10 | ★**prev確定**(処理完了の宣言) | `python scripts/_preorder-increment.py --commit-prev` ← full→prev昇格。**これ以外の方法でprevを触るな**。飛ばすと次回差分が壊れる |
| 10.5 | ★**出荷前レビュー(ゲート)** | `python scripts/_preorder-review.py` ← **exit 0 まで push禁止**。下記で各行裁定 |
| 10.6 | ★**発売日ドリフト**(2026-09-04新設・すてごろブッチ型) | `python scripts/_audit-preorder-date-drift.py` → `python scripts/_apply-preorder-date-drift.py`(dry-run で保留理由を読む) → `--apply` → `_reflect-targeted.py --only $(cat .cache/preorder-date-drift-stems.txt \| tr '\n' ',') --commit-only`。★**予約巻は後から発売日が動く**(延期/前倒し)。この日のharvestが最新スナップショットなので**ここで突合するのが一番安い**(live不要)。適用は**楽天とNDLが一致した行**+★**NDLが現在値のまま3日以上ずれた行は楽天を採る**(2026-10-08 ユーザ裁定「楽天を信じる」=延期を楽天が先に掴む型)。±2日の「奥付日 vs 店頭日」は保留に落ちる(変更しないのが正解)。日付が動いた月は `_build-calendar.py data/manga.v2 data/calendar <当月>` も回す(★2026-09-14〜: 暦は**配信しない内部中間物**= /shinkan データ生成の入力。ホームのカレンダーUIは撤去済) |
| 10.7 | ★**保留頁の自動再訪**(2026-08-24新設③) | `python scripts/_preorder-refresh-held.py --limit 30` ← demographic/caption待ちで索引保留の予約由来頁を楽天再照会で埋める(捏造なし=返った時だけ)。touchedが出たら `_reflect-targeted.py --only <touched> --commit-only`。★2026-09-24 是正: 旧版は booksGenreId を先頭6桁(`001001`=漫画全体)で引き、付いた demographic が**全部 shounen**だった(29頁を null に戻した)。今は9桁で引き、楽天が「その他」(001001012)なら付かない=正常。巡回は最後に照会した日が古い順(`.cache/preorders/refresh-held-state.json`)。「更新 demographic=…」行は**題とレーベルに合っているか1行ずつ目で見る** |
| 10.8 | レビューシート生成(★2026-10-08〜 **送らない**=ドラフト廃止で確認依頼が無くなった。生成は任意・自分の検査用)(2026-08-24新設①) | `python scripts/_gen-review-sheet.py` → `.cache/review-sheet.html` をユーザに送付(SendUserFile render)。書影/出版社/slug/ジャンル/再録疑いを一覧色付け=1頁ずつ開かせない |
| 10.9 | ★**本番化**(2026-10-08 ユーザ裁定「ドラフト廃止」) | `python scripts/_preorder-productionize.py --keep-preview` → `python scripts/_exists.py --build`(ISBN索引)。★10.5のレビューが exit 0・手順9のチェックリストが全部通った後だけ。preorder-pages(恒久)+manga.v2+本番索引へ。previewは当日分の閲覧用に残す(次の日次の4.5で退場)。B(手順12)で作った新作も同じく本番化する |
| 11 | 索引+暦(**commit止め**) | `python scripts/_build-list-index.py .preview-data/manga .preview-data` ; `git add .preview-data && git commit`(★**pushしない**)。★2026-09-14: preview暦(public/calendar)の再生成は**廃止**(ホームのカレンダー/タイムマシン撤去で読み手が消えた) |
| 12 | B NDL新着(任意) | `python scripts/_distill_daily.py --discover`→`--plan`→`--emit` ★**push前に済ませる**(Bもpreviewドラフトを作る=最後の1pushに同梱) |
| 13 | ★**最後に1回だけpush** | `git push` ← 全工程(①〜B)完了後にここで**初めてpush**。Pagesビルドは1回だけ発火=追いpush回避([[reflect_protocol_fast]] NEVER)。中間で絶対pushしない |

### ★生成後チェックリスト (= 全部2026-07-09に実際踏んだ罠。毎回数える)
- □ **kana純カタカナ**(漢字/ひらがな0)。楽天ヨミ無し/汚染は**捏造せずhold**が効いているか
- □ **slug=辞書装置**(`_slug_kana_lib`経由)・英語綴り(summer-blend等)。pykakasi再発明でない。英語出ない語は`katakana-english.yml`に追加
- □ **全巻に発売日**(回収先行巻=種2 db-v2から引く)+**書影**(実URL=harvest/covers seed/楽天API。★構築禁止)
- □ **genre**=captionからprovisional・master32のみ(捏造なら空)
- □ **作者kana**=楽天authorKana由来 or 空(捏造なし。漢字混入0を確認)
- □ **preview=今回のみ**(増加分・前回draft混入0・捏造kana hold済。★手順4.5のswap実行済みか=`--list`で退場漏れ0を確認可。
  ★**頁数がその日のドラフト数と一致するか**を必ず数える= 一致しなければ前回分が残っている[2026-08-14実害])
- □ ★**本番待ちper-caseを見たい時は preview に手で足さない**= 日次のswapが毎回流す。skill `prodwait-preview`(「本番待ちテストに出して」)で
  週次前に一括投入するのが正規ルート。日次をまたいで残したい確認セットだけ `data/seeds/preview-keep.txt` に積む。
- □ ★**発売日ドリフト(手順10.6)の芯が消化済み**(2026-09-04新設)。★**「もう発売済のはずなのに書影が仮のまま」は
  延期のサイン**= 書影を疑う前に発売日を疑う。`preorder-date-drift.tsv` の POSTPONED/ADVANCED が芯、
  `-review.tsv` の「奥付日vs店頭日」は**変更しないのが正解**(NDL=こちらの値)。NOT_LISTED(楽天からも消えた)は人が裁定
- □ **索引skip 0**(Zod検証で落ちる頁=検索に載るが404)
- □ **索引衛生** `python scripts/_audit-index-hygiene.py data`(cover slim全行/スキーマ/head/alt。2026-07-14新設ゲート)
- □ **`--commit-prev` 実行済み**(処理完了後のみ。件数確認だけの日は実行しない)
- □ ★**slug-gate-pending.tsv を確認**(2026-07-14内蔵のヨミ一致ゲート: 装置が題を誤読した疑い
  =剣聖ken-hijiri型がここに落ちる。行があれば当該slugを手裁定=ヨミ基準で正す。
  裸巻数読み尾(アカルイミライニ型)は`clean_kana(base付き)`が自動トリム済=チェック不要)
- □ ★**診断簿を掃除してから読む** `python scripts/_prune-slug-diag-logs.py --apply`
  (kana-mismatch / slug-gate-pending / slug-katakana-pending は**追記専用**で、掃除しないと
   膨らんで誰も読まなくなる= skill が警告している形骸化そのもの。2026-09-05 実測で **676行中94%が残骸**
   [重複 / そのslugが本番にもう無い / 今のゲートでは一致]だった → 掃除して 38行。
   書き手側にも追記dedupを入れたので、以後は「本番に無いslug」の掃除が主目的。
   ★消すのは「もう存在しない・既知の偽陽性・解決済み」だけで、実修正が要る行は残る)
- □ ★**slug-katakana-pending.tsv を確認**(2026-07-14: 辞書に掛からずカナ転写したカタカナ語
  =「自動で決められない箇所」の簿記。lolly/blue-bird-reader型はここから拾ってユーザ報告→裁定。
  和製語(ママ/クズ/メシ等)はヘボンで正しい=報告不要。外来語らしきもの・公式英字がありそうな物だけ
  Web裏取り(公式英字>ユーザ裁定>ヘボン維持)。処理済み行は消してよい。一括監査=`_audit-slug-katakana.py <dir>`)
- □ ★**題末尾の巻表示掃引**(2026-07-14 サムライトルーパー型: 題が「〜　上」等で終わる新draftは
  題/kana(ジョウ)/romaji(jou)から剥離し `volumes[0].volume_label` へ退避。
  検出=`re.search(r"([\s　]+|[\s　]*[（(])(上|下|中|前編|後編)[)）]?$", title)` を新規分に掛ける
  =裸型「〜 上」と括弧型「〜（上）」の両方(ムジナの城型 2026-07-14に8件))
- □ ★**ISBNでない商品コードを弾く**(2026-08-08 ユーザ指摘「魔王軍はホワイト企業」): 楽天は**購入特典のしおり/
  ポスター/巻セット**も同じAPIで返し、それらの `isbn` は **978/979 で始まらない楽天独自コード**(2100015137963型)。
  題も「【特典】…(しおり)」「…1〜5巻セット」になる。**`isbn13` が 978/979 始まりでない巻を持つドラフトは非漫画**
  として deny(preorder-deny.jsonl)+ドラフト除去。★本編は既に頁がある(=続巻扱い)ことが多いので、
  弾いた後に `_exists.py --isbn`(★先に `--build`)で本編頁の巻構成を確認する。
- □ ★**「Vol.N」/「仮」を含む新規題は再編集本疑い**(むこうぶちVol.5仮型 2026-07-14:
  コンビニ廉価のテーマ別再編集シリーズが仮題のせいで1巻新規としてすり抜けた。
  `_lookup.py --title "題 Vol"` で同型Vol.1..N-1の存在と副題(テーマ名)を確認→該当なら drop。
  本編が本番に既存(_exists.py --title)なのに別レーベルVol.Nが来た場合は特に疑う)

### ★2026-08-08 の生成器修正(4件・手作業の再発を止めた)
1. **漢字誤読 → ヨミ基点で自動是正**。根因= slug を**漢字題から**作り、確定ヨミ(楽天titleKana)は
   事後照合に使うだけだった。ゲートが不一致を出したら**ヨミ基点で作り直す**ようにした
   (堕天使→datenshi / 魔導士→madoushi / 聖巡→seijun / 日の名残り→hi-no-nagori 等が自動で直る)。
   語境界は**題側のひらがな助詞**の並びでヨミを割って復元し、は=wa/を=o/へ=e に正規化。
   ★**題にラテン文字がある時は自動採用しない**(「THE COMIC」→ザコミック→zakomikku と劣化するため)。
   その場合は候補を `docs/production-diagnostics/slug-kana-candidate.tsv` に併記=人が1行で裁ける。
2. **題末尾の巻表示**: `(全N)` `(N巻)` `(全N巻)` `（上）` `空白+上下中前後編` を剥がすよう拡張。
   ★**ラテン/記号直後の裸数字は剥がさない**(「THE COMIC10」を取りたいが同じ規則が「ワイルド7」を壊す=検討して却下)。
   曖昧な数字は簿に回す。既存の「かな漢字直後の裸数字」も**ワイルド7型を壊す既知の穴**(今回は触らない)。
3. **CONTINUATION検出の強化**: 既存頁との突合に**強い正規化**(全半角記号/THE COMIC/＠COMIC/コミカライズ/
   末尾巻数を吸収)を追加。姫騎士がクラスメート！ THE COMIC10 が既存『姫騎士がクラスメート!』全9巻の
   **10巻**なのに新作扱いで別頁化されていた型を機械で捕まえる。
   同名別作品の偽陽性は `data/seeds/continuation-false-positive.tsv` に登録して再フラグを止める。
4. **ISBNでない商品コードを弾く**(上のチェックリスト参照)。

### ★2026-09-02 の恒久修正(日次蒸留で実踏した6型・全部scriptに焼いた)
1. **改名頁の続巻が「series_key逆引き不可」で保留**: 分類器の `_slug` は公開slug、manga.v2 のファイル名は SRC stem。
   `_preorder-apply-zokkan.py` に slug-overrides.yml の pub2stem 逆引きを追加(氷舞のアウフギーサー2 等4件)。touched も SRC stem で出す。
2. **特装版/限定版が続巻として種4に入り、通常版と同巻番号で二重化**(ゆるゆり25/大室家9/コナン109/アルスラーン25 等**11件**が本番に出ていた):
   分類器が `SPECIAL_ED`(特装版|限定版|小冊子付|しおり付|ポストカード…)を**続巻でも skip**、apply-zokkan に**同巻番号既在ゲート**
   (頁standard版 or 種4-auto に同番号があれば保留。既在が特装版entryなら通常版で置換=退役記帳)。既存11件は退役済
   (`volumes-supplement-retire-changelog.jsonl` op=retire_special_edition・backup付き)。★種4-autoの退役は seed lint が
   「台帳縮小」で反映を止める → `_check-seeds.py --allow-shrink volumes-supplement-auto.yml` で確認→seed commit→反映。
3. **副題付き続巻が ex_mid に漏れる**(ちいかわ なんか小さくてかわいいやつ(9)/捨てられた妃 めでたく…4/半グレ-六本木…-16/
   漫画 ゆうえんち -バキ外伝-11): 分類器③次マッチ=頁題が harvest題の**先頭セグメント**に一致+著者overlap+★巻連続(頁max+1..+3)。
   スピンオフ(僕ヤバ ラブコメディが始まらない2)は巻連続で落ちて ex_mid(全巻回収)に残る=正。
   併せて norm に引用符“”(チェリー勇者と“せい”なる剣10)、著者末尾♂♀(たかし♂)の正規化。
4. **分離器の巻数取り逃し**: 「〜副題〜9」(閉じ記号直後の数字=確定) / 「GOLD RUSH　8」(英字語+空白+数字=suspect)。
   それまで「裸数字末尾=続巻疑い」skip に落ちて**簿にも出ず消えていた**→ reason付き skip を triage に出すようにした。
5. **slug生成不可(装置が自動で決められない題)の通し方**: `data/seeds/preorder-slug-manual.tsv`(isbn13→slug→根拠)に人がヨミ基準で
   裁いた slug を置き、`_preorder-gen-preview.py new1a --isbn <isbn,...>` / `_preorder-gen-midfill.py --isbn …` で**保留分だけ**再生成。
   ★`--isbn` 無しの再実行は既生成ドラフトと衝突して suffix 付き二重ドラフトを作るので禁止。
6. **rename の同期は script**: `python scripts/_preorder-rename-draft.py old=new ...`(preview/drafts/made lists/kana-pending/pending簿の5点同期
   +衝突チェック+来歴 rename-log.jsonl)。手で mv しない。
7. **著者=出版社名ゲート**(みにくい小鳥の婚約(1)=楽天 author「小学館」): 楽天は著者未登録時に出版社名を返す。生成器が hold
   (著者不明を捏造しない)。★本番にも同型が9頁ある(NHKダーウィンが来た!/放課後ペダル/クローズ海賊版 等)=別途是正待ち。
8. **手塚マンガで憲法九条を読む** = 既刊短編7編の再編集本(解説付き)=抜粋本規則で deny。

### ★2026-09-04 の恒久修正(実踏8型・全部scriptに焼いた)

1. **分類器 ④次マッチ(緩和正規化)+著者=出版社placeholder免除**: 続巻4件が「途中巻/非漫画」に落ち頁が更新されていなかった。
   ・廻天のアルバス9 = 楽天author「小学館」placeholderで著者overlapが取れない
   ・ハンドレッドノート**ー**ホークアイズ**ー**4 = 本番は「-ホークアイズ-」(ASCIIハイフン)、楽天は長音符ーをダッシュに使う
   ・Fate/stay night **[**Heaven's Feel**]**12 = 本番は〈〉、楽天は[]
   ・転生王女は今日も旗を叩き折る12 = 本番題にルビ注記「旗**(フラグ)**」
   緩和キーは畳みが強いので ★**候補1件**+★**巻連続(頁max+1..+3)**を必須ゲートにする(新規衝突177種は全て自動不採用)。
2. ★**上下巻ペアの1頁統合を実装**(下 A2-2 に規定はあったが**実装がどこにも無かった**。grepヒット0)。
   『ひみつー佐世保事件で妹を喪ったぼくの話ー』(同日発売)が 上=new1b(1巻の新作) / 下=ex_mid(全巻回収不成立) に割れていた。
   増加分の**全class**から兄弟を集め volumes 1..N + `volume_label`(上巻/下巻)に組む。上(前編)が揃わなければ従来どおり保留。
3. ★**分離器が漢数字の巻表示を読めなかった**: 『寿司銀捕物帖（三巻）』が vol=None で **新作1巻** に分類されていた
   (=単巻先行登録の事故そのもの)。(一巻)(第三巻)(全五巻)十一〜九十九 を読む規則を `_preorder_title_lib` に追加。
4. **題末尾の巻表示**: `_VOL_TAIL` に **上巻/下巻/中巻** と **漢数字+巻** を追加(#介護ロボットが…（上巻）型)。
5. **ラテン混じり題でkana末尾の巻数読みが剥がれない**: 「Code;OSINT コードオシント 1」→kana「コードオシント**イチ**」。
   `kana_tail_trim` に「題のカタカナだけを抜いた文字列との**完全一致**」を第2照合先として追加。
6. **kanaの波ダッシュ**: ヨミ欄でカナに挟まれた〜/～は長音符なので ー に正規化(と〜ふのあわこ→トーフノアワコ→`toofu-no-awako`)。
7. ★**ヨミ一致ゲートが「辞書の英語化」を誤検出**: katakana-english.yml に ロボット:robot を足した途端 slug生成不可(hold)に落ちた。
   janome がヨミ側の長いカタカナ連を1語(未知語)扱いし辞書変換が効かず、題側=robot / ヨミ側=robotto で不一致に見えていた。
   → 題に**実在する**辞書見出し語だけをヨミ側にも切り出して比べ直す第2読みを追加(`_kana_dict_reading`)。
   ★この関数は**左から最長一致で1回だけ**走査すること。単純な replace 繰り返しだと部分一致キーが内側を割る
   (シャーロックホームズ → シャー+ロック+ホーム+ズ)。
8. ★**評論/研究書ゲート**(`_preorder_draft_lib.looks_like_criticism`): 『アトム』と『火の鳥』手塚SFの世界(前川輝光/鳥影社)が
   新作1巻としてドラフト化された。題は漫画作品名を含み `_SCOPE_OUT` を素通りする。決め手は**caption の語彙**。
   判定= ①コミックレーベル(seriesName)が空 ②評論語(読み解く/論じ/考察/作品解説/入門の決定版…) ③caption が自分を漫画と名乗らない、のAND。
   ★③が要る: ②だけだと「グルメコミックエッセイ」「夕暮宇宙船短編集(あとがき/解説付き)」など**本物の漫画**を2件拾った。
   実測=楽天予約2,823件中3件のみ発火し全て真陽性。**deny でなく hold**(人が裁定)。
9. **発売日ドリフトの保留理由が日数差を見ていなかった**: 61日の延期が ±1日の仕様差22件と同じラベル
   「奥付日vs店頭日=変更しない」で保留表に埋もれていた。±2日以内だけ仕様差、それ超は
   「★NDL未更新の疑い= 人が裁定」に分ける(自動適用はしない)。
   併せて `_apply-preorder-date-drift.py` の stems 出力に**末尾改行**を付けた
   (無いと読み手が最終行を落とす= 2026-09-04 に30頁中29頁しか preview へ入らなかった実害)。

### ★2026-09-14 の恒久修正(実踏5型・全部scriptに焼いた)

1. ★**「VOLUME N」/「VOL.N」の巻表示が読めない**(痛覚探偵 通天寺ナツメ […] VOLUME 2 TWO):
   2巻の本が **新作1巻** としてドラフト化されていた(=単巻先行登録の事故そのもの。1巻 9784040763477 は実在)。
   直した箇所は**3つ**で、1つでも欠けると別の形で詰まる:
   ・`_preorder_title_lib.split_title` の A0v(巻番号を読む) ・`_preorder-gen-midfill.py` の `VOLP`
   (**題base→全巻の逆引き**用。ここが読めないと vol1 が by_base に載らず「全巻回収不成立」でhold)
   ・`_preorder_draft_lib` の `_VOL_TAIL` / `_VOL_KANA`(題とヨミから巻表示を剥がす)。
2. ★**括弧付きローマ数字の巻表示**(部長の夜テクが凄すぎて腰が浮きます疼きます（Ⅻ）= 12巻。既存頁は1-11巻在り):
   全角合字 Ⅻ/Ⅺ は **NFKC で "XII"/"XI" のラテン文字**になるため、数字を要求する B0/B/A0 の
   どの規則にも当たらず vol=None → 新作1巻扱い。`split_title` に paren_roman 規則を追加。
   ★**1文字(I/V/X/L/C)は確定せず suspect**・★**括弧付きだけ**を採る。裸の末尾ローマ数字は題の一部
   (エコエコアザラクⅡ/Arc The Lad Ⅱ/聖戦記エルナサーガⅡ/FINAL FANTASY Ⅻ/闘神都市Ⅲ/ダイヤのB!! act Ⅱ/Bounty XXX
   = 本番7頁で実在)なので**触らない**。この7頁で負テスト済み。
3. ★**ヨミ末尾の巻数読みが剥がれない**(聖弁護士の罪と罰→ヒジリベンゴシノツミトバツ「イチ」/
   カメの足でポップステップ「イチ」/ 100万分の1ルクス→…ルクス「ジョウ」が preview まで通った):
   `kana_tail_trim` は基底題の装置読みとの一致が頼りなので、当て字(聖=ヒジリ)やラテン混じりだと不発。
   → `_preorder_draft_lib.strip_kana_known_vol(kana, vol, part, base)` を新設し、生成器2本に結線。
   **その巻の番号が既知のときだけ**末尾の巻数読み(イチ/ニ/…/ジョウ/ゲ/ダイNカン)を落とす。
   ★偽陽性ガード= **題そのものの読みが同じ尾で終わるなら触らない**(史上最強の弟子ケンイチ型)。
   ★比較は**ローマ字化してから**行うこと(`_letters("イチ")` は空文字を返すので、素で endswith すると常に真になり全件不発)。
4. **コンビニ/再録レーベルのゲート追加**: `ポケットワイド`(リイド社SPコミックス=ゴルゴ13のテーマ別再録。
   2026-09-02 に golgo-13-shorty 等を drop 裁定済) / `Coinsアクション`(双葉社コンビニ版。2026-09-07 に
   クレヨンしんちゃんパニック! を deny 済)。★このゲートは**続巻判定より後**に居るので、既存頁の続巻は
   従来どおり zokkan に流れる=**新規頁化だけ**を止める。
5. ★**CONTINUATION行の種4転送は `scripts/_preorder-transfer-continuation.py`**(新設)で行う。
   series_keys逆引き / 同ISBN既登録 / 同巻番号既在 / covers追記 を `_preorder-apply-zokkan.py` と同実装で持つ。
   手で yml を書くと series_keys を取り違える。
   ★**転送先の頁に源が無いことがある**: `data/manga` にも `data/seeds/source-pages` にも無い頁は
   `promote --only` が対象外にする(=種4を足しても出ない)。その場合は `source-pages/` に
   `slug/title/title_kana/_skey/_note_origin` の stub を置いてから反映する。
   ★**preorder-pages頁**(種2未収載)は series_key が引けない=**種4不可**。seed直接追記が正規経路
   [[preorder_page_zokkan_direct_append]]。
6. **publisher未登録で索引skip**(=「検索に出るのに404」)は **deny でなく登録**で直す。
   別名追加は★**ISBN出版者記号の一致を確認してから**(秋水社=86778 が既存 shuusuisha-hakkoumoto の頁6冊と一致)。
   新社は `publishers.yml` に新キー(傍流堂=911641 → bouryuudou)。

★辞書追加は**本番の綴り慣行で裏取りしてから**入れる(索引を数える)。実測:
addict 4件/adikuto 1件・robot 47/robotto 2・deep 28/diipu 0・abyss 13/abisu 0・sherlock 11/shaarokku 0・holmes 28/0・sketch 13/0。

### ★2026-09-24 の恒久修正(巻表記5型・3か所すべてに焼いた)
楽天題の **巻ノN/巻之N/其ノN(漢数字可)・(第N集)/(N集)/第N集・(v.N)・(N(副題))** が読めず vol=None
= 既刊作品の続巻が**新作1巻として別頁化**されうる穴(当世幻想博物誌（巻ノ1）で発覚。充填側 parse_vol と同時是正)。
- ① `split_title` の **B0m**(matched=`marker_ext`)② `_preorder-gen-midfill.py` の `VOLP`(漢数字は `_kanji_int`)
  ③ `_preorder_draft_lib` の `_VOL_TAIL` / `_VOL_KANA`(ヨミ実測= 巻之五→「マキノゴ」「カンノサン」。★「ソノN」は剥がさない=題側の「その六」と揃わない)
- 検算の型: 楽天ローカル種37.3万件で新旧を突合 → 旧で決まっていた結果の変化は**7件(全部 suspect→確定 か 部分剥がし「巻の」→全剥がしの改善)**、
  新たに読めた 2,814(split)/2,822(VOLP)/2,820(_VOL_TAIL)/27(_VOL_KANA)。★規則を足す時は必ずこの突合を回す。
- 過去の巻き込み = **0件**(本番題・副題・予約保留に該当なし。題に表記を含む本番頁は『其の七の者』=本物の題だけ)。

### ★2026-10-03 の恒久修正(実踏6型・全部scriptに焼いた)
1. ★**副題の開き「〜」がヨミに長音符「ー」で残る**(光の庭〜調香師と失われた香り〜 → ヒカリノニワ**ー**):
   `clean_kana` が「カナに挟まれた〜=長音」の正規化を副題差し引きより**前**にしていた。副題が分離済みなら
   ヨミ側の**対の〜X〜(+後続巻数)を先に落とす**。楽天予約4,025件で新旧突合=変化41件・全て改善(悪化0)。
2. ★**題以外に出るscope外**(`_preorder_draft_lib.scope_out_rec`・hold): 題の「グラフィックノベル」(翻訳)/
   レーベル欄の「ムック」(遊☆戯☆王ジャンプ=集英社ムック)/ captionの「アニメコミックス化」(コナン エピソードZERO)。
   実測8件発火・全て真陽性。
3. ★**1・2巻同時発売の新作で2巻が黙って保留**(イジめてイジられて/カノジョは俺が嫌いらしい/私の夫と結婚して):
   1巻=new1・2巻=ex_mid(全巻回収不成立)に割れていた。gen-preview が増加分の同題+著者+出版社の
   **連番(2,3…途切れるまで)**を同じ頁に入れる。midfill は既にドラフト化済みのISBNを作らない(二重頁ガード)。
4. **書影seedを1件も引けていなかった**: covers.jsonl.gz の列名は `cover_url` なのに生成器2本が `url`/`cover` を読み、
   全件None→毎回楽天live照会で埋めていた(書影自体は正しい=実害は余分なAPI)。
5. `_apply-preorder-date-drift.py`: NDL単発429で traceback 停止 → 3→10→30→90秒の吸収を追加。
   ★**`--apply` 2回目で override 台帳に同じ行が二重追記**(監査TSVを取り直さないと同じ候補が残る)→ (isbn13,date) 既在は書かない。
6. ★**`--help` を解さず本体が走る**(apply-zokkan を `--help` で誤実行→ zokkan-touched.json を空で上書き):
   引数解析の無い予約系10本に `-h/--help` ガード(docstringを出して終了)。
- slug裁定の型(今日29件rename): 当て字ヨミ(愛焦がれ=アコガレ→akogare)/ 音読み数詞は算用数字(5回→5-kai)/
  人名かな(ありす・ゆきと)/ 動詞活用(デレる→dereru)/「バグ」は本番慣行が俗語bagu(距離感がバグってます型)=英語化しない。
  ★LONG_CHECK は「情報」だが今日は12件中7件が語中切れ=**毎回全件目で見る**。

### ★2026-10-08 の恒久修正(実踏9型・全部scriptに焼いた)
1. ★**固定頁(edition-overrides)は種4を読まない**: 無敗のふたり6・Kiss me crying 6・聖女に嘘は通じない7・チンチンデビル6・
   罪と罰のスピカ8・最強出戻り中年冒険者3 が 9/14〜10/3 に種4へ入ったまま頁に出ていなかった(#36 FROZEN)。
   `_preorder-apply-zokkan.py` が override の巻の並びへ**直接追記**(通常版1つ・同ISBN/同巻番号なし・巻連続 max+1..+3・
   出版社一致・発売日順。記帳=edition-fix-changelog op=override_zokkan_append)。種4に既に在る巻も固定頁なら毎回ここを通る。
2. ★**canonical頁は override より後に editions を組み直す**= override 併用 or open_tail 無しの頁は種4でも override でも出ない。
   apply-zokkan は黙って種4に入れず**保留簿「canonical本体へ手で追記」**に出す → `python scripts/_canonical-append-volume.py
   <stem> <巻> <isbn13> <日付> --why "根拠"`(新設。連番・ISBN未使用・日付順ゲート/3行差し込み+読み直し検算/記帳)。
   ★ゴルゴ13は override(通常版1-220)が残っていて open_tail が効かず毎巻手で足していた → 2026-10-08 ユーザ裁定で override を外し
   文庫版を canonical の extra_editions+suppress_types で固定(外す前後で頁は完全一致)= 以後の新刊は種4→末尾追随で自動。
3. **続巻経路にも非漫画ゲート**(頁題に無い語だけ= ハンドレッドノートの「ノート」は止めない): ドラミちゃん かわいいポスターコレクション2 が
   頁『ドラミちゃん』の2巻として続巻判定された。除外語に `ポスター(コレクション|ブック|BOOK|BOX|大全)`。
4. ★**分離器の穴2型**: 「（下巻）」(巻が括弧の内側=＃介護ロボット…（下巻）が新作1巻に)/「N（コミックス）」(酔っ払い令嬢…3（コミックス）が新作1巻に)。
   split_title・midfill VOLP・`_VOL_TAIL`/`_KANA_NUM_TAIL` の3か所。楽天ローカル36.7万題で突合=None→判定 622題のみ(既存判定の変化0)。
   ★「（ラーメン編 上巻）」型は題が「…(ラーメン編」と半端に切れるが、従来から(上)形で97題同じ = 読まないと下巻が新作1巻に落ちる(悪化)ので許す。
5. ★**著者名の表記ゆれで続巻が途中巻/保留に落ちる**(⑤次マッチ新設): 常盤ギヨ⇔常盤魚 / saku⇔saku漫画家 / 和田フミ江⇔和田フミエ /
   ふなつかずき⇔ふなつ一輝 / 河尻みつる⇔河尻 / 著者欄末尾「ほか」(風都探偵21)。題が緩和キーで一致し著者が「似ている」
   (前方一致/共通の先頭2字以上)候補が**ちょうど1件**+**巻連続**の時だけ。@COMIC尾も畳む(最弱テイマー…＠COMIC 第9巻)。
   今日の4冊+過去の保留に埋もれていた12冊=16冊回収(全部 同じ出版社・同じ人を確認)。
6. **版違いの途中巻は別頁を作らない**: 完全版/新装版/愛蔵版/復刻版/オリジナル版/Perfect Edition の途中巻(続巻判定で頁が見つからないもの)は
   途中巻回収に回さず保留(佐武と市捕物控〈完全版〉3 / エロイカより愛をこめて Perfect Edition 1〜8 / 地球を呑む[オリジナル版])。
7. **新作の保留ゲート3種**(捨てずに保留簿へ): 画集レーベル(seriesName 原画集/イラストブック)・題の ART WORKS(ラムネ瓶 raemz ARTWORKS)/
   著者「…ほか」+巻数なし+紹介文なし=アンソロジー疑い(FLOW GLOW / スペリオールμ BIBLE)/
   紹介文「シリーズ第N弾」=頁の無いシリーズの途中の本(心霊浄化師 神楽京 魂の狩人=第9弾=単巻先行の禁止)。
8. **上下巻ラベル**: 上巻だけ先に頁化された予約頁(巻1・ラベル無し)へ下巻が来たら、巻1にも「上」を付けて揃える(頁の既存の書き方に合わせる)。
9. ★**`_promote-bulk-v2.py --dry-run --only …` は予約頁2,318頁を `data/manga.dryrun/`(git追跡ディレクトリ)へ書き出す**
   (予約合流は --only を見ない)。試し生成をしたら未追跡の新規ファイルを消し、追跡ファイルは `git checkout` で戻す。
10. ★**ユーザ裁定(2026-10-08)**: ①発売日ドリフトの「NDL未更新の疑い」は楽天を採る(`_apply-preorder-date-drift.py` に焼いた・台帳 src=rakuten-over-stale-ndl)
    ②題に Perfect Edition /〈完全版〉/[オリジナル版] が付く本は**既存頁の別版**= 別頁を作らず `data/seeds/extra-editions.yml` で版タブを足す
    (エロイカより愛をこめて Perfect Edition 1-8 / 佐武と市捕物控〈完全版〉1-3 / 地球を呑む[オリジナル版])。分類器は版違いを保留簿へ出す=そこから手で足す。
- slug裁定の型(今日20件rename・辞書12語): **バイバイ=baibai**(本番8頁の慣行=英語化しない)/ 死に戻り=shinimodori(多数派)/
  ★**ファンクは辞書に入れない**(「ファンクラブ」を funk-love に割る)= 頁1件だけ直す / 衝突suffixは姓だけ(melodrama-onohama2026)/
  読みが違えば衝突でない(B.B=ビービー vs B＆B=ビーアンドビー → b-and-b)。

### ★2026-10-13 の恒久修正(実踏13型・全部scriptに焼いた)
1. ★**題末尾の裸数字で続巻が理由付き skip に埋もれる**(分類器 ⑥次マッチ新設): 記号直後「…手に入りました！4」/
   数字+空白+数字「三重県津市西区平山町3-15-7　2」は分離器が巻と読まない(ワイルド7型を守るため=分離器は触らない)。
   「裸数字末尾=続巻疑い」skip に落ちたまま誰も適用せず、頁が更新されていなかった。数字を外した題が頁と一致+
   著者overlap+巻連続(頁max+1..+3)の候補が**ちょうど1件**の時だけ続巻へ。当日3冊+過去の埋もれ14冊=17冊回収。
   ★分類をやり直す時は**先に `_exists.py --build`**(ISBN索引が古いと、適用済みの続巻が巻連続ゲートで外れて
   途中巻(ex_mid)へ落ちる=二重頁の元。実際に20冊が ex_mid へ動いた)。
2. ★**直結の「上巻/中巻/下巻」**(それゆけ!! 魔界学校上巻 / 同 下巻(完)): 空白も括弧も無い形を読めず、同日発売の上下巻が
   新作1巻×2に割れた。**4か所**= split_title(D2)・`_VOL_TAIL`・gen-preview の `_JOGE_RE`(ここが抜けると1頁にはなるが
   巻ラベルが付かない)・midfill。裸の直結「上/下」は読まない(屋上型)。「上巻＋下巻」セットは読まない。
   楽天ローカル34.9万題で突合=変化18題・既存判定の変化0。
3. ★**最終巻の印「(完)」**(スクウェア・エニックスの楽天題「…（2）(完)」): `clean_title` が何も剥がせず題に「(2)(完)」が残り、
   兄弟キーも合わず**同日発売の1・2巻が別々**(1巻=新作・2巻=全巻回収不成立で保留)になっていた。clean_title と
   midfill の split_vol で先に落とす。突合=685題が改善(悪化0)。過去の巻き込み=本番2頁の題に残っていた(是正済)。
4. **ヨミ尾の巻数読み(ラテン題)**: 「BRAIN ALIVE　1」→ブレインアライブ「イチ」。ラテン題+空白+1 は分離器が巻と確定しない
   (_vol=None)ので、題側が剥がした末尾数字を巻番号として `strip_kana_known_vol` に渡す(gen-preview)。
5. **再録セレクションのラテン表記**: 「松本あやかSelection」(ぶんか社コミックス=作家別の再録)。SCOPE_BAN はカタカナの
   セレクションだけだった → 題末尾の `Selection` を追加。
6. **`--isbn` 再生成で made 一覧が上書きされる**: 保留分だけ再生成すると最初の生成分が一覧から消えていた → 足す。
7. ★**rename の kana-pending 同期が0件のまま黙って通る**: 行末がCRLFとLFの混在(生成器=Windowsのテキスト追記でCRLF、
   照合器=LFで全行書き戻し)だと「CRLFが在ればCRLFで割る」が効かず json で読めない。混在でも読むよう是正。
   ★**`_verify-kana-pending.py`(手順8)が走っている間は rename しない**= 照合器は開始時の全行を最後に書き戻すので、
   途中の slug 更新が消える。手順8 を終えてから 10.5 の rename に入る。
8. `_reflect-targeted.py` の add 一覧に `data/tameshiyomi-map.json`(3c の生成物)が漏れていた → 追加。
9. ★**作画交代で続巻が途中巻の保留に埋もれる**(分類器 ①'次マッチ新設): 勇者パーティーを追放されたビーストテイマー13
   (茂村モト→益田学昭)/ 服飾師ルチアはあきらめない7(臼土きね→彩綺いろは)は、楽天の著者欄と頁の authors が1人も重ならず
   ex_mid →「全巻回収不成立」「楽天ヨミ無し」で保留。頁の**原作者(索引 original_authors)**との重なり+題の完全一致+
   巻連続+候補1件で続巻にする。当日2冊+過去の埋もれ4冊。★原作者一致を**先頭セグメント一致(③)には使わない**=
   派生シリーズも原作者は同じ(試したら Fate/Grand Order -Epic of Remnant- と Re:ゼロ 第四章 が本編頁の続巻に誤判定された)。
   ★**ex_mid の保留(全巻回収不成立・ヨミ無し)は、本番化の前に `_exists.py --title` で既存頁が無いか1行ずつ確かめる**
   (今日は push の後に気づいて追いの反映になった)。叢書名が前に付く型(東方Project二次創作シリーズ 紅魔館の女たち3)は
   機械化していない= ここで拾って `_preorder-transfer-continuation.py` で転送する。
- ★NDLが連続429/タイムアウトの日は、**手順8の残り・10.6の適用・B を見送る**(NDLを使わない工程は全部進める)。
  10.6 の監査(live不要)は回して芯の件数だけ報告し、適用は次回。
  ★**NDLが戻ってからの続き(「ndl続き試して」)**= 手順8 → 10.6(dry-run→--apply→反映)→ B の順に**1本ずつ**(並走させない)。
  同日の夜に実施した結果(2026-10-13): ヨミ照合 確定49・偽陽性12・残33 / ドリフト適用1 / B=続巻10冊+新作1頁。
10. **NDLの間隔鍵が道具ごとに別だった**: `_apply-preorder-date-drift.py` だけ鍵が `ndlsearch.ndl.go.jp`(他は `ndl`)で、
    ヨミ照合と重なるとNDLから見て倍速になる。`ndl` に統一。NDLを叩く道具を足す時は `_rate_gate.wait("ndl", 1.3)`。
11. **ヨミ照合の「NDL未収載」にタイムアウトが混ざっていた**: NDLが遅い日は1件30秒で落ちた分も「未収載」と表示された。
    今は「照会失敗 N」を別に出す。★**照会失敗が出たら同じコマンドをもう1回**(2回目で15件が確定した)。
12. ★**B の「既存作の巻」(`--plan` の A=既存頁補完候補)は `_backward-apply-existing-vols.py <年>` で足す**。手順書に無く
    誰も回していなかった= NDLに納本済みなのに頁に無い続巻が溜まっていた(猫ピッチャー20・失格紋の最強賢者36(完)・
    キャットニップ5 など10冊。楽天題が直結数字/(完)尾/副題+裸数字で予約側の分類器から漏れた型)。
    `--dry` で適用行の楽天題を目で見る → 実行 → `a-touched.json` を `_reflect-targeted.py --only … --commit-only`。
    特装版ゲート(楽天題)を追加= シャニマス コヒーレントライト(5)「CD付き」は頁に通常版5巻が無く、同番号既存(V)では止まらなかった。
    保留は `backward-<年>-a-holds.tsv`(V=同番号既存は特装版/新装版が大半=そのままで正)。
13. ★**NDL新着(B)の掲載可が、予約側の保留(requeue_hold=過去に見送った途中巻)と同じ作品のことがある**(座頭市物語ノワール:
    1巻は楽天の手元データが壊れていて[発売日2031年・ヨミ欄が漢字]見送り、2巻は「1巻が手元に無い」で保留のまま)。
    その時は B の `--emit` でなく**予約側の生成器**で出す: `_preorder-gen-midfill.py --isbn <保留巻のISBN>`
    (`--isbn` 指定時だけ requeue_hold からも拾うようにした)→ ジャンル → レビュー → `_preorder-productionize.py --slugs <slug> --keep-preview`。
    ★B の `--emit` は著者を「, 」で繋がった1人として書き、役割も既定で埋める(=予約側の生成器より粗い)。予約記録がある作品には使わない。
    B の掲載可で caption が空のもの(発売直後)は従来どおり保留。アメコミ翻訳は `preorder-deny.jsonl` へ(次の `--plan` から候補に出ない)。
- slug裁定の型(今日39件rename・辞書11語): 陽キャ=youkya・陰キャ=inkya / 騎士団長=kishidanchou(本番14対5)/
  メーワク=meewaku(本番2頁の慣行=meiwakuにしない)/ ギャル=gal(本番78)だが辞書には入れない(ギャルソンを割る)/
  スピンオフは本編頁の綴りに揃える(鍋に弾丸…Transit=nabe-ni-dangan-o-ukenagara-transit。ヨミの当て字タマでも本編がdangan)/
  ヨミが楽天・NDLとも欠けている時(あとで→…アト / ヘンヘン)は**かな→カナの写しだけ**直す(漢字の読みは足さない)。

### ★2026-11-11 の恒久修正(実踏3型・scriptに焼いた)
1. ★**裸の「N巻」が題から剥がれない**(一迅社の楽天題「…悪くもない？1巻」「死神と令嬢　2巻」「緑の指を持つ娘〜…〜　1巻」):
   分離器(split_title)は巻を読めていたのに、`_VOL_TAIL`(題の掃除)と midfill の `VOLP`(題base→全巻の逆引き)に
   「第」も括弧も無い **N巻** が無かった。新作は題に「1巻」が残って slug生成不可、2巻は基底題が合わず「全巻回収不成立」で保留。
   2か所に追加(直前が 数字/全/既/・/〜/- の時は読まない=「1・2巻」「22.5巻」「全10巻」)。
   楽天ローカル34.6万題で突合=変化1,390題・全て改善。★過去の巻き込み=予約頁3頁の題に「1巻」が残っていた(是正済。
   うち shinigami-to-reijou-1-kan は slug にも入っている=改名はユーザ確認待ち)。
2. **題の途中のカナ括弧が題の一部の型**(恋する（おとめ）の作り方 (13) ⇔ 頁「恋する〈おとめ〉の作り方」):
   緩和キーが楽天側の（おとめ）をルビ注記として落とし、頁側は括弧だけ外すので食い違っていた。
   分類器④に `norm_loose_keep`(括弧だけ外して中身を残す)を第2キーとして追加(ゲートは同じ=候補1件+巻連続)。
3. **改名した著者**(MUJIN -無尽ー 15 = 崗田屋愉一 ⇔ 頁の著者 岡田屋鉄蔵)は機械化していない=
   ex_mid 保留を `_exists.py --title` で1行ずつ確かめる手順(2026-10-13 の9)で拾い、`_preorder-transfer-continuation.py` で転送する。
- slug裁定の型(今日15件rename): ★**ヨミ基点の作り直しが漢字語の読みに辞書を当てる**(廃嫡=ハイチャク→**high**-chaku /
  配達屋=ハイタツヤ→**high**-tatsuya)= 出たら手で直す(辞書の「ハイ」は消さない=ハイスクール等で要る)/
  ガラス=glass(本番46対16。辞書には入れない=鶏ガラスープを割る)/ 東京=tokyo(268対8)/ モナムール=mon-amour /
  ゴッドマザー=god-mother(本番 god-mother-no-musuko)/ 〜かた は連結が慣行(shitsukekata 16)だが15字超の塊は割る(nekashitsuke-kata)/
  全題が78字以上の時は読点までの本編句で切る(seijo-shoukan-ni-makikomare-mashita)。
- 出版社 A3(re:belle comics)は新キー `a3`(ISBN出版者記号 89219 は風濤社と同じだが同一実体の確証なし=別名にしない)。

### ★2026-11-14 の恒久修正(実踏3型)
1. ★**著者欄の出版社注記で著者が割れる**(東夷(ファンタジア文庫/KADOKAWA刊) → 「東夷(ファンタジア文庫」「KADOKAWA刊)」の2人+著者ヨミが1つずつずれる):
   生成器2本の `author_names` が注記の中の「/」で割っていた。分割の前に `(…刊)` を落とす+「キャラクター原案」の前置きも落とす。
   「伏（龍）」型の筆名は 刊) で終わらないので残る。全角「／」の注記は割れずに名前へ付いたまま頁化されていた=過去の予約頁10頁を是正済
   (preorder-page-fix-changelog op=author_name_strip_publisher_note)。
2. ★**extra-editions.yml の巻には release-date-override が効かない**(tu-casa: ドリフト適用が「seed直接更新」と出ても頁の日付は動かない)。
   10.6 の適用後、対象が版タブ(extra-editions)の巻なら **extra-editions.yml 本体の release_date を直す**(適用後に頁の日付を1件ずつ検算する)。
3. **同題・同著者の他社再刊は版タブへ**(王の庭 上下=朝日新聞出版→KADOKAWA あすかコミックスDX。tu-casa の先例どおり extra-editions・
   label「新装版(KADOKAWA 2027)」・上下は volume_label)。続巻保留の「同巻番号N既在」が1巻から並んでいたらこの型。
   ★白泉社 楽園コミックス → リイド社 蒼天コミックスの全巻再刊(微熱空間/ぱらのま/衒学始終相談/メジロバナの咲く/Spotted Flower)は裁定待ち(2026-11-14 報告)。
- slug裁定の型(今日41件): アラサー=arasa(本番19対2)/ リアル=real(34対0)/ ヴィランズ=villains / 異文化同棲=ホームステイ(楽天ヨミの当て字)→homestay /
  深夜0時=shinya-0-ji / 家系(ラーメン)=iekei(楽天ヨミ。家系女騎士は kakei)/ 続編は本編頁の綴りに揃える(misutaa-marou-blue-after-the-rain)/
  alias と衝突したら -姓+年(ryuji → ryuji-kaneko2027)。

### ★2026-11-25 の恒久修正(実踏3型)
1. ★**題末尾の「〜N」「(コミック)N」が剥がれない**(“愛されない運命”…〜時戻り王妃の二度目の結婚〜1 / 学園一かわいい後輩の…。（コミック）1):
   `_VOL_TAIL` に2規則(閉じ〜直後の数字=直前が数字/〜でない時だけ・(コミック)+任意の数字)。楽天累積8,871題で突合=変化114題・悪化0
   (「本宮ひろ志漫画大全集 001〜008」は読まない)。過去の予約頁4頁の題に残っていた(是正済・preorder-page-fix-changelog op=title_strip_vol_residue)。
2. **固定頁(edition-overrides)への手動転送は種4では出ない**: `_preorder-transfer-continuation.py` は種4にしか書かない。
   転送先が overrides 固定頁なら巻の並びへ直接追記(記帳 edition-fix-changelog op=override_zokkan_append)。★転送後は**頁に巻が出たかを必ず数える**。
3. **星海社 → kodansha の別名**(星海社COMICSのISBNは講談社の出版者記号06)。publisher=null で索引skip になっていた。
- ★未対応= 本番の予約頁 `ryuujin-koutei-to-himitsu-no-tsugai-no-chouhi-fukaai-o-sosogare-yotsug` はヨミに「ブンサツバン」= 分冊版(非掲載が基本)。頁dropはユーザ確認待ち。

### ★2026-12-03 の恒久修正(実踏3型)
1. ★**ヨミ末尾の「…ンカン」が巻読みとして削られる**(14歳の裁判官→「ジュウヨンサイノサイバ」/ドカベン 14巻→「ドカベ」/微熱空間→「ビネツ」):
   `_VOL_KANA` が数詞を**文字クラス** `[イチニサンヨン…]+カン` で書いていたため「ン」1字に当たっていた。数詞を**語の選択**
   (`_VOL_NUM_WORD`)に直した。楽天予約6,362ヨミで新旧突合=変化19件・全て改善(悪化0)。過去の予約頁の巻き込み=0
   (題末尾が 官/館/間… でヨミが カン で終わらない頁を走査)。
2. **完全版が新作1巻としてドラフト化**(ご注文はうさぎですか? Complete Blend 1〜6): 2026-10-08 裁定どおり既存頁の版タブ
   (`extra-editions.yml` type=kanzenban)へ入れ、ISBN を preorder-deny(理由=実体が別頁へ移った)に積んでドラフト除去。
   ★midfill が拾った回収巻は**巻番号が欠けていた**(3巻が抜け 1,2,4,5,6)= 版違いを midfill に流すと番号が壊れる。
3. **ex_mid 保留に既存頁の続巻が埋もれる型が3件**(BlackSheep 3 / 人外カルテ 2 / 永久機関シマエナガ ろっぱいめっ!):
   2026-10-13 の9の手順(`_exists.py --title` で1行ずつ)で拾った。シマエナガは種2で「さんばいめっ!」が欠け以降の巻番号が
   1つずつずれていた= overrides で1-6を固定。人外カルテは予約頁の題が「人外カルテ1」(巻番号残り)= 題/ヨミを是正
   (★slug `jingai-karute-1` の改名はユーザ確認待ち)。
- `edition-overrides.json` を書く時は **`json.dumps(d, ensure_ascii=False, indent=1)` + 改行は既定(CRLF)**。
  `newline='\n'` で書くと全行差分(1.2万行)になる。

### ★2026-12-06 の恒久修正(実踏)
1. **句点直後の巻番号「。N」が題に残る**(乙女ゲームの悪役貴族に転生したので、…買ってみた。1): `_VOL_TAIL` に `(?<=。)\d{1,3}` を追加。
   楽天累積9,258題で突合=変化30題・全て改善(悪化0)。全角ピリオド「．」は Vol．N があるので含めない。★midfill の `VOLP` には未追加(「…。2」の続巻が全巻回収不成立に落ちたら追加する)。
2. **zokkan_hold に新シリーズが埋もれる**: 史上最強の弟子ケンイチ2 〜達人編〜(1-3・2026-08〜)が本編頁の「同巻番号既在」で保留のまま頁なし。
   `_preorder-gen-midfill.py --isbn` は zokkan_hold を拾わない= 新規登録が要る(2026-12-06 報告)。

### ★2026-12-11 の恒久修正(実踏3型)
1. **英字題の後ろのヨミ注記【カナ】が題に残る**(THE A-MEN【ザ ア メン】（1）): `clean_title` で「英字の直後・中身がカナ/空白/中黒だけの【】」を落とす。
   ★【テイム】【パリイ】【ダンジョン】のような題の一部は残す(最初は広く書いて21題を壊しかけた=楽天累積9,700題で突合して絞った。変化1題)。
2. **英字副題の読みがヨミに残る**(街ブラJOKER〜Discover The Next Gotham〜 → マチブラジョーカーディスカバーザネクストゴッサム): 英字は機械読みで差し引けない。
   `clean_kana` で楽天ヨミの空白(語境界)を使い、副題の語数ぶん末尾の区切りを落とす。★落とす区切りが全部カタカナ・残る側に英字が無い時だけ
   (ヨミ欄に英字のまま入った デュエル・マスターズGT3 / ホロライブ学園 特装版 を壊した=当日3,283件で突合して絞った。変化2題)。
3. **回収巻の発売日が黙って空になる**(とりあえず、ヤりましょう2): `real_cover_and_date` が楽天照会の例外を握りつぶしていた → 標準エラーに★を出す。
   生成後チェックリストの DATE 欠けは手元の楽天キャッシュ(`_lookup.py --isbn`)で埋める。
- ★`_reflect-targeted.py --commit-only` の `git add` が .git への書込拒否(Permission denied)で落ちても「完了」と出ていた(続巻81頁が未commit)。
  何もステージできなければ exit 7 で止まるようにした。★反映の後は `git status` で未commitが残っていないかを見る。
- NDL が一日中429の日 = 手順8の残り・10.6の適用・B を見送り(既定どおり)。10.6 の監査だけ回して芯の件数を報告。

### ★2026-12-14 の恒久修正(実踏3型)
1. ★**途中巻の全巻回収が同名の別作品を拾う**(ネリヤカナヤ: キリエ/KADOKAWA 2027 の2巻に、朱鱶マサムネ/メディアックス 2008-09 の
   同名作の1・3巻が題の一致だけで回収され、12/11 に別作品の混ざった頁が本番に出た)。midfill は題base→巻の逆引きしか見ない。
   `_preorder-gen-midfill.py` にゲート: **出版者記号の違う回収巻**が ①予約巻より後の番号に居る ②予約巻の年と6年以上離れる、
   または ③巻順に発売年が2年以上さかのぼる → 保留(人裁定)。★記号の違いだけでは止めない(同じ社が新記号に移るのは普通=
   既存 ex_mid 785頁中84頁)。既存785頁で発火は当の1頁のみ。頁は是正済(preorder-page-fix-changelog op=foreign_volume_removal)。
2. **楽天の限定特典つき商品の題**(【楽天ブックス限定デジタル特典】国際線外資系CA、 カフェ店長になる(描きおろし画像データ…)):
   `clean_title` が先頭の【楽天ブックス限定(デジタル)特典】・末尾の特典説明(入れ子の括弧ごと)・読点のあとの空白を落とす
   (この前置きの題だけ。楽天累積9,711題で突合=狙いの21題だけ変化)。
3. **slug生成不可で保留した新作を翌日以降に出す道が無かった**: 分類は「再投入(requeue_hold)」になり new1a/new1b に載らない。
   `_preorder-gen-preview.py new1a|new1b --isbn …` が requeue_hold の「再投入=new1a/new1b」も拾うようにした(midfill の --isbn と同じ形)。
- ★**手動slugで「手動slug衝突」が出たら既存頁の続巻を疑う**(重婚なんてお断り! 3巻: 楽天予約題に巻番号が無く[既刊は（1）（2）付き]
  新作扱いで保留されていた。書影の「03」「ついに完結!」で確認 → `_preorder-transfer-continuation.py`)。
- ★**捏造でなく保留**: 楽天に紹介文もレーベルも無く漫画か確かめられない新作(全ての道はたまに通ずる/鳥影社)はドラフトから外す
  (preview・drafts・made一覧・kana-pending)。drafts から消すと次回から「再投入」で保留簿に残る=紹介文が付いたら拾える。
- 書影の「原作 / 漫画」表記は著者役割の根拠になる(国際線外資系CA… = 原作 Ryucrew・漫画 くもやあきこ → writer / artist)。

### ★2026-12-19 の恒久修正(実踏3型)
1. ★**集英社の楽天ヨミ「…／1」でヨミ末尾に「/」が残る**(天才姉妹・闇捨て穴・SATANICA 等10頁): `clean_kana` が数字だけ落として / を残していた。
   スラッシュ+巻数の尾を先に落とし、記号除去に「」『』も足した。楽天予約6,010ヨミで突合=変化85件・全て改善(/ 79・かぎ括弧6)。本番の予約頁に巻き込み0。
2. **閉じかぎ直後の巻番号**(「ねえ、俺だけにして？」1): `_VOL_TAIL` に `(?<=[」』])\d{1,3}`。楽天累積1万題で変化1題・本番題に該当0。
3. ★**長題のslugが2語に切れる**(異世界では子どもができるとわかり、…してみた話 → `isekai-de`): ヨミ基点の作り直しで助詞分割がずれ
   (では の ハ を「先頭1文字は助詞にしない」で飛ばし末尾ハナシの ハ まで飲む)60字の塊ができ、70字カットが塊ごと捨てた。
   `make_slug` がカット**前**に15字塊を見て、塊ならヨミ基点を採用しない(題基点のまま)。
- 紹介文もレーベルも無い新作は、著者が「原作/作画」2人+巻1+コミックのISBN帯(978404972…=角川コミックス・エース)なら漫画として通した(錬金術師のハンドメイド)。
  著者が原作者+1人でもISBN帯が漫画と言えないもの(高野聖/赤井千歳・泉鏡花)は外した。

### ★2026-12-21 の恒久修正(実踏)
1. ★**副題の機械読みが途中でずれるとヨミに副題が丸ごと残る**(最恐呪物令嬢 〜彼女は呪物を愛しすぎている〜:
   愛し=楽天アイシ/機械イトシで 3/4 一致が効かず → slug も漢字誤読 sai-osore に落ちた)。`clean_kana` に第3の差し引き=
   末尾から副題読みと同じ長さ(±2)の位置で先頭の半分以上が一致し、★**その位置が楽天ヨミの空白(語境界)の直後**の時だけ切る
   (空白の裏付けなしで試したら「ジュジュツカイセン/」型の半端切れが出た)。副題付き887題で突合=変化19題(汚染3が直り・従来hold16が通る)。
   ★本番の予約頁 `puchi-hontouni-ata-yukaina-hanashi-sai-osore-shinrei-hiken-sp` も 最恐=sai-osore の同型(改名はユーザ確認待ち)。
- ★**手順8(ヨミ照合)の実行中に生成・rename をしない**の再確認: 照合器が最後に全行を書き戻すので、走行中に `--isbn` 再生成した
  新作の kana-pending 行が**消えた**(rename の slug 更新も戻った)。照合後に1行ずつ数えて足し直した。
- ex_mid 保留から既存頁の続巻3冊(カイジ文庫版8-9・病弱な悪役令嬢7)を `_exists.py --title` で拾い転送(2026-10-13 の9の手順どおり)。

### ★2026-12-24 の恒久修正(実踏4型)
1. ★**続巻を1回逃すと永久に埋もれる**(U149 5〜19・After20 5〜18・テムパル 3〜6・ドローイング 21〜22 が 8〜12月の間出ていなかった):
   続巻判定は「頁の最大巻+1〜+3」だけを認めるので、逃すと差が開いて「裸数字末尾」skip か再投入(requeue_hold)に落ちたままになる。
   `_preorder-sibling-sweep.py` が楽天予約の累積(harvest-history)で「同じ題+同じ出版社の本が既に1頁に載っている」時に、
   最大巻+1から途切れず続く範囲を候補に出す。初回=当日分を除き75冊(うち予約頁の2巻が多数)。適用= classified.json の zokkan だけを
   候補に差し替えて `_preorder-apply-zokkan.py`(★終わったら classified.json と zokkan-touched.json を元に戻して合わせる)。
   deny と特装版は候補に出ない。canonical 頁は `_canonical-append-volume.py`、overrides の新装版タブは手で追記。
2. **再刊レーベルの続きが通常版に混ざる**(スリースター 2〜・Forward! 4〜・今どきの若いモンは 7〜 = Cygames の再刊が、小学館/一迅社の通常版の続きに付いた):
   続巻の出版社が通常版と違い、同じ出版社の1巻が別に出ていれば再刊。種4の edition_type を shinsoban・edition_label「Cygames版」・imprint にして版を分ける。
3. **「全巻回収不成立」は楽天の題検索1回で揃うことが多い**(Cygames の7作・純潔の男装令嬢騎士・ギルドの雑用係・恋愛は来世・溺れる熱): 回収は手元の
   `isbn-title-map.json` しか見ない=1巻が予約収集を始める前の発売だと揃わない。当日の ex_mid 保留は `rakuten_live_retry(env,title=…)` で全巻を確かめ、
   題を map に足して `_preorder-gen-midfill.py --isbn`。★同題の小説(ノベルス)が混ざる=レーベルで漫画だけ選ぶ。
4. 楽天ヨミの「1」が **イッカン**(魔王様、結婚です！): `strip_kana_known_vol` に追加。
- `_preorder-transfer-continuation.py` は `--date --publisher --title --cover` を渡さないと発売日が空で入る(付け忘れ4冊を補完した)。
- 著者欄が会社名(約束をしたのは私じゃない=RIDI)は保留。

### ★今日の学び(runbookに焼いた恒久修正・再発防止)
- 増加分ゲート(過去draft再カウント防止) / kana捏造hold / slug辞書装置 / 発売日=種2引き当て / 書影=実URL(構築禁止) / 1API全フィールド捕捉(caption→genre) / preview今回のみ。

## A0. ★増加分ゲート (= 2026-07-09 必須。ここを飛ばすと全部水増しになる)

harvest後・classify前に**必ず**増加分に絞る。`_preorder-increment.py`(下記機能を1本化):
```
python scripts/_preorder-increment.py   # ①latest-prev差分(新ISBN) ②過去draft題を除外 → classified.json は増加分のみ
```
機能(script化して飛ばせなくする):
1. **fresh = preorders-latest − preorders-prev**(ISBN差分)。prev無しなら「初回=全部fresh」と明示ログ。
2. **過去draft除外**: `.cache/preorders/drafts*` + `data/seeds/preorder-pages/` の題(base正規化)集合と突合し、**既ドラフト作は増加分から落とす**。
3. 出力: `classified.json`(or 前段のfresh jsonl)を増加分のみに絞る + 件数ログ「fresh N / 過去draft除外 M / 実処理 K」。
※このscriptが無ければ手動で同等を実施し、**その場でscript化してcommit**(NEVER最終項)。

## A. 楽天予約パイプライン (= 主柱)

```
1. python scripts/_rakuten-preorder-harvest.py        # 6サブジャンル×発売日降順→未来〜当月全量(数分)
1b. python scripts/_preorder-increment.py             # ★A0=増加分に絞る(prev差分+過去draft除外)。飛ばすな
2. python scripts/_preorder-classify.py               # ①続巻/②新作作者既知/③新作作者新規/④途中巻頁無し/skip
   → ★生成後、title_kanaに漢字含むドラフト=捏造→hold(NEVER)。全巻回収の先行巻ヨミも楽天由来のみ。
3. python scripts/_preorder-apply-zokkan.py           # ①→種4自動追加(ゲート:slug実在/巻番号/series_key逆引き)
   → promote --only <touched> → reflect --only <touched> --commit-only  ★**--push禁止**(①も中間はcommit止め・最後の1pushに同梱)
4. python scripts/_preorder-gen-preview.py new1a      # ②ドラフト生成(→.preview-data)
   python scripts/_preorder-gen-preview.py new1b      # ③(著者マスタ新規はヨミ=楽天仮)
   python scripts/_preorder-gen-midfill.py            # ④(キャッシュ全巻回収成立分のみ)
   → 出荷前レビュー(exit 0)+チェックリスト → ★**その日のうちに本番化**(2026-10-08 ドラフト廃止): python scripts/_preorder-productionize.py --keep-preview
   → preview索引再構築 → ★**commit止め(pushしない)** → 全工程完了後に**1回だけpush**
5. (旧: 確認GO後に本番化) 本番化の中身: python scripts/_preorder-promote-drafts.py 相当
   → data/seeds/preorder-pages/(git恒久保管庫=promote合流結線済・フルpromoteで消えない)
   → data/manga.v2(即公開) → reflect --only <last-promoted> --push
   ※種2への正式INSERTは月次蒸留時。それまでpreorder-pagesが恒久化を担う。
```
- 分類の保留/不備は `docs/production-diagnostics/preorder-triage.tsv` に自動記録。
- ②③生成時に**キャッチ/詳細/ジャンルも埋める**なら skill enrich-catch-synopsis を続けて実行。

## A2. ②③品質ゲート (= 2026-07-06 実戦で確立。previewに出す前に必ず)

**楽天予約の題は信用しない**。入口=★**タイトル分離器 `scripts/_preorder_title_lib.py`**(題/巻数/副題の三分解。
末尾(N)・第N巻・N巻・中間(N)副題型[三ツ星レシピ]・裸数字・その六かな数詞・上下巻・直結数字はsuspect格下げ[サンダー3保護/鬼平128照合])。
分類器/生成器は結線済み=剥がさない。previewに出したら以下を検査(全部実際に踏んだ混入):

1. **続巻の誤新作化**: 分離器vol≥2 or suspect≥2 → 既存頁一意一致+巻連続(max+1..+3)なら種4 / 一致なし=1巻から無い→保留(単巻先行登録禁止)
2. **上下巻**: ペア=1頁統合(上=v1,下=v2・題から上下除去) / 下巻単独=保留(上巻の全巻回収要)
3. **scope外**: 特装/限定版・アンソロ・傑作選/再編・コンビニ本(★題でなくimprint判定=集英社リミックス/プラチナコミックス/Gコミックス)・画集/ガイド/BOX・雑誌/別冊・アメコミ翻訳・(仮)・★**分冊版/合本**(2026-08-31 ユーザ裁定=非掲載が基本。下C参照)
4. **Zodスキーマ検証**: `loadAllManga`でskip 0確認(year_ended/authors.role/demographic enum=shounen/shoujo…。索引はPython製で検証なし=「検索に載るが404」の既知クラス)
5. **slug品質**: ★**正規装置 `_slug_kana_lib.make_slug` を使う**(2026-07-09 ユーザ指摘=pykakasi再発明禁止)。janome分かち+**`data/seeds/katakana-english.yml` 貪欲辞書変換**(サマーブレンド→summer-blend/デュエルマスターズ→duel-masters/ビューティーポップ→beauty-pop)+ヘボン(は=wa/長音保持)。**英語綴りが出ない語は辞書に追加して強化**(カタカナ→英単語)。`_preorder_draft_lib.make_slug`は装置に委譲済。rename時は**made lists+rakuten-kana-pending+staging三点同期**
6. 作者の法人クレジット(Magica Quartet/バンダイナムコ型)は既存DB慣行どおり正当=触らない
7. ★**全巻に発売日+書影が付いているか検査**(2026-07-09 ユーザ指摘): 特に④midfillの**回収先行巻**は要注意=
   ・発売日: 予約巻はharvest、**回収巻は種2(db-v2 volumes.release_date)から引く**(捨てるな)。種2未収載のみ空(NDL/enrichで後補完)。
   ・書影: ★**構築禁止**(2026-07-09 実害=cabinetパス/サフィックス`_1_2`/拡張子`.jpg|.gif`はISBNから推測不可・404)。
     **実URLのみ**= harvest cover(予約巻) → `covers.jsonl.gz`(covers seed) → **楽天API `largeImageUrl`**(`real_cover()`) の順。無ければNone(cover harvest/enrichで後補完)。
   ・gen-preview/gen-midfill は `_preorder_draft_lib.real_cover()` で結線済み。生成後 `release_date`/`cover_url` の欠け+**構築URL(`/cabinet/{isbn[-4:-1]}/`)混入**を必ず数える(>0なら原因調査)。

## B. NDL新着回収 (= 従来コア)

```
1. python scripts/_distill_daily.py --discover   # 窓=★前回実行月の前月〜当月(動的・取りこぼさない)
2. python scripts/_distill_daily.py --plan       # 差分レポート+カーソル更新
2b. python scripts/_backward-apply-existing-vols.py <年> --dry → 実行 → a-touched.json を反映   # ★既存頁に無い続巻(2026-10-13 手順化)
3. 新規掲載可→ai-todo.jsonl記入→ --emit(preview先行) ※詳細は従来手順(下の旧手順参照)
   ★予約側に同じ作品の保留があれば --emit でなく _preorder-gen-midfill.py --isbn で出す(上「2026-10-13 の恒久修正」13)
```
- NDLはNDC付与が納本後のため**未来は取れない**(未来=Aの楽天が担当)。

## C. NDL照合キュー消化 (= A裁定「漏れない仕組み」・毎回実行)

```
python scripts/_verify-kana-pending.py --limit 200
```
- `rakuten-kana-pending.jsonl` のpendingを古い順にNDL by-ISBN照合。
- 一致→confirmed / 不一致→`kana-mismatch.tsv`(slug直しの人間判断へ) / **NDL未収載→pendingのまま残る=漏れない**。
- 比較は巻番号・上下巻ヨミ差(「〜1」「ジョウカン」)を許容(2026-07-06 偽陽性4→0実証)。
- ★**不一致の裁定型**(2026-07-14 15件実戦): **偽陽性**=NDL側の巻マーカー`(001)`/副題有無/スペース・中黒差=対応不要。
  **実修正型**=①頁kana末尾に巻数読み(イチ)混入→剥離 ②slug誤読(魔眼=ma-me型)→ヨミ基準でrename
  ③**NDL改題型**=増補改訂で実題が変わったのに楽天旧題のまま(アスペルガー→自閉スペクトラム症)。NDL by-ISBN=ground truthで題/kana/slug更新。
  ★**偽陽性の追加型(2026-08-08)**: NDL の `title_kana` に**著者ヨミが入っている**ことがある
  (ふたりぼっちの失楽園 9784396786304 = NDL title_kana「イッシキイチ」だが実体は著者「一色いち」のヨミ。
  題自体は「ふたりぼっちの失楽園」で楽天と一致)。**題が一致していてヨミだけ人名になっていたらNDL側の異常**=
  楽天ヨミが正。[[audit_title_eq_author]] の「title==著者名」型がヨミ側にも出る、と理解する。
  他の偽陽性型= 巻マーカー(「〜 イチ」「(001)」「アットコミックダイニカン」)/ NDLヨミが副題込みで長い、は従来どおり対応不要。
  ★**分冊版/合本型**(2026-08-31 ユーザ裁定): NDLヨミ末尾に「**ブンサツバン**(分冊版)」「**ガッポン**(合本)」が付く巻は、
  楽天題が通常巻(1)に見えても実体は分冊版/合本 = **非掲載が基本**(分冊のみしか刊行が無い作品のみ掲載だが、多分それはない)。
  → deny(preorder-deny.jsonl・理由に「分冊版」と明記)+ドラフト除去(preview+drafts両方)+kana-pending/kana-mismatch消し込み。
  denyはpreorder経路のみのゲートなので、後日通常単行本が刊行されればMADB月次で正規に入る(その旨をreasonに書く)。
  実例= 死に戻り聖女は毒家族と決別する / 極悪令嬢は仁義を貫く(講談社KCx 2026-10-29。楽天seriesName=KCxが分冊版印刷の暗示)。

## D. 締め: 新刊データ更新(暦は内部入力のみ)

```
python scripts/_build-calendar.py data/manga.v2 data/calendar <当月YYYY-MM>                     # 本番フル(=/shinkan生成の入力。配信しない)
```
- ★2026-09-14: カレンダーは**配信面から撤去**(ホームのCalendarView/TimeMachine削除・out/calendar overlay廃止)。data/calendar は /shinkan の生成入力としてのみ残る。
- (previewカレンダーは廃止済)

## 報告形式

★2026-10-08 ユーザ裁定: **前置きを書かない**(「日次蒸留が終わりました」「push は最後に1回」「テスト環境に反映されるまで15〜20分」「本番公開は週次」等は不要)。
**「結果」から書き始める**。作業中の途中経過も書かない。判断が要る点だけ最後に短く並べる。

A: 収穫N件(月分布)/①続巻追加/②③④本番化した新作数+保留 ・ B: 新着N/欠落M ・ C: 確定/不一致/残pending ・ D: カレンダー月別巻数。

## 旧手順の詳細(B系の worksheet 記入規律)

- `is_manga`/`slug`(ヘボン・勝手命名禁止)/`genres`(closed)/`demographic`/`catch`/`synopsis`(60-120字・ネタバレ無)/`tags`(確信のみ)。
- Layer1: 楽天booksGenreIdがdemographic裏取り(**9桁で引く**: 001001001=少年/001001002=少女/001001003=青年/001001004=レディース/001001012=その他(=決まらない)/001021…=BL)。★`001001`(6桁)は**漫画全体**=先頭6桁で引くと全部少年になる(2026-09-24 refresh-held で29頁実害)。
- 発売直後はcaption空が普通→ゲートが保留にする=正常(捏造して通さない)。caption供給後の日次で自動的に通る。

## 関連
- 後退蒸留=`_distill_backward.py <年>` / preview管理=skill test-deploy / エンリッチ=skill enrich-catch-synopsis

### ★prevの意味(2026-07-10 取りこぼし22件事故 → 同日script化で解消)
- `preorders-prev.jsonl` = **最後に「処理」した時点のfull**(最後にharvestした時点ではない)。処理せず件数確認だけした日をprevにすると、その日の増加分が永遠にスルーされる。
- ★**更新は `_preorder-increment.py --commit-prev` のみ**(手動copy禁止)。incrementが①full退避を毎回上書き(stale穴封鎖) ②絞り済みLATESTへの二重実行をhash検知でabort ③処理完了後のcommit-prevでfull→prev昇格+prev.bak退避、まで面倒を見る。runbook手順10。

### ★ライブ回収の束ねルール(2026-07-10 明日もいい日=スピンオフ混同事故)
- **束ねは正規化題の完全一致**(副題ブロック込み)のみ。title先頭一致は禁止(本編とスピンオフが同じ書き出しのなろう系で誤マッチ)。
- 束ねた後に**巻番号の連続性を検査**((1)が2つ/系列飛び=別シリーズ混在signal)。
- ★**著者集合は判定根拠にしない**(ユーザ裁定: スピンオフで作画が増えるとは限らない=同一人・減る・総入替すべてある。著者軸=分裂の根本原因 [[clustering_unit_is_series]])。
- kana安全網32字の長題誤hold(不貞の子=基底40字なろう系)は**是正済**(2026-07-10): `clean_kana`が基底題の機械読み長と整合(比0.6〜1.5)なら32字超でも通す。副題汚染(読み長より膨らむ)は依然hold。gen-preview/midfill結線済。

### ★版違い保留の足し方(2026-11-11 ユーザ裁定「漏れなく足せるなら足して」)
- 対象の洗い出し = `.cache/preorders/harvest-history.jsonl`(累積)で題に 愛蔵版/新装版/完全版 等を含み、ISBN索引(`_exists.py --build`)に無い本。当日の triage だけ見ると過去の保留(1巻など)を落とす。
- 版の全巻は **楽天liveの題検索1回**(`_lookup.rakuten_live_retry(title=…)`)で集める。巻番号が1から連続する版だけ足す。
- 足す先: 普通の頁 = `data/seeds/extra-editions.yml`(★上下巻は `volume_label`。2026-11-11 に搬送を実装)/ canonical 結線頁 = canonical 本体(鬼平ワイド版66)/ overrides 固定頁 = edition-overrides.json(ギャングキング4)。書影は covers seed へ。記帳 = `edition-fix-changelog.jsonl`。
- imprint が無い時は label を素の「愛蔵版/新装版/完全版」にする(「新装版(2026)」等にすると label がレーベル欄に焼かれる)。
- ★新装版の途中巻が続巻として standard に入ることがある(ただいま、おかえり 新装版2-5 が2016年版1巻の続きに混ざり、新装版1は同番号で出ていなかった)→ 種4の `edition_type/edition_label/imprint` を書き換えて版を分ける。
- 原版の頁が無いもの(意地悪サーキュレーション/pop one's cherry/社内恋愛の相手は俺ですけど?/昭和柔俠伝)は版タブでは足せない = 新規登録の手順へ。ゲームブックの復刊(ガンダム 最期の赤い彗星)は非漫画で deny。
