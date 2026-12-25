import type { ShelfItem } from "./myShelf";
import type { Volume } from "./schema";

/**
 * 作品頁の「N巻まで読んだ」の印(2026-12-24 見本 1+17 → 2026-12-25 棚の巻に付ける形)。 端末(localStorage)だけに残す。
 * r = 最後に読んだ巻 / e = 版の名前(無い = 先頭の版) / t = 最後に触った時刻。
 * ★マイ本棚(lib/myShelf)には書かない: 「読んだ」と「もってる」は別の記録。 本棚は**最初の値として読むだけ**。
 */
export type VolNote = { r: number; t: number; e?: string };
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
      if (v && num(v.r)) out[k] = { r: v.r, t: num(v.t) ? v.t : 0, ...(typeof v.e === "string" ? { e: v.e } : {}) };
    }
    return out;
  } catch {
    return {};
  }
}

/** 1作品分を書き換えた全体を返す(r=null は消す・古い作品から捨てる)。 e = 先頭の版でない時だけ版の名前 */
export function putNote(book: Book, slug: string, r: number | null, e?: string, now = Date.now()): Book {
  const out = { ...book };
  delete out[slug];
  if (r !== null) out[slug] = { r, t: now, ...(e ? { e } : {}) };
  const keys = Object.keys(out);
  if (keys.length <= MAX_WORKS) return out;
  return Object.fromEntries(Object.entries(out).sort((a, b) => b[1].t - a[1].t).slice(0, MAX_WORKS));
}

/** 読んだ所。 b = 版(頁の並びの何番目か)/ own = 本棚の「もってる」から取った */
export type Mark = { b: number; r: number; own?: boolean };

/** 開いた時の「最後に読んだ巻」= この頁で付けた印。 無ければマイ本棚の「もってる・N巻まで」(新しく触った版)。 */
export function startMark(
  note: VolNote | undefined,
  shelf: ShelfItem[],
  slug: string,
  editions: { label: string; numbers: number[] }[],
): Mark | null {
  const at = (label?: string) => (label ? editions.findIndex((e) => e.label === label) : 0);
  if (note) {
    const b = at(note.e);
    if (editions[b]?.numbers.includes(note.r)) return { b, r: note.r };
  }
  const own = shelf
    .filter((x) => x.slug === slug && x.shelf === "own" && (x.owned ?? 0) > 0 && at(x.edition ?? undefined) >= 0)
    .sort((x, y) => y.updatedAt - x.updatedAt)[0];
  if (!own) return null;
  const b = at(own.edition ?? undefined);
  const r = (editions[b]?.numbers ?? []).filter((n) => n >= 1 && n <= (own.owned ?? 0)).pop();
  return r === undefined ? null : { b, r, own: true };
}

/** 発売前か(日まで分かる時だけ言う)。 today = "YYYY-MM-DD" */
export function isUpcoming(date: string | null | undefined, today: string | null): boolean {
  return !!today && !!date && /^\d{4}-\d{2}-\d{2}$/.test(date) && date > today;
}

/** 巻数 = いちばん大きい整数の巻番号(15.5 などの番外編は数えない)。 */
export function volCount(vols: Volume[]): number {
  return Math.max(0, ...vols.map((v) => v.number).filter((n) => Number.isInteger(n))) || vols.length;
}
