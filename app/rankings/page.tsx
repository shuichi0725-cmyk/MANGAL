import { Crumb } from "@/components/nx/CornerParts";
import RankTabs from "@/components/nx/RankTabs";
import { PR_NOTE } from "@/lib/lite";
import { loadListBundle } from "@/lib/loadData";
import { rankAxes } from "@/lib/ranking";

export const metadata = {
  alternates: { canonical: "/rankings" },
  title: "なんでもランキング — 巻数が多い漫画・連載が長い漫画", // 旧 = 名前だけ(2026-12-26)
  // ★2026-10-26 Bing「メタディスクリプションが短すぎる」(34字)→ 頁に並ぶ切り口を具体的に
  description:
    "巻数最長の連載中・完結作品、連載年数の長い作品、完結した大作など、日本の漫画データベースだから作れる切り口のランキング。" +
    "全作品の巻数と発売日から毎回機械で集計し、各作品の全巻一覧へ進めます。",
};

/** なんでもランキング(2026-07-07 新設 → 2026-12-25 見直し案 17A で作り直し):
 *  ビルド時に一覧索引(全作品)から機械で作る。 軸の決まりは lib/ranking.ts。 */
export default function RankingsPage() {
  const { manga } = loadListBundle();
  const year = new Date(Date.now() + 9 * 3600 * 1000).getUTCFullYear();
  return (
    <div className="nx">
      <header className="ph">
        <h1>なんでもランキング</h1>
        <p className="le">人気投票ではなく、数字の事実だけ。</p>
      </header>
      <section className="se t">
        <RankTabs axes={rankAxes(manga, year)} />
        <p className="note c-end">全{manga.length.toLocaleString()}作品のデータベースから、機械で集計しています。</p>
      </section>
      <p className="prn">{PR_NOTE}</p>
      <Crumb>なんでもランキング</Crumb>
    </div>
  );
}
