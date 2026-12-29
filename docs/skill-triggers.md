# MANGAL 更新系 呼びかけ早見表 (= skill一覧。2026-07-04 skill化完了)

ユーザ→Claude のトリガー語と、対応する skill / 内容 / 所要。
skill 実体 = `.claude/skills/<name>/SKILL.md`(git追跡。Opus 4.8 等でも同じ手順で運用可)。

| あなたの言い方 | skill | やること | 所要 |
|---|---|---|---|
| **「反映して」** | reflect-targeted | 直した頁だけ本番manga.v2+索引+テスト同期+push(検証ゲート内蔵)。フルpromote禁止 | 数分 |
| **「テスト環境に出して」** | test-deploy | 対象頁を .preview-data へ投入/入替+索引再構築+push(反映15-20分・追いpush禁止) | 数分+待ち |
| **「本番待ちテストに出して」** | prodwait-preview | 前回週次以降の全変更を一括preview投入=次の週次の事前レビュー(`_prodwait-to-preview.py --push`・ドラフト温存・mtime汚染ガード) | 数分+待ち |
| **「本番化して」** | productionize-drafts | 確認済み予約ドラフトをpreorder-pages(恒久)へ昇格+preview解放。週次蒸留で本番公開。R2配信はしない(=週次/差分反映が担う) | 数分 |
| **「週次蒸留して」** | weekly-distill | 本番へのフルビルド+R2フルアップ(事前再生成→build~2.5h→差分PUT→疎通確認)。コード変更を本番に出す唯一のルート | ~3-4時間 |
| **「差分反映して」** | diff-deploy | 変更ページだけ部分ビルド→本番R2へ選択PUT+cache purge。**コードドリフト時は自動abort→週次へ** | 数分 |
| **「機能蒸留して」** | feature-distill | **コードのみ**本番反映=非漫画の面(ホーム/検索/AI書評/コーナー/ジャンル面)+共有チャンクだけPUT。漫画66k頁・索引・calendar不変。データ凍結staging+コーナーJSONガード内蔵 | ~30分 |
| **「日次蒸留して」** | daily-distill | 2本立て=楽天予約ハーベスト(未来・カレンダー供給)+NDL新着回収+ヨミ照合キュー+カレンダー更新 | 数分〜 |
| **「後退蒸留して 〈年〉」** | backward-distill | 過去年をNDL発見→仕分け→掲載ゲート→preview生成(被覆台帳更新) | 年次第 |
| **「月次蒸留して」** | monthly-distill | `_monthly-distill.py status`→新releaseなしなら終了 / phase1(読み取り専用の差分report)→**Goサイン必須**→phase2(--go引用)→run intake(デタッチ)→頁化→run sanity→postflight | ~3時間+ |
| **作品名+リンク(Wiki/NDL)を貼る** | percase-fix | per-case是正(イアラ式): 汚染除去/版分離/巻補完/variants。型別seed早見表つき | 1作数分〜 |
| **「新規追加」「新刊入れて」** | new-manga-register | 新規マンガ登録(順番固定: 全巻回収→題→ヨミ→一括→enrich→欠落表)。テスト先行→GO→本番 | 件数次第 |
| **「取りこぼしして/取りこぼし続けて」** | torikoboshi-harvest | サイトに出ていない孤児作品44,533件の書誌をISBNで楽天回収(cache→liveの2段・resumable・429はbackoff吸収)。頁化はしない=素材収集 | 500件/回 |
| **「取りこぼしNDLして/取りこぼしNDL続けて」** | torikoboshi-ndl | 楽天で埋まらなかった孤児1,989件をNDL(ISBN直引き)で補完。★NDLの題ヨミ(transcription)=ground truthが取れる。resumable・429はbackoff吸収 | 300件/回 ~7分 |
| **「Koboして/書影補完して/Kobo続けて」** | kobo-covers | Kobo電子版の書影で紙の欠け巻を補完(装丁目視ゲート必須) | 10-20作/回 |
| **「帯混入直して/激マン型見て」** | band-intruder-fix | 少数帯×日付逆行の混入巻をNDL×楽天でスワップ是正 | 数分〜 |
| **「和訳エンリッチして」** | wayaku-enrich | AniList英語descの60-120字和訳要約→synopsis-ja.json純粋追加。★未訳カウントの大半は素材ゼロ=対象外、実仕事は月次dump更新後の小さなdelta | ~100件/batch |
| **「エンリッチして」** | enrich-catch-synopsis | キャッチ(一覧惹句20-40字)と詳細(頁あらすじ60-120字)を全巻紹介文から役割分担生成+ジャンル要素付与 | 100件/batch |
| **「外部エンリッチして/外部エンリッチ続けて」** | external-enrich | 楽天captionが枯れた旧作層に Wikipedia+魚(TinyFish) の一次情報でキャッチ/詳細を付与。**掲載境界(アンソロ/傑作選/コンビニ廉価/ムック/合本)と材料なしは書かずに hold台帳へ**。Opus運転前提 | 18-20件/回 |
| **「あらすじ検品して/あらすじ検品続けて」** | synopsis-audit | synopsis-ja.json(3.9万)の「別作品の内容」型を機械flag(語彙交差)→AI裁定→--fix是正。スワップはペアで直す。**Opus運転前提** | 20-40件/回 |
| **「巻説明つくって」「単行本説明つくって」** | volume-desc | 単行本(巻)単位の説明文を楽天itemCaptionから生成→seed純粋追加(表示結線は未定)。**Opus 4.8運転前提** | 100巻/batch |
| **「Wiki蒸留して」** | wiki-distill | Wikipedia書誌(巻別ISBN+日付)で壊れた長期連載をcanonical復元(釣りキチ65巻等で実証・fail-closedゲート) | 10作/回 数分 |
| **「巻抜け仮想」** | volgap-audit | 残巻抜け算出(~2分)。単巻切り詰め検出(solo-truncated)・巻出力監査も同居 | ~2分 |
| **「ai書評追加」** | ai-review-add | AI書評家リーグ(corner9)の新節。課題図書+共通プロンプト+Claude Opus 5 の書評をチャットに出す→ユーザが他AI4本を貼る→verbatim格納+番人(`_check-ai-reviews.py`) | 1節 |
| **「マンバ蒸留して/マンバ蒸留続けて」** | manba-distill | manba.co.jp の302 Location から BookLive title_id を採取(★BookLiveには1リクエストも出さない=停止札を守る)。同定ゲート2段+版違いガード・誤同定0%実測・resumable。**反映はGO必須** | 100件/回 ~17分 |
| **「試し読み拾って」** | tameshiyomi-harvest | BookLiveのtitle_idを魚で収集→tameshiyomi-booklive.jsonl(判断はscript・AIは保留裁定のみ・Sonnet運転前提・--limit100まで) | 100作/回 ~5分 |
| **「仮書影反映して」** | placeholder-cover-refresh | 柱⑩が溜めたcover-override.jsonlの未反映slugを列挙→targeted反映(Opus+専権。手順はskill内に明文化) | 数分 |
| **「カラー版して/カラー版差分して」** | color-editions | Koboカラー版の収集(全量={カラー版,フルカラー}×ジャンル分割×多ソート / 差分=--delta新着追記=アイドル柱⑪)。★照合buildは表示復活を伴う=ユーザGO必須 | 差分~数分 |
| **「ジャンル検品して/Gemini検品」** | gemini-genre-audit | 本番provisionalジャンル・要素(~25k頁)をGeminiブラインド検品→不一致だけ裁定。429まで回す常設アイドルジョブ・試し読みと並走可 | ~500件/日 |
| **「アイドル運転して」/「やめて」** | idle-run | 常設柱(試し読み+ヨミ照合+完結判定+素材ハーベスト+…+NDL全件データの差分足し)を無限ループbackground起動。やめて=成果無駄なく即停止・同語で再開。Sonnet運転前提 | 無期限 |
| **「素材ハーベストして」** | material-harvest | 本番に書かず素材だけ収集(発売日精密化/wiki本文+infobox/賞P166/魚残差)。生成・反映は各既存protocol。Sonnet運転前提 | フェーズ次第 |
| **「JPROして」「〈作品名〉でJPROして」** | jpro-harvest | **Opus per-case**: 巻抜けを1件ずつ 穴の検死→JPRO全ISBN照会→楽天/NDL裏取り→適用→記帳。一括収穫の柱⑫は2026-08-05退役(偽穴・版取り違えを裁き切れない) | 1作数分 |
| **「Web材料集めて [N]」/「Web材料続けて」/「Web材料判定して [N]」/「Web材料止めて」/「Web材料どう?」** | web-material | 巻数5以上・見える要素3以下の頁を巻数の多い順に、HaikuがWebで集めた材料を漫画ごとの器(いつ・どこで・何を)へ。集めるだけ・本番に書かない・器はローカルのみ(git外)。再開可。判定して=器の材料からHaikuで付与案(案だけ) | 1作 約2.5分・約$0.015 |
| **「ラブコメ判定して/続けて」** | romcom-judge | romance∩comedy候補(残~4,600)を材料ベースでromcom裁定→台帳へ逐次保存(fail-closed・知識判定禁止・**Sonnet運転前提**)。適用=「ラブコメ適用して」(Opus+専権) | 100件/batch |
| **「要素収集して 〈作品〉」/「要素収集続けて」/「要素収集やり直して 〈作品〉」** | element-harvest | ジャンル・要素を付ける前段の**材料集め**(付与しない・本番に書かない)。AniList関連作のタグ・Wikipedia・タグ一覧は道具が自動、百科(アニヲタWiki)・公式・考察・ネタバレは魚で検索し、運転者は開く頁と段落を**番号で指すだけ**(文面は道具が切り出す・読んでいない段落は指せない)。止め札+robots+対象外サイトは道具が断る。数を回す時は**自動運転**(`_element-harvest.py auto` / `_element-batch.py`= 道具が Haiku を土台なしで呼ぶ)。**試行中(v0.5・試金石=俺ガイル)** | 1作 約2分(実測) |
| **「要素付与して 〈作品〉」** | element-assign | 要素収集の束から、ジャンル・要素の**付与案**を作る(本番には書かない)。AniListは票で機械仕分け、語彙の語は材料から機械で拾い、**Sonnet 5.5 を道具が土台なしで1回呼んで** 芯・在る・違う を判定、根拠は道具が一字一句で検査。新しい語は付けずに候補台帳へ。運転はどのモデルでもよい。表に出すのは強い順に最大10語、残りは隠して持つ。**試行中(v0.10・試金石=俺ガイル)** | 1作 約20秒 |
| **「見直し流して [件数]」/「見直し点検して」/「見直しどこまで」** | element-review | ジャンル・要素の**全件見直し**。見直しの表(全頁・経路A/L/W/後)の順に、手元の紹介文を **Haiku が2回判定**して付与案を作る(本番には書かない・続きから再開)。点検=流した回を30頁抜き取り、誤りの**型**を報告(Sonnet。道具は直さない) | 100件 約25分 |

