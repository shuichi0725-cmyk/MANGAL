import fs from "node:fs";
import path from "node:path";
import YAML from "yaml";
import {
  type DataBundle,
  type Manga,
  MangaSchema,
  type ArtBook,
  ArtBookSchema,
  type Publisher,
  PublisherSchema,
  type Magazine,
  MagazineSchema,
  type Genre,
  GenreSchema,
  type DemographicLabel,
  DemographicLabelSchema,
  type MangaListItem,
  type ListBundle,
  type IndexSummary,
} from "./schema";
import { decodeListIndex } from "./listIndexDecode";
import { z } from "zod";

// MANGAL_DATA_DIR でデータルートを差し替え可(= サンプル/プレビュー build 用)。 既定 = ./data
const DATA_DIR = process.env.MANGAL_DATA_DIR
  ? path.resolve(process.env.MANGAL_DATA_DIR)
  : path.join(process.cwd(), "data");

// 一覧用 軽量索引 (= data/manga-list-index.json)。 トップ/一覧/フィルタ/カードはこれを使う
// (= full manga.v2 を props で送らない = 数十MB → 数MB)。 build 時生成 (_build-list-index.py)。
let _listIndex: MangaListItem[] | null = null;
// ★軽量化: 索引は {f,d} 配列形式 → 共有デコーダ(listIndexDecode)で復元(2026-07-14 一本化。
//   fl ビットフィールド展開・authorsパック復元も共通処理=client/serverのドリフト封じ)。
export function loadMangaListIndex(): MangaListItem[] {
  if (_listIndex) return _listIndex;
  const p = path.join(DATA_DIR, "manga-list-index.json");
  // 索引が無い環境(= データ準備中/未生成)でも build を通すため空配列フォールバック。
  if (!fs.existsSync(p)) {
    console.warn(`[loadData] 一覧索引が無い (${p}) → 空一覧。 _build-list-index.py 要実行`);
    _listIndex = [];
    return _listIndex;
  }
  const list = decodeListIndex(JSON.parse(fs.readFileSync(p, "utf8")));
  // catch は別ファイル → server側では build時に merge(SSGカードのため。 client は遅延ロード)
  const cp = path.join(DATA_DIR, "manga-catch-index.json");
  if (fs.existsSync(cp)) {
    const cm = JSON.parse(fs.readFileSync(cp, "utf8")) as Record<string, string>;
    for (const m of list) {
      const c = cm[m.slug];
      if (c) (m as { catch?: string }).catch = c;
    }
  }
  _listIndex = list;
  return _listIndex;
}

/** 別名(英題・通称)の索引 = 画面が /manga-alt-index.json で読むのと同じ物。 無ければ空 */
export function loadAltIndex(): Record<string, string[]> {
  const p = path.join(DATA_DIR, "manga-alt-index.json");
  return fs.existsSync(p) ? (JSON.parse(fs.readFileSync(p, "utf-8")) as Record<string, string[]>) : {};
}

/**
 * 索引サマリ (= 総数と分類件数)。 ★オブジェクトに復元せず {f,d} を直接数える★ ので、
 * 22MB を読んでも 68,724 件のデコードは走らない(build 時 ~0.2 秒)。
 *
 * 用途: /browse の初期表示。 head(100件)だけで件数を計算すると「全100件」と嘘をつくため、
 * フル索引がクライアントに届くまでの間これを表示する ([[IndexSummary]] のコメント参照)。
 */
