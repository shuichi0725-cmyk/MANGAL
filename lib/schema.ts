import { z } from "zod";

export const AuthorRole = z.enum(["writer", "artist", "writer_artist", "editor"]);
export type AuthorRoleT = z.infer<typeof AuthorRole>;

export const Status = z.enum(["ongoing", "completed", "hiatus"]);
export type StatusT = z.infer<typeof Status>;

// ★"other"は廃止(2026-07-13 ユーザ裁定: 意味がないカテゴリは付けない・不明なら空欄)。
//   enumから外すことで再混入をbuildで弾く(genres masterのbackstopと同型)。
export const Demographic = z.enum([
  "shounen",
  "shoujo",
  "seinen",
  "josei",
  "kodomo",
]);
export type DemographicT = z.infer<typeof Demographic>;

export const AuthorSchema = z.object({
  name: z.string().min(1),
  role: AuthorRole,
  /** 著者読み(カタカナ)= 50音索引用。 MADB metadata504(作者master)公式ヨミ由来。 無ければ省略 */
  kana: z.string().optional(),
  /** 著者ローマ字(ヘボン、kana由来)= 検索補助。 無ければ省略 */
  romaji: z.string().optional(),
});
export type Author = z.infer<typeof AuthorSchema>;

/** credits = 著作でない副次クレジット(編集/監修/訳/装丁/解説/企画/協力 等)。
 *  生MADB役割タグ由来。 著者欄・50音索引・著者フィルターには入れない=フリガナ不要。
 *  表示専用 + キーワード検索の対象には入れる。 */
export const CreditSchema = z.object({
  name: z.string().min(1),
  /** 表示役割ラベル(例: 編集 / 監修 / 翻訳 / 装丁・デザイン / 解説 / 企画 / 協力) */
  role: z.string().min(1),
});
export type Credit = z.infer<typeof CreditSchema>;

export const VolumeSchema = z.object({
  // ★0巻は実在する(前日譚の商業化等。可哀想な君は僕だけの甘やかな傷(0)=楽天題も(0)。
  //   2026-07-29: min(1)が0巻頁をビルドskipさせ「索引に居るのに404」の一因になった)
  // ★.5 の半端巻も実在する(番外編。トリニティセブン『七人の魔道士と日常風景 15.5』
  //   9784040721446 = NDL の dcndl:volume も "15.5"。2026-09-06)。int() のままだと
  //   その頁が丸ごとビルドskip=404になる。.5 以外の小数は誤記なので従来どおり弾く。
  //   規則は種4 seed lint(_check-seeds.py)と反映ゲート(_reflect-targeted.py)と同一。
  number: z.number().min(0).refine((n) => Number.isInteger(n * 2), {
    message: "巻番号は整数か .5 のみ",
  }),
  /** 巻ラベル (= 「上」「下」「特装版」等、 数字以外の表示文字。 既定 `第${number}巻` を上書きする) */
  volume_label: z.string().optional(),
  /** 巻の個別題 (= 単巻読切の連番シリーズ統合頁で 「副題(著者)」 を巻詳細に表示。 ソーサリアン型) */
  title_display: z.string().optional(),
  asin: z.string().nullable().optional(),
  kindle_asin: z.string().nullable().optional(),
  /** 電子書籍のみで出た巻(紙の単行本が出ていない。2026-10-04 ユーザ裁定「案2」= 巻の並びの続きに札付きで出す)。
   *  正本 = data/seeds/ebook-only-volumes.yml(promote が版の末尾に足す)。 isbn13 は持たない
   *  (電子に振られた番号は紙の書誌に無く、ISBN基準の照合・監視を壊すため)。 本屋ボタンは電子の店だけ。 */
  ebook_only: z.boolean().optional(),
  /** 楽天Kobo の商品ページ(電子のみの巻の購入先。 無ければ検索)。 */
  kobo_url: z.string().url().optional(),
  isbn13: z.union([z.string(), z.number()]).nullable().optional(),
  cover_url: z.string().url().nullable().optional(),
  /** 紙の本が楽天に在るのに、書影だけきれいな電子版(Kobo)の画像へ替えた巻(cover-override の "paper": true)。
   *  Amazon の紙の商品頁(/dp/)へ直行してよい印(lib/storeLinks.ts amazonFor)。 */
  paper_listed: z.boolean().optional(),
  release_date: z
    .string()
    .regex(/^\d{4}(-\d{2}(-\d{2})?)?$/)
    .nullable()
    .optional(),
  description: z.string().optional(),
  /** 巻ごとの出版社 (= 版元移管・社名変更で **巻の途中から発行元が変わる**作品。
   *  ★版の publisher と異なる巻にだけ入れる(省略時は版の publisher を使う)。
   *  2026-07-26 ユーザ指摘「発売時期が長いと途中で変わって矛盾するのでは?」。
   *  実測1,672版が該当: 鬼平犯科帳122巻=文藝春秋46+リイド社76 / サザエさん68巻=朝日新聞社→朝日新聞出版 /
   *  静かなるドン54巻=小学館→実業之日本社。 従来は多数決で1社に丸めて片方が消えていた。 */
  publisher: z.string().min(1).optional(),
  /** 巻ごとの作画者 (= 学習まんが等、 巻によって作画が異なる作品。 省略時はページ著者を使う) */
  artists: z.array(z.string().min(1)).optional(),
  /** 巻ごとの監修者 (= 学習まんが等の歴史学者監修。 省略可) */
  supervisors: z.array(z.string().min(1)).optional(),
  /** この巻の特装版/限定版 (= 通常版に併存する別商品。 表紙・ISBN・価格が別)。
   *  通常版を主に表示し、 詳細パネルに variant として併記する(捨てずに残す)。 */
  variants: z
    .array(
      z.object({
        label: z.string(),
        isbn13: z.union([z.string(), z.number()]).nullable().optional(),
        cover_url: z.string().url().nullable().optional(),
        price: z.number().nullable().optional(),
      }),
    )
    .optional(),
});
export type Volume = z.infer<typeof VolumeSchema>;

