---
name: weekly-distill
description: 週次蒸留=本番フルビルド+R2フルアップ。トリガー「週次蒸留して」。テスト環境で確認済みの変更を本番へ出す唯一の定期ルート
---

# 週次蒸留 (= フルビルド・フルアップ)

トリガー語: **「週次蒸留して」のみ**。
★★このトリガー以外で**絶対に発動しない**(2026-07-21 ユーザ厳命)。「本番化して」「本番に出して」等の
類語・文脈解釈での代行起動は禁止。週次蒸留が必要な場面なら「『週次蒸留して』の発話が必要」と案内して待つ。
(旧「または明示指示」の抜け穴で 本番化して をGO解釈→誤発動した実害への恒久対策)

## NEVER
- 「週次蒸留して」以外のトリガーで発動しない(類語解釈禁止・上記)
- ★**R2同期の失敗時に考えずに再実行しない**(2026-08-26実害: 一時エラー1件→全量18万PUTを3回=Class A超過$4.50。
  現行scriptは個別リトライ+ETag実物照合で再走もほぼ0 PUTだが、原則=失敗の構造を見てから動く)
- ★**R2予算(Class A 1M/月・27日〆)**: preflightのcheck 11とsyncの「予算予告」行を必ず読む。
  全頁週(UI共通部の変更)=約19万。**5週入る期に全頁週×5=95万で肉薄**=超過見込みが出たら
  UI変更を1週見送る(=差分週化)か、$4.50を許容するかをユーザに聞く。簿記=data/seeds/r2-ops-ledger.jsonl(全PUT経路配線済)
- 価格の静的表示を含むUIを出さない(grep で `¥|price` 表示確認)
- `--prune` を安易に付けない(削除は明示判断)
- 完了主張の前に疎通確認を飛ばさない

## 手順

★**現在地は `python scripts/_weekly-status.py`**(2026-12-07〜・読み取り専用)。各工程の終わった印(ログ・.exit・marker)を時刻順に見て、
表と「次のコマンド」を出す。再開時・待ちから戻った時はまずこれ。★preflight/postbuild/finalize は `| tee .cache/<名>.log` で残す(印になる)。★先頭の `set -o pipefail;` を落とさない(落とすと tee の 0 が返り、preflight の exit 1=ビルド禁止が見えなくなる)。

### 1. 事前再生成 (= stale生成物クラスを全部焼き直す。★2026-08-26 ラッパ化)
```
python scripts/_weekly-step1.py        # 生成器14step順次(失敗で即exit 1。--from <step>で再開・--listで計画)
```
- ★**約1時間かかるので WMI でデタッチ起動する**(2026-12-10〜 `scripts/weekly/_step1.ps1`。ツールの run_in_background は約10分で kill される):
  `$R="C:\Users\chiba shuichi\code\MANGAL"; Remove-Item "$R\.cache\weekly-step1.exit" -ErrorAction SilentlyContinue; Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{CommandLine="powershell.exe -NoProfile -ExecutionPolicy Bypass -File `"$R\scripts\weekly\_step1.ps1`""; CurrentDirectory=$R}`
  → `.cache/weekly-step1.exit` が出るまで前面で待つ。ログは `.cache/weekly-step1.log`(UTF-8)= 現在地と記録係が読む名前。
  ★自前の ps1 を即席で書かない(12/10 実踏: 別名・UTF-16 のログになり、記録に手順1の所要が入らなかった)。
- ★**生成器リストの正本は `scripts/_weekly-step1.py` の STEPS**。新しい生成器はそこへ足す
  (旧=skillの散文リストに人手追記→追記漏れ=恒久stale化、の構造を廃止)。
- 内容: calendar本番/preview(当月自動・引数なし事故根絶) → cover-release-refresh --days 45 --ahead-months 1
  (touched非空→promote自動連鎖) → shinkan → corner-stocks → daily-feature → corner-auto →
  tameshiyomi(harvest/expand/map/LN検査) → anilist-status-map → placeholder --build-queue →
  本番索引(最後)。~1時間(書影refresh ~40分含む)。★2026-09-02実測(リハーサル): 19step 計1h50m(cover-refresh 58分=1,454巻照会・57頁差替)。
- ★**発売前の巻の書影も引き直す**(2026-10-11 ユーザ裁定 B): cover-refresh は「発売後45日」に加えて
  **発売前〜来月末で書影が仮(`/{ISBN}.gif`)か無い巻**も楽天に聞く(`--ahead-months 1`。実書影の巻は発売後に追従するので引かない)。
  旧=今日までに発売した巻だけ=週次の日より後に出る今月の本が仮書影のまま次の週次まで残った
  (10/8 週次の実測: 10/1〜8発売=322/322が実書影、10/9以降=仮358+無し81)。追加は約1,160巻≒25分(10/8時点の見積り)。
  重すぎる週は `--ahead-months 0`(=今月末まで・約400巻)に絞れる。対象数だけ見る = `python scripts/_cover-release-refresh.py --days 45 --ahead-months 1 --plan`。
- ★**2026-12-07〜 cover-refresh は日次の予約収集を使い回す**: `.cache/preorders/preorders-latest-full.jsonl` が36時間以内なら、そこに在る巻は楽天に聞かない
  (12/7 計測 = 2,638巻中 1,063巻・照会 57分→34分。抜き取り30件で live と28件一致・残2件は版数上げのみ)。**週次の前日か当日に日次蒸留を回しておくと効く**。
  従来どおり全部聞く = `--no-harvest`。あわせて**見た目判定**(scripts/_cover_visual.py)で同じ絵の上げ直し・ロゴ/文字だけを書かない。
