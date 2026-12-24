import type { ShelfItem } from "./myShelf";
import type { Edition, Volume } from "./schema";

/**
 * 作品頁の「続きを読む」が覚えておく物(2026-12-24・見本 1+17)。 端末(localStorage)だけに残す。
 * r = 最後に読んだ巻 / t = 最後に触った時刻。
 * ★マイ本棚(lib/myShelf)には書かない: 「読んだ」と「もってる」は別の記録。 本棚は**最初の値として読むだけ**。
 */
export type VolNote = { r: number; t: number };
type Book = Record<string, VolNote>;

export const NOTES_KEY = "mangal:vol-notes:v1";
export const STORE_KEY = "mangal:store:v1";
const MAX_WORKS = 400;

const num = (x: unknown): x is number => typeof x === "number" && Number.isFinite(x);

export function parseNotes(raw: string | null): Book {
  if (!raw) return {};
  try {
    const j = JSON.parse(raw) as unknown;
    if (!j || typeof j !== "object" || Array.isArray(j)) return {};
    const out: Book = {};
    for (const [k, v] of Object.entries(j as Record<string, Partial<VolNote> | null>)) {
      if (v && num(v.r)) out[k] = { r: v.r, t: num(v.t) ? v.t : 0 };
    }
    return out;
  } catch {
    return {};
  }
}

/** 1作品分を書き換えた全体を返す(r=null は消す・古い作品から捨てる)。 */
export function putNote(book: Book, slug: string, r: number | null, now = Date.now()): Book {
  const out = { ...book };
  delete out[slug];
  if (r !== null) out[slug] = { r, t: now };
  const keys = Object.keys(out);
  if (keys.length <= MAX_WORKS) return out;
  return Object.fromEntries(Object.entries(out).sort((a, b) => b[1].t - a[1].t).slice(0, MAX_WORKS));
}

/** 開いた時の「最後に読んだ巻」= この頁で付けた印。 無ければマイ本棚の「もってる・N巻まで」。 */
export function startNote(
  note: VolNote | undefined,
  shelf: ShelfItem[],
  slug: string,
  edition: string,
  numbers: number[],
): number | null {
  if (note && numbers.includes(note.r)) return note.r;
  const s = shelf.find((x) => x.slug === slug && x.shelf === "own" && (x.owned ?? 0) > 0 && (!x.edition || x.edition === edition));
  return numbers.filter((n) => n >= 1 && n <= (s?.owned ?? 0)).pop() ?? null;
}

/** 発売前か(日まで分かる時だけ言う)。 today = "YYYY-MM-DD" */
export function isUpcoming(date: string | null | undefined, today: string | null): boolean {
  return !!today && !!date && /^\d{4}-\d{2}-\d{2}$/.test(date) && date > today;
}

/** 舞台(頁の上の表紙)に使う巻。 刷が複数ある版は「全巻に ISBN がある最古の刷」、その刷に書影が無ければ書影のある刷。 */
export function stageVolumes(ed: Edition): Volume[] {
  const vers = ed.versions;
  if (!vers || vers.length < 2) return ed.volumes;
  const full = (vs: Volume[]) => vs.every((v) => v.isbn13 || v.asin || v.kindle_asin);
  const pics = (vs: Volume[]) => vs.filter((v) => v.cover_url).length;
  const base = (vers.find((v) => full(v.volumes)) ?? vers[0]).volumes;
  if (pics(base) > 0) return base;
  return vers.map((v) => v.volumes).find((vs) => pics(vs) > 0) ?? base;
}

/** 「全14巻で完結」。 巻数 = いちばん大きい整数の巻番号(15.5 などの番外編は数えない)。 */
export function volCount(vols: Volume[]): number {
  return Math.max(0, ...vols.map((v) => v.number).filter((n) => Number.isInteger(n))) || vols.length;
}
export function volCountText(vols: Volume[], status: "ongoing" | "completed" | "hiatus"): string {
  const n = volCount(vols);
  if (status === "completed") return n === 1 ? "1巻完結" : `全${n}巻で完結`;
  return `既刊${n}巻・${status === "hiatus" ? "休載中" : "連載中"}`;
}