let _summary: IndexSummary | null = null;
export function loadIndexSummary(): IndexSummary {
  if (_summary) return _summary;
  const empty: IndexSummary = {
    total: 0, anime: 0, awards: 0, completed: 0, ongoing: 0,
    shounen: 0, seinen: 0, shoujo: 0, josei: 0, kodomo: 0,
  };
  const p = path.join(DATA_DIR, "manga-list-index.json");
  if (!fs.existsSync(p)) {
    console.warn(`[loadData] 一覧索引が無い (${p}) → サマリ0。 _build-list-index.py 要実行`);
    _summary = empty;
    return _summary;
  }
  const raw = JSON.parse(fs.readFileSync(p, "utf8")) as { f: string[]; d: unknown[][] };
  const col = (name: string) => raw.f.indexOf(name);
  const iStatus = col("status");
  const iDemo = col("demographic");
  const iAnime = col("anime_adapted");
  const iAwards = col("awards");
  const out = { ...empty, total: raw.d.length };
  for (const r of raw.d) {
    if (iStatus >= 0) {
      const v = r[iStatus];
      if (v === "completed") out.completed++;
      else if (v === "ongoing") out.ongoing++;
    }
    if (iDemo >= 0) {
      const v = r[iDemo];
      if (v === "shounen") out.shounen++;
      else if (v === "seinen") out.seinen++;
      else if (v === "shoujo") out.shoujo++;
      else if (v === "josei") out.josei++;
      else if (v === "kodomo") out.kodomo++;
    }
    if (iAnime >= 0 && r[iAnime]) out.anime++;
    if (iAwards >= 0) {
      const v = r[iAwards];
      if (Array.isArray(v) && v.length > 0) out.awards++;
    }
  }
  _summary = out;
  return _summary;
}

function readYaml<S extends z.ZodTypeAny>(file: string, schema: S, pre?: unknown): z.infer<S> {
  const parsed = pre !== undefined ? pre : YAML.parse(fs.readFileSync(file, "utf8"));
  const result = schema.safeParse(parsed);
  if (!result.success) {
    throw new Error(
      `データ検証エラー: ${file}\n${JSON.stringify(result.error.format(), null, 2)}`,
    );
  }
  return result.data;
}

function readMasterRecord<S extends z.ZodTypeAny>(
  file: string,
  itemSchema: S,
): z.infer<S>[] {
  const raw = fs.readFileSync(file, "utf8");
  const parsed = YAML.parse(raw) as Record<string, Record<string, unknown>>;
  const items: z.infer<S>[] = [];
  for (const [key, value] of Object.entries(parsed)) {
    const merged = { key, ...value };
    const result = itemSchema.safeParse(merged);
    if (!result.success) {
      throw new Error(
        `マスタ検証エラー: ${file} key=${key}\n${JSON.stringify(result.error.format(), null, 2)}`,
      );
    }
    items.push(result.data);
  }
  return items;
}

let _genreIntros: Record<string, string> | null = null;
/** ジャンル別ランディングの AIキュレーション導入文(data/seeds/genre-intros.yml)。 無ければ空。 */
export function loadGenreIntros(): Record<string, string> {
  if (_genreIntros) return _genreIntros;
  try {
    const p = path.join(DATA_DIR, "seeds", "genre-intros.yml");
    const parsed = YAML.parse(fs.readFileSync(p, "utf8")) as { intros?: Record<string, string> };
    _genreIntros = parsed?.intros ?? {};
  } catch {
    _genreIntros = {};
  }
  return _genreIntros;
}

let _tagI18n: Record<string, { ja: string; genre: string }> | null = null;
/** AniListタグ → {ja 和訳, genre 近いmasterキー}(data/seeds/tag-i18n.yml)。
 *  詳細ページの「要素」欄表示用。 無ければ空。 */
export function loadTagI18n(): Record<string, { ja: string; genre: string }> {
  if (_tagI18n) return _tagI18n;
  try {
    const p = path.join(DATA_DIR, "seeds", "tag-i18n.yml");
    const parsed = YAML.parse(fs.readFileSync(p, "utf8")) as {
      tags?: Record<string, { ja: string; genre: string }>;
    };
    _tagI18n = parsed?.tags ?? {};
  } catch {
    _tagI18n = {};
  }
  return _tagI18n;
}

let _wamei: { allow: Set<string>; alias: Record<string, string>; exclude: Set<string> } | null = null;
/** 和名タグゲート(data/seeds/wamei-tags.yml)。2026-08-11 導入。
 *  楽天あらすじAI付与の和名タグは対訳表(英語→和訳)を通らず全滅していた。
 *  exclude=非テーマ / alias=既存語へ畳む / allow=出現数>=3の確定リストのみ表示。 */
