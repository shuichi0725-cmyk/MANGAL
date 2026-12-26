import Link from "next/link";
import { authorKeyFor } from "@/lib/authors";
import { hubHrefIfExists } from "@/lib/hubs";
import { notFound } from "next/navigation";
import RelatedWorks, { computeRelated } from "@/components/RelatedWorks";
import CompassLink from "@/components/CompassLink";
import MangaStage from "@/components/MangaStage";
import ShareMenu from "@/components/ShareMenu";
import ArtBookCard from "@/components/ArtBookCard";
import MangaFacts from "@/components/MangaFacts";
import { displayBlocks, tameshiyomiBlocks } from "@/lib/editionBlocks";
import { kanaSameAsTitle, yearStatusLabel } from "@/lib/format";
import { buildOnlyMangaSlugs, loadAllManga, loadTagI18n, loadWameiTags } from "@/lib/loadData";
import { OG } from "@/lib/og";
import { coverUrl } from "@/lib/schema";
import { bigCover } from "@/lib/volCovers";
import { EDITION_LABELS } from "@/lib/edition";
import { otherNamesView } from "@/lib/otherNames";
import { factLine, stageVols } from "@/lib/stageView";
import { workSameAs } from "@/lib/sameAs";
import { releaseSentence, seoAllAuthors, seoOriginals, seoTitleAuthors } from "@/lib/mangaSeo";
// ★著者QID(wikidata_qid)が頁の著者/原作者と一致しない頁の一覧(scripts/_audit-author-qid.py が生成・週次step1で焼き直す)。
//   ここに在る頁は「著者: Wikidata」リンクを出さない(別人・キャラ原案の人を著者と見せない。2026-10-22)。
import authorQidHide from "@/data/author-qid-hide.json";
const AUTHOR_QID_HIDE = new Set<string>(authorQidHide as string[]);
import { jaGenre, jaTag } from "@/lib/anilist-i18n";

// ★「しまう」ボタン(マイ本棚 docs/cloud-briefs/my-shelf.md)。 2026-10-31 本番にも出す
//   (旧 = プレビュー専用で、本番は require ごと刈り取っていた)。
import ShelveButton from "@/components/ShelveButton";
import { type Soon, jstIso } from "@/lib/shelfSoon";

/** 版の巻数 = 小数の番外編(15.5 等)を数えない(一覧索引 _build-list-index.py の _card_vol_count と同じ)。 */
function shelfVolCount(vs: import("@/lib/schema").Manga["editions"][number]["volumes"]): number {
  return vs.filter((v) => !(typeof v.number === "number" && !Number.isInteger(v.number))).length;
}

/** これから出る巻(頁を作った日より先の発売日)。 在る版だけ渡す = ほとんどの頁の HTML は変わらない。 出たかどうかは開いた日に見る(components/ShelveButton.tsx) */
function shelfSoon(vs: import("@/lib/schema").Manga["editions"][number]["volumes"]): { soon: Soon[] } | null {
  const today = jstIso();
  const soon = vs.flatMap((v): Soon[] => (typeof v.number === "number" && Number.isInteger(v.number) && (v.release_date ?? "") > today ? [[v.number, v.release_date!]] : []));
  return soon.length ? { soon } : null;
}

export function generateStaticParams() {
  // ★機能蒸留ビルド(コードのみ本番反映= _deploy-feature.py): 漫画詳細66kは生成しない。
  //   placeholder 1頁のみ(= 同期側で manga/** は除外されるので本番に出ない)。
  if (process.env.MANGAL_FEATURE_BUILD === "1") return [{ slug: "_empty" }];
  // ★差分反映の部分ビルド: データは全件・生成は対象頁だけ(lib/loadData.ts buildOnlyMangaSlugs)。
  const only = buildOnlyMangaSlugs();
  if (only) return only.length > 0 ? only.map((slug) => ({ slug })) : [{ slug: "_empty" }];
  const slugs = loadAllManga().manga.map((m) => ({ slug: m.slug }));
  // empty state (= データ準備中) でも build を通すための placeholder。
  // detail page 側で `manga not found` → 404 にフォールバックする。
  return slugs.length > 0 ? slugs : [{ slug: "_empty" }];
}

const SITE = "https://mangal-db.com";

/** ★SEO(2026-07-04): 頁別 title/description + canonical + OGP。66k頁が全て同一メタだった問題の根治 */
// ★SEO強化①②③(2026-08-06 チェンソーマンでテスト→リッチリザルト検証OK→ユーザGOで全展開):
//   ①title/descに巻数・完結・最新刊 ②JSON-LD強化+BreadcrumbList ③別題露出
const SEO_TEST = (_slug: string) => true;

