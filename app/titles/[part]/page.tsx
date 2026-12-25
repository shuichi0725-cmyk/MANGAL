import Link from "next/link";
import { notFound } from "next/navigation";
import KanaView from "@/components/nx/KanaView";
import { kanaPart } from "@/lib/kanaIndex";
import { titlesIndex } from "@/lib/titlesIndex";

/** 題名索引の1頁(2026-08-31 SEO → 2026-12-25 見直し案)。part = "<行key>-<頁番号>"(例 ka-3)。
 *  行の分け方と頁の数は data/titles-pages.json(_gen-titles-pages.py)が単一ソース=sitemapと不整合しない。 */

const SITE = "https://mangal-db.com";

export const dynamicParams = false;

export function generateStaticParams() {
  const keys = Object.keys(titlesIndex().parts).map((part) => ({ part }));
  // ★空ガード(/author/[key] と同型): output: export は params 0件でビルドが落ちるため
  //   placeholder を返す(頁側は parts 不在→404 フォールバック)。
  return keys.length > 0 ? keys : [{ part: "_empty" }];
}

export async function generateMetadata({ params }: { params: Promise<{ part: string }> }) {
  const { part } = await params;
  const x = kanaPart(titlesIndex(), part);
  if (!x) return {};
  return {
    title: `題名索引 ${x.gyo.label}(${x.page}/${x.gyo.pages}ページ)`,
    description: `題名が${x.gyo.label}で始まる漫画作品の一覧、その${x.page}。${x.rows.slice(0, 3).map((w) => `『${w.t}』`).join("")}など${x.rows.length}作品を50音順で掲載。`,
    alternates: { canonical: `${SITE}/titles/${part}` },
  };
}

export default async function TitlesPartPage({ params }: { params: Promise<{ part: string }> }) {
  const { part } = await params;
  const x = kanaPart(titlesIndex(), part);
  if (!x) notFound();
  const { rows, gyo, page, ...rest } = x!;
  return (
    <KanaView
      kind="titles"
      at={gyo.key}
      page={page}
      pages={gyo.pages}
      {...rest}
      titles={rows}
      foot={<nav key="f" className="bc" aria-label="パンくず"><Link href="/">ホーム</Link> › <Link href="/titles">題名索引</Link> › {gyo.label} {page}</nav>}
    >
      <h1 key="h">題名索引 <small>{gyo.label}</small></h1>
    </KanaView>
  );
}