export function loadWameiTags(): { allow: Set<string>; alias: Record<string, string>; exclude: Set<string> } {
  if (_wamei) return _wamei;
  try {
    const p = path.join(DATA_DIR, "seeds", "wamei-tags.yml");
    const parsed = YAML.parse(fs.readFileSync(p, "utf8")) as {
      allow?: string[]; alias?: Record<string, string>; exclude?: string[];
    };
    _wamei = {
      allow: new Set(parsed?.allow ?? []),
      alias: parsed?.alias ?? {},
      exclude: new Set(parsed?.exclude ?? []),
    };
  } catch {
    _wamei = { allow: new Set(), alias: {}, exclude: new Set() };
  }
  return _wamei;
}

export type AiReview = { vendor: string; model: string; text: string };
export type AiReviewSection = {
  setsu: number;
  slug: string;
  title: string;
  author: string;
  prompt: string;
  reviews: AiReview[];
};
let _aiReviews: AiReviewSection[] | null = null;
/** AI書評家リーグ(corner9): data/seeds/ai-reviews.yml。 節(setsu)降順=最新が先頭。 [[ai_review_league_operation]] */
export function loadAiReviews(): AiReviewSection[] {
  if (_aiReviews) return _aiReviews;
  try {
    // ★いつも元のファイルを読む(2026-12-26): テスト環境用の写し(.preview-data/seeds)は更新が止まり、本番と違う課題図書が出ていた
    const p = path.join(process.cwd(), "data", "seeds", "ai-reviews.yml");
    const parsed = YAML.parse(fs.readFileSync(p, "utf8")) as { sections?: AiReviewSection[] };
    _aiReviews = (parsed?.sections ?? [])
      .filter((s) => s && s.reviews && s.reviews.length > 0)
      .slice()
      .sort((a, b) => b.setsu - a.setsu);
  } catch {
    _aiReviews = [];
  }
  return _aiReviews;
}

// ★master (= publishers/magazines/genres/demographics) のみ読む軽量ローダ。
//   一覧索引と組む時に manga 65k を読まずに済む (= loadListBundle 用)。
type Masters = {
  publishers: Publisher[];
  magazines: Magazine[];
  genres: Genre[];
  demographics: DemographicLabel[];
};
let _masters: Masters | null = null;
export function loadMasters(): Masters {
  if (_masters) return _masters;
  _masters = {
    publishers: readMasterRecord(path.join(DATA_DIR, "publishers.yml"), PublisherSchema),
    magazines: readMasterRecord(path.join(DATA_DIR, "magazines.yml"), MagazineSchema),
    genres: readMasterRecord(path.join(DATA_DIR, "genres.yml"), GenreSchema),
    demographics: readMasterRecord(path.join(DATA_DIR, "demographics.yml"), DemographicLabelSchema),
  };
  return _masters;
}

/** ★左レール(全ページの共通シェル)へ props で渡してよい**軽いマスタだけ**を返す。
 *  genres(1,199B) + demographics(166B) = 1.4KB。
 *  ★publishers(41,973B) / magazines(6,626B) は**絶対にここへ足さない**:
 *    layout 経由で全ルートの RSC ペイロード(HTML内 + .txt の2箇所)に焼かれ、
 *    2026-09-09 の実測で **約9.9GB**(out/ 19.0GB の52%)を生んだ。
 *    重いマスタは `/data/masters.json`(生成= scripts/gen-masters-json.ts)から
 *    レールがクライアントで取る([[useRailMasters]])。
 *  番人 = `scripts/_check-shell-wiring.py` の「直列化ペイロードの床」検査。 */
export function loadRailMasters(): Pick<Masters, "genres" | "demographics"> {
  const m = loadMasters();
  return { genres: m.genres, demographics: m.demographics };
}

// 画集 (= data/art-books、 161件程度) のみ読む軽量ローダ。
let _artBooks: ArtBook[] | null = null;
export function loadArtBooks(): ArtBook[] {
  if (_artBooks) return _artBooks;
  const artBooksDir = path.join(DATA_DIR, "art-books");
  const files = fs.existsSync(artBooksDir)
    ? fs.readdirSync(artBooksDir).filter((f) => f.endsWith(".yml") || f.endsWith(".yaml"))
    : [];
  const arr = files
    .map((f) => readYaml(path.join(artBooksDir, f), ArtBookSchema))
    .filter((a) => !a.adult); // 既定: adult 画集は本番に出さない
  arr.sort((a, b) => a.artist.localeCompare(b.artist, "ja") || a.title.localeCompare(b.title, "ja"));
  _artBooks = arr;
  return _artBooks;
}

