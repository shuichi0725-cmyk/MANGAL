# 月次サニティ監査 = 検出器カタログ (本文)

★**索引 = CLAUDE.md「### ★月次サニティ監査」**。 ここはその**本文**(各型の経緯・実測値・是正手順・
自動適用してよいか)。 2026-09-06 に CLAUDE.md から逐語で移した(= CLAUDE.md 全体の 39.7% を占めており、
毎セッション読み込む必要が無いため)。 内容は**一字も要約していない**。

- 実行 = `python scripts/_monthly-distill.py run sanity`(前回比 Δ と、今回新しく出た行の一覧 `sanity-runs/new-rows-<日時>.tsv` を出す)
- ★とばす点検は無い(2026-12-28)。手元だけの点検は4本ずつ同時に動き(約8分)、楽天に聞く1本(#35・約25分)は最後に動く。
  旧 = 重い8本に「heavy」の印を付けて既定でとばし、文書に書いた `run sanity --heavy` は印が子に渡らず黙って捨てられていた
  → 2026-09-02〜12-19 の6回とも8本が動いていなかった。今は「動かなかった点検」が1本でも在ると exit 1、`_monthly-postflight.py` も通らない。
- 登録の突合 = `python scripts/_check-sanity-registry.py`(索引 ⇔ 本文 ⇔ DETECTORS の 3 点)
- 新しい型を足す時 = **本文をここに書き、CLAUDE.md の索引に 1 行足し、DETECTORS に登録する**(3 つ揃わないと番人が鳴る)

---

## ★月次サニティ監査 (= silent 例外の安全網)

個別例外を全部予見できない前提で、 ★**取込後に前月差分で異常を機械 flag** する:
- ★**登録の番人** = `scripts/_check-sanity-registry.py` (= 2026-09-06 新設。 **この節に書いた検出器が
  `_monthly-distill.py` の DETECTORS に載っているか**を突合する。 節に書いただけで登録し忘れると
  その検出器は二度と回らない = 規定は実装の保証ではない [[skill_rule_without_implementation]]。
  実測でこの日 4本(subtitle-orphan-volume / furigana / anilist-verify-gate / seed1-lost)が漏れていた。
  回さない理由が在る検出器は script 内 `EXEMPT` に**理由つき**で書く。 `run sanity` の先頭で自動実行)。
- ★ISBN消失層 = `scripts/_audit-isbn-loss.py` (= 前回本番に在ったISBNが理由なく消えていないか。 intake 末尾 + 週次でも回る)。
- 巻番号の外れ値 (= 年誤 parse「2022巻」型) / 著者ゼロ急増 / 重複ページ / **新レーベルの成年カバー率** / 新雑誌候補 / 文字化け PUA / 分裂スパイク / **外国版流入 (= ISBN国コード非9784)**。
- 土台 = `scripts/_coverage-audit.py` (= 真の公開数・被覆・品質 flag)。 ★**前月との差分**で「今月だけ急増した異常」を浮かせる。
- ★巻番号層 = `scripts/_audit-volume-numbering.py` (= merge解決後 page×edition で巻番号異常を3分類): **AUTO_FIXED**(上下完全揃い+gap=下=3型水増し、 promoteの`_fix_complete_sequence_numbers`が自動是正済=件数監視。 ~1,677件) / **MISSING_HALF**(片側欠落=取りこぼし=種4領域) / **GAP_OTHER**(真の欠番・外れ値1000等)。 ★AUTO_FIXEDが急増したら新たな誤番号型のsignal。
- ★フリガナ層 = `scripts/_furigana-audit.py` (= NDL公式読みground-truthで誤フリガナ検出。 [[furigana-ndl-audit]])。
- ★ヨミ取り違え層 = `scripts/_audit-kana-from-other-volume.py` (= **坊っちゃん型**: 部題・テーマ題シリーズで頁ヨミが「自頁の別巻題の読み」に化ける[『坊っちゃん』の時代のヨミ=アキノマイヒメ=第2部題で発見 2026-07-10]。 ★当て字情報に非依存=比較を「自頁の巻真題集合の機械読み」に閉じ、頁題読みと犯人読みの類似度<0.5の別物のみflag。 出力=`docs/production-diagnostics/kana-from-other-volume.tsv`。 当て字読み注記付き巻題[T・Pぼん/EYES金銀妖瞳型]は既知の許容偽陽性)。
- ★title化け層 = `scripts/_audit-title-eq-author.py` (= **title==著者名** の壊れレコード検出。 MADBクラスタリングで実タイトル/副題が脱落し series.title が著者名に化けた「夜明け」型。 kana も著者読みになり誤る。 出力=`docs/production-diagnostics/title-eq-author.tsv`。 該当は NDL by-ISBN で実題確認 → title/kana是正 or 抜粋本drop)。
- ★デラックス・レーベル割れ層 = `scripts/_audit-deluxe-label-split.py` (= **バーテンダー型** 2026-07-19に4連発で型化: 「◯◯デラックス」(KCデラックス/ジャンプ・コミックスデラックス/ビーボーイ…)は**レーベル名**なのに版種deluxeとしてstandardと分裂。SPLIT=巻相補(統合候補)/DUP=ISBN重複(汚染)/PARALLEL=別ISBNフル並走(**旧版×新装の正当2版の可能性=自動統合禁止**、3×3 EYES型)。出力=`docs/production-diagnostics/deluxe-label-split.tsv`。初回2026-07-19: SPLIT245/DUP24/PARALLEL181。是正はedition-overrides統合(バーテンダー/red Eyes/スピカ/これから俺は=適用済の型見本))。
- ★頁内書影重複層 = `scripts/_audit-cover-dup.py` (= **関東平野型** 2026-07-13: 同一頁の複数版に同じcover_url。 ★別ISBN×同一画像=Kobo補完の誤配置[同巻数ゲートが汚染で巻数一致した版を通す型]→Kobo再照会で出版社×巻数構成から帰属判定・タイは新しい版に残す。 同一ISBN×複数版=ISBN構造ダブリ[isbn-dup-cleanup領域・書影は症状]。 出力=`docs/production-diagnostics/cover-dup.tsv`。 versionsミラー[edition.volumes==versions[0]]は既知偽陽性=検出器で除外済)。
- ★**著者誤混入層** = `scripts/_audit-author-not-in-volumes.py` (= **よろしくメカドック型** 2026-08-02 ユーザ発見: 次原隆二の単独作に**秋本治**が著者として入っていた。秋本治の紐付き先は他が全て「こち亀」関連で1作だけ浮いていた。★判定= 頁の著者が**その頁のどの巻の書誌にも現れない**か。突合元は**楽天のauthor**(種1 metadata101 は古い書籍を収録しておらず、メカドックのジャンプ・コミックス12巻は1件も無く判定不能だった)。★他のsignalが駄目だった実測: series_key の qid と著者 qid の不一致=8,625件・「両方 writer_artist」で絞っても4,784件で、大半が**正当な原作+作画**(武論尊×池上遼一/原哲夫、アンソロジー、原作小説家 阿刀田高/橋田壽賀子/デュマ・フィス)。役割データが粗い([[author_roles_state]])ので**巻の書誌に載っているか**という一次情報でしか切れない。初回実測 **8,680件/5,120頁**。★自動削除禁止= 原作クレジット(矢立肇/富野由悠季)・スタジオ(さいとうプロダクション/ダイナミックプロ)・企画・解説者は表紙に出ないので大量に混じる。出力=`docs/production-diagnostics/author-not-in-volumes.tsv`。是正は `author-role-corrections.yml` の **remove**(誤クレジット人物の完全除去)。月次=新規増加分を見る)
- ★**版混在層** = `scripts/_audit-edition-mix.py` (= **ベルサイユのばら型** 2026-08-01 ユーザ発見: 「愛蔵版の書影が通常版に出ている」を追うと**版の取り違え**だった。中公愛蔵版2巻(9784120015601)が通常版(中公コミックスーリ)の2巻スロットに座り、**本当の2巻(9784124104257)は同巻番号に押し出されてどの頁にも出ていなかった**。同版に集英社の13/14巻まで混在し、発売日は元祖マーガレットコミックスのもの、しかも**元祖MC版は頁に存在しなかった**。★2signalを独立に見る: ①ISBN出版者記号の混在(TAIL=移籍で正当/HEAD/SCATTERED) ②★**楽天 seriesName(叢書名)の混在**=本命(愛蔵版もスーリも出版者記号は同じ978412なので①では捕まらない)。叢書名は表記ゆらぎが激しく(ジャンプコミックス/ジャンプ・コミックス、NICHIBUN COMICS/ニチブンコミックス)、**多数派と包含関係なら SERIES低、非包含なら SERIES高**に分けて優先度を付ける。初回実測: SERIES高1,241 / TAIL1,138 / HEAD448 / SERIES低411 / SCATTERED119。出力=`docs/production-diagnostics/edition-mix.tsv`。是正は `edition-canonical/*.yml` で版を再構築(★`suppress_types` に既存typeを列挙しないと旧版が残って**ISBNが重複**する。null だけでは bunkobon 等が残る=実踏)。月次=SERIES高の新規増加を見る)
- ★**楽天副題だけに出る抜粋本層** = `scripts/_audit-excerpt-subtitle.py` (= **Papa told me型** 2026-08-01 ユーザ発見: promoteの`DROP_SUBTITLE_PATTERNS`は**頁自身(種2)のsubtitle**しか見ないが、抜粋本の決定的証拠が**楽天のsubTitleにしか無い**ことがある。実例=『Papa told me（春/夏/秋/冬）』副題「シーズンセレクション」= 既刊の季節別選集(1996-11に4冊同時刊行)なのに本編と別頁化し、春だけ本編へ統合されて**4冊が3か所に割れ冬は欠落**。初回実測: **本番250頁/324巻**が該当。★**自動dropは禁止**= 副題の「〜セレクション/傑作集」は**レーベル名/叢書名**のことがあり(叶精作セレクション/クマのプー太郎セレクション/カプコン・セレクション型)、その頁の題は実在作品=消すと本物が死ぬ([[konbini_reprint_sweep]]と同じ教訓)。出力=`docs/production-diagnostics/excerpt-subtitle.tsv`(著者・巻数・レーベル・同著者他頁数つき=人が裁ける形)。月次=**新規増加分だけ**を見る)。
- ★**種1→種2 脱落層** = `scripts/_audit-seed1-lost.py` (= MADB(metadata101)に在るのに **種2に入らなかった**巻。 ★孤児series監査は「種2→本番」しか見ないので**この層は構造的に検出できない**[2026-07-26 ユーザ指摘]。 実測 **9,797巻**、脱落理由は**全件 `no_creator`**(schema:creator が空)= `_build-series-v2.py` のクラスタキーが「著者+題」のため著者不明の本を捨てる[[series_fragmentation_rootcause]]。 ★内訳: 成年1,339 / 非成年8,458。 題×レーベルで**2巻以上に纏まるのは1,168シリーズ**だが、その多くは**アンソロジー213 / 雑誌・ムック254 / オムニバス誌28**(著者が巻ごとに違う=著者空は正しい挙動)。 救済候補は実質**673シリーズ前後**(サムライキッズ33巻/メイドイン星矢26巻/集英社版学習漫画 日本の歴史19巻 等)。 出力=`seed1-lost.tsv` + `seed1-lost-groups.tsv`。 ★救済は種2再ビルドを伴うので未着手)。
- ★**孤児series層** = `scripts/_audit-orphan-new-series.py` (= **種2に在るのにサイトに1巻も出ていない** series。 ★根因: promote は**元頁駆動**(`SRC_DIR.glob('*.yml')` = data/manga + preorder-pages)で **DB駆動でない** → 種2に足しただけでは新規シリーズは出ない[新頁は予約ルートと取りこぼし頁化だけが作る]。 ★★**2026-09-06 裁定 = 全件の数字(47,631)を『未掲載の取りこぼし』として読むな**(Fable 5 が「出すものではない」と判断し、Opus 5 が実測で検算。 Opus 5 が3回 改善提案に挙げてユーザに指摘された経緯あり)。 実体= **98%が単巻**(BL/TL/レディコミ/ハーレクインの単発読切が主体)で **6割は楽天caption すら無く genre を確定できない**= 新規登録protocolの必須メタが揃わない = 載せない。 多巻はごく僅かで、中身は **既存頁の分裂クラスタ**(ラテン表記/新装版/別レーベル= ONE PIECE・幽遊白書・シティーハンター・CROWS…)、コンビニ廉価再録、外国語版、アンソロ/ムック、**裁定済みdropの再出現**。 → 頁化案件ではなく「除外」+「既存頁への統合」、頁化すると二重頁を量産する(HxH型/ARMS型の再生産)。 ★そこで検出器が **class列で機械照合**する: 題の正規化一致(ルビ括弧除去つき)/ ラテン題→本番slug一致 / 外国語版(ISBN非9784) / 裁定済みdrop題。 ★**著者ゲート**つき= 題が一致しても著者が1人も重ならなければ `同題別著者(要確認)` として**芯に残す**(同名別作品952件が正当に併存= 隠さない。 実例 剣客商売=さいとう版/大島やすいち版)。 ★あいまい一致(著者×題の包含)は class を動かさず **注記列 `類似頁`** に留める(呪術廻戦≡・東京卍リベンジャーズ〜場地圭介〜・デッドマウント外伝 のような本物の別作品を親作品に吸わせて隠していたため)。 出力= 全件 `orphan-new-series.tsv`(情報は落とさない) + ★**芯 `orphan-new-series-core.tsv`**(= 2巻以上 × class∈{未掲載, 同題別著者}。 実測 47,631→**844**、直近12か月 **515**)。 **月次は芯の直近12か月だけ見る**。 `--core-min-vols N` で閾値可変)。
- ★**頁は在るのに巻だけ出ていない層** = `scripts/_audit-shu2-unlisted-volumes.py` (= **トリニティセブン15.5型** 2026-09-06 ユーザ発見。 『七人の魔道士と日常風景 15.5』(9784040721446)は種2に在り本編頁も在るのに、 種2側で別クラスタに **number=15** で入っていて本編15巻と番号衝突し、どの頁にも出ていなかった。 ★既存監査の死角3つ: 孤児series監査=「そのseriesの巻が**1本も**出ていない」が条件で部分掲載は対象外 / Sugar&Spice型=**楽天題**が「親題+巻番号」を名乗るのが条件 / 巻抜け仮想=番号の**穴**を見るので15と16の間は穴にならない。 ★本検出器は**楽天非依存・種2駆動**= 本番に出ていないISBNを全部見て、持ち主の頁が既に在るものだけ残す(照合= SIBLING[同seriesの別巻が本番に在る] / TITLE[正規化題一致・ルビ括弧除去] / SLUG[ラテン題→本番slug] / NEAR[題の包含=弱い・芯外]、 いずれも**著者ゲート**つき)。 さらに**番号状態**で4分割: **MISSING**(番号ごと欠け=★芯) / DUP(同番号が別ISBNで既在=特装版・重版・別版の1巻。実測は別版が主で薄い) / VOL0(→`_audit-vol0-hidden-first.py`の領域) / YEARNUM(西暦が巻番号に化けた誤番号)。 初回実測 候補21,111巻→**芯107巻/72頁**(ドラベース1-11/蒼竜の側用人1-4/魔法科 侵攻編4-6/皆様の玩具です1-3/うちの3姉妹17-19…)。 ★**第2の鉱脈= x.5 の番外巻直撃**: 種2駆動だとトリニティ15.5自身はDUPに埋まるので、 ISBN題マップを1パス掃いて「題がx.5を名乗るのに本番に無い本」を出す(ガイドブック/ファンブック/公式ガイド/設定資料/特装版・同梱/「2.5次元」は除外)。 初回 **41件/親頁特定31件**(ホリミヤ10.5・青春×機関銃7.5と18.5・範馬刃牙10.5・テニプリ30.5・終わりのセラフ8.5・モテキ4.5・うさぎドロップ9.5・繰繰れ！コックリさん5.5と8.5・田中くん5.5と13.5…)。 ★.5巻を足す機構は[[half_volume_number_mechanism]](番人4か所を揃える。 **Zodのint()だけは失敗が頁ごとビルドskip=404**)。 出力= `shu2-unlisted-volumes.tsv` / ★芯 `-core.tsv` / ★`half-volume-candidates.tsv`。 ★索引の陳腐化を自動検知して作り直す(古い索引は解決済みの巻を復活させる=実踏)。 月次=芯の新規増加を見る)。
- ★外国版層 = `scripts/_audit-foreign-editions.py` (= ★**複数証拠**で scope外の外国語版を検出: ①latin題 ②シリーズ全ISBN非9784[978-4=日本] ③複数巻[typo説明不可]。 intakeの`foreigndrop`stageで`--apply`=純粋追加。 ★単巻のみ非9784はtypo懸念で報告のみ。 旧filterの穴=クリーンlatin題[Akira/Naruto外国版]がEMPTYslug/credit文字列依存をすり抜けていた、 を ISBN国コードで恒久封鎖)。
- ★AniListリンク層 = `scripts/_anilist-verify-gate.py` (= enrich全リンクをmatcher非依存の証拠合議[T題完全一致/W=P8731ラベル/R骨格/著者/年/巻/読切format]で採点。 FAIL/SUSPECTは `_anilist-adjudicate-gate.py`(dump native完全一致+著者ゲートでrelink/drop機械裁定)→残りAIスライス→`_gen-gate-overrides.py` で `anilist-link-overrides.yml` へ畳込=enrich除外/付替。 ★確認済みkeepは `data/seeds/anilist-link-confirmed.json`(key→a_idペア)で再フラグ抑止。 2026-07-18初回: 51,505リンク→drop813/relink616/FAIL 0化)。
- ★publisher層 = 各版の出版社は **種2 ISBN→metadata101 schema:publisher** から promote が自動導出 (= edition.publisher=当時社名、 work.publishers[]=社キー集合。 [[publisher_model_edition_level]])。 ★月次=**新規の未キー社名**(norm未解決)を巻数順に flag → 主要なら `data/publishers.yml` にキー追加。 alias追加は **ISBN出版者記号(帯)一致で同一実体を確認した時のみ**(だろう運転禁止)。 families/企業グループ畳みは**不採用**(実体=ISBN帯=統廃合に不変)。 生成器 `scripts/_gen-publisher-keys.py`。 ★ISBN-10/13混在を `_to_isbn13` で正規化必須。 ★2026-12-25〜 **社名 = 本を出した会社(発行元)**: 元の書誌が `[発売]星雲社`・`アルファポリス` と印で書き分けている本は、売る会社でなく出した会社を出す(部品 `scripts/_pub_role.py`・置き換えない組=同じグループの会社どうし 等の表 `data/seeds/publisher-seller-rulings.yml`)。 月次で新しい発行元の名前が入ったら `data/publishers.yml` に足す(無いと頁の出版社が「(unknown)」になる)。新しい組は `python scripts/_pub_role.py` が多い順に出す。
- ★**途中巻断片層** = `scripts/_audit-solo-truncated.py` (= **蒸留で新規頁を作った後に必ず走らせる**。「5巻だけの頁」等=vol1不在の孤立頁を検出。正体は大半が①**彼岸島型**=残巻が別cluster(本編/親作)に番号衝突で眠りdedup負け ②**分裂cluster**=誤題typo(ちちょっと型)/表記揺れ(第二部vs第2部型) ③コンビニ廉価断片(凍牌竜凰位戦=秋田トップコミックス型)。2026-07-27実測: ユーザ発見17頁→種4+53巻/page-dedup2頁/canonical2で全数是正。★入口側は `_torikoboshi-genpages.py` の**3ゲート**(ISBN既在skip/★vol1不在→保留/★近似題(既存頁と包含一致)→保留)が頁化前に堰き止める=**保留リストは人が裁定してから頁化**。頁化ゲートと事後監査の両輪)。
- ★**年サフィックス二重頁層** = `scripts/_audit-year-suffix-dup.py` (= **ハンター×ハンター型** 2026-07-28ユーザ発見: slug衝突解決の`-姓+西暦`suffixが「同名別作品」でなく**同一作品の別クラスタ**(MADB別ID再登録/表記揺れ/頁化やり直し残骸)にも機械適用され二重頁化。同著者229組中ISBN交差165=REDO_LEFTOVER145(同一_skey残骸)+CLUSTER_SPLIT20(HxH/弐十手/バキ道…)。★入口ゲート= `_torikoboshi-genpages.py` に 同_skey既出skip+**衝突×同著者=保留**(著者未確認も保留=検査してから登録)を実装済。月次=本監査の新規増加0を確認)。
- ★**巻×発売日の大逆行層** = `scripts/_audit-vol-date-regression.py` (= **ギャラ型** 2026-08-17 ユーザ発見「三巻以降別物」: 同一edition内で巻番号が進むのに発売日が**5年以上逆行**=同一クラスタに別作品/別時代の版が同居し番号衝突で接ぎ木された頁。ギャラ=リメイク1-2巻2019-20+原作3-8巻1980-81[原作1-2巻はdedup負けで不可視]。★ISBN有→無の境界が強シグナル。初回実測 **541頁/573版**(30年+86/20-29年116/10-19年199/5-9年172)、主流は「復刻・新装の先頭巻が旧初版の枠を占有」する逆ギャラ型[タンク・タンクロー/鉄腕アトム/ハレンチ学園]。出力=`docs/production-diagnostics/vol-date-regression.tsv`。是正2通り: 別作品=**ギャラ式頁分離**(同_skeyのstub×2+edition-overrides+★新設`anilist:false`でenrich混線遮断) / 同一作品の版違い=edition-canonical版再構築。月次=新規増加分を見る)。
- ★**canonical seed健全性層** = `scripts/_check-edition-canonical.py` (= **版canonical(693本)の番人**: ★壊れたseedはpromoteが`except: continue`で**無警告skip**しreflectは成功と表示する(実験人形ダミー・オスカーで実踏)ため専用検査が要る。見るもの= YAMLパース/slugとファイル名の一致/死にキー(manga.v2不在)/巻番号重複/release_dateが文字列か/種4取りこぼし(canonicalが裏取り済み巻を上書きして消す)/★**連載中の続巻取りこぼし**(検査7 2026-08-20新設=seed主版ISBNで種2を逆引きし同imprint・seed最終日以降の後続巻を検出。canonicalは巻を固定するので連載中は続巻が永久に頁へ出ない)。★reflectのcanonicalゲートに組込済(対象slugだけ`--slugs`で検査しNGなら反映中止)。月次=NG 0 を確認、鳴ったらseedへ種2の値で追記 or opt-in `open_tail: true`)。
- ★**数字表記揺れ分裂層** = `scripts/_audit-numeral-variant-split.py` (= **ロザリオとバンパイアseasonⅡ vs season2型** 2026-07-27ユーザ発見: ローマ数字/漢数字/カナ数詞(ツー)の揺れで同一作品のクラスタが割れ、後年の巻が別頁化する。正規化=共有 `scripts/_title_numnorm.py`(ゲート `_torikoboshi-genpages.py` と同一実装=直すなら両方に効く)。SPLIT=巻相補(統合候補・初回3件全適用済) / DUP=巻交差(二重頁疑い・初回16件=worklist) / SEQ?=題末尾数字の単巻(続編正当例[マンガ家さんと2]があるため**報告のみ・自動統合禁止**)。出力=`docs/production-diagnostics/numeral-variant-split.tsv`)。
- ★**廉価パック/BOX構成員層** = `scripts/_audit-price-pack.py` (= **猫と竜型** 2026-08-26型化: スペシャルプライスパック(2026-07宝島社)が正規巻と同題・同巻番号でMADBに入り、1.2.19で猫と竜1-3巻の主枠を2018原版から奪った。★署名はseries/edition層に無く **metadata101のschema:alternativeHeadline / description内ISBN(set)** にのみ在る=種1 raw直接走査。初回100件・本番掲載15件は全裁定済(是正2=サイコ幽霊愛蔵版[imprint'collection box'恒久drop]+白妖の娘セットISBN / 正当13)。★**合本型**(2026-12-29 本好きの下剋上): 予約の収穫から入った頁は種1に居ない=上の走査では見えない → 手元の楽天の題(`isbn-title-map.json`)が「プライスパック・合本・（1〜3巻）」を名乗る本が頁に在れば marker=合本の題 で並べる。方針=「合本」と**明記された本**は漫画の頁に載せない(2026-12-29 ユーザ裁定。愛蔵版・文庫版・1冊にまとめた版は合本ではない=漫画の側のまま)=巻の代わりに入っていれば外してふつうの巻を入れる。外した紙の合本は `data/seeds/gappon-rulings.yml` の paper に1行足す=合本コーナー `/gappon` に「紙の本」として出る。★同日、元の記録の題でも見るようにし、10桁の ISBN は13桁に直して頁を引く(「合本 真夜中の弥次さん喜多さん」= 楽天の題に「合本」が付かず見落とした)。これで新しく並ぶ秋田書店の7冊(1988〜91年・妖精国の騎士4と11 / 明るい青少年のための恋愛5・6・10 / 悪魔の黙示録1 / 1と2 8)は、前後の巻と番号が続くふつうの巻=正当。出力=`docs/production-diagnostics/price-pack.tsv`。月次=本番掲載の新規増加を裁定)。
- ★**number=0の1巻不可視化層** = `scripts/_audit-vol0-hidden-first.py` (= **泣かせたくてどうしよう型** 2026-08-26型化: promoteの「同editionにnumbered巻があればnumber=0をskip」規則が、無番号登録の**真の1巻**を続巻到着の瞬間に本番から消す。★is_extraは99.95%が1で番外編と区別不能=唯一の機械信号は「0巻日付<全numbered巻」。初回877件→HIDDEN_FIX66を**楽天題ゲート**(副題/アンソロ/限定版=HOLD)で46巻適用[孤独のグルメ/リボンの騎士等44頁vol1復元]。sink=種4-auto(source:vol0-first)。出力=`docs/production-diagnostics/vol0-hidden-first.tsv`。月次=HIDDEN_FIXの新規増加→--apply)。
- ★**レーベル表記ゆれ版分裂層** = `scripts/_audit-canonical-imprint-split.py` (= **ARMS型** 2026-08-28ユーザ発見「21巻が同じ箇所に分裂」: MADBのレーベル誤記(少年サンデーコミ**ツ**クススペシャル / 正=コミ**ッ**クス)を種2が別edition行として持ち、2026-08-17の「ギャラ型是正」一括処理がその区切りをそのまま `edition-canonical` へ焼き込んだため、21巻だけが別版タブへ分裂し**主版は21巻抜け**になっていた(=巻抜け仮想にも現れる)。判定= imprintを正規化(小書きカナ→大書き/中黒・空白除去)して一致する版が同一頁に2つ以上。★**自動統合は禁止**(新装版/復刻版が正当に別版な場合がある。トラジマのミーめ=2025復刻版が実例)。**巻番号が相補**なら統合候補、**重複**なら別run濃厚。裏取りは楽天seriesName(キャッシュ1パス走査で足りる)+Wikipedia刊行リスト。出力=`docs/production-diagnostics/canonical-imprint-split.tsv`。初回13件[ARMS是正済]。月次=新規増加分を見る)。
- ★**刊行run分裂層(名前非依存)** = `scripts/_audit-edition-run-split.py` (= **ARMSワイド版型** 2026-08-28ユーザ発見: 上の表記ゆれ検出器は imprint 文字列の近さで探すため、**英字レーベル名vs和名**(SHONEN SUNDAY COMICS WIDE EDITION ⇔ 少年サンデーコミックスワイド版)や**略称vs正式名**(KCスペシャル ⇔ 講談社コミックススペシャル)を取り逃す。そこで名前を一切見ず、①出版社一致(orISBN出版者記号共通) ②巻番号が重複しない ③合わせると連番 ④巻順で発売日が単調増加 の4条件で「1本のrunが2版に割れている」を検出する。★新装版/復刻版は②か④で落ちるので混ざりにくい。tierA=imprint正規化で一致(ほぼ確実) / tierB=名前が違う(要外部裏取り)。初回 **65ペア/59頁**(A8/B57) → 2026-08-28に全数裁定し **57頁を統合適用済(残7)**。★裁定の型: merge56/keep_separate2/other_issue1、うち**反証で1件が覆った**(biba-usagi-kozou=ノーラコミックスdeluxe→無印は真のレーベル変更の可能性。決着にはNDL by-ISBNで5巻の奥付シリーズ表示が要る)。★真因は3層あった: ①レーベル表記ゆれ ②**種2のクラスタ分裂**(編集クレジット混入・著者名の大小文字) ③★**種4(volumes-supplement)の `edition_type` 既定値 standard**(2026-07-28の続巻ハーベストが既定値で投入し、種2側に該当typeが無いため promote が『通常版/imprint=出版社名』という**実在しない幻の版**を作る型。the-band/hata-manjirou/hi-ni-nagarete/ennead/sekai-no-hate で実踏 = **canonicalを起こすのではなく種4のedition_typeを直すのが根本**)。出力=`docs/production-diagnostics/edition-run-split.tsv`。★自動統合禁止=楽天seriesName(キャッシュ1パス)+MADB容器ID `schema:isPartOf` +ISBN連番+刊行ペース+外部刊行リストで1件ずつ裏取りし、**反証役を別に立てる**(容器IDは*作品*容器で版容器ではない=単独では同一run証明にならない。243容器中81本が複数brandを含む))。
- ★**楽天題が「親題+巻番号」を名乗る未掲載巻層** = `scripts/_audit-subtitle-orphan-volume.py` (= **Sugar&Spice型** 2026-09-03 ユーザ発見「完結してるが抜けているし足りない」: 各巻が固有の巻題を持つ作品で、MADBが17/19/20巻を巻題(Somethin' stupid等)を**題として**別IDで登録→種2の著者+題キーが別sid(0巻/extra)に落とし、本編頁は「17巻欠け+18巻で終わり」に見えた。★既存監査の死角= 孤児sidは単巻・未頁化なので solo-truncated(孤立**頁**)の対象外、巻抜け仮想は内側の穴しか見えず**末尾巻**は「無い」ことが分からない。唯一の機械信号は楽天側(subTitle「Suger ＆ Spice 17」/ title「Rose＆Beast Sugar＆Spice19」)。★実装= 楽天キャッシュ2本(delta 828MB+旧373MB)を1パスし、副題/題末尾/題中の「親題+番号」を抽出→正規化題で既存頁と完全/接尾/接頭一致→そのISBNが本番page-indexに無い巻を列挙。列= 巻状態(MISSING_TAIL/MISSING_GAP/OTHER_ISBN=同番号が別ISBNで既在) × 種2(SPLIT=別sidに眠る/SAME_SID=同sidなのに未表示/ABSENT=真の取込もれ) × tier(A=著者一致) × 一致(EXACT/SUFFIX/PREFIX) × **疑**(YEARLIKE/EDITION/SPINOFF/LABEL/SEQTITLE/DROPIMPRINT/PUBMISMATCH/PREVIEW=偽陽性の型を落とさず立てる)。★芯= MISSING×A×EXACT×疑なし。初回= 候補23,957/芯**1,365巻・809頁**(ABSENT 1,134 / SPLIT 172[69頁: トリニティセブン19-34/六道の悪女たち9-26/ドカベンDT編32-34/Papa told me cocohana6-14…] / SAME_SID 59[0巻規則で隠れた真の0巻=ドラえもん/ハヤテ等・page-dedup残骸・override固定])。★**自動適用禁止**(SEQTITLE=リング2/トイ・ストーリー2型の続編題と番号入り巻題は機械で割れない・LABEL=本宮ひろ志傑作集7型の叢書番号)。是正はSPLIT=種4結線 or merge / ABSENT=既存の`_register-seed4-ndl.py`ゲート経由 / SAME_SID=per-case。出力=`docs/production-diagnostics/subtitle-orphan-volume.tsv`。★**第2部(楽天非依存)= edition-overrides固定頁の続巻取りこぼし**: overridesは巻を固定するので連載中は種2に続巻が来ても永久に出ない(canonical側の検査7に当たる番人がoverrides側に無かった)。初回**25巻/10頁**(フェルマーの料理8巻 2026-06 / 聖女に嘘は通じない6巻 / 壁抜けバグ12巻 2026-07 = 現役連載3頁)。出力=`overrides-frozen-tail.tsv`。月次= 芯の新規増加+第2部の連載中頁を見る。先に `_exists.py --build`)。★**適用は `scripts/_apply-subtitle-orphan-volume.py`**(2026-09-03 正式化。芯を機械ゲート= レーベル整合[正規化一致/**経験別名表**=同一ISBNを種2 imprintと楽天seriesNameが別名で呼ぶペア sid≥3(検出器が `.cache/label-alias-pairs.json` に同時生成)/自頁の既存巻の楽天seriesName一致/包含はstandard版のみ4字以上] × 対象版[楽天seriesNameに合う版>standard最大巻版、文庫・完全版だけの頁は見送り] × 発売日順[「日付を持つ巻」基準・1か月許容] × 同番号無し × ISBN未在 × series_key bind × override(editions固定)・canonical外。SPLITは種2版種keep/番号整合/アニメ系除外/0巻除外+**同クラスタ掃引**(採択sidの兄弟巻=楽天キャッシュに無い巻も拾う)。通過分を `volumes-supplement-auto.yml` へ純粋追加(source: seed2-split-auto / rakuten-title-tail)→ `.cache/subtitle-orphan-apply-stems.txt` を reflect --only へ。見送りは理由列つきで `subtitle-orphan-volume-review.tsv`(人はここだけ見る。日付逆行=頁側が新装/後刷り=版の付け直し案件が主、canonical頁は run 再構築案件)。初回累計= override 8頁 / 別sid 195巻・62頁 / 取込もれ 643+371+7巻。★SAME_SIDは apply では触らない= 人が裁く3型: ①**真の0巻** → ユーザ裁定(2026-09-03「0巻は全部漫画なら出してok」)で **`data/seeds/vol0-show.yml`**(ISBN列挙のopt-in。promoteの `get_vol0_show()` が number=0 のまま出す。載せる前に漫画か確認=ガイドブック/小説/フィルムコミックは載せない。ドラえもん0巻はoverride直書き) ②**page-dedup残骸**(dedupで落とした頁のsidが本編頁に結線されず巻が消える: Bird 3-8/ホヒンダ村1-8/Ψchic 10-11/Wジュリエット2 1-3,6-7) → `series-merge.yml` の merge_keys(非renumber)で結線 ③**MADB誤番号**(number=0/1 extra=1 に巻が畳まれる: 熱中!コボちゃん6-14型) → 楽天題の巻番号で種4。★レーベル違いも同裁定で「漫画なら出す」= 同社後継レーベル/表記違い/移籍は種4 standard、別社の別版(花の慶次 Bunch world版=新潮社全21巻)は `extra-editions.yml` の版タブ。除外した非漫画= スマグラー+4(プラチナコミックス=コンビニ)/あずきちゃん メディアブックス(アニメ)/ガンダムSEED アニメKC(フィルムコミック)])。
- ★**発売日ドリフト層** = `scripts/_audit-preorder-date-drift.py` (= **すてごろブッチ型** 2026-09-04 ユーザ発見「画像が古いままだと思ったら発売日が違う」: 予約(未発売)の巻は**後から発売日が動く**(延期/前倒し)のに、こちらはハーベストした日の値を握ったままで**追随する機構がどこにも無かった**。実例=すてごろブッチ!(9784091543295) 本番2026-08-28 / 楽天・NDL 2026-09-28 の1か月延期。★根因は2層: ①追随機構が無い ②★**promoteの予約頁合流ブロックに release-date-override が通っていない**(= cover/genre/genre-append/magazine に続く「予約頁は本流を通らない」穴の**5件目**。override seedに書いても永久に届かなかった) → 2026-09-04 に結線済(日付が動けば頁の出版年レンジも追随。★現在値が巻から導ける時だけ)。★証拠は**日次の楽天予約ハーベスト**(`.cache/preorders/preorders-latest-full.jsonl`)を1パス突合するだけで出る=liveを叩かない。★適用ゲート(`_apply-preorder-date-drift.py`)= 楽天が日単位 × **NDL(ISBN直引きの出版予定日)が一致** × 同ISBNが1頁1巻 × 未発売 × 層がPREORDER/SEED4/SEED2(canonical/overridesは保留)。★**NDL照合が要る理由**= ±1日のズレは「**NDL/MADB=奥付の発行日 / 楽天=店頭に並ぶ日**」の既知の仕様差で、機械的に楽天へ寄せると誤って書き換える(初回実測19件が該当=**変更しないのが正解**)。★楽天 salesDate の「**頃**」= 楽天も日付を確定していない印(ハーベストの43%)。単独では棄却しない(NDLが同じ日を持てば実在)。初回2026-09-04: 芯30 → **36巻/30頁を適用**(すてごろブッチ/さくらいろダイアローグ2=124日/おせん和な女7=212日/諸星大二郎短編集成=配本順変更で7巻分が1枠ずつ移動)。日次の手順10.6に組込済。出力=`docs/production-diagnostics/preorder-date-drift.tsv` + `-review.tsv`)。
- 既知の例外型: 再登録の別 ID 二重化 / MADB 形式変更 (= タグ消失・年→巻番号) / 成年誤 flag (= 新レーベル未カバー) / 雑誌漏れ (= cm105 凍結) / 巻番号水増し (= 下=3型)。

## 29. 版タブ先頭欠け層 (鉄腕アトム型)

- 検出器 = `scripts/_audit-edition-lead-gap.py` / 出力 = `docs/production-diagnostics/edition-lead-gap.tsv`
- ★2026-09-07 ユーザ発見(「鉄腕アトムが漫画内分裂している」)。 版タブが**途中の巻番号から始まり**、
  同じ頁の別タブが下の巻を持つと、1本の作品が割れているように見える。
  実体は分裂ではなく **その版の先頭巻がまるごと落ちている**(充填案件)。
  鉄腕アトム= 版「講談社コミックス(1993)」が v6,8-15 から始まっていた。 機械証拠は楽天ローカル題索引:
  `4-06-1013xx` = KCスペシャル 全7巻 / `4-06-3133xx` = 講談社コミックス 全15巻 = **別ライン**。
  v1-5,7 は種2に在るのに canonical が上書きして消していた。
- 判定 = 版が①2冊以上 ②ISBNを1冊以上持つ ③最小巻>1 ④同じ頁の別タブが下の巻を持つ ⑤最小巻<=20。
  正当な途中開始(新装版が5巻から復刻等)も拾うが、充填器の5ゲート(題完全一致/版元prefix/ISBN連番/
  発売日/著者)で**実在する本が見つかった時だけ**埋まる自己限定型。
- 月次で見るもの = **版数の新規増加**。 増えたら `--emit-targets` → `_volgap-local-fill-v2.py --targets`
  → `_volgap-adjudicate.py` → `_volgap-apply-fill.py --apply` の充填チェーンに流す。
- 初回(2026-09-07) = 99版 / 95頁 / ターゲット294巻 → 69巻を適用(24頁)。

## 30. 漫画内分裂層 (刊行runが同一頁の版タブに割れる)

- 検出器 = `scripts/_audit-intra-page-run-split.py` / 出力 = `docs/production-diagnostics/intra-page-run-split.tsv`
- 既存2本の穴を埋める: `_audit-canonical-imprint-split.py` はレーベル名の一致で探すので名前が違うと取れず、
  `_audit-edition-run-split.py` は**巻番号の重複ゼロ**を要求するので1巻でも重なると取れない。
- 判定 = 同一頁の2版が ①出版社/ISBN出版者記号が共通 ②合わせると連番 ③巻ごと最古の刷で日付が単調
  ④★**重なりが小さい**(重複<=2冊 かつ 重複/合併<=20%) ⑤どちらも単独では完結していない。
  ④が核心 = AKIRA(1984年版[1-6] と 2003新装版[1-6] = 完全重複)のような**正当な別版**を弾く。
  別版は全巻を丸ごともう一度出すので重なりが大きく、runの分裂は前半/後半なので重なりが小さい。
- 月次で見るもの = tier A/B の新規増加。 ★**自動統合は禁止**([[imprint_split_arms_type]]
  [[edition_run_split_arms_wide_type]])。 楽天seriesName・ISBNブロック・刊行リストで1件ずつ裏取りする。
  ★鉄腕アトムのように「統合ではなく充填が正解」の場合がある = 先に #29 を疑う。
- 初回(2026-09-07) = 8ペア / 8頁(全て tier B)。

## 31. 同人セレクション層 (ハル/POE BACKS型)

- 検出器 = `scripts/_audit-doujin-selection.py` / 出力 = `docs/production-diagnostics/doujin-selection.tsv`
- ★2026-09-07 ユーザ発見(頁「ハル」= hal-ayase)。 唯一の巻 9784865893540 の楽天 seriesName が
  **「POE BACKS 同人作家コレクション 268」** = 同人誌の商業セレクション。
  CLAUDE.md の掲載対象外(drop imprint patterns の `同人`)に該当するのに載っていた。
- ★**レーベル名では判別できない**: imprint は「Poe backs」で、同じレーベルには
  商業BL(Baby comics / Bébé comics / ザオメガバースプロジェクトコミックス)が31頁居る。
  判別できるのは**楽天の seriesName** だけ。
- 判定 = 本番掲載ISBNのうち楽天 seriesName/title/subTitle に「同人」を含むもの。
  **SERIES一致 = 強い信号**(seriesName に出た) / **TITLE一致 = 弱い信号**で分ける。
  ★TITLE一致は「同人を題材にした商業漫画」(大同人物語 / 美少女同人作家と若頭 / 同人はっけん伝 /
  電波教師 / 阿佐ヶ谷サキュバス同人物語)なので**掲載対象**。 混同しない。
- 月次で見るもの = **SERIES一致の新規増加**。 出たら実体を確認して non-manga-drop.yml へ。
- 初回(2026-09-07) = SERIES 14巻/6頁 → 全6頁を drop
  (同人作家コレクション / ハル / いちこ / 木野芽ササ / ヤタ = POE BACKS 同人作家コレクション。
   ティータイム = 白夜書房「同人誌まんが傑作選」全7巻・多数作家のアンソロジー)。
  ★POE BACKS 同人作家コレクションは **題 = 作者名**(作家個人の同人セレクション)という特徴がある。
- TITLE一致 154巻/29頁 は掲載継続。

---

## 32. 配信HTMLの中身が空の層 (AI書評家リーグ型)

- 検出器 = `scripts/_check-ssr-content.py` / 出力 = stdout(FAIL明細は `--list`)
- ★2026-09-15 実害。 `/column-ai-league` の静的HTMLが **h1=0・h2=0・本文0字** だった。
  原因 = AiLeagueClient が公開節数を **クライアントの現在時刻** から計算しており
  (`useState<number|null>(null)` → `if (now===null) return null`)、**サーバー描画では必ず null**。
  ★**ブラウザでは正常に見えるので目視では絶対に気づけない**。 typecheck も vitest も
  「描画結果が空」は見ない = 全緑のまま本番へ出る。 同型は `/browse` でも起きている。
- 直し方 = サーバー(ビルド時)の `Date.now()` を `initialNow` として渡し初期値に使う。
  初回クライアント描画も同じ値なので hydration mismatch なし。 マウント後に実時刻へ更新するので
  「再ビルド不要で毎週1節ずつ増える」性質は保たれる。
- 同時に **型B = 頁側 metadata 未設定で既定値を共有** も見る。 `/art-books` 163頁が
  title/description とも layout の既定のままだった(canonical しか設定していなかった)
  = Bing Webmaster「同一のメタディスクリプションが多すぎる」の実体の一部。
- 検査 = ①本文の実在(床150字。★**RSCのJSONペイロードを除外して数える**。 除外しないと
  空の頁でも `<script>` のJSONで床を超えて素通りする) ②h1がちょうど1個
  ③titleが既定でない ④descriptionが在り既定でない。
  ハブ/コーナー(約1,700)=**全数** / manga・author=各400サンプリング(`--full`で全数)。
- ★**out/(前回ビルド)を読むだけ**= ビルドしない・依存ゼロ・数秒。 ビルドが無い時は黙って exit 0。
- 月次で見るもの = **FAIL の新規増加**。 特に新しいコーナー/ハブを作った月。
  client component で **日付・乱数・localStorage** を使う頁が要注意(サーバーで値が無く null を返す実装になりやすい)。
- 初回(2026-09-15) = FAIL 189 → h1欠け1(`/column-ai-league`)・既定メタ共有188
  (`/art-books` 163 / `/column-ai-league` 14 / `/zenshuu` 10 / `/contact` 1 / `/sansedai-archive` 1)。
  全件是正済み(45dfb9553 / 8f28c9502)。 ★作品頁400・著者頁400のサンプルは FAIL ゼロ = 漫画本体は健全。

## 33. 同一slugを名乗るファイルが複数ある層 (白と黒型)

- 検出器 = `scripts/_audit-duplicate-slug-files.py` / 出力 = `docs/production-diagnostics/duplicate-slug-files.tsv`
- ★2026-09-15 実害(『白と黒』下崎)。 `data/manga.v2` は **ファイル名(SRC stem) ≠ 頁の `slug:` 欄(公開slug)**
  が正常形(slug-override頁)。 このため「別名のファイル2つが同じ公開slugを名乗る」状態が作れてしまい、
  **全索引ビルドで同一作品が2行**出る。 生まれる経路 = 公開slugを変えた(年サフィックス外し等)時に
  **旧名のファイルが残る**。 `data/manga.v2` は gitignore = 履歴が無く気づけない。
- ★**検出器#19(年サフィックス二重頁層)では構造的に見えない**: あちらは入力が
  `by_slug = {r[slug]: r for r in index}` で **同一slugの行が黙って後勝ちで畳まれる**
  (#19が見るのは `X-YYYY` と `X` という別slug名同士の対)。 だから索引でなく **ファイル実体** を走査する。
- 判定(消す前に必ず) = `python scripts/_promote-bulk-v2.py --only <stem>` の **total:**。
  `1`=源あり(残す) / `0`=源なし(残骸)。 中身の厚み(genres/catch の有無)でも裏が取れる。
  消す前に `.cache/` へ退避し、索引は
  `_build-list-index.py data/manga.v2 data --update <生stem> --remove <slug>` で張り直す。
- 月次で見るもの = **0組であること**。 1組でも出たら上の手順で裁定する(自動削除はしない)。
- 初回(2026-09-15) = 1組(`shiro-to-kuro-shimozaki` ← `shiro-to-kuro-shimozaki` / `...2026`)。
  残骸側を退避して索引 69,353 → 69,352。 是正後の再走査で **0組**。 走査は69,353頁を約10秒。


## 34. 源(SRC)なし manga.v2 頁の層

- 検出器 = `scripts/_audit-orphan-source-pages.py` / 出力 = `docs/production-diagnostics/orphan-source-pages.tsv`
- promote の頁producerは **2つだけ** = ① `data/manga/*.yml`(合成ソース) + `data/seeds/source-pages/*.yml`
  の src ループ ② `data/seeds/preorder-pages/*.yml`。 フルpromoteは冒頭で `data/manga.v2/*.yml` を
  **全削除**してから作り直すので、どちらにも源が無い頁は **次の月次で黙って消える**。
  しかも本番索引には載っている = **公開中の頁がある日いきなり404**になる。
- 再発する層である: 2026-08-26 に258件復元 → 2026-09-14 に414件で再実測 → **2026-09-17 に400件**。
  ★根因の多くは「src頁を作ったのに `.cache/apply/key2slug.tsv` に登録し忘れ」
  ([[new_page_creation_srcpage_key2slug]])。 2026-09-17 実測で **400件中398件が key2slug 未登録**だった。
- 復元手順(2026-09-17 実証・396件成功) = `manga.v2` から最小の源stubを `data/seeds/source-pages/` に作る。
  `_skey` は **頁ISBNの種2逆引きの多数決**(1本目のISBNだけで決めない)。 stubのキーは
  `slug`(= SRC stem) / `title` / `title_kana` / `_skey` / `_note_origin` の5つで足りる
  (著者は種2から引き直せる。 数値ペンネームのint化事故を避けるため書かない)。
- ★**復元後に必ず同値確認**する(`promote --only-file` → before/after の題名・ISBN集合・巻数を突合)。
  2026-09-17 実測 = 384/400 が完全同値、12件は題名そのままで巻が純増(= 源が消えて凍結していた頁の追いつき
  = 正常)、**4件は題名が変わった**。 後者は `_skey` が親シリーズを指してしまい、
  **別の生きた頁と重複**する型(『鎌倉ものがたり. 異界編』1巻 → 『鎌倉ものがたり』59巻。
  本番には `kamakura-monogatari` が別に実在)。 この4件は復元を見送り、per-case 裁定に回した。
- 月次で見るもの = **件数の増加**。 増えていたら、その月の頁化フロー(取りこぼし/日次/per-case分割)で
  源の永続化が漏れている。 自動復元はしない(上の重複型があるため)。


## 35. 手で巻を固定した頁の新刊取りこぼしの層(SHIORI EXPERIENCE型)

- 検出器 = `scripts/_audit-frozen-page-new-volumes.py` / 出力 = `docs/production-diagnostics/frozen-page-new-volumes.tsv`
- 楽天 live・約25分/約1,200頁 = 毎回、いちばん最後に動く(2026-12-28 より前は一度も動いていなかった)。
- 型: `edition-overrides.json` の editions や `edition-canonical/*.yml` で巻を固定した頁は、**種2にも楽天キャッシュにも無い新刊**が
  永久に出ない。 #27 第2部(overrides-frozen-tail)は「種2に来た続巻」しか見ないので、MADB が追いつく前の新刊=本命を拾えない。
- 発端(2026-10-05): SHIORI EXPERIENCE が 8/7 の頁統合で22巻固定 → 23〜26巻(2024-12〜2026-08・978-4-301=スクエニ新記号)が未掲載。
  当時の注記「9784301007227=後年付番」は誤り(=26巻)。 電子のみ続巻の全件調査の副産物で発見。
- 照合 = 楽天「題+次の巻番号」→ **巻番号を除いた題が頁題と完全一致** + 著者一致 + MANGAL のどの頁にも無い ISBN。 見つかれば次の番号も続けて引く。
  特装/限定/セット/BOX/ガイド/画集/小説/アンソロジーは外す。
- 初回(2026-10-05) = 1,191頁照会 → 31巻・13頁(★照合が「題を含む」だった版。 誤検出22= ルパン三世Y/officialマガジン・物語日本の歴史・
  うちの3姉妹 傑作選・俺の空 安田一平旅立ち編・うる星やつら アニメ版 → 完全一致に修正済)。
  本物 = サンダー3 10 / ゴルゴ13 222 / 釣りバカ日誌119 / 金瓶梅64 / 少年ケニヤ 角川文庫19-20(追加済)。
  要確認 = 昭和極道史34(楽天のみ)/ サーキットの狼 JC 23〜27(NDLで全27巻を確認)/ エスパー魔美(版の取り違え=per-case)。
- 是正の入れ口 = overrides 頁は edition-overrides の巻の並び / canonical 頁は canonical 本体(後勝ち)。 文字として差し込む(JSON/YAML を
  丸ごと書き直すと書式が変わり差分が数万行になる)。 書影は実物のある巻だけ cover-override(発売前の仮書影 .gif は入れない=発売後の差し替えを止める)。
- 月次で見るもの = 新しく見つかった巻(連載中の長寿作=ゴルゴ13・釣りバカ日誌・金瓶梅 は毎月出るので、出た分だけ足す)。

## 36. 拾ったのに頁に無い層(カクリキ2型 / 7/24種4全消し型)

- 検出器 = `scripts/_audit-harvested-not-on-page.py` / 出力 = `docs/production-diagnostics/harvested-not-on-page.tsv`(ローカルのみ・初回約50秒、以後は git 全版の読み出しをキャッシュ)
- 型: 一度は手元に来た巻(種4 に書いた/楽天予約で拾った/予約頁 seed に書いた)が、今どの頁にも出ていない。既存の番人はどれも見えない:
  `_audit-isbn-loss.py` は連続2回の反映の差しか見ない(基準線より前の消失は見えない)/ 巻抜け監査は途中の欠けしか見ない(末尾の最新巻が抜けても見えない)。
- 発端(2026-10-06): mangaseek の発売日一覧と突き合わせたら、発売済みの続巻が9/17分で19冊・10/6分で4冊抜けていた。辿ると原因は3つ。
  ①7/24 月次(MADB 1.2.18・1e107d9a4)が種4-auto を全消し(2,691 ISBN)。8/26 の復元は 8/21 直前の状態からだったので対象外 → 225冊が誰にも見えないまま消えていた(74冊を復元・`scripts/_restore-seed4-wipe-0724.py`)
  ②日次の楽天予約は「前回から増えた ISBN」しか分類しない → 初見で頁に入らなかった巻は二度と拾われない(予約頁の続巻は分類前に「過去ドラフトの再登場」として捨てられていた)→ `_preorder-increment.py` に再投入
  ③予約頁(preorder-pages)で作られる頁は種4を読まない(promote の予約合流は本流が同じ stem を書いた時だけ seed を退く)→ 種4に入れた97冊が頁に出ていなかった → apply-zokkan が seed へ直接追記
- 見る場所: A=種4(-auto/手動/-offset)の git 全版に一度でも載った ISBN / B=楽天予約の全スナップショット+累積履歴 `.cache/preorders/harvest-history.jsonl`
  (`_preorder-increment.py` が初見の ISBN を毎回追記=発売日を過ぎて予約の窓から外れた巻も引ける)で題・著者が頁と一致 / C=予約頁 seed の巻 /
  D=日次の保留簿 `preorder-triage.tsv` の git 全版(著者列が空の保留行は「題が1頁だけに一致+巻が頁max+1..+3」の時だけ拾う)。
  ★「頁に載っている」は ISBN 索引だけで判定する(種4や予約頁 seed に在るだけでは載っていない扱い)。種2・ドラフト・ISBN 除外簿・退役簿は対象外。
- class: ★LOST(頁に巻番号ごと無い)/ ★NO_PAGE(行き先の頁を決められない)/ ★HARVEST(予約にあり頁と一致するのに無い=日次の再投入が効けば消える)/
  FROZEN(行き先が overrides/canonical/予約頁=本体へ1件ずつ)/ NUM_PRESENT(同番号が別ISBNで在る=情報)。
- 確認済み簿 = `data/seeds/harvested-not-on-page-ack.jsonl`(`{"isbn13","reason","at"}`)。目で見て「戻さない」と決めた行は理由を書いて件数から外す
  (例: ねこぱんち頁に紐付いていた お江戸/おとなの ねこぱんち=別シリーズ、angorumoa の博多編=頁の分離が先、sandman=アメコミ翻訳の疑い)。
- 初回(2026-10-06〜07・是正後): ★LOST 0(確認済み7)/ ★HARVEST 10(AKIRA 4=新しい版の再刊・巻番号なし単巻9=人の判断待ち)/
  ★NO_PAGE 67(手動種4から外した歴史=画集・アンソロ・自選集等が主)/ FROZEN 32 / NUM_PRESENT 163。
  ★是正で回収した巻: 7/24消失74 / 日次の再投入153 / 予約スナップショット・保留簿から見えた発売済み続巻31 / 頁はあるのに続巻判定されない予約10 / 個別9。
- 月次で見るもの = ★3分類の新規増加。LOST/HARVEST は頁に足す(予約頁なら seed、overrides/canonical なら本体)、NO_PAGE は行き先を決める。

## 37. seed キーが頁に届かない層(改名頁型)

- 検出器 = `scripts/_audit-seed-key-reach.py` / 出力 = `docs/production-diagnostics/seed-key-reach.tsv`(約10秒)
- 型: 頁には SRC slug(源頁のファイル名)と公開 slug(`slug-overrides.yml` で改名した後)の2つの名前がある。slug をキーにする seed は約20本あり、
  どちらの名前で引くかが seed ごとにばらばらだったため、改名頁(約2,000枚)では「書いたのにエラーも警告も出ずに効かない」ことが起きていた。
- 発端(2026-12-06 仕様書試作 = `docs/spec-page-field-origins.md`): volume-exclude 3件(花の慶次 v20・カムイ外伝2冊が本番に残存)/
  author-overrides 9件(ゲーム屋ブッちゃけライフ=本番 `(unknown)`)/ catch・synopsis・genre-enrich 各44〜46件。
  同日 promote を `_seed_keys`(SRC→公開slug の順。公開 slug が別の頁の SRC 名と同じ時は引かない)と `_alias_expand` に統一した。
- class: UNREACHED(どの頁にも届かない=drop 頁の残骸が大半)/ SHADOWED(SRC 名と公開 slug の両方にキーがあり値が違う=公開側は使われない)/
  AMBIGUOUS(公開 slug が別の頁の SRC 名と同じ=その SRC 頁にだけ効く)。
- ★検出器の SEEDS 表は promote の引き方と**一致させる**(新しい slug キー seed を promote に足したらここにも足す)。
- 初回(2026-12-06・是正後): UNREACHED 166 / SHADOWED 76 / AMBIGUOUS 50。
- 月次で見るもの = 3分類の新規増加。SHADOWED はどちらの値を残すか人が決めて片方を消す。

## 38. 頁の巻がすべて別の1頁にも入っている層(カムイ外伝型)

- 検出器 = `scripts/_audit-subset-pages.py` / 出力 = `docs/production-diagnostics/subset-pages.tsv`(ISBN索引が古ければ自動で作り直す・約1分)
- 型: 頁 P の ISBN(2冊以上)がすべて別の頁 Q にも在る。#19(年サフィックス)・#33(同一slugファイル)は**名前**で見るので、名前の違う断片頁は見えない。
- 発端(2026-12-06): カムイ外伝が「第1部 / 第2部 / 全集だけ」の頁に割れ、統合先の override も別版(小学館叢書)を混ぜていた。
  横展開調査 = `docs/production-diagnostics/split-mix-2026-12-06/`。
- class: ★RESURRECTED(page-dedup で落としたはずの頁が出ている)/ FRAGMENT(作者が重なる=同じ作品の断片・二重頁=統合候補)/
  FOREIGN(作者が重ならない=同じ題の**別作品**の巻が大きい頁に混入=★統合禁止・混入巻を外す)。
  ★分類は目安: 混入で大きい頁の著者欄まで汚れていると FOREIGN が FRAGMENT に化ける(戦国自衛隊)。
- ★頁を外したら必ず `page-dedup.yml` に登録する。登録しないと次のフル promote で復活する(ワイルド7年別4頁 = 8/8 廃止→12/6 発見、U12 = 9/21)。
- 初回(2026-12-06・ワイルド7再廃止の後): RESURRECTED 0 / FRAGMENT 13 / FOREIGN 8。
- 月次で見るもの = RESURRECTED **0**、FRAGMENT/FOREIGN の新規。是正は1件ずつ外部書誌で確かめて(統合= page-dedup+override / 混入= volume-exclude+移設)。

## 39. 新装版/完全版が元作品と別頁に割れている層(7人のシェイクスピア型)

- 検出器 = `scripts/_audit-reissue-split-pages.py` / 出力 = `docs/production-diagnostics/reissue-split-pages.tsv`(ISBN索引 `.cache/isbn-page-index.json` と題マップを使う・数秒)
- 型: 新装版・完全版・愛蔵版が種2で**別 series**(題に「第一部」「1972」「リアルガール」等)・予約頁・源なし復元頁として入り、元作品とは**別の頁**になる。
  巻が重ならないので #38(ISBN の包含)でも、頁の中を見る #7/#25/#26/#30 でも見えない。同type合流で番号衝突して元頁から消えた版(ハヤテ完全版・テニス完全版)が予約頁として別に立つ形も同じ。
- 発端(2026-12-11 ユーザ報告「七人のシェイクスピア新装版が分裂してる。同型もありそう」): 走査で18頁を是正
  (7人のシェイクスピア/頭文字D/3D彼女/仁義S/五年生/D.B.S/キカイダー/イナズマン/恐怖新聞/BAROQUE/一騎当千/DUEL MASTERS/ハヤテ/天は赤い河のほとり/テニスの王子様S2・S3/ああっ女神さまっ/サルまん)。
- 判定: 頁の巻の楽天題の過半が「○○版」を名乗る × 同じ筆頭著者の頁の題と一致(EXACT)/前方一致(PREFIX)。
  ★英字題と和題の違い(DUEL MASTERS ⇔ デュエル・マスターズ愛蔵版)は拾えない。PREFIX は続編・外伝が大半。
- 是正(自動適用禁止): 楽天 caption で同じ作品と確かめる → `data/seeds/extra-editions.yml` で元頁に版タブ(元頁が edition-overrides 固定なら overrides の editions)
  → 別頁は `page-dedup.yml`(予約頁は preorder-pages から退役)+ `slug-aliases.yml`。
  ★series-merge の `separate_editions` は使わない(元頁の他の sid まで割れて幽霊タブが出る・タブ名がレーベル名になる。2026-12-11 一騎当千で実測)。
- 別頁のままでよい組(続編・外伝・別作)は `data/seeds/reissue-split-ack.tsv` に理由つきで書く(検出器が黙る)。
- 初回(2026-12-11・是正後): EXACT 1(三国志決定版=NDL429で未確認)/ PREFIX 1(ODESSEY=岡田史子作品集の増補新装版=判断保留)/ 確認済み除外31組。
- ★2026-12-28: 「リマスター版」「年度版」を足した(俺節・青春鉄道)。あわせて、2文字の題も題がぴったり同じ時は見る(それまで3文字以上だけ=俺節・銃夢が見えなかった)、
  元の頁を外す決まり(巻の過半が○○版なら元の頁と見ない)では年度版を数えない(青春鉄道の本編の頁は大半が年度版)。
- 月次で見るもの = EXACT/PREFIX の新規。★予約中の版(天は赤い河のほとり愛蔵版・恐怖新聞オリジナル版)は extra-editions が手書き=続刊は手で足す(#35 は overrides/canonical しか見ない)。

## 40. 作画者の抜け層(はたらく細胞BLACK型)

- 検出器 = `scripts/_audit-author-missing-artist.py` / 出力 = `docs/production-diagnostics/author-missing-artist.tsv`(NDL手元全件と楽天控えを1パス・約30秒)
- 型: 頁の著者欄に原作者しか居らず、漫画を描いた人が抜けている(原作者が writer_artist になっている)。
- 原因: 種2の取込(`_populate-v2.py`)が作者表(mangaka)に未登録の作者を黙って飛ばす。作者が後から登録されても過去の作品には結び直されない。
- 発端(2026-12-23): 全頁照合で約300頁。297頁中283頁が種2の作者行の時点で欠けていた → 294頁を `author-overrides.json` で是正。
- 自動の手当て: promote の `_role_credit_fix` ③ = 著者欄が全員[原作]の人で、過半数の巻に[作画]で載る人が頁に居ない時だけ足す(初回5頁)。
  役割タグの無い書誌(約3分の1)は自動では分からない = この検出器で拾う。
- class: ★ORIG_ONLY(芯)/ MISMATCH(本の記載に無い人が著者欄に居る=別人の疑い)/ PARTIAL(一部の人の抜け)。後の2つは同一人物の別表記・合作・アドバイザーが混ざる。
- 是正(自動適用禁止): 本の記載(NDLの役割)と楽天の著者で確かめ、`author-overrides.json`(キー=公開slug)へ。
- 月次で見るもの = ORIG_ONLY の新規。

## 41. 始まりの年が最古の巻より後の層(らーめん再遊記型)

- 検出器 = `scripts/_audit-start-year-late.py` / 出力 = `docs/production-diagnostics/start-year-late.tsv`(manga.v2 を1パス・約20秒)
- 型: 頁の始まりの年(year_started)が、載っている最古の巻の年より後。年は作者の年表・年のページ・一覧の年のしぼり込みに使うので、作品が別の年に並ぶ。
- 原因: 予約の巻(2026年)だけで予約頁を作り、後から前の巻(1巻=2020年 など)を足した時、promote の年の追随が
  「今の年 = 足した後の最古の巻の年」でないと動かず、作った時の年が残っていた。
- 発端(2026-12-25): 作者の年表を作った時に発見。207頁(全部 2026年のまま・差は1〜6年)。
- 自動の手当て: promote の予約頁の合流で、始まりの年 > 最古の巻の年 なら最古の年に合わせる(edition-overrides に年の明示が在る頁は触らない)。
- ★逆向き(始まりの年の方が早い)は、連載開始年を手で入れた頁などの正当な例が在るので見ない。
- 月次で見るもの = **LATE 0**。出たら、年を書いている種(preorder-pages / edition-overrides)か、混ざった古い巻(同じ題の別の本)のどちらが誤りかを見る。

## 42. 題の言葉の番人(キテレツ大百科型)

- 検出器 = `scripts/_audit-title-word-drops.py` / 出力 = `docs/production-diagnostics/title-word-drops.tsv`(元ページを1パス・約20秒)。先に `python scripts/_exists.py --build`(ISBN索引が古いと「出ていない」と誤る)。
- 型: 題に「の秘密」「の謎」「大百科」「大研究」「漫画集」「映画」「劇場版」などの言葉が入るだけで、関連書とみなして外していた。ふつうの漫画の題にも使う言葉なので、本当の漫画が黙って消えていた。
- 発端(2026-12-25): 全集の一覧で「キテレツ大百科=ページはありません」と出ていた。洗い出すと 漫画73作+漫画家が描いた映画・アニメの漫画版25作。新しく作った物と合わせて128頁を載せた。
- 今の決まり: **言葉だけでは外さない**。判定の正本 = `data/seeds/title-word-rulings.tsv`。promote(`_promote-bulk-v2.py`)と取り込みの写し(`_promote_drop_patterns.py` ほか)は、この表を先に見る。
- 月次で見るもの = **未判定 0 / 載せると決めたのに出ていない 0 / 外すと決めたのに出ている 0**。未判定は、中身(楽天の紹介文・書名の副題・作者・レーベル)を見て表に1行足す。言葉の規則を足して済ませない。
- 副題も見る(田邊剛『インスマスの影』は、シリーズ名「ラヴクラフト傑作集」で外れていた)。

## 43. 寄せ集めの本の番人(総点検1,091頁型)

- 検出器 = `scripts/_audit-anthology-credits.py` / 出力 = `docs/production-diagnostics/anthology-credits.tsv`(manga.v2 と国会図書館の手元の控えを1パス・約10秒・外へは聞かない)。
- 型: 寄せ集めの本(アンソロジー)は載せない決まりだが、題に「アンソロジー」と出ない本が多く、作者が1〜4人だけ出ている普通の頁に見える。
- 発端(2026-12-27): 総点検の表で444頁と見積もり、同じ物差しで全頁を見直したら約1,091頁だった(題に出ない物がさらに在った)。
- 物差し(2026-12-21 裁定): 国会図書館・MADB の作者欄が「○○ [ほか]著・他著」(= 同じ役の人が4人以上。目録の決まり)/ 4人以上が並ぶ /「○○編」だけ / 楽天の作者欄が「アンソロジー」。
- 頁を作る時に止められない理由: 新刊の頁は国会図書館に本が入る前に作る。楽天の作者欄は「/」で3〜4人までしか出ず、「ほか」はふつうの新刊(原作者クレジット)にも付く。
- 残す線: 学習まんが / 1人の原作を何人かで漫画にした本 / 1つの話の合作・1人の選集・3人以下。残すと決めたら `docs/production-diagnostics/anthology-credits-ack.tsv` に stem と理由を1行。
- 外し方: 予約頁は `data/seeds/preorder-pages` から外して `preorder-deny.jsonl` へ(両方要る)。ほかは `non-manga-drop.yml`(鍵が別の作品と重なる時は `company-nonmanga-drop.json`)。本番が公開中の頁は転送も見る。
- 月次で見るもの = **前回に無かった頁**だけ。★自動では外さない。

## 44. 元の版・ほかの版が出ていない層(度胸星型)

- 検出器 = `scripts/_audit-edition-runs.py`(中身 = `scripts/_edition_runs.py` の scan + plan・約4分・手元だけ)/ 出力 = `docs/production-diagnostics/edition-runs-missing.tsv`(全候補: 種類・頁・出ていない版・今出ている版・確かさ)。
- 型: 元の記録(種2)には在る版が、頁に出ていない。例 = 『度胸星』は 2000年 小学館の版が消えて 2007年 講談社の文庫だけ、『11人いる!』は初版が消えて後の版だけ。始まりの年・会社も後の版の物になる。
- 原因: 頁を作る道具(`_promote-bulk-v2.py` の `get_editions_with_volumes`)が、同じ種類(通常版どうし・文庫版どうし)の版を1つのタブに畳み、巻の番号1つにつき1冊だけを
  「頁の中で冊数の多い会社の本」から選んでいた。負けた本は**記録も残さず捨てられる**。番号(ISBN)の無い古い本は必ず負ける。
- なぜ気づけなかったか: #14 は捨てられた本を「同じ巻の重なり」と数えて害なしに入れていた / この型を見る道具(`_audit-edition-typemerge-loss.py`・`_scan-hidden-editions.py`)は作っただけで月次に入っていなかった / #10(版の混ざり)は「重い」印で一度も動いていなかった。
- 今の決まり: 元の記録の本は1冊残らず「頁に出す」か「出さない理由を書く」。判定 = 会社+レーベル+発売の流れで版に分け、一番古いそろった版を通常版、ほかは「レーベル(年)」のタブ。
  表 `data/seeds/edition-runs.tsv`(元の記録の番号ごとに tab / hide+理由 / add)を頁を作る道具が読む。表が無ければ従来と同じ。
- 確かめ: `_edition_runs.py try` で全部の頁を試しに作り、`check` が「今出ている本が消える・同じ本が2か所・番号と日付の順が合わない・作者や連載誌が変わる」頁を自動で表から外す(`edition-runs-rulings.tsv` に「そのまま」)。
- 触らない頁: 手で版を決めた頁(edition-canonical / edition-overrides / separate・renumber)、番号の記録が無い本が並ぶ頁(約370・比べようが無い)。一覧には種類を分けて出る。
- 直し方: `python scripts/_edition_runs.py refresh --write`(約8分)→ `.cache/edition-runs/changed.txt` の頁を `_reflect-targeted.py --only-file` で作り直す。
  ★最初の1回は 2026-12-28 に済み(ユーザ Go「go」・3,243頁)。以後は月次で「変わる頁」だけ直す。**300頁を超えて変わる時は、理由(元の記録の更新か、道具の変更か)を確かめてから**。
- 控えの書き方(`data/seeds/edition-runs-rulings.tsv`・頁・種別・判定・理由): 頁まるごと = `版`/`外す`/`そのまま`。1冊ごと = `同じ:M…`(同じ作品)/`別:M…`(別の本)/`待ち:M…`/
  `抜く:M…`/`消す:M…`(今出ていても消してよい = この漫画の巻ではない)/`主:M…`(元の版の巻)/`組:M1=M2`(M1 は M2 の版に入れる)。
- 種4で足した巻を特定の版に入れたい時は、その行に `run_with: M…`(その版の本の記録の番号)を書く。無ければ通常版に入る。
- 前に「別の版の番号」として volume-exclude で外した本も候補に戻して見る。**元の版が1冊も変わらず**、その本が自分のタブに入る時だけ出し、`--write` が外す一覧からその行を消す。
- タブの名前: 楽天・国会図書館の題に「完全版」「新装版」などが在ればそれ、無ければレーベル(年)。
- 罠: `try` は `--jobs 3`(4つだとメモリ不足で1つ落ちた事がある)。`check` は変わった頁に「そのまま」を書いて表から外す = **もう表に在る頁に続けて回さない**(直した物が元に戻る)。
- 元の記録そのものに無い版はこの点検では見えない → `python scripts/_edition_runs_rakuten.py`(約20秒・楽天の手元データ・一覧だけ)= `docs/production-diagnostics/edition-runs/rakuten-only.tsv`。
  - ★足す・足さないを決めた本は `data/seeds/outside-books.tsv` に1冊1行(扱い = 足す/足さない/番号・理由つき)→ `python scripts/_edition_runs.py plan --write` → 変わる頁だけ反映。書いた本は一覧に二度と出ない(12/28 夜に元の版 444冊・230頁を足した)。1つの版だけに固定した頁(edition-overrides の `editions`)は、固定を外さないと足しても出ない。
- 月次で見るもの = 「元の版が出ていない」「2つの版が混ざっている」の新しい行 + 最後の「今の頁に出ていない本」の内わけ。
- コンビニ版の見分けは記録の全部の欄(MADB の2つ目のレーベル・国会図書館の叢書名)で見る。レーベル欄の1つ目だけだと「キングシリーズ / 漫画スーパーワイド」を見落とす。
