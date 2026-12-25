import { kanaToRomaji } from "./romaji";

/** 作者の頁のアドレスの元(ローマ字 → a-z0-9 とハイフン)。 割り当ては lib/authors.ts(同じ読みの人は -2, -3…)。 */
export function slugifyRomaji(romaji: string): string {
  return romaji
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");
}
export const keyFromKana = (kana: string): string => slugifyRomaji(kanaToRomaji(kana));

/** よみから作った物と違うアドレスの人だけの表(同じ読みの人など 約800人)。 ビルドの時に作る = app/data/nx/author-keys.v1.json/route.ts */
let _x: Record<string, string> | null = null;
let _p: Promise<void> | null = null;
export function loadAuthorKeys(): Promise<void> {
  return (_p ??= fetch("/data/nx/author-keys.v1.json")
    .then((r) => (r.ok ? r.json() : Promise.reject(new Error(String(r.status)))))
    .then((d: Record<string, string>) => {
      _x = d;
    })
    .catch(() => {
      _p = null; // 次に要る時にもう一度
    }));
}
/** 作者の頁。 表がまだ・よみが無い人は、作者で絞った検索へ */
export function authorHref(name: string, kana?: string | null): string {
  const key = _x ? (_x[name] ?? (kana ? keyFromKana(kana) : "")) : "";
  return key ? `/author/${key}` : `/browse?author=${encodeURIComponent(name)}`;
}