- ★**2026-12-28〜 発売前の「ロゴだけの絵」も直る**: 上の「仮」は `.gif` だけを数えるので、「MFコミックス」「Kadokawa Comics A」のロゴ(.jpg)は発売まで残っていた。
  日次の予約収集のアドレスがページと違う発売前の巻は、何か月先でも見る(楽天への問い合わせは増えない・良し悪しは見た目判定)。初回 = 2,150巻を36秒で見て179巻が本物に。
  楽天に聞かずにここだけ回す = `python scripts/_cover-release-refresh.py --days 45 --ahead-months 1 --harvest-only`(`--dry` で書かない)。
- ★**2026-12-28〜 版違い(特装版・限定版)も見る+発売から1年以内で仮の絵(.gif)のままの巻は毎回聞く**: 旧= 版違いを1冊も見ず・45日で打ち切り=本物が出ても残った(27巻)。
  対象の行に「発売から1年以内で仮の絵のまま: N」が出る(12/28 = 4巻。増え続けたら楽天の側の異変)。
- ★**新刊一覧は ISBN で巻を引く**(2026-10-11 ユーザ裁定 C): カレンダーの発売1冊 = `[slug, 巻, 題, ISBN]`。
  `_gen-shinkan-data.py` は ①ISBN → ②発売日が合う版 → ③最初の版 の順で引き、旧規則(巻番号で最初の版)と結果が違った冊数を
  「版の取り違えを直した: N冊」と出す(0でなくてよい=直した数。内訳 = `--audit`)。旧=新装版・文庫版・全巻再刊の発売日に
  別の版の書影/ISBN(Amazonリンク・構造化データ)/出版社を出していた(熱愛プリンス 10/13 カルチュア版1〜25巻に2020年ネクストF版)。
- ★**2026-12-27〜 step1 に2つ足した**(どちらも一覧が空なら何もしない・自動で頁を作り直す):
  `author-roles`(shinkan の前)= 国会図書館に記録が入った予約頁の「原作/漫画」を直す(300頁超は書かずに止まる)。
  `author-keys`(masters-json の前)= **作者の頁のアドレスの台帳** `data/seeds/author-keys.json` に新しい人を足す。台帳に在る人のアドレスは、よみを直しても同じよみの人が増えても動かない。
  「★書かれ方だけ違う人」が出たら、国会図書館の作者見出しで同じ人か確かめ、同じなら `data/seeds/author-name-variants.tsv` に1行足して該当頁を反映する(別の人ならそのまま)。
  「アドレスの重なり」が 0 でなければ exit 1 = 台帳を見る。**台帳の行は消さない・書き換えない**(名前の字を直した同じ人だけ、名前の方を書き換える)。
- ★**2026-12-29〜 step1 に合本コーナー(`/gappon`)の2段を足した**: `gappon-harvest`(楽天Koboの新着だけ足す・約15秒。楽天が返らない日は前の控えのまま=止まらない)→
  `gappon-editions`(作品の頁と結び直して `public/data/gappon-editions.json` を作る・約50秒)。合本 = 題・版の名前に「合本」と**明記された物だけ**。
  「★ 頁が無い → 飛ばす」が出たら、その頁が統合・改名されていないか見る。結び付けの直しと載せない物は `data/seeds/gappon-rulings.yml`、判定の一覧は `docs/production-diagnostics/gappon-review.tsv`。
- ai-reviews 等 seed 由来はそのまま(生成不要)。
- ★★**2026-11-15 から下の「未反映書影の反映」は step1 が自動でやる**(step `cover-unreflected` = cover-refresh の直後・shinkan と索引の前。
  非空の時だけ promote を連鎖)。手で挟む必要は無い。step1 完了後に `_cover-override-unreflected.py` を回して「未反映 0」を見るだけでよい
  (0 でなければ下の手順で反映し `--from list-index`)。旧=人が索引の前に挟む約束で、11/15 は索引の後になり索引を焼き直した(16頁)。
- ★**アイドル運転⑩(placeholder-cover-refresh)が seed に足した書影は頁再生成が挟まらない**(2026-09-02リハーサルで実踏: cover-override.jsonl の
  最終行/ISBN の URL が data/manga.v2 に無い頁 = **337頁**、うち当日追記239)。step1の cover-refresh は自分の差替分しか promote しない。
  ★**算出は `python scripts/_cover-override-unreflected.py --out .cache/cover-unreflected-slugs.txt`**(2026-09-07 道具化。
  旧=散文の算出法を毎週手で実装していた)→ `python scripts/_promote-bulk-v2.py --only-file .cache/cover-unreflected-slugs.txt` で反映。
  ★**反映は索引(list-index)より前**に済ませる。索引は cover と cover_gap を焼き込むので、後にやると索引が stale になる
  (順序を崩したら `python scripts/_weekly-step1.py --from list-index` で索引3本を焼き直す=約1分)。
  算出法= cover-override.jsonl を ISBN で最終行勝ちに畳み、URL(?より前)が該当 slug の yml に無く ISBN は在る行 = 未反映。
  2026-09-07 実績: 343頁(promote後 0)。うち182頁は preorder-pages 経路で書かれるため promote の `wrote N` には出ない
  (= `wrote 161` でも全343頁が反映済み。判定は再実行で「未反映 0」を見ること)。
- ★**art-books昇格**(2026-07-29新設・ユーザ発見「.v2に居るのに公開されない」INTRON DEPOT型):
  ビルドが読むのは `data/art-books`(公開側)で、promoteの再生成は `data/art-books.v2`(中間物)に出る=
  **昇格コピーが無いと新規画集は永遠に出ない**。週次前に diff を確認し、検証(kana非空・yaml parse)して
  `.v2 → data/art-books` へコピー。掲載可否に迷う新規はユーザ裁定を仰いでから。
