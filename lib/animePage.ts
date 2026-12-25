import type { AnimeSeasonsView } from "./animeSeason";

/** アニメの原作漫画の頁(/anime・/anime/<季>)の材料(2026-12-25 見直し案 17A)。 */
export const SEASONS = [["winter", "冬"], ["spring", "春"], ["summer", "夏"], ["fall", "秋"]] as const;
/** [年, 冬, 春, 夏, 秋] の作品の数 */
export type AnimeYear = [y: number, winter: number, spring: number, summer: number, fall: number];

/** 年ごとの数(年の抜けなし) */
export function animeYears(v: AnimeSeasonsView): AnimeYear[] {
  const ys = v.order.map((k) => Number(k.split("-")[0]));
  const out: AnimeYear[] = [];
  for (let y = Math.min(...ys); y <= Math.max(...ys); y++) out.push([y, ...(SEASONS.map(([s]) => v.seasons[`${y}-${s}`]?.length ?? 0) as [number, number, number, number])]);
  return out;
}
export const yearSum = (r: AnimeYear): number => r[1] + r[2] + r[3] + r[4];

/** 年を動かした時の行き先 = 作品の在る一番近い年の、同じ季節(その季節が無い年は、その年の終わりの方の季節) */
export function seasonAt(years: AnimeYear[], y: number, season: number): string {
  const r = years.filter(yearSum).reduce((a, b) => (Math.abs(b[0] - y) < Math.abs(a[0] - y) ? b : a));
  let s = season;
  if (!r[s + 1]) for (s = 3; s > 0 && !r[s + 1]; s--);
  return `${r[0]}-${SEASONS[s][0]}`;
}
