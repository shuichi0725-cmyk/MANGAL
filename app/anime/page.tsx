import Link from "next/link";
import type { Metadata } from "next";
import AnimeList, { ANIME_NOTE } from "@/components/nx/AnimeList";
import AnimeStage from "@/components/nx/AnimeStage";
import { Crumb } from "@/components/nx/CornerParts";
import view from "@/data/anime-seasons-view.json";
import { animeYears, SEASONS, yearSum } from "@/lib/animePage";
import { currentSeasonKey, seasonLabel, todaySeasonKey, type AnimeSeasonsView } from "@/lib/animeSeason";
import { PR_NOTE } from "@/lib/lite";

const V = view as unknown as AnimeSeasonsView;

export const metadata: Metadata = {
  alternates: { canonical: "/anime" },
  // ★サフィックスは layout template が付ける(2026-09-04 二重是正)
  // ★2026-09-18: 「原作コミック」「コミカライズ」を title/description に追加(実測で
  //   アニメ化/原作系クエリの表示が Google/Bing とも 0 だったため、語を明示的に持たせる)
  //   ★title に「一覧」を足すと接尾辞込みで30全角を超えて末尾が切れるため入れない
  title: "アニメ化された漫画・原作コミック",
  description:
    "1960年代から現在までのTV・配信アニメについて、アニメ化された漫画・原作コミック・コミカライズを放送季ごとに一覧。全巻の発売日つき。",
};

/** アニメの原作漫画の入口(2026-12-25 見直し案 17A で作り直し) = 今季の本 + 全部の季節への入口 */
export default function AnimeSeasonsIndexPage() {
  const current = currentSeasonKey(V.order);
  const years = animeYears(V);
  const decades = [...new Set(years.map((r) => Math.floor(r[0] / 10) * 10))].reverse();
  return (
    <div className="nx">
      <AnimeStage index at={current} years={years} now={Number(todaySeasonKey().split("-")[0])} />
      <section className="se t">
        <h2>{seasonLabel(current).replace("年", "年 ")}のアニメ<small>{V.seasons[current].length}作・今季</small></h2>
        <AnimeList list={V.seasons[current]} />
        <p className="note c-end">アニメ化された漫画・原作コミック・コミカライズを、放送の季節ごとにまとめています。並びは人気の順です。</p>
      </section>
      <section className="se" id="all">
        <h2>すべての季節<small>{seasonLabel(V.order[0])}〜{seasonLabel(V.order[V.order.length - 1])}</small></h2>
        <div className="dds">
          {decades.map((d) => {
            const list = years.filter((r) => r[0] >= d && r[0] < d + 10 && yearSum(r) > 0).reverse();
            return (
              <details key={d} className="dd">
                <summary><b>{d}年代</b><small>{list.reduce((a, r) => a + yearSum(r), 0).toLocaleString()}作</small><i /></summary>
                {list.map((r) => (
                  <div key={r[0]} className="ch w c-ys">
                    <b>{r[0]}年</b>
                    {SEASONS.map(([k, t], i) => r[i + 1] > 0 && <Link key={k} href={`/anime/${r[0]}-${k}`} aria-current={`${r[0]}-${k}` === current ? "true" : undefined}>{t}<small>{r[i + 1]}</small></Link>)}
                  </div>
                ))}
              </details>
            );
          })}
        </div>
      </section>
      <p className="prn c-pr">{PR_NOTE}<br />{ANIME_NOTE}</p>
      <Crumb>アニメの原作漫画</Crumb>
    </div>
  );
}