- ★**ホームの表紙を目で見る**(2026-12-26〜 step `home-covers` = いちばん最後): `.cache/home-covers-b.png`(一番上に大きく出る本)と
  `.cache/home-covers-s.png`(新刊・アニメ・特集・棚・読みたい話。多い週は `home-covers-s2.png` も)を開き、仮の絵・きわどい絵が残っていたら
  `python scripts/_gen-home-covers.py --ng b12,s52 --sheet`(番号は絵の左上)で外す。 外した分は次の週も残る。
- 生成物を commit+push。
  ★step `completion-released`(2026-11-18)が完結を適用した週は `data/seeds/status-corrections.yml` と
  `docs/production-diagnostics/completion-candidates.tsv` も変わる = 一緒に commit する(`git status` に出る)。
  中身 = 「完結適用して」で承認済みにした行のうち、最終巻の発売日を過ぎた分だけ(未承認の行は触らない)。

### 2. ★preflight (= 2026-07-10 script化。手動チェックリスト全廃)
```
set -o pipefail; python scripts/_weekly-preflight.py --fix 2>&1 | tee .cache/preflight.log     # FAILが1つでもあればビルド開始禁止(exit 1)
```
- 内蔵: コード未コミット検査(2026-07-04実害)/timeout=300/D:空き20GB+/out・.next junction再作成(★実体dirは絶対に自動削除しない=中身有りは手動退避を指示)/staging junction+masters6+索引3本の同期/生成物鮮度WARN。
  ★**ビルドが読む data/ のファイルが作業場所(.cache/proddata)に全部在るか**も見る(2026-12-27〜。`lib/*.ts` の `path.join(DATA_DIR, "…")` を拾って突き合わせ・無ければ FAIL)。
  無いとビルドは止まらず画面だけが黙って欠ける(同日実踏: 巻の表紙の索引 `vc/` が無く、特装版の頁で通常版の表紙が 1,301件中 0件しか出ていなかった・別名の索引が無くホームの件数がずれた)。
- ★ISBN消失FAIL(理由なしN件)の標準対応(2026-08-31確立): 1件ずつ調べる前に**機械帰属**=
  snapshot日以降の `git log -p -- data/seeds/` の -行ISBN net集合と突合(大半が裁定済み作業の正当削除)。
  残りは `git log -S <isbn>`。全件コミットに紐付いたら `data/seeds/isbn-loss-acknowledged.jsonl` へ
  根拠コミット付きで記帳(監査が読む・純簿記)→preflight再実行。紐付かない分だけが真の事故候補。
- 下の「ディスク事前確認」の手動PowerShellはpreflightが代替(復旧手順のみ手動参照)。

### 2.5 ★モード判定 (= ハイブリッド週次 2026-08-27 ユーザ裁定。R2費用と3hビルドの節約)
```
python scripts/_weekly-mode.py    # exit 0=DATA / 1=SURFACE / 2=CODE (根拠ファイルと次コマンドを表示)
# ★2026-09-02: /shinkan 月別頁のHTMLが本番R2(manifest)に無い月(= step1 が当月+3 の窓を進めて生んだ新月)が在れば
#   コード変更が無くても SURFACE週に格上げする(データ週はJSON面だけPUTで頁が建たず、サイトマップだけに載って404になる穴)。
```
- **DATA週**(コード変更なし): 手順3〜6の代わりに**差分ルート**(数分・数千ops):
  `set -o pipefail; python scripts/_deploy-differential.py --weekly-json 2>&1 | tee .cache/diffdeploy.log`(変更頁の部分ビルド+索引+calendar/shinkan/data/idxのJSON面PUT+prune+purge。★ログ名は固定=記録係が読む)
  → `_kv-redirects-sync.py` → `_weekly-finalize.py --data-week`(疎通+prune実証+snapshot)。
  → `python scripts/_weekly-record.py`(★2026-12-09〜 DATA週も記録できる。今回分=前回の記録より後に書かれたログ・PUT数は R2 操作台帳の合計)。
  ★制約: トップ等の**面HTMLは先週のまま**(サーバ埋込の統計数値が1週古い。コーナーはclient fetchなので中身は新しい)。
- **SURFACE週**(非漫画面コードのみ): DATA週手順+ `_deploy-feature.py`(機能蒸留)を1)と2)の間に。
- **CODE週**(app/manga・layout・components・lib等): 従来どおり手順3〜6のフルビルド。
- 判定の正=script(CODE_SCOPEはdiff-deployと同一定義)。迷ったらCODE週(フル)に倒す。

### 3. フルビルド (★CODE週のみ。★**2026-09-08 本番実測 36〜46分**[同日2回=91,157ルート・コンパイル各4.0分・out/manga 138,480枚・FATAL 0。同じ入力でも所要は10分ぶれる=進捗%で見積もり直す]。2026-09-02リハーサルは42分[90,269ルート]、バックグラウンド+Monitor)
★**preflight全通過(exit 0)を確認してから開始**。
★**2026-07-17 C:完結に全面改訂(ユーザ裁定)**: ジャンクション全廃・staging=`.cache/proddata`(実体コピー)・
out/.next=C:実体。**D:はバックアップ倉庫のみでビルド経路に入れない**(外付けD:はストールしやすく、
junction経由だとC:側の操作まで巻き込まれる=2026-07-17実害。旧D:構成は旧PCのC:満杯が理由で新PCでは無意味)。
```
$env:MANGAL_DATA_DIR="C:\Users\chiba shuichi\code\MANGAL\.cache\proddata"
$env:NODE_OPTIONS="--max-old-space-size=12288"     # ★必須(2026-07-27〜)
node scripts\_build-manga-bundle.cjs $env:MANGAL_DATA_DIR .cache\manga-bundle.ndjson   # ★2026-12-06〜 全作品の前処理(増分・初回~3分/2回目~数秒)
$env:MANGAL_MANGA_BUNDLE="C:\Users\chiba shuichi\code\MANGAL\.cache\manga-bundle.ndjson"
npx next build 2>&1 | Out-File .cache\weekly-build.log
```
- ★**メモリ不足対策(2026-12-06)**: ①`next.config.ts` の `experimental.cpus`=8(既定15本。env `MANGAL_BUILD_CPUS` で上書き)
  ②全作品の前処理 `manga-bundle.ndjson`(各ワーカーの YAML 全件読込 約3分→約11秒・`loadAllManga` の結果はハッシュ一致で同一を確認)。
  前処理が無い/古い頁は loadData が YAML を読む=**結果は変わらず遅くなるだけ**。3経路(週次ps1・差分反映・機能蒸留)に結線済。
  ★起動ラッパは **`scripts/weekly/_wkbuild.ps1`(git 管理・2026-12-07〜)**。旧 `.cache/_wkbuild.ps1` は使わない(下の「ビルド環境の罠」に起動コマンド)。
  ★初回の週次で「空きメモリの底・ビルド所要・開始直後の300秒超過の数」を前回(12/3: 95,314ルート)と比べて記録する。
