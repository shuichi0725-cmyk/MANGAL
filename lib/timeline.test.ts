import { describe, expect, it } from "vitest";
import type { Lite } from "./lite";
import { timeline } from "./timeline";

const w = (y: number | undefined, e?: number, v = 5, g?: 1 | 2): Lite => ({ s: `w${y}-${e}-${v}`, t: "題", ...(y ? { y } : {}), ...(e ? { e } : {}), v, ...(g ? { g } : {}) });
const NOW = 2026;
/** 置いた本が同じ段で重ならないか(割合 → px に戻して確かめる) */
function overlaps(ws: Lite[], must: number[], key: "p" | "d", width: number) {
  const t = timeline(ws, must, NOW)!;
  const cw = t[key].cw;
  const W = width - cw;
  const rows = new Map<number, [number, number][]>();
  for (const s of t.spots) {
    const at = s[key];
    if (!at) continue;
    const x = s.x * W;
    const end = Math.max(x + cw, x + s.l * W + (s.go ? cw : 0));
    const list = rows.get(at.r) ?? [];
    list.push([x, Math.min(width, end)]);
    rows.set(at.r, list);
  }
  let bad = 0;
  for (const l of rows.values()) {
    l.sort((a, b) => a[0] - b[0]);
    for (let i = 1; i < l.length; i++) if (l[i][0] < l[i - 1][1] - 0.5) bad++;
  }
  return bad;
}

describe("作者の年表", () => {
  it("年の分かる作品が2作より少ない時は作らない", () => {
    expect(timeline([w(1990)], [], NOW)).toBeNull();
    expect(timeline([w(1990), w(undefined)], [], NOW)).toBeNull();
    expect(timeline([], [], NOW)).toBeNull();
  });

  it("年の無い作品は並べず、番号は渡した並びのまま", () => {
    const t = timeline([w(undefined), w(1990, 1995), w(2000)], [], NOW)!;
    expect(t.spots.map((s) => s.i)).toEqual([1, 2]);
    expect(t.spots[0].x).toBe(0);
  });

  it("同じ段の本は重ならない(スマホ・PC・作品が多い作者も)", () => {
    const many = Array.from({ length: 180 }, (_, i) => w(1950 + (i % 70), 1950 + (i % 70) + (i % 9), 1 + (i % 20)));
    for (const ws of [many, [w(1990, 2020), w(1990, 1991), w(1991, undefined, 3, 1)], [w(2024), w(2024), w(2024)]])
      for (const [k, width] of [["p", 343], ["d", 708]] as const) expect(overlaps(ws, [0, 1], k, width)).toBe(0);
  });

  it("段が多すぎる時は巻数の少ない作品から省き、省いた数を持つ。最初・最長・最新は必ず出す", () => {
    const many = Array.from({ length: 180 }, (_, i) => w(1950 + (i % 70), undefined, 1 + (i % 20)));
    const must = [0, 5, 69];
    const t = timeline(many, must, NOW)!;
    expect(t.p.rows).toBeLessThanOrEqual(7);
    expect(t.d.rows).toBeLessThanOrEqual(6);
    expect(t.p.cut).toBe(many.length - t.spots.filter((s) => s.p).length);
    for (const i of must) expect(t.spots.find((s) => s.i === i)?.p).toBeTruthy();
    // 省いたのは境の巻数までの作品だけ
    const shown = new Set(t.spots.filter((s) => s.p).map((s) => s.i));
    many.forEach((x, i) => { if (!shown.has(i)) expect(x.v!).toBeLessThanOrEqual(t.p.lim); });
  });

  it("連載中は今年まで伸びる", () => {
    const t = timeline([w(2000, undefined, 30, 1), w(2010, 2012)], [], NOW)!;
    const a = t.spots.find((s) => s.i === 0)!;
    expect(a.go).toBe(true);
    expect(a.x + a.l).toBeCloseTo(1, 3);
  });

  it("目盛りは軸の中に収まる", () => {
    for (const ws of [[w(1947), w(2026)], [w(2024), w(2025)], [w(1994), w(2003)]]) {
      const t = timeline(ws, [], NOW)!;
      expect(t.ticks.length).toBeGreaterThan(0);
      expect(t.ticks.length).toBeLessThanOrEqual(8);
      for (const k of t.ticks) expect(k.x >= 0 && k.x < 1).toBe(true);
    }
  });
});
