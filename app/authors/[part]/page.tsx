import Link from "next/link";
import { notFound } from "next/navigation";
import KanaView from "@/components/nx/KanaView";
import { authorsPages } from "@/lib/authors";
import { kanaPart } from "@/lib/kanaIndex";

/** 著者一覧の1頁(2026-09-23 → 2026-12-25 見直し案)。part = "<行key>-<頁番号>"(例 ka-3)。
 *  頁割りは lib/kanaIndex.ts が単一ソース(/authors の表と共有。sitemap は out/authors の実在HTMLから拾う)。 */

const SITE = "https://mangal-db.com";

export const dynamicParams = false;

export function generateStaticParams() {
  const keys = Object.keys(authorsPages().parts).map((part) => ({ part }));
  // ★空ガード(/titles/[part] と同型): output: export は params 0件でビルドが落ちるため placeholder を返す
  return keys.length > 0 ? keys : [{ part: "_empty" }];
}

export async function generateMetadata({ params }: { params: Promise<{ part: string }> }) {
  const { part } = await params;
  const x = kanaPart(authorsPages(), part);
  if (!x) return {};
  return {
    title: `著者一覧 ${x.gyo.label}(${x.page}/${x.gyo.pages}ページ)`,
    description:
      `名前が${x.gyo.label}で始まる漫画家・原作者の一覧、その${x.page}。` +
      `${x.rows.slice(0, 3).map((a) => a.n).join("・")}など${x.rows.length}名を50音順で掲載。各著者の全作品(全巻一覧・発売日)へ。`,
    alternates: { canonical: `${SITE}/authors/${part}` },
  };
}

export default async function AuthorsPartPage({ params }: { params: Promise<{ part: string }> }) {
  const { part } = await params;
  const x = kanaPart(authorsPages(), part);
  if (!x) notFound();
  const { rows, gyo, page, ...rest } = x!;
  return (
    <KanaView
      kind="authors"
      at={gyo.key}
      page={page}
      pages={gyo.pages}
      {...rest}
      authors={rows}
      foot={<nav key="f" className="bc" aria-label="パンくず"><Link href="/">ホーム</Link> › <Link href="/authors">著者一覧</Link> › {gyo.label} {page}</nav>}
    >
      <h1 key="h">著者一覧 <small>{gyo.label}</small></h1>
    </KanaView>
  );
}
