import type { Metadata } from "next";
import NewPage from "@/components/nx/NewPage";
import { OG } from "@/lib/og";
import { jstYm, ymLabel } from "@/lib/shinkanDates";

/** 今月の新刊発売日一覧(=常設URL /shinkan)。
 *  ★2026-09-01 静的化(ユーザ裁定「静的ページのみで問題ない」): 旧 ShinkanClient(client fetch 描画・
 *  静的HTMLは「読み込み中…」だけ=Googleに空)を退役し、build 時の当月分を本文に焼く。
 *  月の切替は月別ページ(/shinkan/YYYY-MM)への静的リンク、鮮度の確かめと旧URL(?m=・#day-25)は components/nx/NewDays.tsx が受ける。
 *  ★2026-12-25 見直し案 15A = 1日ずつ見る形へ(1か月ぶんの本を全部つないだ旧い頁は HTML だけで約6MB あった)。 */
const SITE = "https://mangal-db.com";

export function generateMetadata(): Metadata {
  // ★2026-09-18: title / description から「今月」「YYYY年M月」「N冊」を外した(恒久化)。
  //   旧は `今月の新刊発売日一覧(2026年9月・漫画885冊)` で、月が替わってから次の週次ビルドまで
  //   最大6日「嘘のタイトル」を配信していた。月は h2(subheading)が持つ。
  //   狙いは「漫画 新刊」「漫画 発売日」系クエリを受ける**恒久的な語を持つURL**を1枚作ること
  //   (実測: 新刊/発売日系クエリでの表示は Google/Bing とも 0 だった)。
  // ★layout の title テンプレートが「| 漫画・コミックのMANGAL」を付けるので、ここでは「コミック」を重ねない
  const title = "漫画の新刊発売日一覧";
  const description =
    "漫画・コミックの新刊を発売日ごとに全冊掲載。書影・巻数・著者・出版社・レーベルつきで、" +
    "Amazonでの予約・購入と作品ページ(全巻の発売日)へ移動できます。月別ページから過去の新刊もたどれます。毎週更新。";
  return {
    title,
    description,
    alternates: { canonical: `${SITE}/shinkan` },
    openGraph: { ...OG, title, description, url: `${SITE}/shinkan` },
  };
}

export default function ShinkanPage() {
  const ym = jstYm(0);
  return <NewPage kind="now" ym={ym} title="漫画の新刊発売日一覧" list={`${ymLabel(ym)}の新刊 題名の一覧`} url={`${SITE}/shinkan`} name={`漫画の新刊発売日一覧(${ymLabel(ym)})`} />;
}
