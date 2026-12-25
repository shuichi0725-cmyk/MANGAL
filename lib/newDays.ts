import { hasRakutenPaper } from "./amazon";
import { fullCover, slimCover } from "./coverSlim";
import { isTextCover, volsLabel } from "./monthPicks";
import { sortedDays, type ShinkanItem, type ShinkanMonth } from "./shinkanDates";

/** 新刊の頁(2026-12-25 見直し案 15A = 1日ずつ)の計算だけ。 画面 = components/nx/NewDays.tsx */

/** 日付(YYYY-MM-DD)→ その日の本 */
export type DayBooks = Record<string, ShinkanItem[]>;

/** ひと月ぶんのデータを日付ごとに。 書影は大きさをそろえて可変部だけにする(題名の中に同じ文字が何百回も入るのを避ける) */
export function byDate(ym: string, m: ShinkanMonth): DayBooks {
  const o: DayBooks = {};
  for (const d of sortedDays(m)) o[`${ym}-${d.padStart(2, "0")}`] = m.days[d].map(slim);
  return o;
}
export function slim(x: ShinkanItem): ShinkanItem {
  const c = x[3] && slimCover(x[3].replace(/_ex=(120x120|200x200)$/, "_ex=300x300"));
  return c === x[3] ? x : [x[0], x[1], x[2], c, x[4], x[5], x[6], x[7]];
}

/** その月の最初の日と最後の日 */
export const monthSpan = (ym: string): [string, string] => [`${ym}-01`, `${ym}-${String(new Date(Date.UTC(+ym.slice(0, 4), +ym.slice(5), 0)).getUTCDate()).padStart(2, "0")}`];

/** start から end までの日付(両端を含む) */
export function datesOf(start: string, end: string): string[] {
  const o: string[] = [];
  for (let t = Date.parse(`${start}T00:00Z`); o.length < 400; t += 86400000) {
    const d = new Date(t).toISOString().slice(0, 10);
    if (d > end) break;
    o.push(d);
  }
  return o;
}

/** 開いて最初に見せる日 = 今日。 今日が発売の無い日なら直前の発売日、それも無ければ最初の発売日(2026-08-27 ユーザ要望の「今日へ」と同じ決め方)。
 *  もう過ぎた月は、月のはじめから見せる */
export function openOn(days: [string, number][], today: string): string {
  const on = days.filter((d) => d[1] > 0);
  const past = days[days.length - 1][0] < today;
  return ((!past && on.filter((d) => d[0] <= today).pop()) || on[0] || days[0])[0];
}

/** 同じ日に3冊以上まとめて出る作品は、表紙の並びでは1枚にする(2〜9巻)。 並び = 表紙の在る本が先・あとは元の順 */
export type Pack = { x: ShinkanItem; n: number; no: string };
export function packs(items: ShinkanItem[]): Pack[] {
  const by = new Map<string, ShinkanItem[]>();
  for (const x of items) by.set(x[0], [...(by.get(x[0]) ?? []), x]);
  const o: Pack[] = [];
  for (const g of by.values()) {
    if (g.length < 3) for (const x of g) o.push({ x, n: 1, no: x[1] ? `${x[1]}巻` : "" });
    else {
      const s = [...g].sort((a, b) => (a[1] ?? 999) - (b[1] ?? 999));
      o.push({ x: s.find((x) => !isTextCover(x[3])) ?? s[0], n: g.length, no: volsLabel(s.flatMap((x) => (x[1] ? [x[1]] : []))) ?? "" });
    }
  }
  return [...o.filter((p) => !isTextCover(p.x[3])), ...o.filter((p) => isTextCover(p.x[3]))];
}

/** Amazon に紙の頁が在る本か(2026-10-15 の決まり = 楽天ブックスの紙の画像が在ること) */
export const onAmazon = (x: ShinkanItem): boolean => !!x[4] && hasRakutenPaper(fullCover(x[3]));
/** 店で探す言葉 */
export const asked = (x: ShinkanItem): string => [x[2], x[1] ? `${x[1]}巻` : "", (x[5] ?? "").split("・")[0]].filter(Boolean).join(" ");
/** レーベルの名前(後ろに付いた巻の番号と、二重に書かれた名前を取る) */
export const labelName = (s: string): string => s.replace(/[\s　]+\d+$/, "").replace(/^(.+)[\s　]+\1(?=[\s　]|$)/, "$1");

/** 分野の札。 作品ごとの分野は、題名の一覧と二重に持たないよう「slug の短い印(5字)+ 分野の1字」をつないで渡す */
export const FIELDS: [string, string, string][] = [["s", "shounen", "少年"], ["f", "shoujo", "少女"], ["m", "seinen", "青年"], ["l", "josei", "女性"], ["k", "kodomo", "児童"]];
function mark(slug: string): string {
  let h = 5381;
  for (let i = 0; i < slug.length; i++) h = (Math.imul(h, 33) ^ slug.charCodeAt(i)) >>> 0;
  return h.toString(36).padStart(7, "0").slice(-5);
}
export function packFields(slugs: Iterable<string>, of: (slug: string) => string | null | undefined): string {
  let o = "";
  for (const s of new Set(slugs)) {
    const f = FIELDS.find((x) => x[1] === of(s));
    if (f) o += mark(s) + f[0];
  }
  return o;
}
export function readFields(s: string): (slug: string) => string | undefined {
  const m = new Map<string, string>();
  for (let i = 0; i < s.length; i += 6) m.set(s.slice(i, i + 5), s[i + 5]);
  return (slug) => m.get(mark(slug));
}