/** 巻数・完結・最新刊のSEO文(①): 「全24巻で完結。最新刊24巻は2026年6月22日発売。」 */
function seoVolPhrase(m: import("@/lib/schema").Manga): { phrase: string; nVols: number; latest: { n: number | null; date: string } | null } {
  const nums = new Set<number>();
  for (const e of m.editions) for (const v of e.volumes) {
    if (v.number != null) nums.add(v.number);
  }
  const nVols = nums.size ? Math.max(...nums) : 0;
  // ★「最終巻N巻」は **巻番号が最大の巻** の日付で言う(2026-09-11 是正)。
  //   旧実装は「発売日が最も新しい巻」を latest にしていたため、後ろの巻の日付が
  //   年月精度や欠落だと途中巻が最終巻を名乗り「全14巻で完結。最終巻7巻は…」と食い違った
  //   (実測 2,749頁=6.1%。うち1,588頁は版が1つだけ=版混在ではなく日付の粗さが原因)。
  //   最大巻に完全な日付が無ければ **文ごと出さない**(嘘を言わない)。
  let latest: { n: number | null; date: string } | null = null;
  if (nVols) {
    for (const e of m.editions) for (const v of e.volumes) {
      if (v.number !== nVols) continue;
      const d = String(v.release_date ?? "");
      if (d && (!latest || d > latest.date)) latest = { n: nVols, date: d };
    }
  }
  const parts: string[] = [];
  if (nVols) parts.push(m.status === "completed" ? `全${nVols}巻で完結。` : `既刊${nVols}巻・連載中。`);
  // ★2026-09-01 SEO(発売日の意図): 完結作は「最終巻」の発売日を出す(「作品名 最終巻 いつ」のロングテール)。
  if (latest && latest.n) {
    const s = releaseSentence(m.status === "completed", latest.n, latest.date);
    if (s) parts.push(s);
  }
  return { phrase: parts.join(""), nVols, latest };
}

/** ★catch/synopsis が無い頁の description を、頁が持つ**事実**で差別化する(④)。
 *  (2026-09-11 ユーザ相談「メタディスクリプションが同じのが多過ぎ?」→ 実測で判明)
 *
 *  旧実装の穴: desc = `${巻数フレーズ}${catch || synopsis || ""}` で、題名入りの定型文は
 *  **nVols===0 の時しか使われなかった**。巻はあるが catch が無い頁(全体の42.5%)は
 *  巻数フレーズだけが残り、しかも発売日が年月精度(旧作)だと日付の文も付かないため
 *  「全1巻で完結。」だけになる。実測 = 8,845頁がこの1文字列を共有、重複頁は全体の31.8%。
 *  → 事実(著者/ジャンル/掲載誌/出版社/刊行年)を足して固有率 72.1% → 100.0%(実測)。
 *  ★catch/synopsis が在る頁の挙動は一切変えない(57.5%は現状維持)。 */
function seoFactSentence(
  m: import("@/lib/schema").Manga,
  authors: string,
  originals: string[],
  genreNames: string[],
  publisherName: string | null,
  magazineName: string | null,
): string {
  const g = genreNames.slice(0, 2).join("・");
  // ★題名を必ず含める: 同じ著者×ジャンル×出版社×年の作品が固まるため(実測=赤塚不二夫で24頁)。
  const by = `${originals.length ? `${originals.join("・")}原作` : ""}${originals.length && authors ? "、" : ""}${authors}`;
  const head = `『${m.title}』は${by ? `${by}による` : ""}${g ? `${g}漫画` : "漫画"}。`;
  const tail: string[] = [];
  // ★publisher/magazine は**キー**(shogakukan / big-comic)。必ず masters の表示名に直す
  //   (2026-09-11: 直前の実装がキーを素で出していた)。
  if (magazineName) tail.push(`${magazineName}連載`);
  if (publisherName) tail.push(`${publisherName}刊`);
  const yr = m.year_started
    ? `${m.year_started}年〜${m.year_ended && m.year_ended !== m.year_started ? `${m.year_ended}年` : ""}`
    : "";
  if (yr) tail.push(yr);
  // ★頁が何を載せているかの一文は generateMetadata が全体の長さを見て足す(seoPageTail)
  return `${head}${tail.length ? `${tail.join("、")}。` : ""}`;
}

