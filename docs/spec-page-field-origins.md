# 頁の欄ごとの出どころ表(仕様書・試作 第1弾)

作成 2026-12-06。対象 = `scripts/_promote-bulk-v2.py` の本流(源頁 → `data/manga.v2/*.yml`)。
**実装を読んで「実際にこう動いている」を書いたもの**(あるべき姿ではない)。食い違いは末尾「見つかった問題」へ。

- 未カバー: 予約頁の合流経路(`preorder-pages` 4886行〜。本流と同じ処理を別に書いた第2経路)、画集ストリーム、索引生成・ビルド側(`lib/loadData.ts`)。
- 行番号は 2026-12-06 時点。

---

## 0. 頁1枚ができるまでの順番(後に書いた方が勝つ)

| 段 | 場所 | 何をするか |
|---|---|---|
| 1 | main 4136〜 | 源頁(`data/manga` + `seeds/source-pages`)を1枚ずつ読む。`page-dedup` / `company-nonmanga-drop` の頁は出さない |
| 2 | main 〜4245 | 種2 のクラスタから巻・著者を組む(`_split_ndla_merged` → `_apply_book_credit`) |
| 3 | `build_yml` 3427 | 題・ヨミ・年・status・著者・出版社・掲載誌・対象読者・ジャンル(仮)・別名を決める。**最後に edition-overrides と isbn-fill を当てる** |
| 4 | main 4250 | author-reparse(新刊著者の再パース)で著者を差し替え |
| 5 | main 4259 | volume-exclude(1回目)→ 年を再計算 |
| 6 | main 4281 | **edition-canonical**(版の作り直し)→ 年・出版社を再計算 |
| 7 | main 4327 | extra-editions(版の末尾追加) |
| 8 | main 4333〜 | catch / あらすじ / adult_us / アニメ化 / AniList(anilist_id・タグ・人気・作品QID・著者補完) |
| 9 | main 4421〜 | status のやり直し(再開 → 外部権威で完結へ降格) |
| 10 | main 4464〜 | ジャンル確定(trusted → 楽天 → enrich → AI)→ genre-append → 楽天タグ・enrichタグ → MADB 著者補完 → 新刊あらすじ → 派生ジャンル → 要素の非表示 |
| 11 | main 4572〜 | imprint 掃除 → 対象読者をレーベル表で充填 → 著者ヨミ最終 pass → 特装版是正 → **volume-exclude(2回目)** → 空の版を掃除 |
| 12 | main 4696〜 | 巻クレジットで著者役割の2回目 → 電子のみの巻 → 書影・巻説明・Kindle・発売日の最終充填 → 同名タブの区別 → 生没年の除去 → 他言語名 → 文字の掃除 → 書き出し |

---

## 1. 欄ごとの出どころ(上が強い)

### 題・ヨミ

| 欄 | 優先順(強い順) | 備考 |
|---|---|---|
| title | edition-overrides `title` > 源頁 `_title_force` > 種3 `title` > 種2(クラスタ代表) | PUA 文字は除去 |
| title_kana | edition-overrides `title_kana` > 源頁 `_kana_force` > furigana-corrections > 種2 > title-kana-fill > 源頁 | 空白は全部消す |
| title_romaji | edition-overrides `title_romaji` > ヨミ(分かち書き優先)をヘボン化 > ラテン題なら題を小文字化 > 源頁 > slug | ※edition-overrides で kana だけ変えても romaji は**旧ヨミから作られたまま** |
| subtitle | edition-overrides `subtitle`(空文字なら消す)> 種3 > 種2 | 版名だけの副題(新装版等)と出版社名の混入は捨てる |

### 年・連載状態

| 欄 | 決め方 |
|---|---|
| year_started | 全巻の発売年の最小。edition-overrides に `year_started` があればそれ。volume-exclude・canonical の後にも再計算(override 指定がある頁は除く) |
| year_ended | 通常版の「巻ごとの初版日」で最大巻番号の年。status-corrections > edition-overrides > 再計算。ongoing なら null |
| status | ① status-corrections があれば確定(以後誰も触らない)。② 無ければ: 種3 の値を出発点に、最新巻の初版が12か月以内なら ongoing、種3 が空で12か月より古ければ completed。③ 版を組み直した後にもう一度12か月判定(completed → ongoing の再開)。④ ongoing の頁は AniList FINISHED/CANCELLED → BookLive 完結証拠 → (AniList RELEASING は保護)→ 24か月新刊なし、の順で completed へ降格 |

### 人

| 欄 | 優先順(強い順) |
|---|---|
| authors / original_authors | edition-overrides > author-reparse > author-overrides(公開slugキー)> 巻クレジットの役割補正 > 種2。著者が空や `(unknown)` の時だけ AniList staff → MADB 補完。最後に巻クレジットで役割補正の2回目(手で決めた頁は除く) |
| 著者の kana / romaji | author-yomi(MADB 504)。最終 pass で欠けているものを全部埋める |
| credits | edition-overrides > author-overrides > 種2 の副次クレジット |

### 出版・分類

