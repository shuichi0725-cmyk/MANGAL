import { lastYear, liteOf, type Lite } from "./lite";
import type { MangaListItem } from "./schema";

/**
 * 「あのころの本棚」(雑誌・出版社の頁 2026-12-25 見直し案 13A)の材料。
 * その年に単行本が出ていた漫画 = 始まった年から、最後の巻の年(連載中なら今年)まで。
 */
/** [年, 単行本が出ていた漫画の数, その年に始まった漫画の数] = 年の抜けは 0 で埋める */
export type Bar = [number, number, number];
/** 棒はこの年から(それより前の単行本は、ほとんど登録が無い) */
export const SHELF_FROM = 1960;
/** 1つの棚に並べる数 = PC 7冊×3段(スマホは 4冊×3段まで見せて、残りは押したら) */
export const SHELF_MAX = 21;

export type Shelf = {
  /** 始まりの年の順(同じ年は巻数の多い順) */
  works: Lite[];
  bars: Bar[];
};

const vol = (w: Lite) => w.v ?? 0;
export const byVol = (a: Lite, b: Lite) => vol(b) - vol(a);

/** @param whole true = 全部の作品を持つ(雑誌) / false = 年ごとに巻数の多い21作ずつだけ持つ(出版社 = 多い所は9千作)。 数はどちらも全部で数える */
export function shelfOf(items: MangaListItem[], now: number, whole: boolean): Shelf | null {
  const all = items
    .filter((m) => m.year_started > 0 && m.year_started <= now)
    .map((m) => liteOf(m, { by: true, text: false }))
    .sort((a, b) => a.y! - b.y! || byVol(a, b)); // 雑誌の一覧(lib/hubs.ts の byYearStarted)と同じ並び
  if (!all.length) return null;
  const end = all.map((w) => lastYear(w, now));
  const from = Math.max(SHELF_FROM, all[0].y!);
  const to = Math.min(now, Math.max(...end));
  if (to < from) return null;
  const bars: Bar[] = [];
  const keep = new Set<Lite>();
  for (let y = from; y <= to; y++) {
    const on: Lite[] = [];
    const neu: Lite[] = [];
    for (let i = 0; i < all.length && all[i].y! <= y; i++) if (end[i] >= y) (all[i].y === y ? neu : on).push(all[i]);
    bars.push([y, on.length + neu.length, neu.length]);
    if (!whole) for (const l of [on, neu]) for (const w of [...l].sort(byVol).slice(0, SHELF_MAX)) keep.add(w);
  }
  return { works: whole ? all : all.filter((w) => keep.has(w)), bars };
}

/** 一覧の行に出す小さい棒 = 5年ごとの、始まった漫画の数 */
export function miniBars(items: MangaListItem[], now: number): number[] {
  const n = Math.floor((now - SHELF_FROM) / 5) + 1;
  const h = Array<number>(n).fill(0);
  for (const m of items) {
    const i = Math.floor((m.year_started - SHELF_FROM) / 5);
    if (m.year_started > 0 && i >= 0 && i < n) h[i]++;
  }
  return h;
}

/** 行に並べる表紙 = 巻数の多い順(人気では選ばない・きわどい表紙が混ざりやすいお色気は外す) */
export function fanOf(items: MangaListItem[], n: number): string[] {
  return items
    .filter((m) => m.cover && !m.genres.includes("ecchi"))
    .sort((a, b) => (b.max_edition_volumes || 0) - (a.max_edition_volumes || 0) || a.year_started - b.year_started)
    .slice(0, n)
    .map((m) => liteOf(m, { text: false }).c!);
}