// ★一覧表示用バンドル = 軽量索引 + master + 画集 (= full manga.v2 を読まない)。
//   トップ/一覧/ジャンル/検索はこれを使う。 詳細ページのみ loadAllManga (full)。
let _listBundle: ListBundle | null = null;
export function loadListBundle(): ListBundle {
  if (_listBundle) return _listBundle;
  const m = loadMasters();
  _listBundle = {
    manga: loadMangaListIndex(),
    artBooks: loadArtBooks(),
    publishers: m.publishers,
    magazines: m.magazines,
    genres: m.genres,
    demographics: m.demographics,
  };
  return _listBundle;
}

let cached: DataBundle | null = null;

/** ★部分ビルドで生成する漫画頁(差分反映 2026-09-23)。env MANGAL_ONLY_MANGA_FILE = 1行1公開slug のファイル。
 *  データは全件を読み(関連作品・著者key の -2 連番など「全作品」を見る処理のため)、頁の生成だけを絞る。
 *  旧=対象頁だけのデータでビルド → うる星やつらの関連作品が「同じ回に差分反映した44頁」から選ばれていた。 */
export function buildOnlyMangaSlugs(): string[] | null {
  const p = process.env.MANGAL_ONLY_MANGA_FILE;
  if (!p) return null;
  return fs.readFileSync(p, "utf8").split(/\r?\n/).map((s) => s.trim()).filter(Boolean);
}

/** ★前処理済みの全作品(2026-12-06 週次のメモリ不足対策・案2)。env MANGAL_MANGA_BUNDLE = scripts/_build-manga-bundle.cjs の出力。
 *  ファイル名 → その行の位置 を返す(中身は使う時に1行ずつ JSON.parse = 巨大文字列を作らない)。
 *  無い・読めない時は null = 従来どおり全部 YAML を読む。 */
function openMangaBundle(): { buf: Buffer; idx: Map<string, { s: number; t: number; a: number; b: number }> } | null {
  const p = process.env.MANGAL_MANGA_BUNDLE;
  if (!p || !fs.existsSync(p)) return null;
  try {
    const buf = fs.readFileSync(p);
    const idx = new Map<string, { s: number; t: number; a: number; b: number }>();
    let a = 0;
    while (a < buf.length) {
      let b = buf.indexOf(10, a);
      if (b < 0) b = buf.length;
      if (b > a) {
        // 頭だけ読んで f/s/t を取る(行の並びは {"f":..,"s":..,"t":..,"d":..} 固定)
        const head = buf.toString("utf8", a, Math.min(b, a + 1024));
        const m = /^\{"f":("(?:[^"\\]|\\.)*"),"s":(\d+),"t":([0-9.eE+-]+),"d":/.exec(head);
        if (m) idx.set(JSON.parse(m[1]) as string, { s: Number(m[2]), t: Number(m[3]), a, b });
      }
      a = b + 1;
    }
    return { buf, idx };
  } catch (e) {
    console.warn(`[loadData] manga-bundle を使わない: ${String((e as Error).message)}`);
    return null;
  }
}