- ★**`NODE_OPTIONS=--max-old-space-size=12288` は必須**(2026-07-27 実害)。 既定のV8ヒープ上限=**約4GB**を
  コンパイル段階で超え、**開始95秒**で `FATAL ERROR: Ineffective mark-compacts near heap limit` →
  `build worker exited with code: 134` で即死した(頁生成に入る前なのでログは3KBしか出ない=原因が見えにくい)。
  ★このとき `out/manga` には **前週ビルドの残骸13.5万枚**が残っているので、枚数だけ見ると成功に見える。
  **必ずログの `FATAL ERROR`/`code: 134` を確認する**こと。 搭載31GBに対し12GB指定で通過(ワーカー実測6.5GB)。
- ★`staticPageGenerationTimeout=300s`(next.config.ts)前提。既定60sだと重頁(home-design=66k全読込)がワーカー競合で3回超過しビルドkill(2026-07-05 home-design-05で発覚・是正済)。
- Monitor は 1万頁節目+「after 3 attempts / Export encountered / Build error」+完了のみ通知(2分毎は通知過多)。
- attempt 1-2 の retry は **コールドワーカーの初回66k読込(warmup)**=正常。300s猶予で温まればリトライ成功。
- 終盤(6万頁以降)は重頁が残り生成速度が落ちる=正常。完了判定: log 末尾 `✓ Exporting (2/2)` + `out/manga` ファイル数 ≈ 頁数×2(≈132k)。
  ★**`✓ Exporting (2/2)` 単独では完了扱いしない**(2026-07-17実害: その直後に
  `build worker exited with code: 4294967295` でexport copy workerが即死し、生成は全完了なのに
  out/がスケルトン11MBのままだった)。**必ず out/manga 枚数を数えてから** node kill に進む。
  ★**枚数は安定するまで再カウント**(2026-07-22実測: Exporting(2/2)直後の列挙が 9,103→77,047→135,124枚と
  1分弱伸び続けた=巨大ディレクトリの列挙ラグ+書込flush待ち。1回目の過小値でexport copy死と誤判定しない。
  10-20秒間隔で数え、2回連続同値になってから完了/死の判定をする)。
- ★export copy死の復旧(=再ビルド不要・2026-07-05手順の一般化・07-17に67,920頁で実証102秒):
  `.next/server/app` を walk し `*.html→out/<rel>.html` / `*.rsc→out/<rel>.txt`(`.meta`と`_not-found`はskip・既存skip)。
  静的chunk(out/_next)とpublic系はexport序盤で搬出済みのことが多い=検証は du で。
- ★完了後の**居座りnodeをStop-Process**(Windows恒例。file lock解除)。

### 3.5 ★ビルド後・sync前の一式 (sitemap生成 + 配信HTMLの中身ゲート)
```
set -o pipefail; python scripts/_weekly-postbuild.py 2>&1 | tee .cache/postbuild.log
```
- ⓪★**起動ファイル名の安定化**(2026-12-07〜 `_stable_runtime_name.py`): `webpack-<指紋>.js` の指紋が中の番号の並び順の揺れで毎回変わり、
  **コード無変更でも全HTML(約9.5万)を R2 に上げ直していた主因**。並び順を揃えた中身の指紋で名前を付け直し HTML の参照を書き換える(中身は書き換えない)。
  log に `起動ファイル名: webpack-A → webpack-B(HTML N 件…)` が出る。★**導入後の最初の週次だけは全頁PUT**(名前が初めて変わるため)= 正常。
  2回目以降は「本文が変わった頁+共通部品を変えた週」だけになる見込み = `_r2-sync.py --dry --prune` の PUT 数で事前に確かめる。差分反映・機能蒸留にも同じ処理を結線済。
- ①`_gen-sitemap.py`(out/ に sitemap.xml+分割を書く=syncが拾う。SEO②)
  → ②`_check-ssr-content.py`(**これから上げる実物**が空でないかを見る最後の関門)。
- ★**exit 1 なら手順4(R2同期)に進まない**。中身が空の頁をそのまま配信することになる。
  直し方はスクリプトが出す(典型=client側で日付/乱数/useSearchParams を使っていて
  サーバー描画が fallback のままHTMLになっている)。直して**手順3の next build からやり直す**。
  sitemapは作成済みなので再生成は不要。
- ★2026-09-18 にここへ結線した理由: この番人は月次サニティからしか呼ばれておらず、
  **本番へ出す唯一の定期ルートである週次を一度も通っていなかった**(/tokushu ほか4コーナーが
  「読み込み中…」だけの空HTMLで公開され続けた実害)。preflight はビルドの**前**に走るので
  置けない(これから直す物を見て止めてしまう)。
- 緊急時のみ `--no-gate`(理由を作業ログに残すこと)。

