import { termMatcher } from "./clientSearch";
import { nowMs, perfDiag, since } from "./perfDiag";
import { normalizeForSearch } from "./romaji";
import type { MangaListItem } from "./schema";

/**
 * 話の中身で探す(2026-12-25 見直し案 12A)= 紹介文と要素に、探す言葉が全部ある作品。
 * 題名・作者の検索(lib/clientSearch.ts)を出し終えた後に、別の仕事として動かす
 * = 今までの検索の速さは変えない(実測: 全7万作で 今の6〜8ミリ秒に 11〜27ミリ秒を足すだけ・通信は0)。
 *
 * ★読むのは一覧と一緒に届いている紹介文と要素だけ(あらすじ全文は読まない = 通信が8〜14倍・固まりが出る)。
 * ★並び = 当たりの数(紹介文に在れば1・要素に在れば1を、言葉ごとに足す) → 巻数。 人気は使わない。
 */

/** 書いたまま・ひらがな・カタカナの3通り(紹介文は元の文字のままなので、探す側をそろえる)。 */
export function wordForms(w: string): string[] {
  const t = w.normalize("NFKC");
  const hira = t.replace(/[ァ-ヶ]/g, (c) => String.fromCharCode(c.charCodeAt(0) - 0x60));
  const kata = t.replace(/[ぁ-ゖ]/g, (c) => String.fromCharCode(c.charCodeAt(0) + 0x60));
  return [...new Set([t, hira, kata])];
}
/** 1文字の かな・英数字 は、どの紹介文にも出てくるので探さない(漢字1文字は探す)。 */
const tooShort = (w: string) => [...w].length < 2 && !/[一-龯々]/.test(w);

export const storyWords = (query: string): string[] => query.trim().split(/[\s　]+/).filter(Boolean);

let _themes: { of: MangaListItem[]; list: [string, string][] } | null = null;
/** 一覧に出てくる要素の名前(約640種)と、照合用の形。 */
function themeNames(items: MangaListItem[]): [string, string][] {
  if (_themes?.of !== items) {
    const set = new Set<string>();
    for (const m of items) if (m.themes) for (const t of m.themes) set.add(t);
    _themes = { of: items, list: [...set].map((t) => [t, normalizeForSearch(t)]) };
  }
  return _themes.list;
}

type Genres = readonly { key: string; name: string }[];
let _last: { q: string; of: MangaListItem[]; out: Map<string, number> } | null = null;

/**
 * @returns slug → 当たりの数。 題名・作者で当たる作品も入る(使う側で分ける)。
 * ★紹介文が届いてから呼ぶ(同じ一覧・同じ言葉なら前の結果を返すので、届く前に呼ぶと数え直されない)。
 */
export function storySearch(query: string, items: MangaListItem[], genres: Genres = []): Map<string, number> {
  if (_last && _last.q === query && _last.of === items) return _last.out;
  const t0 = nowMs();
  const out = new Map<string, number>();
  const words = storyWords(query);
  if (words.length && !words.some(tooShort)) {
    const themes = themeNames(items);
    const terms = words.map((w) => {
      const q = normalizeForSearch(w);
      return {
        forms: wordForms(w),
        themes: new Set(q ? themes.filter(([, n]) => n.includes(q)).map(([t]) => t) : []),
        // 2つ目からの言葉は、題名・作者・ジャンルに当たるだけでもよい(「高橋留美子 不老不死」「野球 教師」)
        genres: new Set(q && words.length > 1 ? genres.filter((g) => normalizeForSearch(g.name).includes(q)).map((g) => g.key) : []),
        title: words.length > 1 ? termMatcher(w, items) : null,
      };
    });
    for (let i = 0; i < items.length; i++) {
      const m = items[i];
      const text = m.catch;
      let n = 0;
      for (const t of terms) {
        const hit = Number(!!text && t.forms.some((f) => text.includes(f))) + Number(t.themes.size > 0 && !!m.themes?.some((x) => t.themes.has(x)));
        if (!hit && !(t.genres.size && m.genres.some((x) => t.genres.has(x))) && !t.title?.(i)) {
          n = 0;
          break;
        }
        n += hit;
      }
      if (n) out.set(m.slug, n);
    }
  }
  _last = { q: query, of: items, out };
  perfDiag.storyMs = since(t0);
  perfDiag.storyHits = out.size;
  return out;
}
/** もう数え終わっていれば、その結果(戻ってきた時に、開いた瞬間から同じ並びを出すため) */
export const peekStory = (query: string, items: MangaListItem[]): Map<string, number> | null =>
  _last && _last.q === query && _last.of === items ? _last.out : null;

/** 並び = 当たりの多い順 → 巻数の多い順(元の並びを変えない) */
export function byStory(hits: Map<string, number>, list: MangaListItem[]): MangaListItem[] {
  return [...list].sort((a, b) => (hits.get(b.slug) ?? 0) - (hits.get(a.slug) ?? 0) || (b.max_edition_volumes || 0) - (a.max_edition_volumes || 0));
}

/** 紹介文を、当たった言葉とそれ以外に分ける(当たった言葉に色を付ける)。 */
export function markStory(text: string, query: string): { t: string; on: boolean }[] {
  const forms = storyWords(query).filter((w) => !tooShort(w)).flatMap(wordForms).sort((a, b) => b.length - a.length);
  if (!forms.length) return [{ t: text, on: false }];
  const re = new RegExp(`(${[...new Set(forms)].map((f) => f.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|")})`, "g");
  return text.split(re).map((t, i) => ({ t, on: i % 2 === 1 })).filter((x) => x.t);
}
/** 紹介文に無い言葉が、どの要素に当たったか(出てきた理由の説明) */
export function hitThemes(m: MangaListItem, query: string): string[] {
  const qs = storyWords(query).filter((w) => !wordForms(w).some((f) => m.catch?.includes(f))).map(normalizeForSearch).filter(Boolean);
  return (m.themes ?? []).filter((t) => qs.some((q) => normalizeForSearch(t).includes(q)));
}
