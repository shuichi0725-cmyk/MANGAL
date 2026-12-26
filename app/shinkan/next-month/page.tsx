import type { Metadata } from "next";
import NewPage from "@/components/nx/NewPage";
import { OG } from "@/lib/og";
import { jstYm, ymLabel } from "@/lib/shinkanDates";

/** 来月の新刊発売予定(固定URL・2026-09-01 SEO)。build 時の翌月を静的に焼く。
 *  月別ページ(/shinkan/YYYY-MM)と内容は重なるが、「来月 漫画 新刊」の意図を常設URLで受ける面。 */
const SITE = "https://mangal-db.com";

export const metadata: Metadata = {
  title: "来月の新刊発売予定一覧(漫画・コミック)",
  description:
    "来月に発売予定の漫画・コミック新刊を発売予定日ごとに全冊掲載。書影・巻数・著者・出版社つきで、Amazonでの予約と作品ページ(全巻の発売日)へ移動できます。毎週更新。",
  alternates: { canonical: `${SITE}/shinkan/next-month` },
  openGraph: { ...OG, title: "来月発売予定の漫画・コミック新刊一覧", url: `${SITE}/shinkan/next-month` },
};

export default function ShinkanNextMonthPage() {
  const ym = jstYm(1);
  return <NewPage kind="next" ym={ym} title={`来月(${ymLabel(ym)})の新刊発売予定`} list={`${ymLabel(ym)}の新刊 題名の一覧`} url={`${SITE}/shinkan/next-month`} name={`${ymLabel(ym)}発売予定の漫画・コミック新刊一覧`} />;
}