| 欄 | 優先順(強い順) |
|---|---|
| publisher / publishers | canonical 頁: 最終の版から再計算(**edition-overrides の指定より後**)> edition-overrides > 版の ISBN から社キーを集計(代表=最多巻。社名は**出した会社**=6.9)> 種3 > 源頁 |
| magazine | magazine-corrections > 種3(強い根拠に同じ誌が在る時だけ)> 源頁 > レーベルから推定(★強い根拠に同じ誌が在るか、当たりを確かめた誌×時期だけ。6.9) |
| demographic | imprint-demographic `realign` > edition-overrides > 種3 > 源頁 > レーベル表で空欄だけ充填。`other` は出さない |
| genres | 4つの経路から**1つだけ**選んで代入: trusted(AniList genres+themes ∪ genre-additions ∪ genre-wiki、series_key単位)> genre-rakuten > genre-enrich > 種3(AI)。そのあと genre-append と派生ジャンル規則を**足すだけ**(フラグは変えない)。baseball/soccer があれば sports を足す |
| genres_provisional / genres_rakuten | trusted → 両方なし / 楽天 → rakuten / enrich・AI → provisional |
| tags | AniList の tags に、楽天タグ・enrich タグを足す → tags-hide で表示から外す |
| anime_adapted | AniList の関係(union で true)> anime-adapted-overrides の false > 種3 > 源頁 |
| adult_us | クラスタのどれかが AniList isAdult なら付ける |

### 文章

| 欄 | 優先順(強い順) |
|---|---|
| catch | catch-ja.json(SRC slug キー)。無ければ欄なし |
| synopsis | synopsis-slug-ja > AniList 和訳(synopsis-ja、anilist_id キー。anilist-synopsis-block の頁と edition-overrides `anilist:false` の頁には入れない)> distill-synopsis-2026。種3 のあらすじは使わない |
| other_names | 全工程の後に `_other_names.build`(英題・AniList 別名・Wikidata 言語別ラベル) |

### 版・巻

| 欄 | 決め方 |
|---|---|
| editions | 種2(+種4) → edition-overrides で丸ごと置換 → isbn-fill → volume-exclude① → **canonical**(通常版と愛蔵版を作り直し、他の型は残す)→ extra-editions → 特装版是正 → volume-exclude②(extra/override が足した ISBN は残す)→ 空の版を掃除 → 電子のみの巻を追加 |
| cover_url | cover-override(キーがあれば常に勝つ。空=書影なし)> 既存値 > covers.jsonl.gz。最終 pass で空欄を埋める |
| release_date | 種2 → seed の値 → 最終 pass で release-date-fill / supplement による**精密化だけ**(年 → 年月日)。食い違う時は書かない |
| description / kindle_asin | volume-desc-ja / kindle-asin(ISBN キー)。空欄のみ |

---

## 2. seed のキーの約束(どの名前で引かれるか)

**頁には名前が2つある**: SRC slug(ファイル名)と公開 slug(slug-overrides で改名した後の名前)。改名された頁は 2,029 枚ある。

| 引き方 | seed |
|---|---|
| **SRC slug だけ** | catch-ja, synopsis-slug-ja, distill-synopsis-2026, anilist-synopsis-block, author-reparse-2026, genre-rakuten, tag-rakuten, genre-enrich-2425, tags-enrich-2425, anime-adapted-overrides, volume-exclude, extra-editions, ebook-only-volumes, edition-canonical |
| **公開 slug だけ**(旧名を複製して引けるようにする `_alias_expand` あり) | edition-overrides, status-corrections, isbn-fill |
| **公開 slug だけ**(`_alias_expand` なし) | author-overrides, magazine-corrections |
| 両方で引く | genre-append, tags-hide, status-booklive, imprint-demographic `realign` |
| series_key | genre-additions, genre-wiki, furigana-corrections, title-kana-fill, 種3 |
| ISBN | cover-override, covers, volume-desc-ja, kindle-asin, release-date-*, special-fix 系 |
| anilist_id | synopsis-ja, work-qid, author-fill |

→ **seed ごとに約束がばらばらで、どこにも書かれていない**。これが下の問題 1〜3 の根本原因。

---

## 3. 見つかった問題(機械照合 + 本番 manga.v2 で確認)

### 確認済みの実害

**問題1. 公開 slug で書いた seed が SRC slug で引かれ、届いていない**(SRC だけで引く seed)

| seed | 届いていないキー | 本番での状態(確認例) |
|---|---|---|
| catch-ja.json | 46 | 旧キー(SRC)側の**古いキャッチ**が出ている。例 benibarakurobara: 本番「美しい紅ばら姫の前に悪魔が…」/ 新しい値「1958年『りぼん』の王宮ロマン、完全復刻」は届いていない |
| synopsis-slug-ja.json | 44 | 同じ型(新しいあらすじが届いていない) |
| genre-enrich-2425.json | 46 | 同じ型 |
| genre-rakuten.yml | 1 | sazukarikon |
| volume-exclude.yml | 3 | カムイ外伝の2冊(ビッグコミックス版の誤配属)は除外が効いていなかった。※花の慶次 v20 は「通常版から除外して Bunch world 版タブへ足し直す」組み合わせで、別タブに正しく出ている(初版の記述「本番に残存」は誤り。2026-12-06 訂正) |

※catch/synopsis/genre-enrich の 44〜46 はほぼ同じ頁の集合。後から新しい値を公開 slug キーで足した作業(キャッチ v2 など)が、改名頁にだけ届いていない。

**問題2. 旧名(SRC)で書いた seed が公開 slug で引かれ、届いていない**(`_alias_expand` を通らない seed)

| seed | 届いていないキー | 本番での状態(確認例) |
|---|---|---|
| author-overrides.json | 9 | geemuya-butchake-life(→ gameya-butchake-life): override は「ヒゲフサ」、本番は `(unknown)` |

magazine-corrections は現状 0 件だが、同じ穴がある(改名した瞬間に死ぬ)。

### 潜在バグ(いまは実害なし・条件が揃うと出る)

