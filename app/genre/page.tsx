import GenreRace from "@/components/nx/GenreRace";
import { HubTable, type Hub } from "@/components/nx/HubRows";
import Others from "@/components/nx/Others";
import { RACE_DECADES, RACE_TOP, raceData } from "@/lib/genrePage";
import { genreItems } from "@/lib/hubs";
import { loadListBundle } from "@/lib/loadData";
import { fanOf, miniBars } from "@/lib/shelf";

/** ジャンルの一覧(2026-09-24 → 2026-12-25 見直し案 18A で作り直し)。
 *  上 = 年代で動く棒グラフ(ジャンル・要素・分野)。 下 = 32ジャンル全部(件数・表紙・5年ごとの棒)= 静的なリンクの入口。
 *  件数はジャンルの頁と同じ集計(lib/hubs の genreItems)= 数字が食い違わない。 */

const SITE = "https://mangal-db.com";

export const metadata = {
  title: "ジャンル別 漫画一覧（ジャンルから探す）",
  description:
    "アクション・ファンタジー・恋愛・ラブコメ・ミステリー・スポーツなど、ジャンルごとの漫画作品一覧。各ジャンルの作品を人気順に掲載し、完結済み・年代別にも絞り込めます。",
  alternates: { canonical: `${SITE}/genre` },
};

export default function GenreIndexPage() {
  const now = new Date().getFullYear();
  const rows = loadListBundle()
    .genres.map((g): Hub => {
      const items = genreItems(g.key);
      const done = items.filter((m) => m.status === "completed").length;
      return { k: g.key, n: g.name, c: items.length, q: `（完結 ${done.toLocaleString()}）`, f: fanOf(items, 6), h: miniBars(items, now) };
    })
    .filter((r) => r.c > 0)
    .sort((a, b) => b.c - a.c);
  return (
    <div className="nx">
      <header className="ph">
        <h1>ジャンル別 漫画一覧</h1>
        <p className="le">棒を押すと、その漫画の棚へ進みます。年代を動かすと、はやりの移り変わりが見えます。</p>
      </header>
      {rows.length > 0 && (
        <section className="se t">
          <GenreRace data={raceData()} decades={RACE_DECADES} top={RACE_TOP} />
        </section>
      )}
      <section className="se">
        <h2>{rows.length}ジャンルぜんぶ <small>1つの作品に、いくつか付くことがあります</small></h2>
        <HubTable kind="genre" rows={rows} />
      </section>
      <Others at="genre" />
    </div>
  );
}
