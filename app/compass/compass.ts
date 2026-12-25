// ★羅針盤の計算(純関数・依頼書 docs/cloud-briefs/magic-shelf-compass.md)。 DOM/React に触らない(vitest で素のまま読めるよう相対 import のみ)。
//   2026-12-25 見直し案の採用で作り直し: 真ん中の1冊のまわりに「束」(同じ作者・同じ雑誌…の本の集まり)を置き、押すとその中の本が広がる。
//   置き場所の計算 = places.ts / 網点の出方 = tones.ts。
import { isAhead, jstToday } from "../../lib/lite";
import type { MangaListItem } from "../../lib/schema";

/** 束の種類。 sim = ジャンルの組が近い / simel = 要素の組が近い */
export type DoorKind = "author" | "mag" | "year" | "elem" | "genre" | "sim" | "simel";
/** 旅路の1歩の種類 = どの束から進んだか。 find = 最初の1冊・題名から選んだ / back = 来た道(古い共有リンクに在る) */
export type StepKind = DoorKind | "find" | "back";

export const COLOR: Record<StepKind | "more", string> = {
  author: "#f2c14e",
  mag: "#4fc28e",
  year: "#c792ff",
  elem: "#6ea8ff",
  genre: "#ff9f5a",
  sim: "#d9f843",
  simel: "#a8e4ff",
  more: "#f2f2ec",
  find: "#8a96a0",
  back: "#8a96a0",
};

/** 輪に出す束の最大数(「ほか」を含む) */
export const RING_MAX = 10;
/** そのうち作者の束。 大勢で描いた本(最大29人)は、残りの作者を「ほか」へ */
export const AUTHORS_MAX = 5;
/** 近い順に段を下げ、この冊数に届いた段で止める(少なすぎず、遠い本だらけにもならない数) */
export const NEAR_MIN = 24;
/** ジャンルの重なり(共通のジャンル ÷ どちらかにあるジャンル)の段 */
export const SIM_TIERS: readonly number[] = [0.75, 0.6, 0.5];
/**
 * 要素の組の重なりの段。 ★要素の少ない本は偶然寄りになる(要素の数の中央値は1)ので、中心の要素が5つ以上の時だけ・候補は要素3つ以上の本だけ。
 */
export const SIMEL_TIERS: readonly number[] = [0.5, 0.4, 0.3, 0.25];
export const SIMEL_MIN_CENTER = 5;
export const SIMEL_MIN_CAND = 3;
/** くじの重み = (1 + 近さ)^WEIGHT_POW。 3 = 近い本がかなり出やすい(2026-09-30 ユーザ裁定)。 ★人気は使わない */
export const WEIGHT_POW = 3;
/**
 * ★隠し要素(2026-10-09 ユーザ発案「見えないけどもってる。それによって近い物が見つけやすい」)。
 *   画面には出さず、近さの点数にだけ足す。 重み = 見えている共通の要素1つ = 1 に対して、隠れている共通分1つ = 0.5。
 *   ファイル(public/data/compass-hidden.v1.json = scripts/_build-compass-hidden.py)が無い時は足す分が 0 = 見えている要素だけで動く。
 */
export const HIDDEN_W = 0.5;
/** 相手の鍵がこの数以下なら、隠れている共通分を割り引かない。 超えた分だけ薄める(proxNear) */
export const HIDDEN_FULL = 8;
/** 作品(slug)ごとの「近さの鍵」の番号 = 見えている要素 + 隠し要素。 語は載っていない(番号だけ) */
export type HiddenMap = Readonly<Record<string, readonly number[]>>;

// ───────────────────────── 逆引き表 ─────────────────────────

/** 索引が届いた時に1回だけ作る。 対象(items)は書影とキャッチがある作品だけ。 */
export type Graph = {
  items: MangaListItem[];
  /** 対象の番号ごとの、重複を除いた要素の数・ジャンルの数(重なり率の計算を速くする) */
  nT: number[];
  nG: number[];
  /** 全作品(対象外も)。 真ん中・旅路の本を引くため。 */
  all: Map<string, MangaListItem>;
  byAuthor: Map<string, number[]>;
  byMag: Map<string, number[]>;
  byYear: Map<number, number[]>;
  byTheme: Map<string, number[]>;
  byGenre: Map<string, number[]>;
  /** 近さの鍵(隠し要素のファイルがある時だけ)。 of = slug → 鍵の番号(全作品)/ by = 鍵の番号 → 対象の本の番号 */
  prox: { of: Map<string, readonly number[]>; by: Map<number, number[]> } | null;
};

