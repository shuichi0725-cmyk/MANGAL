import { describe, expect, it } from "vitest";
import { byAngle, dialSize, geoOf, heading, perRound, ringSpots, scatter, shapeOf, TALL, yearRows, type Geo, type Pt } from "./places";

// 舞台の大きさ(画面から見出し・下の札・右の欄を引いた後)
const PHONES = [geoOf(360, 420, "tall"), geoOf(390, 470, "tall"), geoOf(412, 560, "tall"), geoOf(430, 700, "tall"), geoOf(820, 900, "tall")];
const SIDES = [geoOf(367, 280, "side"), geoOf(440, 294, "side"), geoOf(544, 344, "side"), geoOf(660, 380, "side")];
const PCS = [geoOf(652, 560, "wide"), geoOf(994, 594, "wide"), geoOf(1068, 700, "wide"), geoOf(1548, 1000, "wide")];
const ALL = [...PHONES, ...SIDES, ...PCS];
const inside = (p: Pt, w: number, h: number, g: Geo) => p.x - w / 2 >= -0.5 && p.x + w / 2 <= g.W + 0.5 && p.y - h / 2 >= -0.5 && p.y + h / 2 <= g.H + 0.5;
const hit = (a: Pt, b: Pt, w: number, h: number) => Math.abs(a.x - b.x) < w - 0.5 && Math.abs(a.y - b.y) < h - 0.5;

describe("束の輪", () => {
  it("1〜10本: 舞台からはみ出さない・束どうしが重ならない・1本目は真上", () => {
    for (const g of ALL)
      for (let n = 1; n <= (g.wide ? 9 : 10); n++) {
        const S = ringSpots(n, !g.wide && n === 10 ? 5 : -1, g);
        expect(S.filter(Boolean)).toHaveLength(n);
        expect(Math.abs(S[0].x - g.CX)).toBeLessThan(1);
        expect(S[0].y).toBeLessThan(g.CY);
        const h = S[0].bw * TALL + (g.wide ? 0 : 34);
        for (const s of S) expect(inside(s, s.bw, h, g), `${g.W}x${g.H} ${n}本`).toBe(true);
        for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) expect(hit(S[i], S[j], S[i].bw, h), `${g.W}x${g.H} ${n}本 ${i}と${j}`).toBe(false);
      }
  });
  it("「ほか」はスマホではいつも真下", () => {
    for (const g of [...PHONES, ...SIDES])
      for (const [n, more] of [[10, 5], [9, 4], [7, 3], [6, 5]]) {
        const s = ringSpots(n, more, g)[more];
        expect(Math.abs(s.x - g.CX)).toBeLessThan(1);
        expect(s.y).toBeGreaterThan(g.CY);
      }
  });
  it("指の向きに一番近い束を選ぶ・針の角度は真上が0", () => {
    const g = PHONES[1];
    const S = ringSpots(8, -1, g);
    S.forEach((s, i) => expect(byAngle(S, g, { x: g.CX + (s.x - g.CX) * 0.4, y: g.CY + (s.y - g.CY) * 0.4 })).toBe(i));
    expect(heading({ x: g.CX, y: 0 }, g)).toBeCloseTo(0);
    expect(heading({ x: g.W, y: g.CY }, g)).toBeCloseTo(90);
    expect(byAngle([], g, { x: 0, y: 0 })).toBeNull();
  });
});

describe("広げた本", () => {
  it("散らす: 全部出る・舞台の中・本と題名が重ならない・方位盤にかからない", () => {
    for (const g of ALL)
      for (const n of [1, 2, 5, perRound(g)]) {
        const { w, at } = scatter(n, `種${n}`, g);
        const h = w * TALL + (g.wide ? 40 : 33);
        expect(at).toHaveLength(n);
        expect(w).toBeGreaterThanOrEqual(g.wide ? 60 : 40);
        const { R } = dialSize(g, true);
        for (const p of at) {
          expect(inside(p, w, h, g), `${g.W}x${g.H} ${n}冊`).toBe(true);
          expect(Math.abs(p.x - g.CX) >= R + w / 2 || Math.abs(p.y - g.CY) >= R + h / 2).toBe(true);
          // 輪の下の「何回目か」の札にもかからない
          expect(p.y < g.CY || Math.abs(p.x - g.CX) >= 35 + w / 2 || p.y - h / 2 >= g.CY + R + 13).toBe(true);
        }
        for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) expect(hit(at[i], at[j], w, h)).toBe(false);
      }
  });
  it("散らす: 同じ種なら同じ置き方・種が変われば変わる", () => {
    const g = PHONES[1];
    expect(scatter(8, "a", g)).toEqual(scatter(8, "a", g));
    expect(scatter(8, "a", g)).not.toEqual(scatter(8, "b", g));
  });
  it("スマホは画面の高さによらず、1回8冊", () => {
    for (const g of [...PHONES, ...SIDES]) expect(perRound(g)).toBe(8);
  });
  it("年の順: 左上から右下へ・舞台の中・重ならない・方位盤にかからない", () => {
    for (const g of [...ALL, geoOf(393, 552, "tall"), geoOf(393, 600, "tall"), geoOf(360, 640, "tall")])
      for (let n = 1; n <= perRound(g); n++) {
        const { w, at } = yearRows(n, g);
        const h = w * TALL + (g.wide ? 40 : 33) + 18;
        expect(at).toHaveLength(n);
        for (const p of at) expect(inside(p, w, h, g), `${g.W}x${g.H} ${n}冊`).toBe(true);
        const { R } = dialSize(g, true);
        for (const p of at) expect(Math.abs(p.x - g.CX) >= R + w / 2 || Math.abs(p.y - g.CY) >= R + h / 2, `${g.W}x${g.H} ${n}冊が方位盤に重なる`).toBe(true);
        for (let i = 1; i < n; i++) expect(at[i].y > at[i - 1].y || at[i].x > at[i - 1].x).toBe(true);
        for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) expect(hit(at[i], at[j], w, h)).toBe(false);
      }
  });
  it("画面の形: PC の横長・横向きのスマホ・縦", () => {
    const of = (...xs: [number, number][]) => xs.map(([w, h]) => shapeOf(w, h));
    expect(of([1366, 650], [900, 700], [1024, 600])).toEqual(["wide", "wide", "wide"]);
    expect(of([740, 340], [667, 330], [932, 380])).toEqual(["side", "side", "side"]);
    expect(of([390, 844], [1024, 1366], [820, 1180], [899, 600], [568, 270])).toEqual(["tall", "tall", "tall", "tall", "tall"]);
  });
});
