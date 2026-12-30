import { searchWithTiers } from "./clientSearch";
import { normalizeForSearch } from "./romaji";
import type { MangaListItem } from "./schema";

/**
 * 検索窓の候補(2026-12-30 ユーザ採用)= 打っている間に出す、題名・作者の上位だけ。
 * 探し方と並び(一致の強い順 → 人気順)は、検索の結果と同じ。 話の中身・件数の数え直しはしない = 1文字ごとに回しても軽い。
 * ★外国語の題だけに当たった本は後ろへ(そのままだと「ワン」で SPY×FAMILY が上に来る。 本棚の「足す」= AddBox と同じ考え)。
 */
export function suggest(word: string, items: MangaListItem[], max = 8): MangaListItem[] {
  const w = typed(word);
  if (!w) return [];
  const t = searchWithTiers(w, items, false);
  const hits = items
    .filter((m) => t.has(m.slug))
    .sort((a, b) => t.get(a.slug)! - t.get(b.slug)! || (b.popularity ?? 0) - (a.popularity ?? 0))
    .slice(0, 200); // 題名との照らし合わせは重いので、上位だけ
  const words = w.split(/\s+/).map(normalizeForSearch);
  const far = (m: MangaListItem) => {
    if (t.get(m.slug) !== 2) return false;
    const own = [m.title, m.title_kana ?? "", m.subtitle ?? "", ...m.authors.map((a) => a.name)].map(normalizeForSearch);
    return !words.every((x) => own.some((o) => o.includes(x)));
  };
  const near: MangaListItem[] = [];
  const rest: MangaListItem[] = [];
  for (const m of hits) {
    (far(m) ? rest : near).push(m);
    if (near.length === max) break;
  }
  return [...near, ...rest].slice(0, max);
}

/** 変換の途中の「わんp」の、まだ仮名になっていない英字を外す(そのまま探すと、1打ごとに0件になって候補がちらつく) */
export const typed = (word: string): string => word.trim().replace(/([ぁ-んァ-ヶー])[a-zａ-ｚ]{1,3}$/, "$1");