### 4. R2 同期 (差分PUT + ★不要頁の削除)
```
python scripts/_prune-check.py                             # ★先に(2026-12-27〜・数秒・読み取り専用): 消えるページに理由が在るか
python scripts/_r2-sync.py --bucket mangal-site --prune    # 実際は _r2sync.ps1 を WMI で起こす(下の「ビルド環境の罠」)
```
- ★**`_prune-check.py` が exit 1 なら同期しない**(理由の無い作品ページ・行き先の無い転送が在る)。上限に当たる週は、付ける `-PruneMax` の値まで出る
  = 一度止めてからやり直さず、最初からその値で1回で流す(2026-12-27 = 4,684件を1回で完了)。
- ★**アップ無しのリハーサル= `--dry --prune`**(認証不要。索引/カレンダー overlay+差分計算+prune判定だけで終了。
  2026-09-02実測: ハッシュ照合~10分、PUT 180,880 / 削除136 と出た=CODE週の全量PUT見込みが事前に分かる)。
- ★**2026-09-08 夜 2回目(CODE週・同日再走)**: 手順1 **1h05m**(書影refresh 33分=1,408巻→更新15巻/14頁)/ ビルド **46分** /
  R2同期 **53分**(照合フェーズはログ0バイトで38分無言=CPU時間の伸びで生存判定)/ PUT **182,330** / prune **9**(旧チャンク・CSSのみ=頁削除ゼロ)/
  疎通 PASS 14・FAIL 0 / 索引23.1MB / edge purge 42パス / IndexNow 10,000受理・**81,132持ち越し**(ナビ改訂=全頁の本文が変化。正常)。
  ★この回は **KV自動連鎖が成功した**(下の「毎回落ちうる」は確率事象=落ちたら単独再実行、で正しい)。
- ★**2026-09-08 本番実績(CODE週)**: PUT **183,488** / prune **647**(漫画286頁+著者24+旧チャンク)/
  同期~40分 / 疎通 PASS 14・FAIL 0 / 索引23.1MB / edge purge 42パス / IndexNow 298URL受理。
  ★**KV自動連鎖はこの回も落ちた**(下の「毎回落ちうる」を参照)= 単独再実行で解決。
- ★**KV同期(_kv-redirects-sync.py)は r2-sync 成功時に自動連鎖**(2026-08-26機械化。旧=手動2コマンド
  で忘れると「pruneで頁を消したのに301が付いてこない=404の窓」)。自動連鎖が失敗すると exit 4 で
  名指しされるので単独再実行。抑止は `--no-kv`。Worker側は6h TTLで自動再読込。
  ★**この自動連鎖は毎回落ちうる**(2026-09-07 / 2026-09-15 実踏。★**WMI起動でも同じく落ちた** = 原因は Start-Process 固有ではなく**デタッチ起動全般**): r2-sync をデタッチ起動すると、
  子プロセス内の `wrangler kv put` が OAuth トークンの更新を非対話で通せず `Authentication error [code: 10000]` で落ちる。
  **wrangler のログイン切れではない**(`npx wrangler whoami` は通り workers_kv(write) も在る)ので、
  ログインし直すのではなく **対話シェル側で `python scripts/_kv-redirects-sync.py` を単独実行**すれば通る(KV書込のみ=R2 PUTは発生しない)。
  ※exit 4 は「R2は成功・KVだけ未反映」の意味なので、**r2-sync の再実行は絶対にしない**(全量PUTのやり直し=Class A浪費)。
- 疎通確認(_prod-smoke.py)に **301追跡テスト**が入っており(alias 1件を実プローブ)、KV陳腐化はそこでも鳴る。
- ★**workers/ か wrangler-r2.jsonc を変更した週は Worker も deploy**(R2同期はファイルだけ=Workerコードと設定は別デプロイ)。
  判定 = `git diff --stat <前回週次のcommit> HEAD -- workers/ wrangler-r2.jsonc` に r2-serve.js / br-index.js / wrangler-r2.jsonc 等が出たら必須
  (★設定だけの変更も含む= 2026-11-20 ログ間引き head_sampling_rate はここで初めて本番に効く):
```
python scripts/_deploy-worker.py
```
  ★素の `npx wrangler deploy -c wrangler-r2.jsonc` は使わない(お問い合わせのメール転送バインディングが剥がれる=_deploy-worker.py の冒頭)。
  ★索引の事前圧縮版(2026-11-17)は r2-sync が自動で R2 に置くが、**Worker を出し直すまで配られない**。
  確認 = `python scripts/_index_br.py --status`(4本とも「使用中」)+ `curl -s -D - -o NUL -H "Accept-Encoding: br" https://mangal-db.com/manga-list-cols.v1.json` で etag が `W/"<元のMD5>"`・content-encoding br・本体 約3.4MB。
- ★検索回帰は vitest に内蔵(lib/clientSearch.test.ts=イース型tier/数字表記揺れ/複数語AND)。緑でなければ出さない
- ★**`--prune` 必須**(2026-07-26 追加)。 これが無いと **非掲載にした頁が本番で200のまま残る**。
  prune 無し運用の結果、孤児HTMLが **1,041頁** 溜まっていた([[r2_orphan_pages_prune_missing]])。
  フィルムコミック等をdropしても、prune しない限りユーザには消えて見えない。
- 安全弁は script 内蔵で、**消さない方向に倒す**:
  ①`--prune-floor 0.9` = out/ の manga頁数が前回の90%未満なら**削除中止**(build途中失敗の全消し防止)
  ②`--prune-max 3000` = 削除候補がこれを超えたら**削除中止**して報告のみ
  ③削除キーは実行前に `.cache/r2-pruned-<日時>.txt` へ必ず記録
