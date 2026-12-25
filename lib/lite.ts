import { slimCover } from "./coverSlim";
import type { MangaListItem } from "./schema";

/**
 * 作者・雑誌・年・ジャンル・コーナーの頁に埋め込む1作ぶん(2026-12-25 見直し案の採用)。
 * ★部品に渡した物は HTML の中と .txt の2か所に書かれる = 使う物だけ・空の欄は持たない・書影は可変部だけ(fullCover で戻す)。
 */
export type Lite = {
  /** slug */
  s: string;
  /** 題名 */
  t: string;
  /** 書影の可変部 */
  c?: string;
  /** 始まりの年 */
  y?: number;
  /** 終わりの年(始まりと同じ・不明なら無し) */
  e?: number;
  /** 1 = 連載中 / 2 = 休載中(無し = 完結) */
  g?: 1 | 2;
  /** 巻数 */
  v?: number;
  /** 1 = 巻数に、まだ出ていない予約の巻が入っている(「既刊」と言わない) */
  u?: 1;
  /** 雑誌の名前 */
  m?: string;
  /** 紹介文 */
  p?: string;
  /** 作者(2人まで) */
  a?: string;
  /** アニメになった */
  n?: 1;
  /** 1巻の Kindle の番号 */
  k?: string;
  /** 1巻の ISBN(Amazon に紙の頁が在る時だけ) */
  i?: string;
};

/** 日本の今日(YYYY-MM-DD) */
export const jstToday = (): string => new Date(Date.now() + 9 * 3600e3).toISOString().slice(0, 10);
/** いちばん新しい巻がまだ出ていないか。 月までしか分からない本は、その月が終わるまで「出た」と言い切らない。
 *  ★「発売予定」とは書かない = 頁は中身が変わった時しか作り直さないので、発売日を過ぎても「予定」のまま残る(lib/mangaSeo.ts と同じ決まり)。
 *    「既刊」を外すだけなら、日が過ぎても誤りにならない。 */
export const isAhead = (latest: string | null | undefined, today = jstToday()): boolean =>
  !!latest && (latest.length > 7 ? latest > today : latest >= today.slice(0, 7));

export function liteOf(m: MangaListItem, o: { mag?: string | null; by?: boolean; text?: boolean } = {}): Lite {
  const w: Lite = { s: m.slug, t: m.title };
  const c = slimCover(m.cover);
  if (c) w.c = c;
  if (m.year_started > 0) w.y = m.year_started;
  if (m.year_ended && m.year_ended !== m.year_started) w.e = m.year_ended;
  if (m.status === "ongoing") w.g = 1;
  else if (m.status === "hiatus") w.g = 2;
  if (m.max_edition_volumes) w.v = m.max_edition_volumes;
  if (w.g && w.v && isAhead(m.latest_date)) w.u = 1;
  if (o.mag) w.m = o.mag;
  if (o.text !== false && m.catch) w.p = m.catch;
  if (o.by) {
    const names = [...new Set([...(m.original_authors ?? []), ...(m.authors ?? [])].map((x) => x.name).filter((x) => x && x !== "(unknown)"))];
    if (names.length) w.a = names.slice(0, 2).join("・") + (names.length > 2 ? "ほか" : "");
  }
  if (m.anime_adapted) w.n = 1;
  return w;
}

/** "2019年〜" / "1987〜1996年" / "2020年" */
export function years(w: Lite): string {
  if (!w.y) return "";
  if (w.g === 1) return `${w.y}年〜`;
  return w.e && w.e > w.y ? `${w.y}〜${w.e}年` : `${w.y}年`;
}
/** "全38巻" / "既刊21巻" / "21巻"(予約の巻まで数えている) / "1冊" */
export function vols(w: Lite): string {
  if (!w.v) return "";
  if (!w.g) return w.v === 1 ? "1冊" : `全${w.v}巻`;
  return `${w.u ? "" : "既刊"}${w.v}巻`;
}
/** 題名の下の1行。 mag = 雑誌も書く */
export const meta = (w: Lite, mag = true): string => [years(w), vols(w), mag ? w.m : ""].filter(Boolean).join("・");
/** 単行本が出ていた最後の年 */
export const lastYear = (w: Lite, now: number): number => (w.g === 1 ? now : Math.max(w.y ?? 0, w.e ?? 0));
/** 店で探す言葉(ほかのコーナーと同じ「題名 作者」) */
export const askFor = (w: Lite, author?: string | null): string => [w.t, author ?? w.a].filter(Boolean).join(" ");
/** 頁の最後の広告の表記(新刊と同じ文言)。 */
export const PR_NOTE = "[PR] Amazonリンクにはアフィリエイト広告を含みます";