/** ★description が短い頁の締めの一文(2026-10-26 Bing「メタディスクリプションが短すぎる」1.2K頁)。
 *  旧実装は事実文が62字以下の時だけ「全巻の発売日・ISBN・書影を掲載。」を足していたため、
 *  巻数フレーズ込みで60字前後の頁が残った(つるぎのまい! 59字・髭とハイヒール 67字・手塚治虫エッセイ集 47字)。
 *  全体が SEO_DESC_MIN 未満なら、catch の有無にかかわらず頁の中身を述べる一文を足す。
 *  ★Bing の目安 150〜160字は英語向け。日本語SERPは約100〜120字で切れるので上限120字のまま。 */
const SEO_DESC_MIN = 90;
function seoPageTail(nVols: number): string {
  return `${nVols > 1 ? "全巻の" : ""}発売日・ISBN・書影と、書店の購入リンクを掲載。`;
}

/** 短い頁に足す事実(頁に載っている物だけ): 1巻の発売年月(2巻以上の時)/ 通常版以外の版。 */
function seoExtraFacts(m: import("@/lib/schema").Manga, nVols: number): string {
  const out: string[] = [];
  if (nVols > 1) {
    let first = "";
    for (const e of m.editions) for (const v of e.volumes) {
      const d = String(v.release_date ?? "");
      if (v.number === 1 && d.length >= 7 && (!first || d < first)) first = d;
    }
    if (first) out.push(`1巻は${Number(first.slice(0, 4))}年${Number(first.slice(5, 7))}月発売。`);
  }
  const eds = [...new Set(m.editions.map((e) => e.type).filter((t) => ["kanzenban", "shinsoban", "aizoban", "deluxe", "wideban", "bunkobon"].includes(t)))];
  if (eds.length) out.push(`${eds.map((t) => EDITION_LABELS[t]).join("・")}も掲載。`);
  return out.join("");
}

/** ★④ description の余白を書誌で埋める(2026-09-14)。上限120字に対し実測で
 *  45%が80字未満・11%が60字未満だった(catch が短い頁)。catch を持つ頁にだけ、
 *  余白が大きい時に限って「掲載誌・出版社・刊行年」を足す。
 *  catch が無い頁は seoFactSentence が既に同じ事実を含むので**足さない**(重複回避)。 */
function seoBiblioTail(
  publisherName: string | null,
  magazineName: string | null,
  yearStarted?: number | null,
  yearEnded?: number | null,
): string {
  const t: string[] = [];
  if (magazineName) t.push(`${magazineName}連載`);
  if (publisherName) t.push(`${publisherName}刊`);
  if (yearStarted) t.push(`${yearStarted}年〜${yearEnded && yearEnded !== yearStarted ? `${yearEnded}年` : ""}`);
  return t.length ? `${t.join("、")}。` : "";
}

