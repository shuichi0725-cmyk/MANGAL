import view from "@/data/anime-seasons-view.json";
import type { AnimeSeasonsView } from "./animeSeason";
import { HUB_MIN, hubIndex, hubItems } from "./hubs";
import { liteOf, type Lite } from "./lite";
import { loadListBundle } from "./loadData";
import type { MangaListItem } from "./schema";

/** 年の頁の材料(2026-12-25 見直し案 13A)。 ビルドの時だけ使う(索引を全部読む)。 */
const SEASONS = (view as AnimeSeasonsView).seasons;
const vol = (m: MangaListItem) => m.max_edition_volumes || 0;
const byVol = (a: MangaListItem, b: MangaListItem) => vol(b) - vol(a) || (a.first_volume_date ?? "").localeCompare(b.first_volume_date ?? "");
/** 月ごとの棚にはじめから出す数(PC は1段=7冊・スマホは4冊) */
const PER_MONTH = 7;

/** 年の頁が在る年だけを並べた棒(抜けた年も幅はとる)。 [年, 作品数, 頁が在るか] */
let _bars: [number, number, 0 | 1][] | null = null;
export function yearBars(): [number, number, 0 | 1][] {
  if (_bars) return _bars;
  const n = new Map<number, number>();
  for (const m of loadListBundle().manga) if (m.year_started > 0) n.set(m.year_started, (n.get(m.year_started) ?? 0) + 1);
  const keys = hubIndex("year").defs.map((d) => Number(d.key));
  _bars = [];
  if (keys.length) for (let y = keys[0]; y <= keys[keys.length - 1]; y++) _bars.push([y, n.get(y) ?? 0, (n.get(y) ?? 0) >= HUB_MIN.year ? 1 : 0]);
  return _bars;
}

export type Month = {
  /** 0 = 月が分からない */
  m: number;
  /** 分野ごとの作品数("" = 全部) */
  n: Record<string, number>;
  /** 分野ごとに、はじめから並べる作品(pool の番号) */
  w: Record<string, number[]>;
};
export type YearData = {
  long: Lite[];
  on: Lite[];
  anime: Lite[];
  months: Month[];
  pool: Lite[];
  /** [key, 名前, 作品数] 多い順 */
  dems: [string, string, number][];
};

export function yearData(key: string, now: number): YearData {
  const y = Number(key);
  const data = loadListBundle();
  const items = [...hubItems("year", key)].sort(byVol);
  const lite = (m: MangaListItem) => liteOf(m, { by: true, text: false });
  const bySlug = new Map(data.manga.map((m) => [m.slug, m]));
  const seen = new Set<string>();
  const anime = ["winter", "spring", "summer", "fall"]
    .flatMap((s) => SEASONS[`${key}-${s}`] ?? [])
    .map((x) => bySlug.get(x.slug))
    .filter((m): m is MangaListItem => !!m && !seen.has(m.slug) && !!seen.add(m.slug));
  const long = items.filter((m) => vol(m) >= 5).slice(0, 18);
  const on = now - y >= 5 ? items.filter((m) => m.status === "ongoing").slice(0, 12) : [];

  const count = new Map<string, number>();
  for (const m of items) if (m.demographic) count.set(m.demographic, (count.get(m.demographic) ?? 0) + 1);
  const dems = [...count].filter(([, n]) => n > 2).sort((a, b) => b[1] - a[1]).map(([k, n]): [string, string, number] => [k, data.demographics.find((d) => d.key === k)?.name ?? k, n]);
  const pool: Lite[] = [];
  const at = new Map<string, number>();
  const put = (m: MangaListItem) => {
    let i = at.get(m.slug);
    if (i === undefined) {
      at.set(m.slug, (i = pool.length));
      pool.push(lite(m));
    }
    return i;
  };
  const groups = new Map<number, MangaListItem[]>();
  for (const m of items) {
    const d = m.first_volume_date ?? "";
    const k = d.startsWith(key) ? Number(d.slice(5, 7)) || 0 : 0;
    const g = groups.get(k);
    if (g) g.push(m);
    else groups.set(k, [m]);
  }
  const months = [...groups]
    .sort((a, b) => (a[0] || 99) - (b[0] || 99))
    .map(([m, list]): Month => {
      const n: Record<string, number> = { "": list.length };
      const w: Record<string, number[]> = { "": list.slice(0, PER_MONTH).map(put) };
      for (const [k] of dems) {
        const l = list.filter((x) => x.demographic === k);
        if (!l.length) continue;
        n[k] = l.length;
        w[k] = l.slice(0, PER_MONTH).map(put);
      }
      return { m, n, w };
    });
  return { long: long.map(lite), on: on.map((m) => liteOf(m, { by: true })), anime: anime.slice(0, 24).map(lite), months, pool, dems };
}
