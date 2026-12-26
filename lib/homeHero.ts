import { rng } from "../app/compass/compass";
import { slimCover } from "./coverSlim";
import { fit } from "./fit";
import { dayNo, isoOf, type HeroBook } from "./homeDays";
import { liteOf, vols } from "./lite";
import { isTextCover } from "./monthPicks";
import type { MangaListItem } from "./schema";
import type { ShinkanItem } from "./shinkanDates";
import { hookOf } from "./tategaki";

/** ホームの一番上 = 1日8冊(アニメの原作3・新刊3・特集2)。 ★どの本を出すかは くじ(人気では選ばない)。
 *  紹介文の一文を大きく縦に組むので、一文が使える本だけ。 */
export type HeroSource = {
  get: (slug: string) => MangaListItem | undefined;
  /** その日の季の作品と、季の字(秋) */
  anime: (date: string) => { name: string; slugs: readonly string[] };
  /** その日に出る本 */
  out: (date: string) => readonly ShinkanItem[];
  /** その日の特集の作品 */
  feature: (date: string) => readonly string[];
  /** 上の3つで8冊に足りない日に使う本(ふだんは使わない。 作品の少ないテスト環境で要る) */
  rest?: () => readonly string[];
  /** 出さない表紙 */
  ng?: CoverNg;
};

/** 本物の表紙の可変部(文字だけの仮書影は使わない)。 大きさは 300 にそろえる */
export const realCover = (c: string | null | undefined): string | null =>
  c && !isTextCover(c) ? slimCover(c.replace(/_ex=\d+x\d+$/, "_ex=300x300")) : null;

/** ホームに出さない表紙(可変部 → 理由)。 p = 「coming soon」やロゴだけの仮の絵 / k = 肌の色が多い絵 / s = 小さくて引き伸ばすとぼける絵 / m = 目で見て外した絵。
 *  URL では見分けられないので、週次で画像を見て data/home-cover-ng.json に書く(scripts/_gen-home-covers.py)。 */
export type CoverNg = Readonly<Record<string, "p" | "k" | "s" | "m">>;

/** 並べる順 = 種類が続かないように(0 アニメ / 1 新刊 / 2 特集) */
const ORDER = [0, 1, 2, 0, 1, 0, 2, 1];
/** 新刊 = 今日から見て何日の本まで(きのう〜あさって) */
const NEAR = [-1, 0, 1, 2];

/** 日付などの種で決まる くじの順。 ★1冊ずつ番号を引いて並べる = 元の並び順に左右されず、本が1冊増えても減っても、ほかの本の順は変わらない。
 *  (出す表紙は、先に画像を見て確かめておく = scripts/_gen-home-covers.py。 混ぜ直す式だと、少しの違いで全部入れ替わり、見ていない表紙が出る) */
export const lot = <T,>(l: readonly T[], seed: string, key: (x: T) => string): T[] =>
  l.map((x) => ({ x, n: rng(`${seed} ${key(x)}`)() })).sort((a, b) => a.n - b.n).map((o) => o.x);

export function heroBook(m: MangaListItem | undefined, k: string, vol?: ShinkanItem, ng: CoverNg = {}): HeroBook | null {
  // 要素が1つも付いていない本は、中身が確かめられていない = 大きくは出さない
  if (!m || !fit(m) || !m.themes?.length || m.title.length > 30) return null;
  // 2010年より前に出た本の画像は、ほとんどが幅120 = 大きく出すとぼける
  const c = vol || (m.first_volume_date ?? "") >= "2010" ? realCover(vol ? vol[3] : m.cover) : null;
  const h = hookOf(m.catch);
  const w = liteOf(m, { by: true, text: false });
  if (!c || ng[c] || !h || !w.a) return null;
  return { s: m.slug, t: m.title, a: w.a, v: vol?.[1] ? `${vol[1]}巻` : vols(w), c, l: h.l, e: h.e, k, ...(vol?.[1] ? { n: vol[1] } : {}) };
}

export function heroDays(src: HeroSource, base: string, days: number): HeroBook[][] {
  const used = new Set<string>();
  return Array.from({ length: days }, (_, i) => {
    const day = isoOf(dayNo(base) + i);
    const an = src.anime(day);
    const pools: (HeroBook | null)[][] = [
      lot(an.slugs, `hero a ${day}`, (s) => s).map((s) => heroBook(src.get(s), `a${an.name}`, undefined, src.ng)),
      lot(NEAR.map((n) => isoOf(dayNo(day) + n)).flatMap((d) => src.out(d).map((x) => [d, x] as const)), `hero n ${day}`, ([, x]) => `${x[0]} ${x[1]}`).map(([d, x]) =>
        heroBook(src.get(x[0]), `n${d}`, x, src.ng),
      ),
      lot(src.feature(day), `hero f ${day}`, (s) => s).map((s) => heroBook(src.get(s), "f", undefined, src.ng)),
    ];
    const today: HeroBook[] = [];
    const take = (p: number): HeroBook | null => {
      for (let b = pools[p].pop(); b !== undefined; b = pools[p].pop()) if (b && !used.has(b.s)) return b;
      return null;
    };
    let more: string[] | null = null;
    const spare = (): HeroBook | null => {
      more ??= lot(src.rest?.() ?? [], `rest ${day}`, (s) => s);
      for (let s = more.pop(); s !== undefined; s = more.pop()) {
        const b = used.has(s) ? null : heroBook(src.get(s), "z", undefined, src.ng);
        if (b) return b;
      }
      return null;
    };
    for (const p of ORDER) {
      const b = take(p) ?? take((p + 1) % 3) ?? take((p + 2) % 3) ?? spare();
      if (!b) continue;
      today.push(b);
      used.add(b.s);
    }
    return today;
  });
}
