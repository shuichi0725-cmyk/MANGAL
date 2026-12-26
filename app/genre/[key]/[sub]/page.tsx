import Link from "next/link";
import { notFound } from "next/navigation";
import GenreView from "@/components/nx/GenreView";
import { lengthShelves, themeShelves } from "@/lib/genrePage";
import { loadListBundle } from "@/lib/loadData";
import { genreSubItems, genreSubStaticParams, genreSubs, hasGenreSub, pop, repTitle, subLabel } from "@/lib/hubs";
import { OG } from "@/lib/og";

/** ジャンル下位面(2026-09-04 SEO): /genre/<key>/completed(完結済み) と /genre/<key>/<yyyy>s(年代)。
 *  「完結済み ファンタジー漫画」「1990年代 少女漫画」型の長尾の着地面。 閾値(GENRE_SUB_MIN)以上の組だけ生成。
 *  一覧は人気順の上位120(書影グリッド)。 全作品への静的リンクは年別ハブ(/year)が担う。 */

const SITE = "https://mangal-db.com";

export const dynamicParams = false;

export function generateStaticParams() {
  return genreSubStaticParams();
}

type P = { params: Promise<{ key: string; sub: string }> };

function resolve(key: string, sub: string) {
  const data = loadListBundle();
  const genre = data.genres.find((g) => g.key === key);
  const label = subLabel(sub);
  if (!genre || !label || !hasGenreSub(key, sub)) return null;
  const items = genreSubItems(key, sub) ?? [];
  return { data, genre, label, items };
}

function headingOf(label: string, genreName: string): string {
  const base = genreName.endsWith("漫画") ? genreName : `${genreName}漫画`;
  return `${label}の${base}`;
}

export async function generateMetadata({ params }: P) {
  const { key, sub } = await params;
  const r = resolve(key, sub);
  if (!r) return {};
  const n = r.items.length.toLocaleString();
  const top = r.items.filter((m) => pop(m) > 0).slice(0, 3).map((m) => repTitle(m.title));
  const title = `${headingOf(r.label, r.genre.name)} おすすめ一覧（人気順・${n}作品）`;
  const what = sub === "completed" ? "完結済みの" : `${r.label}に始まった`;
  const description =
    `${what}${r.genre.name}ジャンルの漫画${n}作品を人気順に掲載。` +
    (top.length > 0 ? `『${top.join("』『")}』など。` : "") +
    "各作品の全巻一覧・発売日・ISBN・購入リンクつき。";
  const url = `${SITE}/genre/${key}/${sub}`;
  return {
    title,
    description,
    alternates: { canonical: url },
    openGraph: { ...OG, title, description, url },
  };
}

export default async function GenreSubPage({ params }: P) {
  const { key, sub } = await params;
  const r = resolve(key, sub);
  if (!r) notFound();
  const { data, genre, label, items } = r!;
  // 同じ条件(完結済み/同年代)を持つ他ジャンル = 下位面同士の横リンク網
  const others = data.genres.filter((g) => g.key !== key && hasGenreSub(g.key, sub));
  const breadcrumbLd = {
    "@context": "https://schema.org",
    "@type": "BreadcrumbList",
    itemListElement: [
      { "@type": "ListItem", position: 1, name: "ホーム", item: `${SITE}/` },
      { "@type": "ListItem", position: 2, name: genre.name, item: `${SITE}/genre/${key}` },
      { "@type": "ListItem", position: 3, name: label, item: `${SITE}/genre/${key}/${sub}` },
    ],
  };
  const done = sub === "completed";
  const base = `genre=${encodeURIComponent(key)}`;
  const query = done ? `${base}&status=completed` : `${base}&launch=${sub}`;
  return (
    <>
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(breadcrumbLd) }} />
      <GenreView
        gkey={key}
        name={genre.name}
        h1={headingOf(label, genre.name)}
        lead={done ? `終わりまで読める${items.length.toLocaleString()}作を、長さごとの棚に分けました。` : `${label}に始まった${items.length.toLocaleString()}作。多い要素ごとの棚に分けました。`}
        subs={genreSubs(key)}
        sub={sub}
        shelves={done ? lengthShelves(key, items, query) : themeShelves(key, items, query)}
        items={items}
        query={query}
        mags={[]}
        others={others}
        crumbs={<nav className="bc" aria-label="パンくず"><Link href="/">ホーム</Link> › <Link href="/genre">ジャンル別</Link> › <Link href={`/genre/${key}`}>{genre.name}</Link> › {label}</nav>}
      />
    </>
  );
}
