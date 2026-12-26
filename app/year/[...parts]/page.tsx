import { notFound } from "next/navigation";
import HubListPage from "@/components/HubListPage";
import { hubHref, hubMeta, hubStaticParams, resolveHubParts } from "@/lib/hubs";
import { OG } from "@/lib/og";

/** 連載開始年別 漫画一覧(2026-09-04 SEO ハブ面)。 /year/<yyyy>(1頁目) と /year/<yyyy>/<n>(続き)。
 *  ★年を持つ全作品を必ず載せる = 作品頁66k枚への静的な内部リンク(孤児頁の発見経路)。 */

const KIND = "year" as const;
const SITE = "https://mangal-db.com";

export const dynamicParams = false;

export function generateStaticParams() {
  return hubStaticParams(KIND);
}

type P = { params: Promise<{ parts: string[] }> };

export async function generateMetadata({ params }: P) {
  const { parts } = await params;
  const r = resolveHubParts(KIND, parts);
  if (!r) return {};
  const { title, description } = hubMeta(r.def, r.page);
  const url = `${SITE}${hubHref(KIND, r.def.key, r.page)}`;
  return {
    title,
    description,
    alternates: { canonical: url },
    openGraph: { ...OG, title, description, url },
  };
}

export default async function YearHubPage({ params }: P) {
  const { parts } = await params;
  const r = resolveHubParts(KIND, parts);
  if (!r) notFound();
  return <HubListPage def={r.def} page={r.page} />;
}