export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const data = loadAllManga();
  const m = data.manga.find((x) => x.slug === slug);
  if (!m) return {};
  const authorList = (m.authors ?? []).map((a) => a.name).filter(Boolean);
  const authors = authorList.join("・");
  // ★title の著者は2名まで(2026-09-14)。アンソロジーで20名以上並び、実測で最長272文字の
  //   title が出ていた。日本語SERPの表示は概ね30〜35文字なので、長い著者列は「表示されない
  //   のに、稼ぎ頭の語(全N巻/発売日)を表示外へ押し出す」だけの純損失。
  //   ★原作者も出す(2026-12-22。 旧 = 作画だけで、原作者のいる12,015頁で原作者名が無かった)。
  const authorsShort = seoTitleAuthors(m);
  const originals = seoOriginals(m).slice(0, 2);
  let title = `${m.title} 全巻一覧・発売日${authorsShort ? ` | ${authorsShort}` : ""}`;
  let desc = (m.catch || m.synopsis ||
    `${m.title}(${authors})の漫画全巻一覧・発売日・ISBN・出版社情報。楽天ブックス等の購入リンクつき。`)
    .slice(0, 120);
  if (SEO_TEST(m.slug)) {
    // ★①: 「何巻まで/完結/最新刊いつ」クエリ対応(2026-08-06 テスト=チェンソーマン)
    const sv = seoVolPhrase(m);
    // ★語順(2026-09-14): 旧 `題名 | 著者 - 全N巻の…` は、著者名の長さぶんだけ「全N巻」「発売日」が
    //   表示外に落ちていた(実測 中央値48文字=全頁が35文字超)。検索者のクリックを決める語を
    //   題名の直後へ出す。★サフィックスは 2026-09-18 に D案へ改訂(下の return を参照)。
    if (sv.nVols) title = `${m.title} 全${sv.nVols}巻の発売日・全巻一覧${authorsShort ? ` | ${authorsShort}` : ""}`;
    // ★④(2026-09-11): catch/synopsis が無ければ「巻数フレーズだけ」で終わらせず事実文で埋める
    const genreNames = (m.genres ?? []).map((k) => data.genres.find((x) => x.key === k)?.name ?? k);
    const pubName = data.publishers.find((p) => p.key === m.publisher)?.name ?? null;
    const magName = data.magazines.find((x) => x.key === m.magazine)?.name ?? null;
    const hasText = Boolean(m.catch || m.synopsis);
    const body = m.catch || m.synopsis || seoFactSentence(m, authors, originals, genreNames, pubName, magName);
    // ★原作者(2026-12-22): キャッチ・あらすじで始まる頁にも名前を出す(事実文の頁は文の中に入っている)
    const origPhrase = hasText && originals.length ? `原作は${originals.join("・")}。` : "";
    let d = `${sv.phrase}${origPhrase}${body}`;
    // ★④: catch を持つ頁で余白が大きい時だけ書誌を足す(catch 無しは事実文に既に入っている)
    if (hasText && d.length < 84) d = `${d}${seoBiblioTail(pubName, magName, m.year_started, m.year_ended)}`;
    if (d.length < SEO_DESC_MIN) d = `${d}${seoExtraFacts(m, sv.nVols)}`;
    if (d.length < SEO_DESC_MIN) d = `${d}${seoPageTail(sv.nVols)}`;
    desc = d.slice(0, 120) || desc;
  }
  const cover = coverUrl(m);
  // ★2026-09-18 サフィックス D案(ユーザ裁定。2026-08-31 のA案を作品頁についてのみ改訂):
  //   作品頁だけ「| 漫画・コミックのMANGAL」(12.5全角)→「| MANGAL」(4.5全角)に短縮する。
  //   実測(n=1,000): 作品頁 title の中央値 38.5全角で、日本語SERPの表示上限(約30全角)に
  //   収まるのは **0.1%**。つまり検索結果には「| 漫画・コミッ…」という尻切れだけが出ていて、
  //   キーワードもブランド名も**両方表示されていなかった**。短縮すると収まるのが 48.8% になる。
  //   ★著者頁(20,203)は現状でも 97% が枠に収まっている(中央値27.0)ので**対象外**=サフィックス維持。
  //   ハブ/コーナー頁も同様に維持(title が短く、汎用語クエリを狙う面なので語が活きる)。
  //   ★absolute を使う理由: layout の template を迂回するため。app/manga に layout を足すと
  //   69,352ルートのRSCツリーに segment が増えるので使わない。
  //   ★og:title は従来どおりサフィックス無し(ブランドは og:site_name が出す)。
  return {
    title: { absolute: `${title} | MANGAL` },
    description: desc,
    alternates: { canonical: `${SITE}/manga/${m.slug}` },
    openGraph: {
      title,
      description: desc,
      url: `${SITE}/manga/${m.slug}`,
      siteName: "MANGAL",
      type: "book",
      // ★書影が無い頁(実測10,837件=15.7%)も既定OG画像で覆う(2026-09-14 SEO穴③)。
      //   ルートの openGraph.images を継承させるより、頁側で明示した方が上書き規則に依存しない。
      images: cover
        ? [{ url: bigCover(cover) ?? cover }] // ★共有カード用に 600px 版(元の 200px 版は実寸128×200で粗い・2026-12-22)
        : OG.images,
    },
    // ★共有カード = 書影が在る頁は小さい正方形(横長だと縦長の書影の上下が大きく切れる・2026-12-22 ユーザ裁定B)。
    //   書影が無い頁は既定画像が横長(1200×630)なので大きいカードのまま。
    twitter: { card: cover ? "summary" : "summary_large_image" },
  };
}

