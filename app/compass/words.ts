// ★羅針盤の言葉(純関数)。 束の名前・冊数・本の1行の説明。
import type { MangaListItem } from "../../lib/schema";
import { creditNames } from "../../lib/format";
import { authorNames, komaVolumes, regenreLabel, type Door, type Regenre } from "./compass";

/** 雑誌・ジャンルの鍵 → 名前 */
export type Names = { mag: (key: string) => string; genre: (key: string) => string };

export const num = (n: number): string => n.toLocaleString("ja-JP");
/** 冊数。 近い本だけに絞った束は「近い41冊」(全部の冊数だと思わせない) */
export const howMany = (d: Door): string => `${d.cut ? "近い" : ""}${num(d.items.length)}冊`;

/** 束の種類(名札の上の行) */
export function doorCap(d: Door): string {
  switch (d.kind) {
    case "author":
      return d.lead ? "原作が同じ" : "同じ作者";
    case "mag":
      return "同じ雑誌";
    case "year":
      return "同じ年";
    case "elem":
      return "要素";
    case "genre":
      return "ジャンル";
    default:
      return "よく似た漫画";
  }
}

/** 束の名前(名札の下の行) */
export function doorName(d: Door, n: Names): string {
  switch (d.kind) {
    case "mag":
      return n.mag(d.value);
    case "genre":
      return n.genre(d.value);
    case "year":
      return `${d.value}年に開始`;
    case "sim":
      return "ジャンルが近い";
    case "simel":
      return "要素が近い";
    default:
      return d.value;
  }
}

/** 下の札に書く名前。 re = ジャンルを組み替えた束の時 */
export function doorTitle(d: Door, n: Names, re: Regenre | null = null): string {
  if (re) return `${regenreLabel(re, n.genre)}の漫画`;
  const of = (s: string) => `${s}${d.cut ? "のうち、近い漫画" : "の漫画"}`;
  switch (d.kind) {
    case "author":
      return `${d.value}の漫画`;
    case "mag":
      return of(`「${n.mag(d.value)}」`);
    case "genre":
      return of(`「${n.genre(d.value)}」`);
    case "elem":
      return d.cut ? of(`「${d.value}」`) : `要素が「${d.value}」の漫画`;
    case "year":
      return d.cut ? `${d.value}年に始まった漫画のうち、近い漫画` : `${d.value}年に始まった漫画`;
    case "sim":
      return "ジャンルが近い漫画";
    case "simel":
      return "要素が近い漫画";
  }
}

/** 本の1行の説明: 作者 ・ 年 ・ 巻数 */
export function bookLine(m: MangaListItem): string {
  const who = creditNames(m);
  const lead = (name: string) => ((m.original_authors ?? []).some((a) => a.name === name) && !(m.authors ?? []).some((a) => a.name === name) ? `原作 ${name}` : name);
  const { year_started: a, year_ended: z } = m;
  const years = !a ? "" : m.status !== "completed" ? `${a}年〜` : z && z !== a ? `${a}〜${z}年` : `${a}年`;
  return [who.slice(0, 2).map(lead).join("・") + (who.length > 2 ? " ほか" : ""), years, komaVolumes(m)].filter(Boolean).join(" ・ ");
}

/** 2冊の共通点(作者 → 雑誌 → ジャンル → 要素 → 年・6つまで) */
export function inCommon(a: MangaListItem, b: MangaListItem, n: Names): string[] {
  const names = new Set(authorNames(a));
  const both = (x: readonly string[] | null | undefined, y: readonly string[] | null | undefined) => [...new Set(y ?? [])].filter((v) => (x ?? []).includes(v));
  return [
    ...authorNames(b).filter((v) => names.has(v)),
    ...(a.magazine && a.magazine === b.magazine ? [n.mag(a.magazine)] : []),
    ...both(a.genres, b.genres).map(n.genre),
    ...both(a.themes, b.themes),
    ...(a.year_started && a.year_started === b.year_started ? [`${a.year_started}年`] : []),
  ].slice(0, 6);
}

/** 表紙の下の題名: 漢字とカタカナの間・英字をつなぐ記号の後(HUNTER×HUNTER)で折り返せるようにする(見えない区切り) */
export const softTitle = (t: string): string => t.replace(/[一-龥々](?=[ァ-ヴ])|[×☆★♡♥♪†∞&＆+＋=＝](?=[A-Za-z0-9])/g, "$&\u200b");
/** 紹介文: 行の頭に「―」「…」が来ないようにする(見えない糊) */
export const softCatch = (t: string): string => t.replace(/([―—…]+)/g, "\u2060$1");
