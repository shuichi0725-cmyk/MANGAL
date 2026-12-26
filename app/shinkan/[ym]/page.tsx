import type { Metadata } from "next";
import { notFound } from "next/navigation";
import NewPage from "@/components/nx/NewPage";
import { OG } from "@/lib/og";
import { jstYm, listShinkanMonths, loadShinkanMonth, monthCount, ymLabel } from "@/lib/shinkanData";

/** 月別の新刊発売日ページ(2026-09-01 SEO): /shinkan/2026-09。
 *  public/shinkan/{ym}.json が実在する月だけ生成(dynamicParams=false)。
 *  「漫画 発売日」「コミック 新刊 9月」等の着地先。当月以降は見た時にデータの新しさを確かめる(components/nx/NewDays.tsx)。 */
const SITE = "https://mangal-db.com";

export const dynamicParams = false;
export function generateStaticParams() {
  return listShinkanMonths().map((ym) => ({ ym }));
}

function pageTitle(ym: string, n: number): string {
  // ★layout の title テンプレートが「| 漫画・コミックのMANGAL」を付けるので語を重ねない
  return `${ymLabel(ym)}の新刊発売日一覧(漫画${n.toLocaleString()}冊)`;
}
/** ★canonical(2026-09-01 レビュー指摘=同一本文の相互自己canonical矛盾の解消):
 *  常設URL(/shinkan=今月, /shinkan/next-month=来月)を正とし、その別名になっている月だけそちらへ向ける。
 *  過去月・それ以外は自己canonical。build 時点の判定(データ週は次のビルドまで据え置き)。 */
function canonicalFor(ym: string): string {
  if (ym === jstYm(0)) return `${SITE}/shinkan`;
  if (ym === jstYm(1)) return `${SITE}/shinkan/next-month`;
  return `${SITE}/shinkan/${ym}`;
}

export async function generateMetadata({ params }: { params: Promise<{ ym: string }> }): Promise<Metadata> {
  const { ym } = await params;
  const d = loadShinkanMonth(ym);
  if (!d) return {};
  const n = monthCount(d);
  const title = pageTitle(ym, n);
  const description =
    `${ymLabel(ym)}に発売される漫画・コミックの新刊${n.toLocaleString()}冊を発売日ごとに全冊掲載。` +
    "書影・巻数・著者・出版社・レーベルつきで、Amazonでの予約・購入と作品ページ(全巻の発売日)へ移動できます。";
  return {
    title,
    description,
    alternates: { canonical: canonicalFor(ym) },
    openGraph: { ...OG, title, description, url: `${SITE}/shinkan/${ym}` },
  };
}

export default async function ShinkanMonthPage({ params }: { params: Promise<{ ym: string }> }) {
  const { ym } = await params;
  const d = loadShinkanMonth(ym);
  if (!d) notFound();
  return <NewPage kind="month" ym={ym} title={`${ymLabel(ym)}の漫画・コミック新刊 発売日一覧`} list={`${ymLabel(ym)}の新刊 題名の一覧`} url={canonicalFor(ym)} name={pageTitle(ym, monthCount(d))} />;
}