export default async function MangaDetailPage({
  params,
}: {
  params: Promise<{ slug: string }>;
}) {
  const { slug } = await params;
  const data = loadAllManga();
  const manga = data.manga.find((m) => m.slug === slug);
  if (!manga) notFound();

  // 表紙は volume.cover_url のみ。openBD/NDL fallback は使わない方針。
  // 1巻に無ければ表紙のある巻にフォールバック。
  const cover = coverUrl(manga);

  const publisher = data.publishers.find((p) => p.key === manga.publisher);
  const magazine = data.magazines.find((m) => m.key === manga.magazine);
  const tagI18n = loadTagI18n();
  const wamei = loadWameiTags();
  const demographic = data.demographics.find((d) => d.key === manga.demographic);

  // ★この作家の画集 = 作者名(作画家)一致のみ。 特定漫画への作品名一致紐付けはしない
  //   (特定漫画に紐付かない一般イラスト集も多く誤紐付けになるため)。 原作者には紐付けない。
  const authorNames = new Set(manga.authors.map((a) => a.name));
  const artistArtBooks = data.artBooks.filter((ab) => authorNames.has(ab.artist));

  // 関連作品 = シリーズ(題名前方一致) + 同作者。 説明と版リストの間(2026-06-12 ユーザ指定位置)
  const related = computeRelated(manga, data.manga);

  // ★基本情報欄(components/MangaFacts.tsx = 見本その2「D3 コマ割り」・2026-10-07 ユーザ裁定)の材料。
  //   各値を押すと、その値の頁(著者頁・年/出版社/雑誌のハブ・ジャンル面)か絞り込み検索へ飛ぶ。
  //   ★リンク先は旧 <dl>(灰色の枠)のときと同じ。 見た目だけ変えた(SEO の内部リンクは不変)。
  // ★ジャンル(= masterジャンル + Wiki/AniList/AI 由来。 filter link 付き)と
  //   要素(= AniListタグの和訳。 filter 無しの素チップ)を分離。
  //   ・ジャンル欄 = master genres ∪ genres_anilist(jaGenre)
  //   ・要素欄    = tags の和訳。 除外= ①Demographic(分野欄に既出) ②スポーツ競技
  //                (野球/サッカー以外は不採用) ③ジャンル名と完全一致(畳む) ④ノイズtag
  const genreNames = new Set<string>();
  const genreItems: Array<{ name: string; key?: string }> = [];
  for (const g of manga.genres) {
    const name = data.genres.find((x) => x.key === g)?.name ?? g;
    if (genreNames.has(name)) continue;
    genreNames.add(name);
    genreItems.push({ name, key: g });
  }
  for (const g of manga.genres_anilist ?? []) {
    const ja = jaGenre(g);
    if (genreNames.has(ja)) continue;
    const masterKey = data.genres.find((x) => x.name === ja)?.key;
    genreNames.add(ja);
    genreItems.push({ name: ja, key: masterKey });
  }
  const NOISE_TAGS = new Set([
    "Heterosexual",
    "Male Protagonist",
    "Female Protagonist",
    "Primarily Adult Cast",
    "Primarily Child Cast",
    "Primarily Teen Cast",
  ]);
  const elemNames = new Set<string>();
  const elemItems: string[] = [];
  for (const t of manga.tags ?? []) {
    if (t.category === "Demographic") continue; // 分野欄に既出
    if (t.category.startsWith("Theme-Game-Sport")) continue; // スポーツ競技は不採用
    if (NOISE_TAGS.has(t.name)) continue;
    // 和訳がある tag のみ採用(英語のまま出さない)。 tag-i18n.yml 優先、 旧辞書 fallback。
    const fromYml = tagI18n[t.name]?.ja;
    const fromDict = jaTag(t.name);
    let ja = fromYml ?? (fromDict !== t.name ? fromDict : undefined);
    if (!ja) {
      // 和名タグ(楽天あらすじAI付与)= wamei-tags.yml のゲートで通す(2026-08-11)
      if (wamei.exclude.has(t.name)) continue;
      if (wamei.alias[t.name]) ja = wamei.alias[t.name];
      else if (wamei.allow.has(t.name)) ja = t.name;
      else continue;
    }
    if (genreNames.has(ja)) continue; // ジャンル名と完全一致 → 畳む
    if (elemNames.has(ja)) continue;
    elemNames.add(ja);
    elemItems.push(ja);
  }
  const genreKeys = [...new Set(genreItems.map((it) => it.key).filter((k): k is string => !!k))];
  // ★著者静的ページへ(2026-08-10 SEO⑤)。romaji無し著者のみ従来のクエリ絞込へ
  const personLink = (name: string, param: "author" | "originalAuthor") => {
    const ak = authorKeyFor(name);
    return { name, href: ak ? `/author/${ak}` : `/browse?${param}=${encodeURIComponent(name)}` };
  };

  // ★構造化データ(JSON-LD): ComicSeries — 検索リッチ化(2026-07-04 SEO)
  const seoTest = SEO_TEST(manga.slug);
  // ★他言語名(2026-10-19): other_names 欄が在る頁は新表示(言語名つき・AI訳題なし)。 無い頁=旧表示のまま
  const otherNames = otherNamesView(manga);
  const altNames = otherNames
    ? otherNames.all
    : ([manga.alternative_titles?.en, ...(manga.synonyms ?? [])].filter(Boolean) as string[]);
  const svMain = seoTest ? seoVolPhrase(manga) : null;
  const jsonLd = {
    "@context": "https://schema.org",
    "@type": "ComicSeries",
    name: manga.title,
    url: `https://mangal-db.com/manga/${manga.slug}`,
    ...(cover ? { image: bigCover(cover) ?? cover } : {}),
    author: seoAllAuthors(manga).map((name) => ({ "@type": "Person", name })),
    ...(workSameAs(manga).length ? { sameAs: workSameAs(manga) } : {}),
    ...(publisher ? { publisher: { "@type": "Organization", name: publisher.name } } : {}),
    ...(manga.year_started ? { startDate: String(manga.year_started) } : {}),
    ...(manga.synopsis ? { description: String(manga.synopsis).slice(0, 200) } : {}),
    // ★②強化(テストゲート内): 巻数/終了年/ジャンル/別題/巻Book(先頭3+最新)
    ...(seoTest && svMain
      ? {
          ...(svMain.nVols ? { numberOfItems: svMain.nVols } : {}),
          ...(manga.status === "completed" && manga.year_ended ? { endDate: String(manga.year_ended) } : {}),
          ...(manga.genres?.length ? { genre: manga.genres.map((k) => data.genres.find((g) => g.key === k)?.name ?? k) } : {}),
          ...((otherNames ? altNames.length : manga.alternative_titles?.en) ? { alternateName: altNames } : {}),
          workExample: (() => {
            const std = manga.editions.find((e) => e.type === "standard") ?? manga.editions[0];
            const vs = (std?.volumes ?? []).filter((v) => v.number != null && v.isbn13);
            const pick = [...vs.slice(0, 3), ...(vs.length > 3 ? [vs[vs.length - 1]] : [])];
            return pick.map((v) => ({
              "@type": "Book",
              name: `${manga.title} ${v.number}`,
              isbn: String(v.isbn13),
              position: v.number,
              ...(v.release_date ? { datePublished: String(v.release_date) } : {}),
              ...(publisher ? { publisher: { "@type": "Organization", name: publisher.name } } : {}),
              bookFormat: "https://schema.org/Paperback",
            }));
          })(),
        }
      : {}),
  };
  const breadcrumbLd = seoTest
    ? {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        itemListElement: [
          { "@type": "ListItem", position: 1, name: "ホーム", item: "https://mangal-db.com/" },
          ...(manga.genres?.[0]
            ? [{ "@type": "ListItem", position: 2, name: data.genres.find((g) => g.key === manga.genres![0])?.name ?? manga.genres[0], item: `https://mangal-db.com/genre/${manga.genres[0]}` }]
            : []),
          { "@type": "ListItem", position: manga.genres?.[0] ? 3 : 2, name: manga.title, item: `https://mangal-db.com/manga/${manga.slug}` },
        ],
      }
    : null;

  // ★頁の形 = 2026-12-25 見直し案の採用(部品 = components/MangaStage.tsx)。 ここでは材料をそろえて渡すだけ。
  const blocks = displayBlocks(manga.editions);
  const trials = tameshiyomiBlocks(manga.slug, blocks);
  const stageEditions = blocks
    .map((e) => ({ label: e.label, pub: [e.publisher, e.imprint].filter(Boolean).join(" / "), trial: trials.blBlocks.has(e), vols: stageVols(e.volumes) }))
    .filter((e) => e.vols.length > 0);
  const magazineLink = magazine
    ? { name: magazine.name, href: hubHrefIfExists("magazine", magazine.key) ?? `/browse?magazine=${encodeURIComponent(magazine.key)}` }
    : null;
  const people = [
    ...manga.original_authors.filter((a) => !authorNames.has(a.name)).map((a) => personLink(a.name, "originalAuthor")),
    ...manga.authors.map((a) => personLink(a.name, "author")),
  ];
  // ★ヨミが題名をカナにしただけの時は出さない(2026-11-04)
  const kana =
    !kanaSameAsTitle(manga.title, manga.title_kana) ||
    (!!manga.subtitle_kana && !kanaSameAsTitle(manga.subtitle, manga.subtitle_kana))
      ? `${manga.title_kana}${manga.subtitle_kana ? ` : ${manga.subtitle_kana}` : ""}`
      : "";
  // ★英題は出所のある物だけ(AIが埋めた英題は出さない = 2026-10-19 ユーザ裁定A1)
  const enTitle = otherNames
    ? otherNames.primary.find((x) => x.lang === "en")?.names[0]?.name
    : manga.alternative_titles?.en;
  const showEn = enTitle && enTitle.toLowerCase() !== manga.title.toLowerCase() ? enTitle : "";
  const titleLen = [...manga.title].length;

  // ★MangaStage(client)へ渡す要素には key を付ける(無いと開発時に毎回 key の警告が出る)
  const head = (
    <div key="h" className="ms-ti">
      <div className="ms-tl">
        <ShelveButton
          slug={manga.slug}
          editions={blocks.map((e) => ({ label: e.label, total: shelfVolCount(e.volumes), ...shelfSoon(e.volumes) }))}
          maxTotal={Math.max(0, ...manga.editions.map((e) => shelfVolCount(e.volumes)))}
        />
        <ShareMenu title={manga.title} url={`${SITE}/manga/${manga.slug}`} />
      </div>
      <h1 className={titleLen > 22 ? "l" : titleLen > 12 ? "m" : undefined}>{manga.title}</h1>
      {/* 副題 (= MADB の ` : ` 右側)。 無い頁は行ごと出さない */}
      {manga.subtitle && <p className="ms-su">{manga.subtitle}</p>}
      {(kana || showEn) && (
        <p className="ms-yo">
          {kana && <span>{kana}</span>}
          {showEn && <span lang="en">{showEn}</span>}
        </p>
      )}
      <p className="ms-wh">
        {people.slice(0, 3).map((x) => (
          <Link key={x.href} href={x.href}>{x.name}</Link>
        ))}
        {people.length > 3 && <span>ほか{people.length - 3}名</span>}
        <span>{magazine?.name ?? publisher?.name}</span>
      </p>
    </div>
  );

  const info = (
    <div key="i">
      <MangaFacts
        year={{
          name: yearStatusLabel(manga),
          // ★SEO(2026-09-04): 年別/出版社別/連載誌別ハブ(/year /publisher /magazine)が在る時はそこへ。
          //   無い時(閾値未満)は従来の /browse? フィルタへフォールバック。
          href:
            hubHrefIfExists("year", manga.year_started) ??
            `/browse?yearMin=${manga.year_started}&yearMax=${manga.year_started}`,
        }}
        authors={manga.authors.map((a) => personLink(a.name, "author"))}
        originals={manga.original_authors.map((a) => personLink(a.name, "originalAuthor"))}
        credits={Object.entries(
          manga.credits.reduce<Record<string, string[]>>((acc, c) => {
            (acc[c.role] = acc[c.role] || []).push(c.name);
            return acc;
          }, {}),
        ).map(([role, names]) => ({ role, names }))}
        publisher={{
          name: publisher?.name ?? manga.publisher,
          href: hubHrefIfExists("publisher", manga.publisher) ?? `/browse?publisher=${encodeURIComponent(manga.publisher)}`,
        }}
        magazine={magazineLink}
        demographic={
          manga.demographic
            ? {
                name: demographic?.name ?? manga.demographic,
                href: `/browse?demographic=${encodeURIComponent(manga.demographic)}`,
              }
            : null
        }
      />
      {/* ★他言語名(2026-10-19 ユーザ裁定A1): 言語名つき。 英語・中国語・韓国語は常に、残りは畳む。
          出所 = AniList公式英題・Wikidata言語別ラベル・AniList別名(文字種判定)。 AIが埋めた英題は出さない。 */}
      {otherNames ? (
        <div>
          {otherNames.primary.length > 0 && (
            <div className="ms-on">
              <h3>ほかの言語の題名</h3>
              <OtherNameGrid rows={otherNames.primary} />
              {otherNames.rest.length > 0 && (
                <details>
                  <summary>{otherNames.restSummary}</summary>
                  <OtherNameGrid rows={otherNames.rest} />
                </details>
              )}
            </div>
          )}
          {otherNames.jaAliases.length > 0 && (
            <div className="ms-on">
              <h3>別名</h3>
              <p>{otherNames.jaAliases.join(" / ")}</p>
            </div>
          )}
        </div>
      ) : (
        // other_names 欄の無い頁(約250頁)= 持っている別題を並べるだけ
        altNames.length > 0 && (
          <div className="ms-on">
            <h3>別題</h3>
            <p>{[...new Set([...altNames, ...Object.values(manga.alternative_titles ?? {}).filter(Boolean)])].join(" / ")}</p>
          </div>
        )
      )}
      {manga.awards && manga.awards.length > 0 && (
        <div className="ms-on">
          <h3>受賞歴</h3>
          <p>{manga.awards.join(" / ")}</p>
        </div>
      )}
      {/* 外部リンク = 存在するものだけ作品/著者を明示して集約。
          ・作品 AniList = anilist_id(連携済み作品のみ)
          ・作品 Wikidata = work_wikidata_qid(AniList漫画ID経由で一意取得)
          ・著者 Wikidata = wikidata_qid(= series.qid は著者QIDなので「著者」と明示) */}
      {(manga.anilist_id || manga.work_wikidata_qid || (manga.wikidata_qid && !AUTHOR_QID_HIDE.has(manga.slug))) && (
        <div className="ms-on">
          <h3>外部リンク</h3>
          <p className="ms-ex">
            {manga.anilist_id && (
              <a href={`https://anilist.co/manga/${manga.anilist_id}`} target="_blank" rel="noopener nofollow">
                作品: AniList #{manga.anilist_id}
              </a>
            )}
            {manga.work_wikidata_qid && (
              <a href={`https://www.wikidata.org/wiki/${manga.work_wikidata_qid}`} target="_blank" rel="noopener nofollow">
                作品: Wikidata {manga.work_wikidata_qid}
              </a>
            )}
            {manga.wikidata_qid && !AUTHOR_QID_HIDE.has(manga.slug) && (
              <a href={`https://www.wikidata.org/wiki/${manga.wikidata_qid}`} target="_blank" rel="noopener nofollow">
                著者: Wikidata {manga.wikidata_qid}
              </a>
            )}
          </p>
        </div>
      )}
    </div>
  );

  return (
    <>
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }} />
      {breadcrumbLd && (
        <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(breadcrumbLd) }} />
      )}
      {/* 電子カラー版帯 = 表示停止のまま(2026-08-02 ユーザ裁定「勝手につけられた」。 部品 = components/ColorEditionNote.tsx・再開はユーザGOで)。 */}
      <MangaStage
        slug={manga.slug}
        title={manga.title}
        author={manga.authors[0]?.name ?? null}
        status={manga.status}
        yearStarted={manga.year_started}
        yearEnded={manga.year_ended}
        anime={!!manga.anime_adapted}
        animeYear={manga.anime_first_year}
        editions={stageEditions}
        trial={trials.bl}
        head={head}
        lead={
          manga.catch ||
          factLine({
            originals: manga.original_authors.filter((a) => !authorNames.has(a.name)).map((a) => a.name),
            authors: manga.authors.map((a) => a.name),
            genres: genreItems.map((g) => g.name),
            publisher: publisher?.name,
            year: manga.year_started,
          })
        }
        synopsis={manga.synopsis}
        // ★SEO(2026-09-04): /browse?genre= はクライアント描画の行き止まり。 実在する
        //   ジャンル面 /genre/[key] へ向け、 66k頁→32ハブの内部リンクにする(元は可視0本)。
        tags={[
          ...genreItems.map((g) => ({ name: g.name, href: g.key ? `/genre/${encodeURIComponent(g.key)}` : null })),
          ...elemItems.map((name) => ({ name, href: `/browse?theme=${encodeURIComponent(name)}` })),
        ]}
        related={
          <div key="r">
            {related.length > 0 && <RelatedWorks items={related} magazine={magazine?.name} />}
            <CompassLink slug={manga.slug} title="羅針盤で、この漫画のまわりを見る" note="作者・雑誌・年・ジャンルのつながりから探す" />
          </div>
        }
        // ★同じジャンル条件で検索(2026-09-23 ユーザ要望): 作品のジャンルを全部押した状態(既定AND)で /browse を開く。
        //   札自体は SEO の内部リンクとして /genre/<key> のまま。 /browse?… は robots で Disallow 済。
        search={genreKeys.length > 0 ? `/browse?genre=${genreKeys.map(encodeURIComponent).join(",")}` : null}
        info={info}
      >
        {/* この作家の画集 (= 作画家一致のみ。 作品単位でなく作家単位で出す) */}
        {artistArtBooks.length > 0 && (
          <section key="ab" className="ms-se">
            <h2>この作家の画集</h2>
            <ul className="ms-ab">
              {artistArtBooks.map((ab) => (
                <li key={ab.slug}>
                  <ArtBookCard artBook={ab} />
                </li>
              ))}
            </ul>
          </section>
        )}
        <p key="e" className="ms-end">
          <Link href="/">ホームへ戻る</Link>
        </p>
      </MangaStage>
    </>
  );
}

/** 他言語名の表(言語名の列 + 名前の列)。 中国語は字体の札(簡/繁)を名前の後ろに小さく添える */
function OtherNameGrid({ rows }: { rows: import("@/lib/otherNames").OtherNameRow[] }) {
  return (
    <dl>
      {rows.map((r) => (
        <div key={r.lang}>
          <dt>{r.label}</dt>
          <dd>
            {r.names.map((n, i) => (
              <span key={i}>
                {i > 0 && " / "}
                {n.name}
                {n.tag && <small>{n.tag}</small>}
              </span>
            ))}
          </dd>
        </div>
      ))}
    </dl>
  );
}