export const EditionType = z.enum([
  "standard",
  "kanzenban",
  "bunkobon",
  "shinsoban",
  "aizoban",
  "wideban",
  "deluxe",
  "renewal",
  "anime",
  "other",
]);
export type EditionTypeT = z.infer<typeof EditionType>;

export const EditionSchema = z.object({
  type: EditionType,
  label: z.string().min(1),
  /** 出版社 (= 版ごと。 再販・他社化で作品内に複数出版社が在る場合に版単位で保持。
   *  単一出版社作品では作品 publisher と同じ。 省略時は作品 publisher を使う) */
  publisher: z.string().nullable().optional(),
  imprint: z.string().nullable().optional(),
  year_started: z.number().int().nullable().optional(),
  year_ended: z.number().int().nullable().optional(),
  volumes: z.array(VolumeSchema).min(1),
  /** 刷/バージョン (= 同一(出版社×type)で同巻数の別刷: 初版/新装版/復刻 等)。
   *  複数刷がある時のみ。 frontend は古い順タブで表示し、 既定は「全巻ISBN有りの最古刷」。
   *  edition.volumes は既定刷と同じ(版なし消費者の後方互換)。 */
  versions: z
    .array(
      z.object({
        label: z.string().min(1),
        year_started: z.number().int().nullable().optional(),
        volumes: z.array(VolumeSchema).min(1),
      }),
    )
    .optional(),
});
export type Edition = z.infer<typeof EditionSchema>;

export const AlternativeTitlesSchema = z.object({
  en: z.string().optional(),
  fr: z.string().optional(),
  de: z.string().optional(),
  it: z.string().optional(),
  pt: z.string().optional(),
});
export type AlternativeTitles = z.infer<typeof AlternativeTitlesSchema>;