- 中止された時は一覧を確認し、意図した削除なら `--prune --prune-max <件数+100>` で再実行
  (デタッチ起動なら `_r2sync.ps1` の引数に `-PruneMax <件数+100>`)。
  一覧の確かめ方 = 上の `_prune-check.py`(消える作品ページが転送表か外した頁の台帳に必ず在る事・転送先が out/ に在る事)。
  ★旧版は削除を止めた回でも台帳(`.cache/r2-manifest.json`)を今回分だけで上書きしていて、再実行しても候補0件=旧ページが200で残る穴だった。
  今は「消していないキー N 件は台帳に残した」と出る。
- ★★**ISBN消失snapshot / prune待ち台帳の突合は finalize が自動実行**(2026-08-26 機械化):
  finalize が ①台帳の各slugを本番へ実プローブ(200=prune未実施→**abort** / 404・301=消滅→**行を自動消し込み**)
  ②smoke全PASS後に `_audit-isbn-loss.py --snapshot` で基準取り直し、まで面倒を見る。手動突合・手動snapshotは廃止。
- ★**初回(2026-07-26以降の最初の週次)は約2,100キー削除**の見込み(孤児1,041頁×html+txt)= 正常。
- 起動直後に**生存確認**(python の CPU 時間が伸びているか)。ログ0バイトでもハッシュ照合中は無言(10-25分)が正常。
- スクリプトが .env.local から R2_* 自動読込・**本番索引 overlay(out/ ルートへ)+5MBガード**内蔵。
- レイアウト級の変更(全頁共通部)があった週は全量PUT=正常。
- ★**JSONのedge cache purge(索引4本+data/*.json+calendar/*.json)は finalize が自動実行**
  (2026-08-26 機械化。旧=手でworker /api/purgeを叩く前提で忘れると最長1週間前のまま配信)。

### 5+6. ★finalize (= 2026-07-10 script化+2026-08-26 締め残務を全部内蔵)
```
set -o pipefail; python scripts/_weekly-finalize.py 2>&1 | tee .cache/finalize.log
```
- 内蔵順序: ①ビルド完了判定(log『✓ Exporting』+out/manga≥120k枚) → ②sitemap存在 → ③疎通確認(`_prod-smoke.py`=主要頁200/索引ルート直下+5MBガード/¥非含有/**301追跡**/contact POST) → ③.5 **prune実証+台帳自動消し込み**(pending slugが本番200なら**abort**=prune忘れ検出) → ③.7 **edge purge自動実行**(索引4本+data+calendar) → ④marker更新 → ⑤`_init-pages-manifest.py` → ⑥ **isbn-loss --snapshot**。
- ★**CODE週は面の HTML(一覧・コーナー・新刊の月別など 約2,100ページ)の古い控えも落とす**(2026-12-26)。旧= "/" だけで、画面の作りを変えた週に
  `/anime` などが最長1日古いまま、しかも `--prune` で消した旧い部品を呼んで崩れうる状態だった。
- ★**検索エンジンへの知らせが 12,000件を超える週**(全ページの中身が変わった週。2026-12-26 = 97,840件・約1時間)は finalize が前面で送らず、
  `scripts/weekly/_indexnow-drain.ps1` を WMI で起こすコマンドを出す。起こしたら `.cache/indexnow-drain.exit` で終わりを見る
  ★終わったら `.cache/indexnow-drain.log` の最後の行の「失敗 N」も見る(EXIT=0 でも一部が相手の一時的な不調 503 で断られる。12/27 = 500件)→ `python scripts/_indexnow.py --drain --purge` をもう一度(残りだけ送る)。
  (同日に前面で待って10分の時間切れで途中で止まった。止まっても待ちの一覧は残るので、流し直せばよい)。
- ★**①〜③のどれかがFAILならmarkerを書かずabort**(=diff-deployは前回基準のまま安全側)。手動one-liner写経は廃止。
- 疎通だけ単独で回す時: `python scripts/_prod-smoke.py`(検証練習は `--no-post`)。URL正解はscriptに焼き込み済(索引は**ルート直下**=/data/ではない。2026-07-04誤検証の教訓)。

### 6.5 ★回ごとの記録(2026-12-07〜)
```
python scripts/_weekly-record.py      # finalize の後に1回。ログを .cache/weekly-runs/<日付>/ へ写し、数字を docs/weekly-runs.jsonl(git)へ1行
```
- 手順1の遅いstep・書影の見た目判定・ビルド所要/コンパイル/ルート数/300秒超過の数・**空きメモリの最小値**・R2 PUT/prune・本文が本当に変わった頁数・smoke を残す。前後1日より古いログは読まない(古い回の数字を混ぜない)。
- 報告では**前回の行と比べた差**を言う(所要・PUT・空きメモリ)。commit に docs/weekly-runs.jsonl を含める。
- ★finalize の出力は `.cache/finalize.log` に残すこと(`python scripts/_weekly-finalize.py 2>&1 | tee .cache/finalize.log`)。残さないと smoke が記録されない。