**問題3. volume-exclude の2回目が edition-overrides を SRC slug で引いている**(4660行)
他のすべての箇所は `_slug_override(slug)` で引いている。改名頁では「override が足した巻は残す」という保護が効かず、override の巻が剥がされる。該当は現在 q-e-d の1頁だけで、除外 ISBN と override の巻は重なっていない(=実害なし)。

**問題4. edition-overrides の publisher 指定を canonical の再計算が上書きする**
build_yml の中で edition-overrides の `publisher` を当てた後、canonical 頁では main で出版社を再計算する(4317行)。両方の seed を持つ頁では override の出版社が負ける。CLAUDE.md の「canonical が後勝ち」は版・巻については書かれているが、出版社については書かれていない。

**問題5. edition-overrides で版を差し替えても publishers[] が古いまま**(要検証)
publishers の集計(3706行)は override で版を置換する(3727行)**前**にある。canonical では同じ穴を 2026-08-07(鬼平)に直したが、edition-overrides と extra-editions では直していない。editions を置換していて publisher を指定していない override は 464 頁。

**問題6. canonical は既存の「愛蔵版(aizoban)」を無言で消す**(→ **2026-12-06 測定: 実害0**。canonical 788頁を計測入りで試し組み直し(dry-run)。canonical 直前に愛蔵版を持つ頁は18、その巻のISBNは全部 canonical 後の頁のどこかに残っていた=消えた巻なし。コードの穴は残るので、新しい canonical を書く時は愛蔵版を extra_editions に入れること)
`apply_edition_canonical` は standard と aizoban の既存版を捨て、seed の `compact_edition` があれば作り直す。canonical 788 本のうち 785 本は compact_edition を持たない。種2 に本物の愛蔵版があった頁では、その版が頁から消えている可能性がある。(docstring には「他版(文庫等)は温存」としか書かれていない)

### 仕様の不整合(バグではないが規則が割れている)

**問題7. status が、信頼しないと決めた種3 の値に左右される**
コメントでは「種3 の status は AI 推測で根拠にならない」(7/16 裁定)としている。それでも最新巻が12〜24か月前の頁は、種3 が ongoing なら ongoing のまま、種3 が空なら completed になる。同じ事実から種3 次第で結論が変わる。

**問題8. 種3(AI fill)を信頼する度合いが欄ごとにばらばら**
status は不信任、synopsis は不使用なのに、demographic・magazine・publisher(fallback)・genres(最後の fallback)は種3 を第一候補に使っている。(→ **2026-12-12 訂正**: 種3 には publisher の欄が無い=出版社は巻の ISBN から決まる。詳しくは 6章)magazine-corrections が 8,167 件まで膨らんでいるのはこの結果と思われる。

**問題9. edition-overrides で title_kana だけ変えると title_romaji が旧ヨミのまま**
romaji は override を当てる前のヨミから作られる。
→ **2026-12-11 済**: 実測167頁(+ `_kana_force` 2頁)で、旧ヨミ=作者名のヨミ等のローマ字が残っていた(例 BUZZER BEATER=`inoue takehiko`)。override の title_kana に title_romaji の明示が無ければ直したヨミから作り直す・`_kana_force` も同様。169頁反映済。

**問題10. 手で決めた値どうしの勝ち負けが、規則ではなくコードの順番で決まっている**
- demographic: imprint-demographic の `realign` が edition-overrides より勝つ
- edition-overrides の `year_ended` と status-corrections の `year_ended` は、build_yml の中で後に当てる override が勝つ。しかも ongoing 頁で year_ended が null でなくなることがある

### 掃除の対象(害は小さい)

- どの頁にも無いキー: catch 1,537 / synopsis-slug 793 / genre-enrich 679 / tags-enrich 1,218 / magazine-corrections 134 / status-corrections 83 / edition-overrides 11(`_dead_` 付きの印あり)。多くは drop した頁の残骸と思われる。
- 同じ処理が本流と予約頁合流(4886行〜)の2か所に書かれている(要素の非表示・書影・対象読者など)。片方だけ直す事故が起きやすい。

---

## 3.5 対応状況(2026-12-06)

