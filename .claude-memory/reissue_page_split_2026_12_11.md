---
name: reissue_page_split_2026_12_11
description: "新装版/完全版/愛蔵版が元作品と別頁に割れる型(7人のシェイクスピア型)。12/11 18頁是正・検出器#39新設。是正はextra-editions(separate_editionsは使わない)"
metadata:
  node_type: memory
  type: project
  originSessionId: bb75d538-9443-4431-8eab-e87098c4bc99
  modified: 2026-12-11T02:12:28.525Z
---

**2026-12-11 是正済**(ユーザ「七人のシェイクスピア新装版が分裂してる。同型もありそう」→表で案→「全部行う」)。反映・テスト環境投入済み、本番R2は次の週次。

## 型
新装版などが種2で別series(題に「第一部」「1972」「リアルガール」)・予約頁・源なし復元頁として入り、元作品とは**巻の重ならない別頁**になる。
同type合流の番号衝突で元頁から消えた版(ハヤテ完全版・テニス完全版S2/3・女神さまっ新装版)が別頁に立つ形も同じ。#38(ISBN包含)では見えない。

## 是正の形(★決定)
- 元頁に版タブ = `data/seeds/extra-editions.yml`(キー=SRC stem。元頁のタブは変えない・ISBN重複は自動skip)。
  元頁が edition-overrides 固定(テニス)なら overrides の editions、canonical 固定(恐怖新聞)も extra-editions で足せる(canonical の後に適用)。
- ★series-merge `separate_editions` は**使わない**: 元頁の他sidまで割れて幽霊タブ(一騎当千 Gum comics 2010)・タブ名がレーベル名化・ジャンルが合流で変わる(3D彼女)。dry-runで実測。
- 別頁 = page-dedup drop + slug-aliases。予約頁は page-dedup が効かない(promoteの予約頁ループは見ない)→ preorder-pages から git rm で退役。
- 別頁側に edition-canonical が在ると死にキーで #21 NG(サルまん)→ 退役。

## 実施(18頁)
7人のシェイクスピア(+slug `7nin-no-7-eikusupia`→`7-nin-no-shakespeare`・pub鍵seed3本を移設)/頭文字D/3D彼女/仁義S/五年生/D.B.S/キカイダー/イナズマン/恐怖新聞/BAROQUE/一騎当千/DUEL MASTERS(愛蔵版)/ハヤテ/天は赤い河のほとり/テニスS2・S3(S1の11-12巻も復活)/ああっ女神さまっ(新装版1-12巻も楽天から)/サルまん。
台帳 = series-merge-changelog.jsonl op=reissue-split-merge・控え .cache/reissue-split-bak-20261211/。

## 残り
- 仮面ライダーアマゾン1974完全版=別作(すがやみつる版と石ノ森版)→ ack。
- 三国志決定版・ODESSEY も同日 **NDL手元全件**(.cache/ndl-dump/all.jsonl.gz)で確定し統合済(決定版=同じ原作/シナリオ/画/作画・同社 / ODESSEY 1966～2005=NDL注記「初版=オデッセイ1966～2003(飛鳥新社)」→ odessey-1966-2003 へ)。#39 候補0・除外32組。
- ★追加済: 三国志『赤壁の戦い』上下(2008・楽天題は「三国志（上巻）」書影無)・決定版オリジナル版(2016・楽天に無し)。NDL頁数 539/537 が両者同一(5巻版計1,104p)=**全編の2冊本**と判定、副題は映画レッドクリフ(2008/11/1公開・手元Wiki)に合わせた販促題。手元Wikiは5巻版しか載せない。→ 12/11 ユーザ「go」で extra-editions に版タブ2つ追加・反映済(21160941c8・書影なし)。
- ★予約中の版(天は赤い愛蔵版7巻〜・恐怖新聞オリジナル版)は extra-editions が手書き=続刊は手で足す。日次蒸留が続刊で予約頁を作り直したら #39 が拾う。
★12/28: 銃夢(講談社の新装版5巻・`shinsouban-gunnm`)を `gunnm` にまとめた。残る候補8組は題を見ただけ(未確認・ack もまだ): 変身忍者嵐1972 完全版(復刊ドットコム 2022・2巻)⇔ 変身忍者嵐 = 石ノ森の漫画が2つ(マガジン版と『希望の友』版)在り、どちらの本か未確定 / コナンvs.怪盗キッド・ロボットポンコッツ豪!・セーラームーン ショートストーリーズ・銀河鉄道の夜 初期形・元祖みっちゃん登場編(×2)・MASTERキートン Reマスター = 別の漫画に見える。それまで #39 は題が3文字以上の時しか見ず、2文字の題(銃夢・俺節)を見落としていた → 同じ題なら2文字も見るように直した。
検出器 #39 `_audit-reissue-split-pages.py` / 別頁でよい組 = data/seeds/reissue-split-ack.tsv。関連: [[seed_rename_dead_keys_2026_12_11]](同日RiN分割)
