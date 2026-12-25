import { loadListBundle } from "./loadData";
import type { MangaListItem } from "./schema";

/**
 * 「この漫画に近い漫画」(1作だけの作者の頁・2026-12-25 見直し案 11A)= 同じジャンルと要素が多く重なる順。
 * ★人気は使わない(同じ点なら、題名ごとに決まる順 = ビルドのたびに入れ替わらない)。
 * 約1万人の作者の頁で全作品と比べるので、語ごとの作品の表を先に作り、点だけを足していく(1作 1ミリ秒ほど)。
 */
type Table = {
  items: MangaListItem[];
  at: Map<string, number>;
  genres: Map<string, Int32Array>;
  themes: Map<string, Int32Array>;
  /** ジャンル・要素の数で引く分(点の高い順に見るための下ごしらえ) */
  minus: Float32Array;
  tie: Uint32Array;
  score: Float32Array;
  hit: Int32Array;
};
let _t: Table | null = null;

const hash = (s: string) => {
  let h = 0x811c9dc5;
  for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 0x01000193) >>> 0;
  return h;
};

function table(): Table {
  if (_t) return _t;
  // 表紙と紹介文のある作品だけ(薦めた先が空っぽにならない)
  const items = loadListBundle().manga.filter((m) => m.cover && m.catch);
  const g = new Map<string, number[]>();
  const t = new Map<string, number[]>();
  const add = (map: Map<string, number[]>, k: string, i: number) => {
    const l = map.get(k);
    if (l) l.push(i);
    else map.set(k, [i]);
  };
  const minus = new Float32Array(items.length);
  items.forEach((m, i) => {
    for (const k of m.genres ?? []) add(g, k, i);
    for (const k of m.themes ?? []) add(t, k, i);
    minus[i] = 0.25 * (m.genres ?? []).length + 0.15 * (m.themes ?? []).length;
  });
  const pack = (map: Map<string, number[]>) => new Map([...map].map(([k, l]) => [k, Int32Array.from(l)]));
  _t = {
    items,
    at: new Map(items.map((m, i) => [m.slug, i])),
    genres: pack(g),
    themes: pack(t),
    minus,
    tie: Uint32Array.from(items, (m) => hash(m.slug)),
    score: new Float32Array(items.length),
    hit: new Int32Array(items.length),
  };
  return _t;
}

export type Near = { m: MangaListItem; /** 重なった要素とジャンル(表示の名前) */ why: string[] };

export function nearWorks(base: MangaListItem, n: number): Near[] {
  const t = table();
  const { score, hit, minus, tie, items } = t;
  let hits = 0;
  // 重なり1つの点に、重ならなかった分の引き算をあらかじめ戻しておく(点 = 重なり − 相手だけが持つ物)
  const sum = (list: Int32Array | undefined, p: number) => {
    if (!list) return;
    for (let q = 0; q < list.length; q++) {
      const i = list[q];
      if (score[i] === 0) hit[hits++] = i;
      score[i] += p;
    }
  };
  for (const k of base.genres ?? []) sum(t.genres.get(k), 1.25);
  for (const k of base.themes ?? []) sum(t.themes.get(k), 2.35);
  const self = t.at.get(base.slug) ?? -1;
  const best: number[] = [];
  const pt = (i: number) => score[i] - minus[i];
  const less = (a: number, b: number) => pt(a) < pt(b) || (pt(a) === pt(b) && tie[a] > tie[b]);
  for (let q = 0; q < hits; q++) {
    const i = hit[q];
    if (i === self || pt(i) <= 1) continue;
    if (best.length === n && !less(best[n - 1], i)) continue;
    let k = best.length < n ? best.push(i) - 1 : n - 1;
    best[k] = i;
    while (k > 0 && less(best[k - 1], best[k])) {
      [best[k - 1], best[k]] = [best[k], best[k - 1]];
      k--;
    }
  }
  const G = new Map(loadListBundle().genres.map((g) => [g.key, g.name]));
  const bg = new Set(base.genres ?? []);
  const bt = new Set(base.themes ?? []);
  const out = best.map((i) => ({
    m: items[i],
    why: [...(items[i].themes ?? []).filter((x) => bt.has(x)), ...(items[i].genres ?? []).filter((x) => bg.has(x)).map((x) => G.get(x) ?? x)].slice(0, 4),
  }));
  for (let q = 0; q < hits; q++) score[hit[q]] = 0;
  return out;
}
