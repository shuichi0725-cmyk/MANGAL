import type { Manga } from "@/lib/schema";
import { creditNames } from "./format";

/** 作品頁の題・説明文(検索結果に出る文)と構造化データの部品(2026-12-22)。 */

type Names = Pick<Manga, "authors" | "original_authors">;

/** 巻書誌の役割語が人名として入ってしまった物(「企画」=30頁)。 検索結果の題には出さない。 */
const NOT_A_NAME = new Set(["企画", "原作", "原案", "監修", "協力", "脚本", "作画", "漫画"]);
const names = (list?: ReadonlyArray<{ name: string }> | null) =>
  creditNames({ authors: list }).filter((n) => !NOT_A_NAME.has(n));

/** 原作者(作画と同じ人は除く) */
export function seoOriginals(m: Names): string[] {
  const art = new Set(names(m.authors));
  return names(m.original_authors).filter((n) => !art.has(n));
}

/** 構造化データの author = 原作者 → 作画 */
export function seoAllAuthors(m: Names): string[] {
  return [...seoOriginals(m), ...names(m.authors)];
}

/** 頁の題に出す著者(2名まで)。 ★原作者がいる作品は「原作の1人目・作画の1人目」=
 *  原作者が2名以上でも作画の名前が題から消えないようにする(勇者シリーズ=矢立肇・富野由悠季ほか)。 */
export function seoTitleAuthors(m: Names): string {
  const orig = seoOriginals(m);
  const art = names(m.authors);
  const all = [...orig, ...art];
  const shown = orig.length && art.length ? [orig[0], art[0]] : all.slice(0, 2);
  return `${shown.join("・")}${all.length > shown.length ? "ほか" : ""}`;
}

/** 「最新刊20巻は2026年12月22日発売。」
 *  ★「発売予定」は書かない: 頁は中身が変わった時しか作り直さないので、発売日を過ぎても「予定」のまま残る
 *    (2026-12-22 本番で実測)。 「発売」なら前でも後でも正しい。 日まで分からない時は文ごと出さない。 */
export function releaseSentence(completed: boolean, n: number, date: string): string {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(date);
  if (!m) return "";
  return `${completed ? "最終巻" : "最新刊"}${n}巻は${Number(m[1])}年${Number(m[2])}月${Number(m[3])}日発売。`;
}
