import { defaultCollator, jaCollator } from "./collator";
import type { MangaListItem } from "./schema";

/**
 * 一覧の並べ替え(ListClient から切り出し)。
 *
 * ★切り出しの目的(2026-08-01): 実索引に対する検索スナップショット試験
 * (`lib/searchSnapshot.test.ts`)が「本番と同じ並べ替え」を通すため。
 * 内部にコピーを持つと、テストが緑でも本番だけ壊れる型のドリフトが起きる。
 *
 * ★ここは 2026-08-01 時点の ListClient の挙動をそのまま転写したもの。
 * 変更するとスナップショットに必ず差分が出る(= 意図した変更かを人が確認する)。
 */

export type SortId =
  | "kana" | "year-asc" | "year-desc" | "vols-desc" | "latest-desc" | "popularity"
  // ↓ 一覧表の見出しを押した時だけの並び(2026-12-25 見直し案 14A)。 上の6つの動きは変えていない
  | "kana-desc" | "vols-asc" | "latest-asc" | "author" | "author-desc" | "magazine" | "magazine-desc" | "on" | "done";

export const SORTS: Array<{ id: SortId; label: string }> = [
  { id: "popularity", label: "人気順" },
  { id: "kana", label: "50音順" },
  { id: "year-asc", label: "開始が古い" },
  { id: "year-desc", label: "開始が新しい" },
  { id: "vols-desc", label: "巻数が多い" },
  { id: "latest-desc", label: "最新刊が新しい" },
];

/** 見出しだけの並びの名前(選ぶ欄に、いまの並びを出すため) */
export const HEAD_SORTS: Partial<Record<SortId, string>> = {
  "kana-desc": "50音の逆順", "vols-asc": "巻数が少ない", "latest-asc": "最新刊が古い", author: "著者の50音順", "author-desc": "著者の逆順",
  magazine: "雑誌の50音順", "magazine-desc": "雑誌の逆順", on: "連載中が先", done: "完結が先",
};
export const isSortId = (s: string | null): s is SortId => !!s && (SORTS.some((x) => x.id === s) || Object.hasOwn(HEAD_SORTS, s));

/** 表示・並べ替え共通の巻数(一覧表の「巻数」列と同じ値)。 */
export function volCount(m: MangaListItem): number {
  return m.max_edition_volumes;
}
/** 表示・並べ替え共通の最新刊日(未設定は空文字)。 */
export function latestDate(m: MangaListItem): string {
  return m.latest_date ?? "";
}

/** 文字の列の並べ替え = 空の行は、逆順でも最後 */
function byText(f: (m: MangaListItem) => string, dir: 1 | -1) {
  return (a: MangaListItem, b: MangaListItem) => {
    const x = f(a);
    const y = f(b);
    return x && y ? dir * jaCollator.compare(x, y) : Number(!x) - Number(!y);
  };
}
const byAuthor = (m: MangaListItem) => { const a = m.original_authors?.[0] ?? m.authors?.[0]; return a ? a.kana || a.name : ""; };
const live = (m: MangaListItem) => (m.status === "ongoing" ? 0 : m.status === "hiatus" ? 1 : 2);

/** 並べ替えの比較器。 mag = 雑誌のキー → 名前(雑誌の列だけで使う) */
export function compareBy(sortId: SortId, mag: (key: string) => string = (k) => k): (a: MangaListItem, b: MangaListItem) => number {
  if (sortId === "author" || sortId === "author-desc") return byText(byAuthor, sortId === "author" ? 1 : -1);
  if (sortId === "magazine" || sortId === "magazine-desc") return byText((m) => (m.magazine ? mag(m.magazine) : ""), sortId === "magazine" ? 1 : -1);
  if (sortId === "latest-asc") return byText(latestDate, 1);
  if (sortId === "kana-desc") return byText((m) => m.title_kana || m.title, -1);
  return (a, b) => {
    switch (sortId) {
      case "vols-asc":
        return (volCount(a) || 999) - (volCount(b) || 999);
      case "on":
        return live(a) - live(b);
      case "done":
        return live(b) - live(a);
      case "popularity":
        return (
          (b.popularity ?? 0) - (a.popularity ?? 0) ||
          (b.score ?? 0) - (a.score ?? 0) ||
          // ★共有Collator(2026-08-01): 本番索引は48.5%が popularity 未設定で、
          //   ほぼ全比較がこの文字列比較まで落ちる。localeCompare 都度呼びだと
          //   67k件の並べ替えで実測225ms(=初期表示直後の固まりの主因)。
          jaCollator.compare(a.title_kana, b.title_kana)
        );
      case "year-asc":
        return (a.year_started ?? 9999) - (b.year_started ?? 9999);
      case "year-desc":
        return (b.year_started ?? 0) - (a.year_started ?? 0);
      case "vols-desc":
        return volCount(b) - volCount(a);
      case "latest-desc":
        return defaultCollator.compare(latestDate(b), latestDate(a));
      default:
        return jaCollator.compare(a.title_kana || a.title, b.title_kana || b.title);
    }
  };
}

/**
 * 一覧の行を並べ替える。
 * @param rows      絞り込み済みの行(この配列は破壊しない)
 * @param sortId    有効な並び順(検索中×未タッチなら呼び手が "popularity" を渡す)
 * @param tiers     検索中なら searchWithTiers の結果。null なら tier 整列しない
 * @param sortTouched ユーザが並び順を明示選択したか(true なら tier 整列しない)
 */
export function sortRows(
  rows: MangaListItem[],
  sortId: SortId,
  tiers: Map<string, number> | null,
  sortTouched: boolean,
  mag?: (key: string) => string,
): MangaListItem[] {
  const sorted = [...rows].sort(compareBy(sortId, mag));
  // ★案A(2026-07-23): 検索中×並び順未タッチ → 一致の強い順(同tier内=人気順。安定ソート)
  if (tiers && !sortTouched) {
    sorted.sort((a, b) => (tiers.get(a.slug) ?? 9) - (tiers.get(b.slug) ?? 9));
  }
  return sorted;
}
