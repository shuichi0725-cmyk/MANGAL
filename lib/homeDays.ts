/** ホームの日替わり・週替わりの中身。 サーバー(lib/homeData.ts)が14日ぶん作って頁に入れ、端末の日付(日本時間)で選ぶ。
 *  ★本番は週に1度しか作り直さない = 「今日」はビルドの日ではなく、見ている人の日付で決める。
 *  ここは型と日付の計算だけ(fs に触らない = 画面側からも読める)。 */

/** [slug, 題名, 表紙(可変部)] */
export type Book = [string, string, string];

/** 一番上の1冊 */
export type HeroBook = {
  s: string;
  t: string;
  /** 作者 */
  a: string;
  /** 巻数(全16巻・32巻) */
  v: string;
  /** 表紙(可変部) */
  c: string;
  /** 紹介文の一文を縦に分けた物 と その長さ(lib/tategaki.ts) */
  l: string[];
  e: number;
  /** 札の元 = "a秋"(アニメの季)/ "n2026-12-28"(発売日)/ "f"(今日の特集)/ "z"(ほかの本) */
  k: string;
  /** 新刊の巻(作品頁でその巻を開く) */
  n?: number;
};

/** 新刊の1枚 = [slug, 題名, 表紙(可変部), 札(3巻・1〜9巻), 開く巻] */
export type NewBook = [string, string, string, string, number | null];
/** 発売のある1日。 n = 冊数 / g = 表紙の枚数(同じ作品は1枚) / b = はじめの8枚 */
export type NewDay = { d: string; n: number; g: number; b: NewBook[] };
/** アニメの季。 n = 全部の作品数 / b = 並べてよい本 */
export type SeasonRow = { k: string; n: number; b: Book[] };
/** 日替わり特集。 a・x = 面の色と、濃い方の色 */
export type FeatureDay = { t: string; n: number; a: string; x: string; b: Book[] };
/** 今日の一冊。 w = 名前 / j = 何の人か / m = ひとこと */
export type Voice = { w: string; j: string; s: string; t: string; c: string; m: string };
/** きょうが1巻の発売日の漫画 */
export type Birthday = { s: string; t: string; c: string; y: number };

export const dayNo = (iso: string): number => Date.parse(`${iso}T00:00Z`) / 864e5;
export const isoOf = (no: number): string => new Date(no * 864e5).toISOString().slice(0, 10);
/** 日本時間の今日の番号 */
export const todayNo = (): number => Math.floor((Date.now() + 324e5) / 864e5);
export const mod = (n: number, m: number): number => ((n % m) + m) % m;

const WEEK = ["日", "月", "火", "水", "木", "金", "土"];
export const weekOf = (iso: string): string => WEEK[mod(dayNo(iso) + 4, 7)];
/** "12月26日" */
export const mdOf = (iso: string): string => `${+iso.slice(5, 7)}月${+iso.slice(8)}日`;

/** 日の帯 = 今日の前の発売日4つ・今日(発売が無くても出す)・後ろ2つ */
export function stripOf(days: readonly NewDay[], today: string): [string, number][] {
  const c = new Map(days.map((d) => [d.d, d.n]));
  if (!c.has(today)) c.set(today, 0);
  const all = [...c].sort((a, b) => (a[0] < b[0] ? -1 : 1));
  const i = all.findIndex((d) => d[0] === today);
  const from = Math.max(0, Math.min(i - 4, all.length - 7));
  return all.slice(from, from + 7);
}
/** 開いた時に見せる日 = 今日。 今日が発売の無い日なら直前の発売日、それも無ければ最初の発売日 */
export const openDay = (days: readonly NewDay[], today: string): string =>
  ([...days].filter((d) => d.d <= today).pop() ?? days[0])?.d ?? today;
/** 見出し */
export function dayTitle(d: string, today: string): string {
  const k = dayNo(d) - dayNo(today);
  if (k === 0) return "きょう出る漫画";
  if (k === -1) return "きのう出た漫画";
  if (k === 1) return "あした出る漫画";
  return `${mdOf(d)}に${k < 0 ? "出た" : "出る"}漫画`;
}
/** 帯の1日の上の字。 月が変わったら月を書く */
export const dayTag = (d: string, today: string): string => (d === today ? "今日" : d.slice(5, 7) !== today.slice(5, 7) ? `${+d.slice(5, 7)}月` : weekOf(d));
/** その日の一覧(新刊の頁)。 今月・来月は1つの頁、前の月は月の頁 */
export const dayHref = (d: string, today: string): string => `${d.slice(0, 7) < today.slice(0, 7) ? `/shinkan/${d.slice(0, 7)}` : "/shinkan"}#${d}`;

/** 一番上の本の札の字(k = HeroBook の k・at = 見る日) */
export function tagOf(k: string, at: string): string {
  if (k[0] === "a") return `${k.slice(1)}アニメの原作`;
  if (k[0] === "f") return "今日の特集";
  if (k[0] !== "n") return "今日の一冊";
  const n = dayNo(k.slice(1)) - dayNo(at);
  return `${["きのう", "きょう", "あした", "あさって"][n + 1] ?? mdOf(k.slice(1))}${n < -1 || n > 2 ? "に" : ""}発売`;
}

const START: Record<string, string> = { winter: "01-01", spring: "04-01", summer: "07-01", fall: "10-01" };
/** その日の季 = 並べた季のうち、もう始まっている一番新しい物(まだ1つも始まっていなければ最初の物) */
export const seasonOn = <T extends { k: string }>(rows: readonly T[], date: string): T =>
  rows.filter((r) => `${r.k.slice(0, 4)}-${START[r.k.slice(5)]}` <= date).pop() ?? rows[0];

/** 種(0〜1)から、いつも同じ並びを作る くじ */
export function dice(seed: number): () => number {
  let a = Math.floor(seed * 4294967296);
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
/** 端末でのくじ */
export function shuffled<T>(l: readonly T[], rand: () => number = Math.random): T[] {
  const a = [...l];
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(rand() * (i + 1));
    [a[i], a[j]] = [a[j], a[i]];
  }
  return a;
}
