import type { Metadata } from "next";
import NewPage from "@/components/nx/NewPage";
import { OG } from "@/lib/og";
import { jstYm } from "@/lib/shinkanDates";

/** 今週の新刊発売日(固定URL・2026-09-01 SEO)。build 時の今週(月〜日・JST)を静的に焼き、
 *  見た時に週が進んでいれば、その週のデータを取って帯ごと差し替える(components/nx/NewDays.tsx)。 */
const SITE = "https://mangal-db.com";

export const metadata: Metadata = {
  title: "今週の新刊発売日一覧(漫画・コミック)",
  description:
    "今週発売の漫画・コミック新刊を発売日ごとに全冊掲載(月曜〜日曜)。書影・巻数・著者・出版社つきで、Amazonでの予約・購入と作品ページ(全巻の発売日)へ移動できます。毎週更新。",
  alternates: { canonical: `${SITE}/shinkan/this-week` },
  openGraph: { ...OG, title: "今週の漫画・コミック新刊発売日一覧", url: `${SITE}/shinkan/this-week` },
};

export default function ShinkanThisWeekPage() {
  return <NewPage kind="week" ym={jstYm(0)} title="今週の漫画・コミック新刊 発売日一覧" list="今週の新刊 題名の一覧" url={`${SITE}/shinkan/this-week`} name="今週の漫画・コミック新刊発売日一覧" />;
}