export function loadAllManga(): DataBundle {
  if (cached) return cached;

  const { publishers, magazines, genres, demographics } = loadMasters();

  const publisherKeys = new Set(publishers.map((p) => p.key));
  const magazineKeys = new Set(magazines.map((m) => m.key));
  const genreKeys = new Set(genres.map((g) => g.key));

  const mangaDir = path.join(DATA_DIR, "manga");
  // CI で全 yaml 削除した状態 (= データ準備中) でも build を通すため、
  // ディレクトリ不在時は空配列で扱う。 通常運用では .gitkeep があるため
  // ディレクトリは存在する。
  const files = fs.existsSync(mangaDir)
    ? fs
        .readdirSync(mangaDir)
        .filter((f) => f.endsWith(".yml") || f.endsWith(".yaml"))
    : [];

  // ★堅牢化(2026-06-13): 1ページの不良(schema違反/未定義キー)で全体を落とさない。
  //   不良は skip + 警告(本番でも1頁が全サイトを500にしない安全網)。 schema検証自体は維持。
  //   既知の根因: ①著者名 "029" 等の数値見え文字列を PyYAML が無quote出力→JS yaml が数値解釈
  //   ②genre 'other'(master外)。 どちらも promote側で恒久修正予定。
  let _skipped = 0;
  const manga: Manga[] = [];
  const bundle = openMangaBundle();
  let _fromBundle = 0;
  for (const f of files) {
    try {
      const fp = path.join(mangaDir, f);
      // ★サイズと mtime が前処理の時と同じ頁だけ前処理の値を使う(違えば YAML を読む = 結果は従来と同一)
      let pre: unknown = undefined;
      const ent = bundle?.idx.get(f);
      if (ent && bundle) {
        const st = fs.statSync(fp);
        if (st.size === ent.s && st.mtimeMs === ent.t) {
          pre = (JSON.parse(bundle.buf.toString("utf8", ent.a, ent.b)) as { d: unknown }).d;
          _fromBundle += 1;
        }
      }
      const m: Manga = readYaml(fp, MangaSchema, pre);
      if (m.publisher !== "(unknown)" && !publisherKeys.has(m.publisher)) {
        throw new Error(`未定義の publisher: ${m.publisher}`);
      }
      for (const pk of m.publishers) {
        if (!publisherKeys.has(pk)) throw new Error(`未定義の publishers[]: ${pk}`);
      }
      if (m.magazine && !magazineKeys.has(m.magazine)) {
        throw new Error(`未定義の magazine: ${m.magazine}`);
      }
      for (const g of m.genres) {
        if (!genreKeys.has(g)) throw new Error(`未定義の genre: ${g}`);
      }
      manga.push(m);
    } catch (e) {
      _skipped += 1;
      if (_skipped <= 30) {
        console.warn(`[loadData] skip ${f}: ${String((e as Error).message).split("\n")[0]}`);
      }
    }
  }
  if (_skipped > 0) console.warn(`[loadData] ★${_skipped} ページを skip(schema/キー不良)`);
  if (bundle && _fromBundle < files.length) {
    console.warn(`[loadData] manga-bundle: ${_fromBundle}/${files.length} 頁を前処理から(残りは YAML)`);
  }

  manga.sort((a, b) => a.year_started - b.year_started || a.title.localeCompare(b.title, "ja"));

  // ★画集 = 別ストリーム (data/art-books/)。 manga と混ぜない。 軽量ローダ経由。
  const artBooks = loadArtBooks();

  cached = { manga, artBooks, publishers, magazines, genres, demographics };
  return cached;
}

// 題名索引ハブ(/titles)= _gen-titles-pages.py の出力(2026-08-31 SEO)。
// ★50音分類・頁割りは Python 側が単一ソース(sitemap と共有)。TS では再計算しない。
export type TitlesEntry = [
  slug: string, title: string, kana: string | null,
  authors: string, year: number | null, vols: number | null,
];
export type TitlesPages = {
  page_size: number;
  gyo: Array<{ key: string; label: string; pages: number; count: number }>;
  parts: Record<string, TitlesEntry[]>;
};
let _titlesPages: TitlesPages | null = null;
export function loadTitlesPages(): TitlesPages {
  if (_titlesPages) return _titlesPages;
  const p = path.join(DATA_DIR, "titles-pages.json");
  // 無い環境(データ準備中)でも build を通す空フォールバック(索引ローダと同じ流儀)
  if (!fs.existsSync(p)) {
    console.warn(`[loadData] 題名索引ハブが無い (${p}) → 空。 _gen-titles-pages.py 要実行`);
    _titlesPages = { page_size: 0, gyo: [], parts: {} };
    return _titlesPages;
  }
  _titlesPages = JSON.parse(fs.readFileSync(p, "utf8")) as TitlesPages;
  return _titlesPages;
}