export const MangaSchema = z.object({
  slug: z.string().regex(/^[a-z0-9-]+$/, "slug は小文字英数字とハイフンのみ"),
  title: z.string().min(1),
  title_kana: z.string().min(1),
  title_romaji: z.string().min(1),
  /** 副題 (= MADB title field の ` : ` 右側、 例: 「ジョジョの奇妙な冒険 Part8」) */
  subtitle: z.string().optional(),
  /** 副題ふりがな (= MADB kana の ` : ` 右側、 無い時は空) */
  subtitle_kana: z.string().optional(),
  year_started: z.number().int().min(1900).max(2100),
  year_ended: z.number().int().min(1900).max(2100).nullable(),
  status: Status,
  authors: z.array(AuthorSchema).min(1),
  original_authors: z.array(AuthorSchema).default([]),
  /** 副次クレジット(編集/監修/訳/装丁/解説/企画/協力 等)。 表示+キーワード検索のみ、 著者扱いしない */
  credits: z.array(CreditSchema).default([]),
  /** キャッチコピー(30〜36字目安、カードで2行表示)。 知らない作品への興味喚起用 */
  catch: z.string().optional(),
  /** 代表出版社キー (= 最多巻の版。 ヘッダ表示用)。 全版が長尾社の時は "(unknown)" */
  publisher: z.string().min(1),
  /** 全版の出版社キー (= distinct、 フィルタ用)。 1作が複数社から出た場合に全社を保持。
   *  publisher は代表1社、 こちらは「どれかの版を出した社」全部 (= 集合フィルタ) */
  publishers: z.array(z.string()).default([]),
  magazine: z.string().min(1).nullable().optional(),
  // ★不明は空欄(旧"other"廃止 2026-07-13)。必須だったことが生成器の"other"捏造を誘発していた
  demographic: Demographic.nullable().optional(),
  genres: z.array(z.string().min(1)).default([]),
  /** ★genres が信頼源(AniList/Wikipedia)でなく AI 暫定のみ = 低信頼。
   *  信頼源が来たら上書きされる(蒸留/第三の源で埋まる余地)。 trusted 由来時は省略/false。 */
  genres_provisional: z.boolean().optional(),
  /** ★genres が楽天あらすじ由来(Phase③、 較正済の高精度推定)。 trusted(AniList/Wiki)より弱いが
   *  AI暫定(genres_provisional)より強い中間信頼。 trusted が来たら上書きされる。 */
  genres_rakuten: z.boolean().optional(),
  synopsis: z.string().default(""),
  /** アニメ化されたか (= 何らかの形で映像化済) */
  anime_adapted: z.boolean().optional(),
  /** 最初のアニメ化年 (= 複数あれば一番古い) */
  anime_first_year: z.number().int().min(1900).max(2100).optional(),
  /** 海外配信タイトル / 別名。 検索の柔軟性 + SEO 用 */
  alternative_titles: AlternativeTitlesSchema.optional(),
  /** 受賞歴。 自由記述 (例: "講談社漫画賞 少年部門 1985") */
  awards: z.array(z.string()).optional(),
  /** 関連作品の先頭固定 slug 群 (= 関連欄の最初に並べる。 例: ドラえもん→大長編ドラえもん)。 edition-overrides由来 */
  related_pin: z.array(z.string()).optional(),
  /** Wikidata の QID (例: "Q282470")、 cross-reference / debug 用。 ★series.qid=著者QID */
  wikidata_qid: z.string().regex(/^Q\d+$/).optional(),
  /** 作品(work)の Wikidata QID。 AniList漫画ID(P8731)経由で一意取得。 著者QIDとは別 */
  work_wikidata_qid: z.string().regex(/^Q\d+$/).optional(),
  /** 日本語 Wikipedia 記事 URL (= fetch:wikipedia で発見した canonical link) */
  wikipedia_url: z.string().url().optional(),
  /** AniList 由来 genres (= 種3 genres と並列保持、 上書きしない、 比較用) */
  genres_anilist: z.array(z.string()).optional(),
  /** AniList 由来 tags (= 案2 filter 適用後 = Demographic + Theme rank≥60 + Cast/Setting rank≥70) */
  tags: z
    .array(
      z.object({
        name: z.string(),
        category: z.string(),
        rank: z.number().int().min(0).max(100),
      }),
    )
    .optional(),
  /** AniList entry ID (= source 追跡、 後の更新差分取得用) */
  anilist_id: z.number().int().positive().optional(),
  /** AniList 人気度(= リストに入れたユーザ数。 「人気順」discovery用。 コミュニティ不要で人気が出せる) */
  popularity: z.number().int().nonnegative().optional(),
  /** AniList 平均スコア(0-100)。 「高評価順」discovery用 */
  score: z.number().int().min(0).max(100).optional(),
  /** 他言語タイトル / 別名 (= AniList synonyms 由来、 alternative_titles.en 補助) */
  synonyms: z.array(z.string().min(1)).optional(),
  /** ★他言語名 (2026-10-19)。 言語コード付き = en / zh-hans / zh-hant / zh / ko / th / vi / id / fr / de /
   *  it / es / pt / ru / pl / ar / alt(言語不明のラテン文字表記)。 出所 = AniList公式英題・Wikidata言語別ラベル・
   *  AniList別名(文字種判定)。 ★AIが埋めた英題は入れない。 組み立て正本 = scripts/_other_names.py。
   *  欄が在れば(空配列でも)処理済み = 表示は alternative_titles.en を使わずこちらだけを出す。 */
  other_names: z.array(z.object({ lang: z.string().min(1), name: z.string().min(1) })).optional(),
  editions: z.array(EditionSchema).min(1),
});
export type Manga = z.infer<typeof MangaSchema>;

