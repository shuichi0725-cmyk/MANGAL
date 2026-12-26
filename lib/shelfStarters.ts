import { fit } from "./fit";
import { coverNg } from "./homeData";
import { realCover } from "./homeHero";
import { loadMangaListIndex } from "./loadData";
import { jstYm } from "./shinkanDates";

/** 空の本棚に並べる本 [slug, 題, 表紙(可変部), 作者, 巻数] */
export type Starter = [slug: string, title: string, cover: string, author: string, vols: number];

/** 空の本棚を開いた人に「この中に、持っている漫画はありますか?」と並べる本(server 専用・頁を作る時に1度)。
 *  ★選び方は人気ではない = アニメになった、いま続いている漫画を、巻の多い順に(= 持っている人が多く、続きを知らせる甲斐がある)。
 *  頁の HTML に入れておく = 一覧索引(約3.4MB)を待たずに、開いてすぐ押せる。 */
export function shelfStarters(n = 24): Starter[] {
  const ng = coverNg();
  const from = jstYm(-6);
  return loadMangaListIndex()
    .filter((m) => m.anime_adapted && m.status === "ongoing" && (m.latest_date ?? "") >= from && fit(m))
    .sort((a, b) => b.max_edition_volumes - a.max_edition_volumes || (a.slug < b.slug ? -1 : 1))
    .flatMap((m): Starter[] => {
      const c = realCover(m.cover);
      return c && !ng[c] ? [[m.slug, m.title, c, m.authors[0]?.name ?? "", m.max_edition_volumes]] : [];
    })
    .slice(0, n);
}
