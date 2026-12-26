import Link from "next/link";
import { notFound } from "next/navigation";
import GenreView from "@/components/nx/GenreView";
import { themeShelves } from "@/lib/genrePage";
import { loadListBundle, loadGenreIntros } from "@/lib/loadData";
import { genreItems, genreMagazines, genreSubs, pop, repTitle } from "@/lib/hubs";
import { OG } from "@/lib/og";

const SITE = "https://mangal-db.com";

/** ★SEO(2026-09-04): ジャンル面32頁が全て既定title「MANGAL — 日本の漫画データベース」で
 *  Googleに同一頁に見えていた穴を塞ぐ。 title/description を頁ごとに焼く(件数・完結数・代表作)。
 *  ★「| 漫画・コミックのMANGAL」は layout の template が付けるのでここでは書かない。 */
export async function generateMetadata({ params }: { params: Promise<{ key: string }> }) {
  const { key } = await params;
  const data = loadListBundle();
  const genre = data.genres.find((g) => g.key === key);
  if (!genre) return { alternates: { canonical: `${SITE}/genre/${key}` } };
  const items = genreItems(key);
  const n = items.length.toLocaleString();
  const completed = items.filter((m) => m.status === "completed").length.toLocaleString();
  const top = items.filter((m) => pop(m) > 0).slice(0, 3).map((m) => repTitle(m.title));
  // 「4コマ漫画」「エッセイ漫画」は名前自体が「漫画」で終わる = 二重にしない
  const label = genre.name.endsWith("漫画") ? genre.name : `${genre.name}漫画`;
  const title = `${label} おすすめ一覧（人気順・${n}作品）`;
  const description =
    `${genre.name}ジャンルの漫画${n}作品を人気順に掲載（完結${completed}作）。` +
    (top.length > 0 ? `『${top.join("』『")}』など。` : "") +
    "各作品の全巻一覧・発売日・ISBN・購入リンクつき。";
  return {
    title,
    description,
    alternates: { canonical: `${SITE}/genre/${key}` },
    openGraph: { ...OG, title, description, url: `${SITE}/genre/${key}` },
  };
}

/** ジャンルの頁(2026-12-25 見直し案で作り直し) = 年代の棒 → 多い要素ごとの棚(紹介文と買うボタンつき) → 人気の順120作。
 *  ★SEO: 紹介文(genre-intros.yml)・下位面(完結済み/年代)・連載誌・ほかのジャンルへのリンクは残す。
 *  設計の経緯 = [[genre_quality_improvement]] [[anilist_link_quality]] */
export function generateStaticParams() {
  const keys = loadListBundle().genres.map((g) => ({ key: g.key }));
  return keys.length > 0 ? keys : [{ key: "_empty" }];
}

export default async function GenrePage({ params }: { params: Promise<{ key: string }> }) {
  const { key } = await params;
  const data = loadListBundle();
  const genre = data.genres.find((g) => g.key === key);
  if (!genre) notFound();
  const items = genreItems(key);
  const done = items.filter((m) => m.status === "completed").length;
  const query = `genre=${encodeURIComponent(key)}`;
  return (
    <GenreView
      gkey={key}
      name={genre!.name}
      h1={`「${genre!.name}」の漫画`}
      lead={
        <>
          {loadGenreIntros()[key]}
          <small>{items.length.toLocaleString()}作・完結 {done.toLocaleString()}作。多い要素ごとの棚に分けました。</small>
        </>
      }
      subs={genreSubs(key)}
      shelves={themeShelves(key, items, query)}
      items={items}
      query={query}
      mags={genreMagazines(key)}
      others={data.genres.filter((g) => g.key !== key)}
      crumbs={<nav className="bc" aria-label="パンくず"><Link href="/">ホーム</Link> › <Link href="/genre">ジャンル別</Link> › {genre!.name}</nav>}
    />
  );
}