function uniq<T>(xs: readonly T[]): T[] {
  return [...new Set(xs)];
}

/** 作者の束に使う名前(重複・空を除く)= authors(作画側)に続けて original_authors(原作者)。
 *  ★2026-11-14 ユーザ裁定「原作者を作者の糸に入れる」: 原作付きの作品から同じ原作者の別作品へ行けるようにする。
 *  相手の本では作画・原作のどちらに名前が在ってもつながる。 */
export function authorNames(m: Pick<MangaListItem, "authors"> & Partial<Pick<MangaListItem, "original_authors">>): string[] {
  const nm = (xs: readonly { name?: string | null }[] | null | undefined) =>
    (xs ?? []).map((a) => (a?.name ?? "").trim()).filter(Boolean);
  return uniq([...nm(m.authors), ...nm(m.original_authors)]);
}

/** 中央の本での呼び名: 原作者の欄にだけ在る名前は「原作」、それ以外は「作者」。 */
export function authorLead(m: Pick<MangaListItem, "authors">, name: string): "作者" | "原作" {
  return (m.authors ?? []).some((a) => (a?.name ?? "").trim() === name) ? "作者" : "原作";
}

function push<K>(map: Map<K, number[]>, k: K, i: number): void {
  const a = map.get(k);
  if (a) a.push(i);
  else map.set(k, [i]);
}

export function isEligible(m: MangaListItem): boolean {
  return !!m.cover && !!m.catch;
}

export function buildGraph(list: readonly MangaListItem[], hidden?: HiddenMap | null): Graph {
  const prox: Graph["prox"] = hidden ? { of: new Map(), by: new Map() } : null;
  const g: Graph = { items: [], nT: [], nG: [], all: new Map(), byAuthor: new Map(), byMag: new Map(), byYear: new Map(), byTheme: new Map(), byGenre: new Map(), prox };
  for (const m of list) {
    g.all.set(m.slug, m);
    // 鍵は「自分の持ち物」だけ読む(slug が constructor 等でも配列以外を拾わない)
    const own = hidden && Object.prototype.hasOwnProperty.call(hidden, m.slug) ? hidden[m.slug] : undefined;
    const ks = Array.isArray(own) && own.length ? uniq(own as readonly number[]) : null;
    if (prox && ks) prox.of.set(m.slug, ks);
    if (!isEligible(m)) continue;
    const i = g.items.length;
    g.items.push(m);
    for (const n of authorNames(m)) push(g.byAuthor, n, i);
    if (m.magazine) push(g.byMag, m.magazine, i);
    if (m.year_started) push(g.byYear, m.year_started, i);
    const ts = uniq(m.themes ?? []);
    const gs = uniq(m.genres ?? []);
    g.nT.push(ts.length);
    g.nG.push(gs.length);
    for (const t of ts) push(g.byTheme, t, i);
    for (const k of gs) push(g.byGenre, k, i);
    if (prox && ks) for (const k of ks) push(prox.by, k, i);
  }
  return g;
}

/** 中央(slug)と対象の各本の「共通の鍵の数」(鍵 = 見えている要素 + 隠し要素)。 隠し要素が無ければ空 */
export function proxCounts(g: Graph, slug: string): Map<number, number> {
  const out = new Map<number, number>();
  const ks = g.prox?.of.get(slug);
  if (!g.prox || !ks) return out;
  for (const k of ks) for (const i of g.prox.by.get(k) ?? []) out.set(i, (out.get(i) ?? 0) + 1);
  return out;
}

/**
 * 中央(slug)から見た近さを返す関数を作る: near(i, sh) = sh + HIDDEN_W × 隠れている共通分 × 割引。
 *   sh = 見えている共通の要素の数(呼ぶ側が数える)。
 *   隠れている共通分 = 鍵の共通数 − sh(鍵は見えている要素も含むので引く。 ファイルが古くて負になる時は 0)。
 *   ★割引 = 鍵の多い本ほど何にでも当たる(実測: ONE PIECE 71個・チェンソーマン 47個・しゅごキャラ! 34個 = どの本の周りにも出た)
 *     ので、相手の鍵が HIDDEN_FULL 個を超えたら、超えた分だけ薄める(× HIDDEN_FULL ÷ 相手の鍵の数)。
 *     見えている共通の要素(sh)は割り引かない。
 * 隠し要素が無ければ near(i, sh) = sh(今までと同じ)。
 */