| 提案 | 状態 |
|---|---|
| 1. キーの約束を1本化 | **済**。`_seed_keys` / `_sget` / `_sin`(SRC slug を先に、無ければ公開 slug。公開 slug が別の頁の SRC 名と同じ69件は引かない)。author-overrides・magazine-corrections にも `_alias_expand`。4660行の seed_keep は公開 slug で引くよう修正。両方のキーがある時は従来どおり SRC 側が勝つ = いま出ている値は変わらない |
| 2. 門番 | **済**。`scripts/_audit-seed-key-reach.py`(月次サニティ #37)。初回 UNREACHED 166 / SHADOWED 76 / AMBIGUOUS 50。★2026-12-11 SHADOWED 76→0(公開slug側の死にキーを除去。うち3件は表示中のキャッチが別作品の内容だった=スティープルチェース編/タイガーマスク二世/それゆけ!異世界チート魔術師→公開slug側の正しい文へ差替。台帳 seed-key-reach-changelog.jsonl) |
| 3. 再計算を1か所へ | **済**。`_final_years_status_publisher`(電子のみの巻の後で1回だけ): 年は volume-exclude / canonical の頁だけ本計算と同じ規則で、status の戻し・降格、ongoing なら year_ended=null、publishers は最終の版から(代表=最多巻・同数なら今の代表を残す)、edition-overrides の publisher が最後に勝つ。問題3・4・5・10(year_ended の一部)が解消 |

dry-run の比較(本番には書いていない):
- 1: 対象62頁+対照150頁 → 変化22頁(著者3・あらすじ10・ジャンル9・キャッチ2・カムイ外伝の巻)、対照は0
- 3: seed 関係の全頁+無作為500頁 = 5,495頁 → 変化182頁(status は0、年88・代表出版社64・publishers一覧のみ等)。無作為500頁は0

## 4. 改善の方向(提案)

1. **キーの約束を1本化する**: すべての slug キー seed を「公開 slug と SRC slug の両方で引く」1つの関数に通す(genre-append が 8/3 に直したのと同じ形)。問題1〜3 が型ごと消え、今後の改名でも静かに死ななくなる。
2. **門番を足す**: 月次サニティに「どの頁にも届かない seed キー」の検出器を追加する(このスクリプト = 機械照合を常設化)。
3. **再計算を1か所に寄せる**: 年・出版社・status の再計算が 3〜4 か所に散っている。最終 pass で1回だけ計算し、override はその後に当てる。
4. 問題5・6 は本番データで数を測ってから直すかどうか決める。

---

## 付録: 機械照合の方法

各 seed のキー集合と、`data/manga` + `seeds/source-pages` の stem 集合(SRC)、`slug-overrides.yml` の改名表を突き合わせた。
- 「SRC で引く seed」なのに、キーが「改名後の公開 slug で、SRC stem としては存在しない」 → 届かない
- 「公開 slug で引く seed(alias なし)」なのに、キーが「改名された SRC stem」 → 届かない

---

## 5. 予約頁の合流経路(第2弾・2026-12-06)

予約頁(`data/seeds/preorder-pages/*.yml`、3,050件中3,034頁がこの経路で書かれる)は種2を通らず、promote の末尾(4927行〜)で seed だけ当てて書き出す。本流と**同じ処理を2か所に書いている**ので、本流にだけ足した処理が予約頁に届かない(コード内コメントで「穴の11件目」まで記録あり)。

### 5.1 seed(キー引き)の到達
seed-key-reach の全 seed を予約頁の stem/公開slug と突合した。予約経路が当てていない seed で予約頁にキーがあるのは **volume-exclude 2件だけ**(piron-no-himitsu / tange-sazen-tezuka1981)。どちらも「旧頁の全集タブを外す」古い行で、いまの予約頁は全集タブそのもの=**当てると頁が空になる。当てないのが正しい**(seed 側の残骸)。

### 5.2 本流の最終passにあって予約経路に無い処理(実測 = 本番 manga.v2 の予約頁3,034頁・5,060巻)

| 本流の処理 | 予約頁での実害 |
|---|---|
| **著者ヨミ充填**(author-yomi.yml で kana 欠けを埋める) | **127頁・179人**がヨミ空(seed にはヨミが在る) |
| **発売日の精密化**(release-date-fill.jsonl: 年/年月→年月日) | **63頁・70巻**が粗い日付のまま |
| Kindle ASIN 充填(kindle-asin.jsonl) | 0(収穫がまだ予約ISBNに届いていないだけ=収穫が進むと漏れる) |
| 特装版是正 / 電子のみの巻 / imprint=版名の除去 / 同名タブ区別 / 日付形式の正規化 | 0 |
| 年・status・出版社の最終pass(`_final_years_status_publisher`) | 未測定(予約頁は新作で連載中が大半) |

**対応(2026-12-06 済)**: 著者ヨミ+巻ごとの充填(書影/巻説明/Kindle/日付正規化/発売日精密化)を `_final_fill_page` に切り出し、本流と予約経路の両方から呼ぶ。dry-run で無作為の本流250頁は不変・予約頁は意図した差分のみ。141頁を反映し、再測定で著者ヨミ空・粗い日付とも **0**。年・status・出版社の最終pass(`_final_years_status_publisher`)は予約経路にまだ通していない(独自の年再計算あり)。

---

## 6. 問題7・8 の決めどころ(2026-12-12・裁定と実施は 6.6)

本番 manga.v2 全70,364頁(種3あり66,561頁)を1パスで数えた(読み取りのみ・道具は使い捨て)。
「種3 だけで表示が決まっている頁」と、確かめられる範囲での**種3 の当たり率**を出し、欄ごとに案を並べる。

### 6.1 連載状態(問題7)

今の決まり方: 人/Wiki の完結是正(status-corrections)> 新刊12か月内=連載中 > それ以外は**種3 次第**。
最終passは「連載中」の頁だけを見直す(AniList/BookLive 完結なら完結へ、24か月新刊なしなら完結へ、ただし AniList 連載中なら連載中のまま守る)。
「完結」の頁は見直さない。そのため種3 が「完結」と言うと、AniList の「連載中」が効かない。

| 最新巻の初版 | 外部の根拠 | 種3=連載中 → 表示 | 種3=完結 → 表示 |
|---|---|---|---|
| 12〜24か月前 | なし | 連載中 **217** | 完結 **217**(+種3空 5) |
| 12〜24か月前 | AniList 連載中 | 連載中 300 | **完結 171**(+2) |
| 12〜24か月前 | AniList 完結 | 完結 310(根拠が勝つ) | 完結 431 |
| 24か月超 | AniList 連載中 | **連載中 334**(保護) | **完結 1,018** |

→ 種3 が表示を左右しているのは約2,260頁。

**当たり率**: 12〜24か月前で AniList の答えが分かる1,212頁では、種3 の当たりは 731(60%)。
「全部完結にする」だけでも 741(61%)当たる = **種3 は機械の規則より良くない**。
ただし AniList の「連載中」は、古い作品では当てにならない(実例: 最新巻2018年・2021年の作品にも付いている)。

| 案 | 中身 | 表示が変わる頁 |
|---|---|---|
| **A(おすすめ)** | 種3 を見ない。順番 = 完結是正 > BookLive/AniList 完結 > 新刊12か月内=連載中 > 12〜24か月前は AniList 連載中なら連載中 > それ以外は完結(24か月超は AniList 連載中でも完結) | 連載中→完結 551(217+334)/ 完結→連載中 173 |
| B | A と同じ。ただし24か月超でも AniList 連載中なら連載中で守る(8/18 の保護を全頁に広げる) | 連載中→完結 217 / 完結→連載中 約1,190 |
| C | 今のまま | 0 |

A は 8/18 の「AniList 連載中は24か月を過ぎても守る」をやめることになる(今それが効いている334頁は種3=連載中の頁だけ)。
迷う頁は、これまでどおり完結判定(楽天の説明文)と、人/Wiki の完結是正が上書きする。

### 6.2 連載誌(問題8)

- 種3 の値がそのまま出ているのは **2,083頁**。うち根拠台帳(magazine-ledger)で裏付けが無いのは **698頁**。
- **当たり率**: 根拠のある頁で、種3 の誌名が合っていたのは1,194・別の誌だったのは1,003(**約5割**。誌名の表記ゆれで外れに数えた分を少し含む)。
  例: ハンチョウ=月刊ヤンマガ(正しくは週刊)/リリサ=週刊少年ジャンプ(正しくは少年ジャンプ+)/4P田中くん=サンデー(正しくはチャンピオン)。
- 種3 のキーが雑誌マスタに無い1,779件は、もともと表示に使われていない(promote が捨てる)。

| 案 | 中身 |
|---|---|
| **A(おすすめ)** | 裏付けの無い698頁は空欄にする(根拠が見つかったら出す) |
| B | 今のまま出す |

補足: 根拠なしで出ている連載誌は全部で8,101頁。残り約7,400頁は種3 ではなく、レーベル名からの推定表(BRAND_TO_MAGAZINE)などの経路で、当たり率は測っていない。同じ決まりを当てるかは、測ってから決める。(→ 12/13 に測定・裁定=今のまま。6.7)

### 6.3 対象読者(問題8)

- 種3 の値がそのまま出ているのは **61,978頁(88%)**。
- 連載誌の根拠で確かめられる頁では、一致7,697・食い違い158(残り)。これまでに週次の「確かさA」で約3,900頁を直している。
  → 確かめられた範囲での当たりは**おおよそ3件に2件**(大きな雑誌の作品に偏った概算)。
- 確かめようが無いのが **54,123頁**。

| 案 | 中身 |
|---|---|
| **A(おすすめ)** | 今のまま出す。週次の「確かさA」で直し続ける |
| B | 根拠の無い頁は空欄(5.4万頁が対象読者の絞り込みから消える) |
| C | 出すが「AI推定」の印を付ける(画面は変えない) |

A を勧める理由: B は絞り込みがほぼ使えなくなる。C の印は、`_demographic-worklist.py` がすでに出どころを数えているので今は要らない。

### 6.4 アニメ化(問題8・新たに確認)

- 「アニメ化」の絞り込み(lib/filters.ts)は**全部種3 の値**。アニメ化ありは4,438頁で、うち AniList 結線なしが1,255頁。
- 誤りの実例: ロケットけんちゃん(12/11)。当たり率は未測定。

| 案 | 中身 |
|---|---|
| **A(おすすめ)** | まず機械で確かめる(手元 Wikipedia・AniList のアニメ関連・アニメ季節データ。読み取りのみ)。当たり率を見てから決める |
| B | 今のまま |

### 6.5 決めなくてよいもの(済み・または問題の取り違え)

- ジャンル: 6/13 裁定(AniList/Wikipedia 優先、AI だけのものは `genres_provisional` 印)で済み。AI 単独24,659頁は、要素の全件見直しの流れで扱う。
- 英題: 10/19 裁定 A1(AI の訳題は表示しない)で済み。全頁に `other_names` が在り、alternative_titles.en は表示に使われていない。
- あらすじ: 種3 は使わない(5/31 裁定)。
- 出版社: **種3 には publisher の欄が無い**(問題8の記述は誤り)。表示は巻の ISBN から決まる。ISBN 由来の社が無いのは275頁だけ。

### 6.6 裁定と実施(2026-12-12 ユーザ「①A ②A ③A ④A」)

**①A 連載状態 = 実施済み**(`scripts/_promote-bulk-v2.py`: build_yml で種3 status 不使用 / 最終pass の規則を統一)。
- 反映 1,961頁(targeted): 連載中→完結 **555** / 完結→連載中 **173**(AniList 連載中・12〜24か月)。
- ★種3の「休載」が消えるため、Wikipedia(手元ダンプ)で休載中と確認できた6作を `status-corrections.yml` に status: hiatus で入れた
  (NANA / 美味しんぼ / バガボンド / X / BASTARD!! / HUNTER×HUNTER)。GANGSTA. は確認できず(2026-08 新刊あり)= 規則どおり。
- SRC stub に status 欄は無い(0/7万)= 種3 不使用で他の源は消えない。

**②A 連載誌 = 実施済み**(promote: 種3 の誌名は根拠台帳の**強い根拠**に同じ誌が在る時だけ。無ければ**空欄**・レーベル推定でも埋めない)。
- 反映: 空欄になった **804頁**。
- ★測り直しで分かったこと: 台帳の Wikipedia 照合は Infobox の「掲載誌」系の欄しか読まず、「連載 =」の欄(漫画記事の約3%)や
  表記ゆれ(コミックZERO-SUM / 月刊コミックZERO-SUM)を取りこぼしていた(20世紀少年=スピリッツ が根拠なし扱い)。
  → 漫画記事(Infobox animanga/Manga・著者一致)の**冒頭に誌名がある132頁**を台帳 wiki-article.jsonl に `via: wiki-head-mention` で記録し、表示を残した。
- ★レーベル推定(BRAND_TO_MAGAZINE)で埋め直すと227頁が別の値に化けた(20世紀少年→ビッグコミック 等)= 推定表は粗い。
  「根拠なしで出ている連載誌 8,101頁」の残り(種3以外の経路)にこの推定表が多く含まれるはず = 次に測る候補。
- 台帳 = `data/seeds/seed3-trust-changelog.jsonl`(1頁1行・before→after)。
- ★**同日の是正(実装の誤り)**: 種3 の誌名が連載誌一覧のキーでない時(「週刊少年ジャンプ」の生表記・未登録キー)は、元から表示に使われず
  旧yml→レーベル推定で埋まっていた。この場合まで「推定もしない」にしていたため **19頁**が空欄に化けていた
  (BLUE DRAGON ラルΩグラド=強い根拠ジャンプ / ケロロ軍曹 / D.Gray-man / おおきく振りかぶって / ヒストリエ / 日常 等)。
  → 裁定の対象を「種3 の値が有効なキーで実際に表示されていた時」に絞り、該当123頁を作り直して元の値に戻した(台帳 op `magazine_restore_bugfix`)。
  検算: ②の前の索引と比べて連載誌が変わったのは **空欄化 793頁だけ**で、全頁が「種3の有効キー・強い根拠なし」に当たる(他の値への変化 0)。
- ①の副作用 1頁: 種3=連載中→最終passで完結に降格する時に入っていた完結年が、最初から完結扱いになって入らなくなった
  (日下部書… 2000年・標準版の巻に日付なし)。完結なのに完結年なしは元から532頁あり、同じ形(未着手)。

**③A 対象読者 = 変更なし**(週次の「確かさA」を続ける)。

**④A アニメ化 = 測定のみ実施**(読み取り・道具は使い捨て)。「アニメ化あり」5,346頁:

| 区分 | 頁 |
|---|---|
| 確認: AniList にアニメ関連 | 2,854 |
| 確認: アニメ季節データ | 421 |
| 確認: Wikipedia にアニメの記述(著者一致の記事) | 538 |
| Wikipedia 記事あり・アニメの記述なし | 161(うち実写化の記述だけ 66) |
| 同題の記事はあるが著者が合わない | 160 |
| 根拠なし(AniList 結線あり・関連なし・記事なし) | 460 |
| 根拠なし(AniList 結線なし・記事なし) | 752 |

確認できたのは **71%**。「記述なし」の例 = 中年スーパーマン左江内氏・甘辛しゃん・風雲ライオン丸(実写のみ)/21世紀少年。
「根拠なし」には 4コマ版・画集・スピンオフ(たまごっち4コマ・RPGドラえもん・ああっ女神さまっcomplete 等)が多い。
8/11 の前例(`anime-adapted-overrides.yml`: 素材なし→false・AniList に関係が付けば自動で戻る)がある。

**④ 次の裁定 = 実施済み**(ユーザ「④進めて」・同日)。ユーザ指摘「アニメイトの情報も元にしていた」を受け、
アニメイトタイムズ季節まとめ(`animatetimes-seasons.jsonl`・2010冬〜4,176作)も照合に加えた。
- 頁の印が**季節データ(アニメ化コーナーの結線 `anime-season-links.jsonl`)を読んでいなかった**= コーナーに居るのに頁に印が無い頁があった
  (ラノベ原作の漫画版。AniList のアニメ関係が原作小説側に付くため enrich union が届かない)。
  → promote に「結線済みなら印を立てる」を追加(本流+予約頁・override より後=自己修復)。**151頁に印**。
- 誤結線3行を `anime-season-accepts.jsonl` の slug:null で止めた: ヴァイス・サヴァイヴ(2期分)→おかざき真里『＆』/
  ハッスルパンチ(1965 東映動画)→堀田あきお『ハッスル!パンチ』(1993)。題だけで結ばれた残り34件は年・Wikipedia で確認し問題なし。
- 多層ゲート(8/11 と同じ段+2段): AniList ADAPTATION 2,854 / 季節データ 436 / Wikipedia アニメ記述 525 / 同題別著者=残す 158 /
  AniList 他の関係のアニメ 204 / シリーズ作品1hop 245 / アニメイトタイムズ 題完全一致 14・題の一部+著者一致 74 / アニメ題完全一致 10
  → どれにも当たらない **826頁を false**(記事なし 695 / 記事に実写化の記述だけ 62 / 記事にアニメの記述なし 69)。
  題の一部だけの一致は数えない(銀河鉄道999 ANOTHER STORY→綾辻『Another』型の誤一致が混ざる)。
- 否定リスト 629→1,455行。台帳 = `data/seeds/anime-flag-changelog.jsonl`(977行・op anime_flag_false / anime_flag_season_true)。
- 残る論点(未着手): アニメ原作の漫画版(リリカルなのはA's THE COMICS・ストリートファイターⅡV列伝 等)は AniList に関係が無いと false になる。
  「アニメ化あり」をこの頁に付けるかは意味の問題(アニメが先)。季節データに結線されたもの(ガールズバンドクライ等)は印が付く。

★道具の不具合を1件直した: `_reflect-targeted.py` の「slug変更検知」が、SRC名が**別の頁の公開slug**と同じ時
(SRC rin=ハロルド作石 RiN → 公開 rin-sakuishi2013 / 公開 rin=新井英樹 RIN)に、別の頁の索引エントリと宛ての alias 2件を消していた。
slug-overrides の行き先にある名前は purge しないように修正・索引と alias は元に戻した(70,364頁・差0)。

### 6.7 残りの裁定(2026-12-13 ユーザ「そのままでよい」)

12/13 の残務報告で出した2問と参考1件は、どれも**今のまま**とする(変更なし)。
- **レーベル推定の連載誌**(BRAND_TO_MAGAZINE・強い根拠なしで表示 7,359頁): 推定を続ける。
  当たり率の実測(根拠のある頁で照合)= てんとう虫コミックス2% / 角川コミックスエース30% / ビッグコミックス32% /
  マーガレットコミックス41% / アクションコミックス44% / 花とゆめCOMICS52% / ジャンプコミックス55% ↔
  ヤングジャンプ96% / 少年チャンピオン97% / モーニング96% / りぼん・ちゃお・ヤンマガ92%。
  食い違いの一覧 = `docs/production-diagnostics/magazine-brand-inference-mismatch-2026-12-13.tsv`(1,594頁)。
  ★この推定は②A(種3の誌名=根拠なしは空欄)とは別経路。②Aの規則をこの経路へ広げるのは、ユーザから新たに指示があった時だけ。
  → **2026-12-25 に新しい指示が出た**(「根拠の無い物は空欄にしてよいですか」→「全部良い」)= 6.9。
- **巻の日付がどこにも無い156頁の開始年**(promote の既定値 `src_yml.get("year_started", 2000)` の「2000」): 今のまま表示する。
- **掲載境界と同じ型の残り**(特選コボちゃん型の再録選集・ジャンプ放送局・りぼん新人まんが家デビュー作集): 掲載を続ける。

### 6.8 6.7 の続き = 調べて直す(2026-12-13 ユーザ「これはネットなどで調べられない？」→「すすめて」)

6.7 の「今のまま」は「推定・仮の値を消さない」の意味で残し、**根拠が取れた頁から直す**ことにした。
- **日付(仮の開始年2000の157頁)**: 同じ ISBN の楽天発売日(75冊)と手元 NDL の日付で 62頁を是正(dc816261a9)。
  ★NDL は推定日付を角かっこ「[2023.2]」・著作年「c2015」で書くが `_ndl-date-backfill.py` が読めず null にしていた → 是正。
  補完表の null のうち手元 NDL に日付があった 214冊も読み直した(表示が変わったのは花鈴のマウンド1頁)。
  残り 95頁(赤塚不二夫漫画大全集の電子版 37頁を含む)は楽天・NDL・楽天Kobo のどれにも同じ本の日付が無い = Web で少しずつ。
  作者記事の年(14頁)は楽天と20頁中13頁しか合わない(連載開始年・別の版の年)= 単独では使わない。
- **連載誌(レーベル推定 7,249頁)**:
  1. promote が根拠台帳の「?誌名」(記録した日にマスタに無かった誌)を引き直していなかった → `clean_hits` で引き直す。
     雑誌マスタに7誌(YOU/ヤンマガWeb/モバMAN/マンガMee/ちゃおプラス/ジャンプGIGA/水曜日はまったりダッシュエックスコミック)・別名9。
     強い根拠が1誌にそろう 34頁を是正(とんがり帽子のアトリエ=月刊モーニングtwo・高台家の人々=YOU 等)+種3誌が戻る4頁(2cbd56ce86)。
  2. 新しい強い根拠 = **Wikipedia 作者記事の作品一覧**(`wiki-author.jsonl`・強い根拠のある 5,607頁で初出誌の一致 94.6%)。
     単独で直すのは**誌ごとの当たり率90%以上(10件以上)**に限る → 494頁を是正(マーガレット→別冊マーガレット109 等)・
     一致739頁は裏付け・種3と作者記事が同じ誌を言う64頁で誌名が戻る(2b46d73f0c)。
  3. 残り約5,300頁は手元に出どころが無い(作者記事に誌名が無い/作者記事が無い)= Web で少しずつ。
     保留(当たり率が低い誌145・測れない351・注記92・出版社不一致30)は台帳に根拠が残っている。
- NDL は連載誌を持たない(32.7万件中、注記に連載/掲載/初出があるのは53件)= 連載誌の出どころにしない(従来どおり)。
- **同日追加(ユーザ指摘「雑誌名のwikiなどに連載漫画が載っているケースがある」)**: 新しい強い根拠 = **Wikipedia 雑誌の記事の連載作品**
  (`wiki-magazine.jsonl`・雑誌マスタ全誌の誌の記事+「〜連載作品の一覧」457誌468記事・題と作者が同じ行に並ぶ頁 22,650・MADB/作品記事のある 7,328頁で 94.3%)。
  雑誌の記事と作者記事が同じ誌 284頁+雑誌の記事だけで誌の当たり率90%以上 717頁 = 1,001頁を是正・種3誌が戻る53頁(33b155315f)。
  レーベル推定 7,249頁の内訳(12/13 終わり時点) = 是正 1,529 / 裏付け 約1,740 / 保留 約1,000 / 手元に出どころ無し 約4,100(⏳Web)。
  ★別件で見つけた型(未着手): 完結年の計算時に通常版の巻に日付が無く、後の最終充填で入る頁は、文庫など別の版の年で完結年が決まる(Angel=1996・規則どおりなら1993)。
  通常版に日付のある完結頁 58,114 のうち完結年が通常版の最終巻の年と違うのは 126頁。
  ★台帳の表の「空欄・根拠あり」は 13,347頁(連載誌が空欄なのに強い根拠がある)= 次の候補(未着手・指示待ち)。
- **同日(ユーザ「強い根拠がある頁が13,347をつかって！」)**: 連載誌が空欄で強い根拠が1誌にそろう **6,565頁を埋めた**(eca6734c1c・規則は上と同じ)。
  保留 = 当たり率を測れない/低い 3,583・出版社不一致 1,960・マスタに無い誌を含む 1,315・根拠が割れる 726・注記 101・一覧だけ 35。
  ★訂正表のキーが数字に見える slug(「99」「5080」)は YAML で数字になり効かない = 引用符で囲む。
- **同日・ユーザ「順番にすすめて」→ 1〜4**: ①雑誌マスタに10誌・別名22(d51da08caa)②空欄埋め1,508頁(当たり率は MADB 照合か作者記事×雑誌の記事の相互一致で測る)
  ③食い違い255頁是正(85b70ac953)④完結年の Angel型=通常版の日付が最終充填で入る頁は年を計算し直す(21頁)。
  ★作者記事の読み取りを締めた(題の直後30字は括弧の手前まで・題の後が「空白+文字」は別の題)→ 今日の訂正109件を根拠なしで取り消し。
- **同日・ユーザ裁定「二つともそれでよい」**:
  ⑤**対象読者 = 連載誌に強い根拠がある頁は誌の対象読者に合わせる**(③A を改める・promote `_demographic_from_magazine`・5,107頁・7358222e75)。
    人の決めた値(edition-overrides の demographic / imprint-demographic.yml の realign)は動かさない。
  ⑥**連載状態は雑誌の記事を使わない**(今の規則=新刊の時期と AniList のまま)。食い違いの一覧は
    `docs/production-diagnostics/status-vs-magazine-article-2026-12-13.tsv`(目で確かめる用)。
- **同日・ユーザ「123進めて」**: ①作者記事の読み取りの取りこぼしを直した(副題を飛ばす・別名で英字副題・レーベルの後の括弧・記号つき誌名。
  誤りの型も封じた=隠し注記・人名・初出が一覧に無い誌・題+副題が別の頁の題)→ 14,707頁・95.4%(c2720e79e0・891abe51e0)
  ②今日取り消した127頁: 69頁は規則で戻り、15頁を作者記事を読んで人の裁定(manual)で是正、43頁は根拠なしのまま
  ③**年・状態は最終的に表示する巻で最後に必ず1回計算し直す**(promote・b275b5a4ad)= 通常版の最終巻とずれる89頁を是正。
  人の指定した年(edition-overrides 180・status-corrections 72)は対象外。

### 6.9 出版社=出した会社 / 連載誌の推定は根拠の在る物だけ(2026-12-25 ユーザ「全部良い」)

- **出版社**: 元の書誌(加工前の metadata101.json)は `["[発売]星雲社", "アルファポリス"]` と印で書き分けている。加工後の書誌は印を落とし、
  promote が配列の先頭を採っていたため、売る会社の名前が出ていた。部品 `scripts/_pub_role.py` が「ISBN → 出した会社・売る会社」の表を作り、
  promote の `_ISBN2PUB`(巻)と `_seller_to_publisher`(種に手で書かれた版・予約頁)で置き換える。
  置き換えない組 = 同じグループの会社どうし(幻冬舎と幻冬舎コミックス・講談社と星海社 等)と、会社でない名前(編集部・レーベル)。
  例外 = 一迅社・フレックスコミックス(今のままだと同じ漫画の途中で名前が割れる)。表 = `data/seeds/publisher-seller-rulings.yml`。
  結果 = 約6,400冊・約2,040頁で会社が変わり、出版社が「(unknown)」の頁は 309 → 38。
  **2026-12-26 追加(ユーザ「2直して」)**: ①種に手で書かれた版(edition-canonical / edition-overrides / 付加版)の社名が元の書誌と食い違い、
  書誌の側に「この社ではない」と言う巻が在る時は、書誌の社名へ直す(`_record_says`)。記録の無い巻は票に数えない。同数なら今の社名。同じグループの別名には巻の印を付けない。
  ②元の書誌には「大都社(発売元)」「秋水社(発行元)」のように**名前の後ろに印**が在る書き方もある = `_pub_role.py` の `_ISSUE_TAIL` で読む(94頁。大都社・青泉社 → 秋水社 など)。
  ③社名を手で決める時は `publisher-seller-rulings.yml` の `by_isbn`(1冊ずつ)・`spelling`(表記)・`same_group`(置き換えない組)。
- **連載誌**: レーベル名からの推定(BRAND_TO_MAGAZINE)を、強い根拠の在る頁 約9,400 で測り直した(根拠が 12/13 より増えている)。
  ビッグコミックス17% / 角川コミックス・エース21% / マーガレットコミックス39% / アクションコミックス36% / 花とゆめコミックス50% / ジャンプコミックス56% /
  モーニングKC66% / アフタヌーンKC70% / 少年サンデーコミックス82% / ヤングジャンプコミックス85% / りぼんマスコットコミックス87% / ヤングサンデーコミックス99%。
  → 根拠なしで誌名を出していた 4,089頁のうち、**3,822頁を空欄**に。残したのは、時期で分けると9割以上(10件以上)当たっていた所 = 253頁
  (`_BRAND_MAG_RELIABLE`: モーニング・アフタヌーンの2009年まで、ヤングサンデー、ガンガンの2000年代以外 等)と、出版社の紹介文に誌名が在った14頁(うち7頁は別の誌に直った)。
  根拠が後で見つかれば、台帳(magazine-evidence)か magazine-corrections に足すだけで次の反映から出る。
