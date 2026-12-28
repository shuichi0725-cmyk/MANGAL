---
name: scope_konbini_anthology_adult_drop
description: コンビニ限定は絶対drop・アンソロジー疑い/成人向け疑いもdrop(2026-12-21 ユーザ裁定)。★外す前に普通の版が無い事を3つの資料で確かめる(12/28 に間違って外していた33作を戻した)
metadata:
  node_type: memory
  type: feedback
  originSessionId: 755047e6-7296-4808-a51c-66191261d420
  modified: 2026-12-21T08:52:46.204Z
---

ユーザ裁定(2026-12-21):「**コンビニ限定は絶対ドロップ**」「アンソロジー疑い、かつ成人向け疑いもドロップ」→「進めて」。

**Why:** 本番で「本当にあった」を検索すると、実話誌の再録アンソロジー(竹書房ぷち/メガ盛・芳文社〜盛!〔生〕・講談社の読者体験もの)と
コンビニ廉価版(SP pocket wide・蒼コミックスBLACK BUNKO・ぷちの単著再録)が126頁中120頁を占めていた。6/19の「アンソロはシリーズ単位でまとめる」より新しい方針。

**How to apply:**
- 仕分けの決め手 = 1冊の作家数(頁の authors 4人以上)/楽天 author が「アンソロジー」「〜他」/著者「オムニバス」/廉価判型レーベル/H体験談系。
- 残すのは単著の連載・単著本(楽天題が「作家名の〜」・通常レーベル・通常価格)。例: 田島みるくの本当にあった愉快な話・霊媒先生・フォロワーさんの本当にあった怖い話。
- 外し方 = 種2逆引き series_key を non-manga-drop.yml(reason anthology_multi_artist / konbini_reprint / adult_suspect)+ changelog → `_reflect-targeted.py --drop`。予約頁は preorder-pages を git rm + preorder-deny.jsonl。
- 表 = docs/production-diagnostics/hontou-ni-atta-drop-2026-12-21.tsv(commit f851673b21 の次)。

関連: [[exclusion_priority_policy]] [[konbini_sweep_2026_08_state]] [[amecomi_drop_tsv_not_wired]] [[drop_page_redirect_chain]]

## 2026-12-21 続き = コンビニ版の全体掃引(ユーザ「wikiやネットで可能なかぎりしらべてすすめて」)
- 根拠 = Wikipedia「コンビニコミック」の出版社別レーベル一覧(手元ダンプ)+「少年画報社」(YKベスト=コンビニ)。検出器 `_audit-konbini-editions.py` の HIGH/SETTLED に焼いた。
- 実施: コンビニ版だけの頁 **255頁** を non-manga-drop(konbini_reprint)で外した(commit d14c0dc5c0)。混在12頁は volume-exclude で巻だけ抜いた(+extra-editions の5版を除去)。
- ★罠: 種2の版ラベルを信じない。女帝の「Gコミックス」版の中身は9-24巻が普通版(ニチブン1152円/芳文社607円)だった=誤って抜いて戻した。**混在は巻ごとに楽天叢書名・価格で確認**。
- ★罠: 巻を抜くと number-dedup で隠れていた同版の別ISBNが浮く(COBRA MFR・乾いて候)→ 種2から版の全ISBNを一括で抜く。extra-editions 由来の版は volume-exclude の後に足し直されるので本体から消す。
- 非コンビニと裁定: ホラーコミックススペシャル(秋田サスペリア系)/A.L.C.SELECTION/少年サンデーコミックススペシャル/マンサンコミックス/on BLUE/秋田コミックスセレクト。
- 続き(同日・ユーザ「つづけて!」): canonical 33頁の extra_editions からコンビニ版を除去(本体yml)/全版コンビニの5頁を非掲載(手塚治虫のこわい本・項羽と劉邦・三国志諸葛孔明2002・鎌倉ものがたり推理編・新女苦道伝れい。後2者は本編とkey共有→page-dedup+alias)/楽天叢書名で接ぎ木を確認した6頁の巻を除去(ブッダ9-10・キューティーハニー2-3・キジトラ猫・続戦国自衛隊8-10・ルパン三世H3・かってにシロクマ2015新装)。死にキーになった canonical 3本(tanpenshuu・za-sanbiki-no-samurai・tezuka-osamu-no-kowai-hon)を退役。
- 非コンビニ追加裁定: 蒼コミックスBLACK BUNKO(蒼馬社 怪奇恐怖全集の文庫)/Sebunコミックス(世界文化社880円)。
- これで当日の候補表(konbini-mixed-2026-12-21.tsv)は全件処理済み。次の掃引は `_audit-konbini-editions.py`(★volume-flat.tsv が古いと新頁を見ない=先に作り直す)。
- 12/21 照合表(volume-flat.tsv)を作り直して再掃引: 新たに ねこぱんちデカ盛(にゃんCOMI)非掲載・仁義S新装版(秋田トップコミックスWIDE 662円=12/11に extra-editions で付いた)除去・鎌倉ものがたり推理編は予約頁seedから復活していたので seed撤去+deny。★頁dropは preorder-pages seed も残っていないか確認すること。再掃引後 = A 0 / B 1(女帝=種2がGコミックスと誤ラベル・実際はニチブンコミックス921円=残す既知例外) / D 0。

## 2026-12-28 = 見落としていたレーベルと、間違って外していた作品(ユーザ「go」で実施済み)
- 外した: コンビニ版だけの頁 105(候補133のうち30は**普通の版が在った**ので残し、その版に替えた)。混ざっている頁からはその巻だけ抜いた。
- ★**戻した: 7月と12/21に「コンビニ版だけ」と間違えて外していた33作**(ミナミの帝王・高橋留美子劇場・サユリ・女衒・ゆうひが丘の総理大臣 ほか28 + 7/27 にユーザが外した5作〔同日「1戻す」で戻した〕)+「ジャンプコミックスセレクション」を消していた18頁150冊。
  原因 = 頁を作る道具が版を畳んでいて、頁にコンビニ版しか見えていなかった [[edition_typemerge_hides_volumes]]。
- ★**外す前の約束**: 頁の見かけで決めない。楽天・国会図書館・元の記録の**3つとも**で「普通の版が無い」事を確かめてから外す。
- ★**ジャンプコミックスセレクション(ホーム社)はコンビニ版ではない**(ワイド版の出し直し)。**1999年7月より前の本はコンビニ版ではない**(コンビニコミックの始まり)。
  ただし `release-date-override.jsonl` が元の版の日付を貸していた33冊が「1999年より前」に見えてすり抜けていた = 年は**いちばん新しい記録**で見る。
- 残りの疑い(値段が314〜419円・レーベルでは言い切れない)= `docs/production-diagnostics/edition-runs/konbini.tsv`(ユーザの Go 待ち)。
- 足したレーベル: マンサンQコミックス(9/1 裁定済み)/ Kodansha platinum comic(= KPC)/ 希望コミックスカジュアル / Bunch world special・selection / マイファーストカジュアル。判定は `_audit-konbini-editions.py` の `is_konbini()`(全角を半角にそろえてから見る)。
- コンビニ版ではない: 講談社 REKC(460円だが全巻の出し直し。Wikipedia も版として数える)/ 小池書院 King series・キングシリーズ(712円・愛蔵版。「漫画スーパーワイド」だけがコンビニ版)。フェアベルコミックスは出し直しと新作の両方に使う名前 = 名前だけでは決めない。