## 常時参照系skill(トリガー語でなく状況で発動)
| 状況 | skill | 内容 |
|---|---|---|
| 楽天/NDL/キャッシュを引きたい | external-data-access | **必ず `_lookup.py` から**(レート1.3s内蔵・キャッシュ資産マップ・NDL不在≠不存在) |
| 60秒超のジョブを走らせる | long-job-ops | 生存確認・監視の絞り方・ハング判定・wrangler/シェルの罠 |
| 「表示がおかしい」と言われた | display-bug-triage | 環境特定→キャッシュ→stale生成物→データ実体の順で1往復診断 |
| APIが無い+WebFetchが弾かれるサイト /「TinyFishで」 | tinyfish | `_tinyfish.py fetch/search`(無料枠のみ・search=GET・Agent/Browserは有料=ユーザ承認)。序列=_lookup.py→WebFetch→TinyFish |
| **「魚で調べて」** | tinyfish | **TinyFishだけ**で調査(他ソース使わない) |
| **「魚などで調べて」** | tinyfish | **全ソース調査**(_lookup.py→WebFetch→TinyFishのエスカレーション込み) |
| **「アクセス解析して」** | cf-analytics | `_cf-analytics.py web`(訪問者/人気ページ/国=主役)+`report`(Worker総req/エラー率=クロール込み) |

