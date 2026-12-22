---
name: kindle-harvest
description: Kindle穴埋めして(巻番号つきの取り直し・2026-12-22新設)/Kindle収穫して/Kindle収穫続けて/Kindle収穫止めて/Kindle収穫どう?=Amazon Creators APIで全頁の巻のKindle版ASINを集める(電子優先=紙の照会はしない)。12秒/回・24時間の回数上限なし・200以外1回で即停止・二重起動禁止・再開可。集めるだけ(seedに書かない)。Sonnet運転前提
---

# Kindle収穫 (= 2026-11-23 新設。電子優先)

**トリガー語**
| 言い方 | やること |
|---|---|
| 「Kindle収穫して」「Kindle収穫続けて」 | 手順1→2(続きから回す。どちらも同じ) |
| 「Kindle収穫止めて」 | 手順3 |
| **「Kindle穴埋めして」「Kindle穴埋め続けて」** | 下の「★穴埋め」(続きから回す。どちらも同じ) |
| 「Kindle収穫どう?」「Kindle穴埋めどう?」 | 手順1だけ打って数字を報告 |

目的: 頁の各巻に Kindle 版の ASIN を付け、Kindle リンクを `/dp/<ASIN>`(ブラウザで開く)にする
([[kindle_link_browser_not_app]])。★**集めるだけ**。`data/seeds/kindle-asin.jsonl` への適用・反映は**ユーザGO後に Opus が行う**。

## ★絶対に守ること (= 一番まずいのは「叩きすぎて API が使えなくなる」こと)

1. **間隔を変えない**。既定 = 1回12秒・**24時間の回数上限なし**・**200以外1回で即停止**(2026-11-25 ユーザ指定を道具の既定に焼いた。旧既定は直近24時間2,700回で自分で休む仕組みで、総数だけ見て何時間も始まらなかった=ユーザ「総計をみて開始しないので修正して」)。環境変数を付けずに起動すればこの条件になる。429/403 の見出し・本文は `.cache/kindle-asin/throttle-429.jsonl`
   - `KINDLE_ASIN_FAST=1` を**付けない**(1秒間隔=すぐ429)。`PACE_PER_UNIT`/`KINDLE_ASIN_PACE`/`KINDLE_ASIN_BUDGET` を変えない。
2. **二重起動しない**。走っている間にもう1本起動すると叩く速さが倍になる。道具は台帳(`.cache/kindle-asin/calls.log`)に5分以内の呼出があると起動を拒む。拒まれたら**それが正しい**=起動し直さない。
3. **429 / 403 が出たら道具が自分で止まる。再起動しない**。ユーザに報告して待つ。
   - 429 = 叩きすぎ(枠切れ)。**最低1時間休ませてから**ユーザの指示で再開。
   - 403 `AssociateNotEligible` = アソシエイトの売上条件を失った = API そのものが使えない。即報告。
4. **鍵を表示しない**。`.env` の `AMAZON_CREATORS_*` を cat / echo / ログ出力しない。repo は公開。
5. **道具を直さない**(Sonnet 運転時)。照合の誤り・例外を見つけたら報告に書くだけ。直すのは Opus。

## 手順

```
# 1. 現在地(★まずこれ。走っている/止まっている・済/残・採る/見直し/なし)
python scripts/_kindle-asin-harvest.py status

# 2. 続きを回す(background・ログはファイルへ追記)
python scripts/_kindle-asin-harvest.py harvest --kindle-only >> .cache/kindle-asin/harvest/run-$(date +%Y%m%d%H%M).log 2>&1
#   → Bash の run_in_background で起動。終わると通知が来る(ポーリングしない)。
#   → 50頁ごとに1行進み具合が出る。確かめたい時は ログの末尾2行だけ読む(全部読まない)。

# 3. 止める(次の頁の前で止まる。プロセスを kill しない=書きかけを残さない)
touch .cache/kindle-asin/harvest/STOP
```
- `--kindle-only` を**必ず付ける**(付けないと紙の商品頁の照会もする=単位の約7割を食い、遅くなる)。
- 順番は決まった種で混ぜた順(人気順ではない)。`done.txt` に済んだ頁を書くので、止めても次は続きから。
- 速さの目安: 12秒/回 = 1日 最大約7,200回。実際の枠(TPD)は売上で上下し、超えると429で止まる(11/25 観察=直近24時間5,193回でも429が出た)。

