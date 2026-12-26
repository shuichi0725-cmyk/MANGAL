import { notFound } from "next/navigation";
import HubListPage from "@/components/HubListPage";
import { hubHref, hubMeta, hubStaticParams, resolveHubParts } from "@/lib/hubs";
import { OG } from "@/lib/og";

/** 出版社別 漫画一覧(2026-09-04 SEO ハブ面)。 /publisher/<key>(1頁目) と /publisher/<key>/<n>(続き)。
 *  対象は HUB_MIN.publisher(50作)以上の社 ≈ 100社。 それ未満の社は作品頁チップが /browse? にフォールバック。 */

const KIND = "publisher" as const;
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

export default async function PublisherHubPage({ params }: P) {
  const { parts } = await params;
  const r = resolveHubParts(KIND, parts);
  if (!r) notFound();
  return <HubListPage def={r.def} page={r.page} />;
}