### 7. 報告
工程表(ビルド頁数/PUT数/疎通結果)で完了報告。異常は隠さずそのまま。
- ★**報告の最後に「すべてパージ」の一言を必ず添える**(2026-12-26 ユーザ裁定「自分でできる」= 鍵[API トークン]は作らない):
  「Cloudflare の管理画面で mangal-db.com →『キャッシュ(Caching)』→『構成(Configuration)』→『すべてパージ(Purge Everything)』を押すと、
  どこから見てもすぐ新しい版になります(押さなくても最長24時間で入れ替わる)」。
  理由 = finalize の purge(配信プログラムの `cache.delete`)は、要求が届いた1か所の控えしか消せない。「すべてパージ」は
  Cache API で置いた控えも全部の場所で消える(公式: https://developers.cloudflare.com/workers/reference/how-the-cache-works/ )。
  ★端末(ブラウザ)のキャッシュを消しても直らない(配信側の控えなので)。押すのは finalize が全部通った**後**(前に押すと古い物がまた控えに入る)。
- ★対象読者(2026-12-15 ユーザ裁定「①②お願い」で**自動化**): step1 の `demographic-worklist` が `--seed-a --auto` で
  確かさA(裏付けのある根拠だけで決まり食い違いなし)を seed realign へ自動追記し、`demographic-seed-a-promote` が頁を再生成する(GOは聞かない)。
  報告には「対象読者 確かさA を自動で直した: N 頁」を1行。★**300頁を超えた週は自動で書かない**(根拠側=連載誌台帳/レーベル表の変化か異常)
  → log の「★確かさA … 自動適用しない」を見たら中身を確かめてユーザに聞く → GO後 `python scripts/_demographic-worklist.py --seed-a`(上限なし)→ 400頁ずつ反映。
  人が裁定した頁(少年誌連載なので少年のまま 等)は realign に値を書く = 一覧に二度と出ない。B(連載誌の裏付けなし)・根拠なしは埋めない。経緯=記憶 t0_holes_are_intentional_empties。

## ★成功判定 (= 完了主張の前にこの数字を全部言えること)
- preflight exit 0 / out/manga ≈ **132k files**(≥120kがfinalize下限) / R2 PUT数(全量=レイアウト週・少数=データ週)
- smoke **FAIL 0**(検査数は増える。2026-11-15 = PASS 17) / 索引 **25MB級**(5MB未満=preview索引化事故)
- 本棚の巻の書影 = r2-sync ログ `本番 巻の書影 overlay: vc/ 64本 (約14MB)`(データ週は差分反映の `巻の書影 vc/: 変更 N/64本`)。作るのは step1 の vol-covers(2026-10-31 本棚の本番化)
- marker `note=週次蒸留` + pages-manifest 初期化ログ
- どれかが言えない=完了していない(finalizeがexit 0を返すまで完了報告禁止)


## ★ディスク方針 (= 2026-07-17 C:完結に改訂。旧D:ジャンクション運用は全廃)
- preflightがC:空き30GB+を検査(out/.next 10-15GB+staging ~3GB)。新PCはC:850GB級空きで余裕。
- **ジャンクションは作らない**(残骸junctionがD:を指しているとD:ストール時にC:側の操作まで固まる=2026-07-17実害)。
- ★D:の役割=**バックアップ倉庫のみ**(stub-manga保険ミラー等)。ビルド・staging・一時ファイルは全てC:。
- ENOSPC復旧(参考・C:が万一逼迫した時): `.next/server/app`の`.html`/`.rsc`を out へ手コピー(.rsc→.txt改名・既存skip)で再ビルド回避可(2026-07-05実証)。

## 備考
- ★カレンダーは索引と同型の二重化(2026-07-06): public/calendar=preview実在フィルタ版なので、_r2-sync.pyが **data/calendar(本番フル)で自動overlay**する。Step1の再生成はフル/preview両方を回すこと(daily-distill Dと同じコマンド)。
- Defender除外は実施済(2026-07-04)。ビルドが異常に遅い時は `Get-MpPreference | Select ExclusionPath` で除外が生きてるか確認。
- 本番ドメイン mangal-db.com = 紐付け済(2026-07-10 疎通200確認。smokeの既定BASE)。
- edge cache(HTML s-maxage=86400)により旧頁が最長1日残る。確認は `?v=` クエリでバイパス。

## ★ビルド環境の罠(2026-07-12 実害3連発→2026-07-17 C:完結化で一部陳腐化。現行版)
- ~~D:\node_modules junction~~ = **C:完結化で不要になった**(.next/outがC:実体になったためrequire解決は普通に届く)。
- ★**buildは WMI(Win32_Process.Create)で起こす**(2026-09-15 改訂): ツールのrun_in_backgroundは~10分で親ごとkill。
  **`Start-Process -WindowStyle Hidden` でも足りない** = Claude Code のセッションが落ちると**道連れで死ぬ**
  (同日実踏: 45,635/91,271頁で無音停止・node 0本・`.exit`未書込で22分が無駄に)。WmiPrvSE の子にすれば生き残る:
  ★**2026-12-07〜 ラッパは git 管理の `scripts/weekly/`**(パスはファイルの場所から決まる=PC移行で書き直さない)。**記録係と本体を2本とも WMI で起こす**(PowerShell):
  ```
  $R="C:\Users\chiba shuichi\code\MANGAL"; Remove-Item "$R\.cache\weekly-build.exit","$R\.cache\r2sync.exit" -ErrorAction SilentlyContinue
  Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{CommandLine="powershell.exe -NoProfile -ExecutionPolicy Bypass -File `"$R\scripts\weekly\_memsampler.ps1`" -Log `"$R\.cache\weekly-mem.log`" -StopFile `"$R\.cache\weekly-build.exit`""; CurrentDirectory=$R}
  Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{CommandLine="powershell.exe -NoProfile -ExecutionPolicy Bypass -File `"$R\scripts\weekly\_wkbuild.ps1`""; CurrentDirectory=$R}
  ```
  ★記録係(_memsampler)は30秒ごとに空きメモリ・node本数を `.cache/weekly-mem.log` へ書き、`.exit` を見て自分で終わる。
  ★**WMI 起動の PowerShell の中から Start-Job / Start-Process で子を起こさない**(2026-12-07 試験で2回とも親が返らなくなった=.exit が書かれない)。だから記録係は別起動。
  ★**ps1 は UTF-8 の BOM 付きで保存する**(Windows PowerShell 5.1 は BOM 無しを Shift-JIS で読み、日本語コメントが化けて次の行を飲み込む。2026-12-07 実踏で param が消えた)。
  ★生死判定= `@(Get-Process node).Count` と `.exit` ファイル(out/manga の枚数は前週残骸が居るので使えない)。[[detached_job_dies_on_session_teardown]]
  ★**起動の前に `.exit` を自分で消す**(`Remove-Item .cache\weekly-build.exit,.cache\r2sync.exit -ErrorAction SilentlyContinue` を
  Invoke-CimMethod と同じコマンドで先に)。ps1 の先頭で消すのを待つと、直後に張った待ちが**前週の EXIT=0 を拾って即「完了」と誤報**する(2026-11-07 実踏)。
  ★ビルド中は空きメモリが約3GBまで落ち、Claude Code が**待ちの shell だけ** kill することがある(ビルド本体はWMI起動なので無傷)。
  kill 通知が来たら勝手に張り直さず、`.exit` と node 本数で状態を告げてから再開する。
  ★**ビルドの待ちは最初から前面で張る**(2026-11-15 実踏: run_in_background の待ちは開始13分で kill された)。
  前面の Bash で「`.exit` が出るまで20秒刻み×28回(=約9分)で抜ける」待ちを timeout 600000 で繰り返す。前面の待ちは kill されず、
  抜けるたびに `Generating static pages (N/M)` の最終値と node 本数を見れば進捗も分かる。R2同期の待ちも同じ形でよい。
  ★**2026-11-15 実測(CODE週)**: 手順1 1h19m(書影refresh 63分)/ ビルド **61分**(92,829ルート・コンパイル6.9分・out/manga 140,038枚)/
  R2同期 **29分**(PUT 185,797・prune 112・KV連鎖成功)/ 疎通 PASS 17・FAIL 0 / 索引24.3MB / IndexNow 10,000受理・82,938持ち越し。
- (旧)Start-Process でのデタッチ起動: ツールのrun_in_backgroundは~10分で親ごとkillされworker巻き添え死。
  ★**-Fileのパスは引用符を引数の内側に埋め込む**(2026-07-22実害: ArgumentListは空白joinされるため
  「chiba shuichi」の空白で `-File 'C:\Users\chiba'` に分断→無音起動失敗。症状=ログ0バイト+node無し):
  `Start-Process powershell -ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-File','"C:\Users\chiba shuichi\code\MANGAL\.cache\_wkbuild.ps1"' -WindowStyle Hidden`
- ★**ps1ラッパの先頭に `[Console]::OutputEncoding=[System.Text.Encoding]::UTF8` / `$OutputEncoding=同` / `$env:PYTHONUTF8="1"` を置く**
  (2026-09-02実踏: 無いと python の UTF-8 出力を PS がCP932解釈→Out-File で二重変換され日本語ログが読めない。ログを読む側も `PYTHONUTF8=1`+`utf-8-sig`)。
- **r2-syncも同様にscript file経由でデタッチ**(`scripts\weekly\_r2sync.ps1` を同じ形で WMI 起動・`.cache/r2sync.time` に開始/終了)。PSの`|Out-File`パイプ直渡しは空ログ即死する
- ★**デタッチしたpythonの生死はMSYSのpsでなく`tasklist`で判定**(2026-07-22実害: 隠しウィンドウ起動の
  プロセスをMSYSのpsが間欠的に見失い「終了」と誤検知×2回。`tasklist //FI "IMAGENAME eq python.exe"`
  +10秒後の2段確認が確実。ログ無言でもpythonのCPU時間が伸びていれば稼働中=ハッシュ照合フェーズ)
- ps1 は `scripts/weekly/`(git 管理)。中身のパスは `$PSScriptRoot` から決まる=PC移行で書き直さない。

## ★IndexNow 自動通知 (2026-09-04 ユーザ裁定「自前で直接叩く」)
- `_r2-sync.py` が差分PUT/prune の頁URLを `.cache/indexnow-pending.json` に積み、`_weekly-finalize.py` が **edge purge 後**に送信(drain)する(Bing/Yandex/Naver 系の即時クロール。Google は読まない=sitemapが正)。
- 鍵 = `public/efa08a89a5e7a14dc0bde143738fae20.txt`(公開ファイル・秘密ではない)。本番の鍵ファイルが200でないと送らず pending に保持。抑止は各スクリプト `--no-indexnow`、状態は `python scripts/_indexnow.py --status`、手動送信は `--drain`。
- ★積むのは **本文が変わった頁だけ**(2026-09-04): 全頁HTMLにハッシュ付きチャンク名が埋まるのでコード変更週は byte 差分が全頁になる。`_indexnow.pending_add_files` が「クローラが読む部分」だけのハッシュ(台帳 `.cache/indexnow-content.json`)で実質無変更を落とす。台帳が空(初回/消失)は**台帳作成のみ・通知なし**。
- ★**本文ハッシュは v2**(2026-11-15): 比べるのは head の title/meta/canonical/JSON-LD と、body の**文字・リンク先・画像**だけ。
  `<header><footer><aside><nav>`(全頁共通の枠)・class・script の本数は比べない。旧式は共通部を直した週に全9万頁を「変更」と数え、
  週1万しか送れないので未送信が2か月 8〜9万で横ばいだった(同日に全部送って空にした)。
  ★**r2-sync ログの `本文ハッシュ判定: 通知 N` が数万に跳ねたら異常**(本当に全頁の本文を変えた週を除く)= 全頁共通の文言が
  枠の外(`<nav>` 等で包まれていない所)に出ていないかを見る。式を変えたら台帳のファイル名の版を上げ、
  `python scripts/_indexnow.py --rebuild-ledger out` で通知なしに作り直す(out/ が本番と同じ時だけ)。
- ★**送る順 = 削除と新しい頁が先**、その後に変更(積んだ順)。未送信が残っていても新しい頁は次の送信で出る。
- ★finalize の drain は `purge=True` = **送るURL自身を先に purge** してから送る(HTMLは s-maxage=86400。旧: 索引/JSONしか purge せず漫画頁は旧HTMLのままクローラを呼んでいた)。purge に失敗したURLはその回は送らず pending に残る。1回の上限 10,000 URL(超過は次回へ持ち越し・残数を表示)。
