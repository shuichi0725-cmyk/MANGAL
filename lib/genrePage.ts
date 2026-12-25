import { decadeOf, demographicName } from "./hubs";
import { liteOf, type Lite } from "./lite";
import { loadListBundle } from "./loadData";
import { VOLUME_BUCKETS, volumeBucket } from "./filters";
import type { MangaListItem } from "./schema";

/** ジャンルの頁の材料(2026-12-25 見直し案)。 ビルドの時だけ使う。 */

/** 見出しにして大きく並べるのには向かない要素(検索の条件としては、今までどおり全部選べる) */
const NOT_SHELF = new Set(["残酷描写", "拷問", "官能", "変態", "下ネタ", "幼女", "心理性愛", "ハーレム", "逆ハーレム", "奴隷", "自殺", "妊娠", "ボディホラー", "LGBTQ+", "ボーイズラブ", "ティーンズラブ", "バイセクシャル", "オメガバース", "複数恋愛", "不倫", "禁断の恋", "売春", "麻薬"]);
const SHELVES = 8;
const PER = 12;
const LEAST = 6;

export type GenreShelf = {
  t: string;
  /** その棚に当てはまる作品の数(全部) */
  n: number;
  /** 全部見る先 */
  href: string;
  w: Lite[];
};

const vol = (m: MangaListItem) => m.max_edition_volumes || 0;
const lite = (m: MangaListItem) => liteOf(m, { by: true });
/** 棚に出せる作品 = 表紙と紹介文がある。 お色気は、その頁だけ */
const showable = (key: string) => (m: MangaListItem) => !!m.cover && !!m.catch && (key === "ecchi" || !m.genres.includes("ecchi"));

/** 要素ごとの棚 = そのジャンルで多い要素から。 同じ作品は1度だけ・巻数の多い順(人気では並べない) */
export function themeShelves(key: string, items: MangaListItem[], query: string, max = SHELVES): GenreShelf[] {
  const count = new Map<string, number>();
  for (const m of items) for (const t of m.themes ?? []) count.set(t, (count.get(t) ?? 0) + 1);
  const ok = showable(key);
  const pool = items.filter(ok).sort((a, b) => vol(b) - vol(a));
  const used = new Set<string>();
  const out: GenreShelf[] = [];
  for (const [t, n] of [...count].sort((a, b) => b[1] - a[1])) {
    if (out.length >= max) break;
    // ジャンルとほぼ同じ意味の要素(グルメの「料理」・魔法少女の「魔法」)は、棚に分けた事にならない
    if (NOT_SHELF.has(t) || n > items.length * 0.45) continue;
    const w = pool.filter((m) => !used.has(m.slug) && m.themes?.includes(t)).slice(0, PER);
    if (w.length < LEAST) continue;
    w.forEach((m) => used.add(m.slug));
    out.push({ t, n, href: `/browse?${query}&theme=${encodeURIComponent(t)}`, w: w.map(lite) });
  }
  return out;
}

const LENGTH: Record<string, string> = { "1": "1冊で終わる", "2-5": "2〜5巻でまとまる", "6-10": "6〜10巻で完結", "11-15": "11〜15巻で完結", "16-20": "16〜20巻で完結", "21+": "21巻以上の長い漫画" };
/** 長さごとの棚(完結済みの頁) = 新しい順 */
export function lengthShelves(key: string, items: MangaListItem[], query: string): GenreShelf[] {
  const ok = showable(key);
  return VOLUME_BUCKETS.flatMap((b) => {
    const list = items.filter((m) => volumeBucket(m) === b.key);
    const w = list.filter(ok).sort((x, y) => y.year_started - x.year_started || vol(y) - vol(x)).slice(0, PER);
    return w.length < LEAST ? [] : [{ t: LENGTH[b.key] ?? b.label, n: list.length, href: `/browse?${query}&volume=${encodeURIComponent(b.key)}`, w: w.map(lite) }];
  });
}

/** 動く棒グラフ(ジャンルの一覧の頁) = [key, 名前, 年代ごとの数…, 全部] */
export type RaceRow = [string, string, ...number[]];
export const RACE_DECADES = [1950, 1960, 1970, 1980, 1990, 2000, 2010, 2020];
/** はじめに見せる本数 */
export const RACE_TOP = 12;
export function raceData(): Record<"g" | "t" | "d", RaceRow[]> {
  const data = loadListBundle();
  const n = RACE_DECADES.length;
  const table = { g: new Map<string, number[]>(), t: new Map<string, number[]>(), d: new Map<string, number[]>() };
  for (const m of data.manga) {
    const i = RACE_DECADES.indexOf(decadeOf(m.year_started));
    const add = (k: "g" | "t" | "d", v: string) => {
      let r = table[k].get(v);
      if (!r) table[k].set(v, (r = Array<number>(n + 1).fill(0)));
      r[n]++;
      if (i >= 0) r[i]++;
    };
    m.genres.forEach((g) => add("g", g));
    m.themes?.forEach((t) => add("t", t));
    if (m.demographic) add("d", m.demographic);
  }
  const name = { g: (k: string) => data.genres.find((g) => g.key === k)?.name ?? k, t: (k: string) => k, d: (k: string) => demographicName(k) ?? k };
  const rows = (k: "g" | "t" | "d"): RaceRow[] => {
    const all = [...table[k]];
    // どの年代でも一度も上位に入らない物は持たない(要素は約640種)
    const keep = new Set<string>();
    for (let c = 0; c <= n; c++) [...all].sort((a, b) => b[1][c] - a[1][c]).slice(0, RACE_TOP).forEach(([v, r]) => r[c] && keep.add(v));
    return all.filter(([v]) => keep.has(v)).sort((a, b) => b[1][n] - a[1][n]).map(([v, r]) => [v, name[k](v), ...r]);
  };
  return { g: rows("g"), t: rows("t"), d: rows("d") };
}