## ★keywords 取り直し (= 2026-12-20 追加。1巡目のあと)

1巡目の title 指定検索は**毎日一定で28%が NoResults**(時間帯の偏りなし=規制ではない・API の癖)。keywords 指定なら出る
(KAPPEI 若杉公徳= title 0件 → keywords 4件)。title 検索が全部0件だった頁だけを keywords で取り直す。
トリガー = 「Kindle取り直して」「Kindle取り直し続けて」(止める=「Kindle収穫止めて」と同じ STOP 札)。★ユーザの GO なしに始めない。

```
# 対象を作る(API は呼ばない・生応答を1回なめる ~数分)。12,029頁(2026-12-20)
python scripts/_kindle-asin-harvest.py kw-targets
# 回す(background・続きから。間隔12秒・二重起動ガード・200以外で即停止は harvest と同じ)
python scripts/_kindle-asin-harvest.py harvest-kw >> .cache/kindle-asin/harvest/run-kw-$(date +%Y%m%d%H%M).log 2>&1
# 現在地(status の最後の行に「keywords 取り直し: 対象/済/残」)
python scripts/_kindle-asin-harvest.py status
```
- 1頁1検索(題+作者の keywords)。結果が10件で題の合う物が続く時だけ次の頁をめくる。目安 約1.2万回 = 約40時間。
- 結果は `candidates.jsonl` に追記(`"via": "kw"`・同じ巻は後の行が勝つ)。済みは `kw-done.txt`。生応答は kind=`kindle-search-kw`。
- 12/20 7:40〜の初回分(338頁)は旧い照合で書いた。★12/20 以降の再開は rejudge と同じ照合(起動時に一覧索引から題索引を作る)で書く。それでも**正の判定は下の rejudge の出力**(頁をまたぐ同ASINは rejudge だけが見る・kw 分も生応答から入る)。

## ★穴埋め (= 2026-12-22 追加。巻番号を付けて引く)

1巡目の検索は1頁100件で打ち切るので、長い作品(こち亀・はじめの一歩・クッキングパパ)は100巻あたりで止まっていた。
「はじめの一歩 101 森川ジョージ」のように巻番号つきで1巻ずつ引く。途中だけ欠けた巻・照会後に発売された巻・未照会の頁も一緒に回す。
トリガー = 「Kindle穴埋めして」「Kindle穴埋め続けて」。★ユーザがこう言った時だけ始める(言ったらそれが GO)。

```
# 1. 現在地(最後の行「穴埋め(巻番号つき): 対象/済/残」)
python scripts/_kindle-asin-harvest.py status
# 2. 回す(background・続きから。12秒間隔・二重起動ガード・200以外1回で即停止・STOP札は harvest と同じ)
python scripts/_kindle-asin-harvest.py harvest-gap >> .cache/kindle-asin/harvest/run-gap-$(date +%Y%m%d%H%M).log 2>&1
# 3. 残0になったら判定し直す(API不要・約4分)。 ここで終わり=seed への適用はしない(Opus + ユーザGO)
python scripts/_kindle-asin-harvest.py rejudge
```
- 対象は作成済み(12/22 = 2,400件/502頁・最大 約8.3時間)。対象を作り直すのは `gap-targets`(API不要・約40秒)。済みは `gap-done.txt` に残るので二度引かない。
- 発売前の巻は入っていない。後日 rejudge → gap-targets を打ち直すと、その間に発売された巻が入る。
- 結果の語: hit=見つかった / hit_neighbor=隣の巻の応答に入っていた(検索なし) / none=出なかった / gave_up=3回引いて題と作者の合う物が0件の頁なので残りを引かない。
- 記録 = `gap-results.jsonl`。正の判定は rejudge の出力。

## ★判定し直し rejudge (= 2026-12-20 追加・API不要・約3分)

