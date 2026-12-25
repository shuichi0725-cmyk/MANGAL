import { kanaIndex, type KanaIndex } from "./kanaIndex";
import { liteOf, type Lite } from "./lite";
import { loadListBundle, loadTitlesPages } from "./loadData";

/** 題名索引(/titles と /titles/[part] が共有)。
 *  行の分け方と頁の数は data/titles-pages.json(_gen-titles-pages.py)に合わせる = sitemap と食い違わない。
 *  行の中の並びと、表紙・連載の状態は、ここで一覧索引から付ける。 */
let _x: KanaIndex<Lite> | null = null;
export function titlesIndex(): KanaIndex<Lite> {
  if (_x) return _x;
  const tp = loadTitlesPages();
  const at = new Map(loadListBundle().manga.map((m) => [m.slug, m]));
  const list = Object.entries(tp.parts).flatMap(([part, rows]) => {
    const g = part.slice(0, part.lastIndexOf("-"));
    return rows.map(([slug, title, kana, by, y, v]) => {
      const m = at.get(slug);
      const r: Lite = m ? liteOf(m, { by: true, text: false }) : { s: slug, t: title, ...(by ? { a: by } : {}), ...(y ? { y } : {}), ...(v ? { v } : {}) };
      return { g, y: kana || title, r };
    });
  });
  return (_x = kanaIndex(list, tp.page_size || 200, { deep: 100 }));
}