export function proxNear(g: Graph, slug: string): (i: number, sh: number) => number {
  const all = proxCounts(g, slug);
  if (!g.prox || !all.size) return (_i, sh) => sh;
  const of = g.prox.of;
  return (i, sh) => {
    const hid = (all.get(i) ?? 0) - sh;
    if (hid <= 0) return sh;
    const nI = of.get(g.items[i].slug)?.length ?? 0;
    return sh + HIDDEN_W * hid * Math.min(1, HIDDEN_FULL / Math.max(1, nI));
  };
}

/** 決まった種の乱数。 */
export function rng(seed: string): () => number {
  let a = 0;
  for (const c of seed) a = (a * 31 + c.charCodeAt(0)) | 0;
  return () => {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// ───────────────────────── 束 ─────────────────────────

type Center = Pick<MangaListItem, "slug" | "themes" | "genres">;
/** i = Graph.items の番号 / score = くじの近さ */
export type Item = { i: number; score: number };
export type Door = {
  /** 種類:中身(例 "author:尾田栄一郎" "genre:adventure" "sim")。 頁のURL ?open= にも使う */
  key: string;
  kind: DoorKind;
  /** 作者名・雑誌の鍵・年・要素・ジャンルの鍵(sim・simel は空) */
  value: string;
  /** 真ん中の本で原作者の時だけ */
  lead?: "原作";
  /** この束の本(旅で通った本は入っていない) */
  items: Item[];
  /** 当てはまる本の全部ではなく、真ん中の本に近い本だけに絞ってある */
  cut: boolean;
};

/** 真ん中の本から見た近さ(1冊につき1回だけ数え上げ、全部の束で使い回す) */
function around(g: Graph, c: Center) {
  const n = g.items.length;
  const sh = new Uint8Array(n); // 共通の要素の数
  const gn = new Uint8Array(n); // 共通のジャンルの数
  const themes = uniq(c.themes ?? []);
  const genres = uniq(c.genres ?? []);
  /** 要素・ジャンルを1つでも共有する本(sh・gn が 0 でない本) */
  const withT: number[] = [];
  const withG: number[] = [];
  for (const t of themes) for (const i of g.byTheme.get(t) ?? []) if (!sh[i]++) withT.push(i);
  for (const k of genres) for (const i of g.byGenre.get(k) ?? []) if (!gn[i]++) withG.push(i);
  const near = proxNear(g, c.slug);
  return {
    sh,
    gn,
    themes,
    genres,
    withT,
    withG,
    /** 近さ = 見えている共通の要素の数 + 隠れている共通分(HIDDEN_W) */
    px: (i: number) => near(i, sh[i]),
    /** ジャンルの組の重なり率 */
    jac: (i: number) => (gn[i] ? gn[i] / (genres.length + g.nG[i] - gn[i]) : 0),
  };
}

/** 段の高い順に集め、NEAR_MIN 冊に届いた段で止める(同じ段の本は全部入れる) */
function topTiers(xs: readonly number[], level: (i: number) => number, floor = 0): number[] {
  const cnt: number[] = [];
  for (const i of xs) cnt[level(i)] = (cnt[level(i)] ?? 0) + 1;
  let min = cnt.length;
  for (let k = cnt.length - 1, sum = 0; k >= floor && sum < NEAR_MIN; k--) {
    sum += cnt[k] ?? 0;
    min = k;
  }
  return xs.filter((i) => level(i) >= min);
}

/** 重なり率の段(高い方から)。 NEAR_MIN 冊に届いた段で止める */
function byRate(xs: readonly number[], rate: (i: number) => number, tiers: readonly number[]): number[] {
  let out: number[] = [];
  for (const t of tiers) {
    out = xs.filter((i) => rate(i) >= t - 1e-9);
    if (out.length >= NEAR_MIN) break;
  }
  return out;
}

/**
 * 真ん中の本のまわりの束。 ring = 輪に出す束(上から時計回り)/ more = 入りきらない要素・ジャンル(「ほか」)。
 *   並び(2026-10-06 ユーザ裁定): 作者 → 雑誌 → ジャンル → ジャンルが近い →(ほか)→ 要素が近い → 要素 → 年。
 *   作者・雑誌・年・ジャンルが近いは必ず出し、残りの枠に要素(冊数の多い順)とジャンル(冊数の少ない順 = 特徴的な順)を入れる。
 *   冊数が多い要素・ジャンルは、真ん中の本の「ほかの要素・ジャンル」に多く当てはまる順に段を下げて絞る(cut)。
 */
export function doorsOf(g: Graph, c: MangaListItem, visited: ReadonlySet<string> = new Set()): { ring: Door[]; more: Door[] } {
  const A = around(g, c);
  const { px, jac, sh, gn } = A;
  const ok = (i: number) => g.items[i].slug !== c.slug && !visited.has(g.items[i].slug);
  const door = (kind: DoorKind, value: string, xs: readonly number[], score: (i: number) => number, cut = false, lead?: "原作"): Door => ({
    key: value ? `${kind}:${value}` : kind,
    kind,
    value,
    items: xs.filter(ok).map((i) => ({ i, score: score(i) })),
    cut,
    ...(lead ? { lead } : null),
  });
  const full = (d: Door) => d.items.length > 0;
  const not = (i: number) => g.items[i].slug !== c.slug;

  const people = authorNames(c)
    .map((n) => door("author", n, g.byAuthor.get(n) ?? [], px, false, authorLead(c, n) === "原作" ? "原作" : undefined))
    .filter(full);
  const authors = people.slice(0, AUTHORS_MAX);
  // 雑誌・年は数が多いので、近さ1以上の本だけ
  const some = (kind: "mag" | "year", value: string, all: readonly number[]) => {
    const xs = all.filter((i) => px(i) >= 1);
    return [door(kind, value, xs, px, xs.filter(not).length < all.filter(not).length)].filter(full);
  };
  const mags = c.magazine ? some("mag", c.magazine, g.byMag.get(c.magazine) ?? []) : [];
  const years = c.year_started ? some("year", String(c.year_started), g.byYear.get(c.year_started) ?? []) : [];
  const sims = [door("sim", "", byRate(A.withG.filter(not), jac, SIM_TIERS), (i) => 4 * jac(i) + px(i))].filter(full);
  const simels = [simThemeDoor(g, c, A, door)].filter((d): d is Door => !!d && full(d));

  // 要素・ジャンル。 段 = この札のほかに、いくつ同じ要素・ジャンルを持つか
  const others = A.themes.length + A.genres.length - 1;
  const level = (i: number) => sh[i] + gn[i] - 1;
  const tag = (kind: "elem" | "genre", value: string, list: readonly number[]) => {
    const xs = list.length <= NEAR_MIN || !others ? list : topTiers(list, level);
    return door(kind, value, xs, (i) => px(i) + 4 * jac(i), xs.length < list.length);
  };
  const lists = (keys: readonly string[], by: Map<string, number[]>) =>
    keys.map((k) => ({ k, list: (by.get(k) ?? []).filter(not) })).filter((x) => x.list.length > 0);
  const elems = lists(A.themes, g.byTheme).sort((a, b) => b.list.length - a.list.length).map((x) => tag("elem", x.k, x.list)).filter(full);
  const genres = lists(A.genres, g.byGenre).sort((a, b) => a.list.length - b.list.length).map((x) => tag("genre", x.k, x.list)).filter(full);

  // ★枠の配分は「要素が近い」を数えずに決め、その1枠は要素の枠から譲る(2026-10-06 ユーザ指摘: 込みで割ったらジャンルが「ほか」に押し出された)
  const room0 = Math.max(0, RING_MAX - authors.length - sims.length - mags.length - years.length);
  let nE = elems.length;
  let nG = genres.length;
  if (people.length > AUTHORS_MAX || nE + nG + simels.length > room0) {
    const room = Math.max(0, room0 - 1); // 「ほか」の1枠
    nE = Math.min(elems.length, Math.ceil((room * 3) / 5));
    nG = Math.min(genres.length, room - nE);
    nE = Math.min(elems.length, room - nG);
    if (simels.length) {
      if (nE > 0) nE--;
      else if (nG > 0) nG--;
    }
    // ★「ほか」をいつも輪の真下に置く(2026-10-06 ユーザ指摘)= ほかより前の数が輪の半分になるよう、ジャンルと要素の枠を融通する
    const front = authors.length + mags.length + sims.length;
    let d = Math.floor((front + years.length + simels.length + nE + nG + 1) / 2) - (front + nG);
    for (; d > 0 && nE > 0 && nG < genres.length; d--) nG++, nE--;
    for (; d < 0 && nG > 0 && nE < elems.length; d++) nG--, nE++;
  }
  return {
    ring: [...authors, ...mags, ...genres.slice(0, nG), ...sims, ...simels, ...elems.slice(0, nE), ...years],
    more: [...people.slice(AUTHORS_MAX), ...genres.slice(nG), ...elems.slice(nE)],
  };
}

type MakeDoor = (kind: DoorKind, value: string, xs: readonly number[], score: (i: number) => number, cut?: boolean) => Door;

/** 要素が近い = 要素の組の重なり(共通 ÷ どちらかにある)が大きい本 */
function simThemeDoor(g: Graph, c: Center, A: ReturnType<typeof around>, door: MakeDoor): Door | null {
  // ★見えている要素が5つに満たない本だけ、要素の組を「鍵」(見えている要素 + 隠し要素)で測る(2026-10-09)。
  //   見えている要素が5つ以上の本を鍵で測ると、組が大きくなって重なり率が下がり、かえって減る(らんま1/2 が 12冊 → 3冊)
  const keys = g.prox?.of.get(c.slug);
  const keyed = !!keys && A.themes.length < SIMEL_MIN_CENTER && keys.length >= SIMEL_MIN_CENTER;
  const size = keyed ? keys.length : A.themes.length;
  if (size < SIMEL_MIN_CENTER) return null;
  const all = keyed ? proxCounts(g, c.slug) : null;
  const common = (i: number) => Math.max(all?.get(i) ?? 0, A.sh[i]);
  const sizeOf = (i: number) => (keyed ? Math.max(g.nT[i], g.prox?.of.get(g.items[i].slug)?.length ?? 0) : g.nT[i]);
  const rate = (i: number) => common(i) / (size + sizeOf(i) - common(i));
  const pool = uniq([...(all?.keys() ?? []), ...A.withT]).filter((i) => g.items[i].slug !== c.slug && sizeOf(i) >= SIMEL_MIN_CAND);
  return door("simel", "", byRate(pool, rate, SIMEL_TIERS), (i) => 4 * rate(i) + A.gn[i] * 0.25);
}

// ───────────────────────── くじ と 回 ─────────────────────────

/** くじの点 = 乱数^(1/重み)。 大きい順に並べると、近い本ほど前に来やすい非復元くじになる(Efraimidis–Spirakis) */
const ticket = (it: Item, rand: () => number) => Math.pow(rand(), 1 / Math.pow(1 + Math.max(0, it.score), WEIGHT_POW));

/** 広げた時に1回だけ決める全冊の並び。 回を全部見れば必ず全冊に会う・同じ種なら同じ並び */
export function lottery(items: readonly Item[], rand: () => number): Item[] {
  return items
    .map((it) => ({ it, k: ticket(it, rand) }))
    .sort((a, b) => b.k - a.k)
    .map((x) => x.it);
}

/** lottery の先頭 n 冊だけ(輪の束に見せる表紙用。 並べ替えないので速い) */
export function lotteryTop(items: readonly Item[], rand: () => number, n: number): Item[] {
  const top: { it: Item; k: number }[] = [];
  for (const it of items) {
    const k = ticket(it, rand);
    if (top.length === n && k <= top[n - 1].k) continue;
    let at = top.length;
    while (at > 0 && top[at - 1].k < k) at--;
    top.splice(at, 0, { it, k });
    if (top.length > n) top.pop();
  }
  return top.map((x) => x.it);
}

/** 回の切れ目 = 均等割り(25冊を8冊ずつなら 7+6+6+6)= 最後の回だけ1冊、が無い。 [始まり, 終わり](0始まり・終わりは含まない) */
export function roundRanges(n: number, max: number): [number, number][] {
  if (n <= 0) return [];
  const R = Math.ceil(n / max);
  const base = Math.floor(n / R);
  const extra = n - base * R;
  const out: [number, number][] = [];
  let a = 0;
  for (let k = 0; k < R; k++) {
    const sz = base + (k < extra ? 1 : 0);
    out.push([a, a + sz]);
    a += sz;
  }
  return out;
}

/** 0始まりの回を輪にまわす(最後の次は最初) */
export const wrapRound = (k: number, total: number): number => (total ? ((k % total) + total) % total : 0);

// ───────────────────────── 絞る ─────────────────────────

export type Tags = { themes: string[]; genres: string[] };
export const NO_TAGS: Tags = { themes: [], genres: [] };
export const tagCount = (t: Tags): number => t.themes.length + t.genres.length;

export function hasTags(m: Pick<MangaListItem, "themes" | "genres">, t: Tags): boolean {
  return t.themes.every((x) => (m.themes ?? []).includes(x)) && t.genres.every((x) => (m.genres ?? []).includes(x));
}

/** 絞る札 = 真ん中の本の要素・ジャンルのうち、押すと本の数が変わる物(選んである札は残す)。 n = 押した後の冊数・多い順 */
export function tagChips(g: Graph, d: Door, c: Center, on: Tags): { kind: "elem" | "genre"; value: string; n: number; on: boolean }[] {
  const cur = d.items.filter((x) => hasTags(g.items[x.i], on));
  const make = (kind: "elem" | "genre", keys: readonly string[], picked: readonly string[], of: (m: MangaListItem) => readonly string[]) =>
    uniq(keys)
      .map((value) => ({ kind, value, n: cur.filter((x) => of(g.items[x.i]).includes(value)).length, on: picked.includes(value) }))
      .filter((x) => x.on || (x.n > 0 && x.n < cur.length))
      .sort((a, b) => b.n - a.n);
  return [...make("genre", c.genres ?? [], on.genres, (m) => m.genres ?? []), ...make("elem", c.themes ?? [], on.themes, (m) => m.themes ?? [])];
}

// ───────────────────────── ジャンルを組み替える(ホラー抜きのベルセルク・2026-10-05) ─────────────────────────

export type Regenre = { drop: string[]; add: string[] };
export const NO_REGENRE: Regenre = { drop: [], add: [] };

/** 「ホラー抜き・歴史入り」 */
export function regenreLabel(r: Regenre, name: (key: string) => string = (k) => k): string {
  return [...r.drop.map((k) => `${name(k)}抜き`), ...r.add.map((k) => `${name(k)}入り`)].join("・");
}

/**
 * 組み替えたジャンルに近い本(2026-10-05 ユーザ裁定の測り方):
 *   ① 足したジャンルは必ず持つ・外したジャンルは持たない。
 *   ② 残したジャンルに当てはまる数の多い順に段を下げ、NEAR_MIN 冊に届いた段で止める。
 *      1つも当てはまらない段は、足したジャンルがある時だけ使う(外すだけの時に使うと「無関係な本」になる)。
 */
export function regenreDoor(g: Graph, c: MangaListItem, r: Regenre, visited: ReadonlySet<string> = new Set()): Door | null {
  const kept = uniq(c.genres ?? []).filter((k) => !r.drop.includes(k));
  if ((!r.drop.length && !r.add.length) || !(kept.length + r.add.length)) return null;
  const lv = new Uint8Array(g.items.length);
  for (const k of kept) for (const i of g.byGenre.get(k) ?? []) lv[i]++;
  const xs: number[] = [];
  g.items.forEach((m, i) => {
    const gs = m.genres ?? [];
    if (m.slug === c.slug || visited.has(m.slug) || (!lv[i] && !r.add.length)) return;
    if (r.add.every((k) => gs.includes(k)) && !r.drop.some((k) => gs.includes(k))) xs.push(i);
  });
  const near = topTiers(xs, (i) => lv[i], r.add.length ? 0 : 1);
  if (!near.length) return null;
  const { px } = around(g, c);
  return {
    key: `re:${r.drop.join("+")}|${r.add.join("+")}`,
    kind: "genre",
    value: "",
    items: near.map((i) => ({ i, score: (4 * lv[i]) / Math.max(1, kept.length) + px(i) })),
    cut: near.length < xs.length,
  };
}

// ───────────────────────── 真ん中の本のコマ割り ─────────────────────────
// 題名・キャッチの「長さ・欠け」の判断だけ(見た目は KomaPage.tsx)。

/** 題名コマの文字の大きさ(px)。 短い題は大きく書き文字、長い題(ラノベ原作の長題など)は小さく4行まで */
export function komaTitleSize(title: string): number {
  const n = [...title].length;
  // 列の幅は約160px。 9字の題が2行に収まる大きさまで(10字/行を超える大きさにしない)
  if (n <= 5) return 28;
  if (n <= 9) return 23;
  if (n <= 16) return 19;
  if (n <= 28) return 15;
  return 13;
}

/** 吹き出しの文字の大きさ(px)。 キャッチは約30〜90字 */
export function komaCatchSize(text: string): number {
  const n = [...text].length;
  if (n <= 40) return 12.5;
  if (n <= 70) return 11.5;
  return 10.5;
}

type Vols = Pick<MangaListItem, "status" | "max_edition_volumes" | "total_volumes" | "first_volume_date" | "latest_date">;

/** 巻数の言い方: 完結=全N巻 / それ以外=既刊N巻(いちばん長い版の巻数。 予約の巻まで数えている時は「N巻」) / 1巻がこれから出る本=発売日。 0巻なら出さない */
export function komaVolumes(m: Vols, today = jstToday()): string | null {
  const n = m.max_edition_volumes || m.total_volumes || 0;
  if (!n) return null;
  const [, month, day] = (m.first_volume_date ?? "").split("-").map(Number);
  if (month && (m.first_volume_date as string) > today) return `${month}月${day ? `${day}日` : ""}発売`;
  return m.status === "completed" ? `全${n}巻` : `${isAhead(m.latest_date, today) ? "" : "既刊"}${n}巻`;
}

/** キャッチが無い本の吹き出しのコマ = 書誌から言えることだけのナレーション(作らない・推測しない) */
export function komaNarration(
  m: Vols & Pick<MangaListItem, "year_started" | "magazine">,
  magName: (key: string) => string = (k) => k,
): string {
  const head = m.year_started
    ? m.magazine
      ? `${m.year_started}年、「${magName(m.magazine)}」で連載開始。`
      : `${m.year_started}年に始まった作品。`
    : m.magazine
      ? `「${magName(m.magazine)}」の作品。`
      : "";
  const v = komaVolumes(m);
  return `${head}${v ? `${v}。` : ""}`;
}

// ───────────────────────── 控え(「詳細」へ飛ぶ直前の旅)を使うかの判定(2026-11-17) ─────────────────────────
// 「詳細」を押す時に旅の状態を端末(sessionStorage)へ控え、OS の戻るで帰ってきた時に戻す(2026-09-30)。
// 旧 = 控えがあれば無条件に戻していたので、2つの誤りがあった(2026-11-16 本番で再現):
//   ① 作品頁の羅針盤マーク(/compass?from=別の作品)で開いても、from を無視して前の旅が出た
//   ② 戻る(頁がそのまま生きて帰る = 控えを使わない)の後、羅針盤を開き直すと「詳細を押した時点」の旅に戻った
// 新 = 控えに id を持たせ、控えを書いた頁(履歴の1こま)にも同じ id を印として付ける(MagicCompass.tsx の RESUME_MARK)。
//      開いた頁の印が控えの id と同じ時だけ「戻ってきた」と見て使う。

/** 控えの有効期間(これより古い控えは捨てる) */
export const RESUME_MAX_AGE_MS = 3600_000;
/** use = 旅を戻す / keep = 別の頁の控え(触らず残す = その頁へ戻った時に使う)/ drop = 捨てる */
export type ResumeVerdict = "use" | "keep" | "drop";

/**
 * 控えをどうするか。 rec = 端末から読んだ控え(形は信用しない)/ mark = いま開いた頁の印(無ければ null)/ now = 今の時刻(ms)。
 *   drop: 読めない・id の無い古い形・旅路が空・時刻が無い・期限切れ
 *   use : 印が控えの id と同じ(= 控えを書いた頁そのものへ戻ってきた)
 *   keep: それ以外(= 新しく開いた頁。 控えは別の頁のもの)
 */
export function resumeVerdict(rec: unknown, mark: string | null | undefined, now: number): ResumeVerdict {
  if (!rec || typeof rec !== "object") return "drop";
  const r = rec as { id?: unknown; t?: unknown; path?: unknown };
  if (typeof r.id !== "string" || !r.id) return "drop";
  if (!Array.isArray(r.path) || !r.path.length) return "drop";
  if (typeof r.t !== "number" || !Number.isFinite(r.t) || now - r.t >= RESUME_MAX_AGE_MS) return "drop";
  return mark === r.id ? "use" : "keep";
}