```
python scripts/_kindle-asin-harvest.py rejudge   # → harvest/candidates-v2.jsonl(毎回上書き)。収穫中に打ってもよい
```
- 保存した生応答(raw/*.jsonl.gz の全検索)で全頁を今の照合で判定し直す。**適用はこの v2 から**(candidates.jsonl は収穫の追記ログ扱い)。
- 照合の直し(12/20): ①副題が後ろに付く形は長さ上限を外す(響〜小説家になる方法〜) ②Kindle題が別の頁の題そのもの=続編/新〜/外伝は当てない
  ③版の一致=文庫/ワイド/愛蔵/完全/新装 の版にはその語を含むKindleだけ・通常版に新装版/完全版Kindleは見直し(日付が合っても)
  ④同じ頁の別の版に同じASIN=1つの版だけ ⑤頁をまたぐ同ASIN=題が完全一致する頁だけ ⑥前置き(新〜・〇〇全集)は日付が合う時だけ・題の途中一致は見直し
  ⑦話売り(act.N/storyNN/#N/話販売)を除く ⑧異体字(﨑髙德…)を両側で揃える。見直しは `why` 欄に理由。
- ★12/22 追加(ユーザ「カラー版と取り違え/漫画と思ったらラノベ、この二つは回避したい」): ⑨Kindle題がカラー版そのもの(カラー版/フルカラー/セミカラー/パートカラー/極彩色…・おまけ表記【〜カラーイラスト付き】は除く)で頁・版がカラー版でない → `why=color` ⑩Kindle側がマンガ/コミック売り場に無く小説・文芸・書籍の売り場(ライトノベル/小説・文芸/文学・評論/新書・文庫/Kindle書籍タイトル…)に在る → `why=not_manga`(文庫のエッセイ漫画も落ちる=取り違え回避を優先・売り場分類の無いTL/BL/成人漫画は対象外)。
- ★12/22 追加(ユーザ共有: Dr.スランプ= JC全18巻・文庫全9巻・Kindleは「JC DIGITAL」名で全9巻=文庫の区切り): ⑪ある版の全巻が Kindle と巻番号+日付±62日で揃い版語が無いだけで見直しになっていて、Kindle側にその冊数より先の巻が無い → その版に採る(`why=date_edition`)。同じASINを日付のずれた別の版(B)に当てていた分は見直し(`why=date_edition_other`)。Amazonは電子化の元版の発売日をKindle側に載せる。
- ★12/22 追加(最終チェック・ユーザGO): ⑫`episode`=雑誌掲載版/プチキス/プチララ/【短編】は採らない ⑬`other_ed_date`=B で Kindle 日付が別の版の同じ巻に±62日で合う ⑭`older_source`=B で Kindle 日付が2010年より前かつ紙より2年以上早い(古い版が元) ⑮`kindle_more`=B で Kindle の方が版より巻が多く、同じ版に日付一致(A)が無い(冊数の違う版・話売りの連番)。どれも見直しへ。正しい物も混ざる=違う巻を開かせないことを優先。
- 取り直し(harvest-kw)が終わったら rejudge をもう一度打つ。

## 出力 (= すべて `.cache/kindle-asin/harvest/`、git 外)

| ファイル | 中身 |
|---|---|
| `candidates.jsonl` | 巻ごとの判定。`verdict` = take(採る) / review(見直し) / none(Kindle版なし) |
| `done.txt` | 済んだ頁(SRC slug) |
| `run-*.log` | 実行ログ |
| `../raw/YYYYMM.jsonl.gz` | API の生応答(取り直さないための控え) |

判定(ユーザ裁定「そろってれば取る」): A=題+巻番号+発売日±62日 → 採る / B=日付ズレ → その版の巻が Kindle 側で全部そろっている時だけ採る / 他は見直し。

## 報告の形 (= 日本語・短く)

- 1行目: 走っている/止まった(理由: 自然終了 / STOP / 429 / 403)
- `status` の数字をそのまま引用(済/残・採る/見直し/なし・直近24時間の単位)
- 止まった理由が 429/403 なら「再開はユーザの指示待ち」と書く

## 後回し (= この skill ではやらない)

- 紙の商品頁の照会(`--kindle-only` を外すと再開。または版名つきの本売り場検索=うる星で 71冊→約26単位の実測あり)
- 見直し(review)の裁定・seed への適用・テスト反映 = Opus + ユーザGO