/**
 * 一覧用 軽量索引アイテム (= data/manga-list-index.json の 1 要素)。
 * トップ/一覧/フィルタ/カードが必要とする slim フィールドのみ。
 * ★重い editions/volumes全体・synopsis・tags・wikidata 等は持たない (= props/転送を軽量化)。
 * cover と total_volumes は build 時に事前計算 (= `scripts/_build-list-index.py`)。
 * 詳細ページは従来通り full Manga (manga.v2 個別 yml) を読む。
 */
export type MangaListItem = {
  slug: string;
  title: string;
  title_kana: string;
  subtitle?: string | null;
  /** 事前計算済み表紙 URL (= coverUrl 相当)。 無ければ null */
  cover: string | null;
  year_started: number;
  year_ended: number | null;
  status: Manga["status"];
  catch?: string;
  authors: { name: string; role?: Manga["authors"][number]["role"]; kana?: string }[];
  original_authors: { name: string; kana?: string }[];
  genres: string[];
  /** 要素タグ(= AniListタグの和訳。 detail と同じ規則で算出済の表示文字列)。 フィルタ/件数用。 */
  themes?: string[];
  demographic: Manga["demographic"];
  publisher: string;
  publishers: string[];
  magazine?: string | null;
  awards?: string[];
  anime_adapted?: boolean;
  /** 事前計算済み 全版合計巻数 (= filters の巻数ソート用 = 旧 totalVolumes 同値) */
  total_volumes: number;
  /** 事前計算済み 最大単一版の巻数 (= ListClient の巻数表示/ソート用) */
  max_edition_volumes: number;
  /** 事前計算済み 最新刊の発売年月 "YYYY-MM" (= ListClient の最新刊順) */
  latest_date?: string | null;
  /** 事前計算済み 創刊日 (= standard版1巻の発売日。 精度はそのまま=完全日/年月。 発売日昇順sort+創刊カレンダーの素) */
  first_volume_date?: string | null;
  popularity?: number;
  score?: number;
  /** 1冊のみ かつ その巻が1巻でない(= 統合失敗/取りこぼし signal。 テスト診断用) */
  solo_nonfirst?: boolean;
  cover_gap?: boolean;
  /** 複数巻あるのに途中の巻が抜けている(= fill漏れ/欠番 signal。 テスト診断用) */
  vol_gap?: boolean;
  /** 1巻が無い(= 先頭がごっそり欠け)。vol_gap にも立つが内側の穴と区別するための別旗 */
  no_vol1?: boolean;
  /** アンソロジー統合ページ(= テスト点検用。 本番化前の確認) */
  _anthology?: boolean;
  /** slug修正対象(= テスト点検用。 現slug→_slugfix_new の目視確認) */
  _slugfix?: boolean;
  _slugfix_new?: string;
};

/**
 * 索引サマリ (= build 時に data/manga-list-index.json から集計)。
 *
 * ★なぜ要るか(2026-08-01 ユーザ報告「まだ200になるしおそいよ」):
 *   一覧/検索面は head(先頭100件)で即描画し、フル索引(6MB brotli)は後から届く。
 *   その到着までの数秒〜十数秒、件数を head の件数だけで計算するため
 *   「全200件」「完結133」等の★嘘の数字★が出ていた。
 *   総数と分類件数だけを SSR props で先に渡し、フル索引が届いたら実データに切り替える。
 *   ※ props はビルド時のスナップショット。週次蒸留・機能蒸留のたびに焼き直される。
 *     差分反映(データのみ)の後は次のビルドまでずれるが、フル索引到着で自動的に解消する。
 */
export type IndexSummary = {
  total: number;
  anime: number;
  awards: number;
  completed: number;
  ongoing: number;
  shounen: number;
  seinen: number;
  shoujo: number;
  josei: number;
  kodomo: number;
};

/**
 * 画集 (= 漫画家の画集/原画集/イラスト集)。 ★漫画とは別カテゴリ・別ストリーム。
 * Manga と別の軽量型 = `editions` を持たず `volumes` 直下 (画集は版分岐が薄い)。
 * volumes は通常の Volume と同形 = 書影・アフィリンクが同じ仕組みで効く。
 */
export const ArtBookLinkSchema = z.object({
  /** 紐付け先の漫画 slug */
  slug: z.string(),
  /** 画集 title が作品名を含む = その作品ページに優先表示 (§3-2 段階1) */
  title_match: z.boolean().default(false),
});
export type ArtBookLink = z.infer<typeof ArtBookLinkSchema>;