## skill でない便利トリガー
| 言い方/操作 | 内容 |
|---|---|
| 本番URL末尾に **#debug** | 本番でも診断チップ(画像なし/巻抜け/コピー等)を表示(localStorage永続)。**#nodebug** で解除 |
| 「月次蒸留して」の Go サイン | 「OK」「進めて」「ゴー」等の明示的肯定のみ有効 |

## 厳守ルール(全skill共通)
- 本番R2への build/sync は「週次蒸留して」以外で自発実行しない
- 価格の静的表示は絶対禁止(動的取得のみ)
- NDL/楽天 live は 1.2-1.3秒/req・429=即中断
- 推測・捏造で埋めない。不明=報告して待つ
- push後のpreview反映は15-20分・追いpush禁止

- **ISBNダブリの続き/ISBNダブリ潰して** = skill `isbn-dup-cleanup`(検出→層別→判定→適用→検証。進行状態=memory isbn-dup-cleanup-state)
- **Kindle穴埋めして/続けて** = skill `kindle-harvest` の「★穴埋め」(巻番号つきの取り直し・12/22新設・Sonnet運転可)
- **Kindle収穫して/続けて/止めて/どう?** = skill `kindle-harvest`(Creators APIでKindle版ASINを電子優先で収集・11秒/単位・429/403即停止・二重起動禁止・集めるだけ。Sonnet運転可)

## 実験環境(2026-12-08〜)
| 言い方 | やること |
|---|---|
| (サイトの改修全般) | 実験ブランチ `exp/site`(worktree `C:\Users\chiba shuichi\code\mangal-site-exp`)で直して push → https://exp-site.mangal-preview.pages.dev 。週次には出ない |
| **「テスト環境に移して」** | `exp/site` を作業ブランチへ merge → push(テスト環境に出る・次の週次で本番)。★合図はこの言葉だけ=別の用件への「go」では移さない(2026-12-29)。合流の前に `python scripts/_guard-exp-to-test.py --check`。★「テスト環境に出して」(=test-deploy・作品頁)とは別 |
| 日次蒸留 | ★変わらずテスト環境(作業ブランチ)で行う |
