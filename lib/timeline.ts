import { lastYear, type Lite } from "./lite";

/**
 * 作者の頁の年表(2026-12-25 見直し案 11A)= 作品を「年の軸」に並べる。
 * 横の位置と板の長さは割合で持ち、段だけを スマホ・PC の2通り決めておく
 * = 画面の幅を測らずに済む(サーバ描画のまま動く・開いた後に位置がずれない)。
 */

/** 1つの画面での置き場所。 r = 段 / t = 題名を書く幅(割合)。 t 無し = 題名を書く隙間が無い */
export type Place = { r: number; t?: number };
export type Spot = {
  /** 作品の番号(渡した並びの何番目か) */
  i: number;
  /** 左端(割合)・板の長さ(割合) */
  x: number;
  l: number;
  /** 連載中 = 板の端が薄れる */
  go: boolean;
  /** スマホ・PC(無し = その画面では省いた) */
  p: Place | null;
  d: Place | null;
};
export type Timeline = {
  spots: Spot[];
  /** 縦の点線(年・割合) */
  ticks: { y: number; x: number }[];
  /** 段の数・表紙の幅・省いた作品の巻数の境(この巻数まで省いた)と作品数 */
  p: { rows: number; cw: number; lim: number; cut: number };
  d: { rows: number; cw: number; lim: number; cut: number };
};

type Rec = { i: number; f: number; to: number; go: boolean; v: number };
/** [画面の中身の幅, 段の上限, 表紙の幅]。 幅は、その置き方で見せる一番せまい画面に合わせる */
const PHONE = { w: 343, max: 7, cw: (n: number) => (n > 24 ? 33 : 38) };
const DESK = { w: 708, max: 6, cw: () => 58 };
/** 本と本のすき間 */
const GAP = 5;

function pack(all: Rec[], must: Set<number>, o: typeof PHONE | typeof DESK) {
  for (let lim = 0; ; lim++) {
    const L = all.filter((r) => r.v > lim || must.has(r.i));
    const cw = o.cw(L.length);
    const W = o.w - cw;
    const ends: number[] = [];
    const placed: (Rec & { r: number; x: number; e: number })[] = [];
    for (const r of L) {
      const x = r.f * W;
      const e = Math.min(o.w, Math.max(x + cw, r.to * W + (r.go ? cw : 0)));
      let row = ends.findIndex((v) => v + GAP <= x);
      if (row < 0) row = ends.push(0) - 1;
      ends[row] = e;
      placed.push({ ...r, r: row, x, e });
    }
    if (ends.length > o.max && L.length > must.size) continue;
    const at = new Map<number, Place>();
    for (const p of placed) {
      const next = Math.min(o.w, ...placed.filter((q) => q.r === p.r && q.x > p.x).map((q) => q.x));
      const free = Math.min(p.e + 26, next) - p.x - cw - 9;
      at.set(p.i, free > 44 ? { r: p.r, t: +(free / W).toFixed(4) } : { r: p.r });
    }
    return { at, rows: ends.length, cw, lim, cut: all.length - L.length };
  }
}

/** ws = 年の順の作品。 must = 必ず出す作品(最初・最長・最新)。 年の無い作品は並べない。 */
export function timeline(ws: Lite[], must: number[], now: number): Timeline | null {
  const rows = ws.map((w, i) => ({ w, i })).filter((r) => r.w.y);
  if (rows.length < 2) return null;
  const y0 = Math.min(...rows.map((r) => r.w.y!));
  const y1 = Math.max(...rows.map((r) => lastYear(r.w, now)));
  const n = Math.max(4, y1 - y0 + 1);
  const all: Rec[] = rows
    .map(({ w, i }) => ({ i, f: (w.y! - y0) / n, to: (lastYear(w, now) - y0 + 1) / n, go: w.g === 1, v: w.v ?? 0 }))
    .sort((a, b) => a.f - b.f || b.v - a.v || a.i - b.i);
  const keep = new Set(must);
  const p = pack(all, keep, PHONE);
  const d = pack(all, keep, DESK);
  const spots = all
    .map((r) => ({ i: r.i, x: +r.f.toFixed(4), l: +(r.to - r.f).toFixed(4), go: r.go, p: p.at.get(r.i) ?? null, d: d.at.get(r.i) ?? null }))
    .filter((s) => s.p || s.d);
  // 目盛り = 文字が重ならない間隔(年・2年・5年・10年…)
  const px = (PHONE.w - 38) / n;
  const step = [1, 2, 5, 10, 20, 50].find((s) => s * px >= 46) ?? 50;
  const ticks: Timeline["ticks"] = [];
  for (let y = Math.ceil(y0 / step) * step; y < y0 + n; y += step) ticks.push({ y, x: +((y - y0) / n).toFixed(4) });
  return { spots, ticks, p: { rows: p.rows, cw: p.cw, lim: p.lim, cut: p.cut }, d: { rows: d.rows, cw: d.cw, lim: d.lim, cut: d.cut } };
}