export const ArtBookSchema = z.object({
  slug: z.string().regex(/^[a-z0-9-]+$/, "slug は小文字英数字とハイフンのみ"),
  /** ★カテゴリ = 常に「画集」(漫画と別カテゴリで識別・フィルタ用) */
  category: z.string().default("画集"),
  title: z.string().min(1),
  title_kana: z.string().min(1),
  /** 分かち書きフリガナ (= slug生成用、 語境界スペース有)。 NDL spaced 由来。 任意 */
  title_kana_segmented: z.string().optional(),
  /** ローマ字。 ★ローマ字化生成器が未実装(GO待ち)のため任意。 暫定は空 */
  title_romaji: z.string().default(""),
  /** ★作画家 (artist role)。 原作者は入れない (ラノベ等) */
  artist: z.string().min(1),
  /** トリビュート/複数作画家の合同画集 (= 代表 artist に紐付けつつ印を残す) */
  multi_artist: z.boolean().optional(),
  /** true は表示除外 (= 既定で build 時に出力しない)。 データは保持 */
  adult: z.boolean().default(false),
  /** 紐付け漫画 (= build/promote 時に計算。 作画家一致 + title 一致は優先) */
  linked_works: z.array(ArtBookLinkSchema).default([]),
  publisher: z.string().min(1).nullable().optional(),
  year: z.number().int().min(1900).max(2100).nullable().optional(),
  /** series.qid (= 著者QID)、 cross-reference / debug 用 */
  wikidata_qid: z.string().regex(/^Q\d+$/).optional(),
  volumes: z.array(VolumeSchema).min(1),
});
export type ArtBook = z.infer<typeof ArtBookSchema>;

export function primaryEdition(manga: Manga): Edition {
  return manga.editions[0];
}

export function primaryVolume(manga: Manga): Volume | undefined {
  return manga.editions[0]?.volumes[0];
}

export function allVolumes(manga: Manga): Volume[] {
  return manga.editions.flatMap((e) => e.volumes);
}

/**
 * 作品の代表表紙。 第1巻の cover_url を優先し、 無ければ表紙のある最初の巻に
 * フォールバック (= 旧版の1巻が書影未取得でも、 別巻の表紙でカードを埋める)。
 */
export function coverUrl(manga: Manga): string | null {
  const v1 = primaryVolume(manga);
  if (v1?.cover_url) return v1.cover_url;
  // ★既定刷の1巻に書影が無ければ、同じ版の別刷(新装版カバー等)の1巻を先に見る
  //   (2026-11-06 ユーザ報告=うる星やつら: 初版カバー34巻が書影ゼロで、点画・共有画像が復刻BOXになっていた)。
  for (const ver of manga.editions[0]?.versions ?? []) {
    if (ver.volumes[0]?.cover_url) return ver.volumes[0].cover_url;
  }
  for (const v of allVolumes(manga)) {
    if (v.cover_url) return v.cover_url;
  }
  return null;
}

export const PublisherSchema = z.object({
  key: z.string(),
  name: z.string(),
});
export type Publisher = z.infer<typeof PublisherSchema>;

export const MagazineSchema = z.object({
  key: z.string(),
  name: z.string(),
  publisher: z.string(),
  demographic: Demographic,
});
export type Magazine = z.infer<typeof MagazineSchema>;

export const GenreSchema = z.object({
  key: z.string(),
  name: z.string(),
});
export type Genre = z.infer<typeof GenreSchema>;

export const DemographicLabelSchema = z.object({
  key: Demographic,
  name: z.string(),
});
export type DemographicLabel = z.infer<typeof DemographicLabelSchema>;

export type DataBundle = {
  manga: Manga[];
  /** ★画集 = manga[] とは別配列 (構造的に混ざらない保証) */
  artBooks: ArtBook[];
  publishers: Publisher[];
  magazines: Magazine[];
  genres: Genre[];
  demographics: DemographicLabel[];
};

/**
 * 一覧表示用の軽量バンドル。 DataBundle と同形だが manga が slim な MangaListItem[]。
 * トップ/一覧/フィルタは full manga を props で送らずこれを使う (= 数十MB → 数MB)。
 */
export type ListBundle = {
  manga: MangaListItem[];
  artBooks: ArtBook[];
  publishers: Publisher[];
  magazines: Magazine[];
  genres: Genre[];
  demographics: DemographicLabel[];
};
