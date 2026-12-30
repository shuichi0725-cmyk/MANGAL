// ★羅針盤の置き場所(純関数)。 座標は舞台(方位盤を置く四角)の左上が 0,0。
//   スマホ = 真上から時計回りに3列(左・真ん中・右)/ PC = だ円。 広げた本 = 重ならないように散らす(同じ種なら同じ置き方)。
import { rng } from "./compass";

/** 画面の形: tall = スマホ(札は下)/ side = 横向きのスマホ(札は右。 束と本の大きさはスマホのまま)/ wide = PC の横長(右に札と一覧) */
export type Shape = "tall" | "side" | "wide";
export type Geo = {
  shape: Shape;
  /** = shape が wide */
  wide: boolean;
  W: number;
  H: number;
  /** 方位盤の中心 */
  CX: number;
  CY: number;
  /** 本を置かない下の空き(縦のスマホ = 道具の列) */
  foot: number;
};
export type Pt = { x: number; y: number };

export const shapeOf = (w: number, h: number): Shape => (h < 520 ? (w >= 640 ? "side" : "tall") : w >= 900 && w > h * 1.05 ? "wide" : "tall");
/** 縦のスマホは、下の道具の列(48px)の分だけ中心を上へ */
export const geoOf = (W: number, H: number, shape: Shape): Geo => ({ shape, wide: shape === "wide", W, H, CX: W / 2, CY: (H - (shape === "tall" ? 48 : 0)) / 2, foot: shape === "tall" ? 54 : shape === "side" ? 6 : 14 });
/** 方位盤の半径と、真ん中の本の幅 */
export function dialSize(g: Geo, spread: boolean): { R: number; cw: number } {
  if (g.wide) return spread ? { R: 92, cw: 84 } : { R: 116, cw: 112 };
  if (spread) return { R: 62, cw: 58 };
  const R = Math.min(90, g.W * 0.226, (g.H - g.foot) * 0.21);
  return { R, cw: R * 0.94 };
}
/** 1回に広げる冊数 */
export const perRound = (g: Geo): number => (g.wide ? (g.W * g.H > 640000 ? 16 : 14) : 8);
/** 書影の高さ ÷ 幅 */
export const TALL = 1.42;

// ───────────────────────── 束の輪 ─────────────────────────

/** bw = 束の書影の幅 / lw = 名札の幅の上限 / side = PC で名札を置く側 / a = 中心から見た角度(ラジアン) */
export type Spot = Pt & { bw: number; lw: number; side?: "l" | "r"; a: number };

/** n 本の束の置き場所(真上から時計回り)。 more = 「ほか」の番号(無ければ -1)= スマホではいつも真下 */
export function ringSpots(n: number, more: number, g: Geo): Spot[] {
  const { W, H, CX, CY } = g;
  if (!n) return [];
  const spot = (x: number, y: number, bw: number, lw: number, side?: "l" | "r"): Spot => ({ x, y, bw, lw, a: Math.atan2(y - CY, x - CX), ...(side ? { side } : null) });
  if (g.wide) {
    const k = Math.min(1.25, Math.max(1, W / 1000));
    const rx = Math.min(W / 2 - 165, 430 * k);
    const ry = H / 2 - 74;
    return Array.from({ length: n }, (_, i) => {
      const t = ((-90 + (360 * i) / n) * Math.PI) / 180;
      const x = CX + rx * Math.cos(t);
      return spot(x, CY + ry * Math.sin(t), (n > 9 ? 70 : 76) * k, 150, x < CX - 30 ? "l" : "r");
    });
  }
  const top = 6;
  const bottom = H - g.foot;
  const rest = Array.from({ length: n }, (_, i) => i).filter((i) => i !== more);
  const first = rest.shift();
  // 真下 = 「ほか」。 無くて残りが奇数なら、真ん中の順番の束
  const last = more >= 0 ? more : rest.length % 2 ? rest.splice(Math.floor(rest.length / 2), 1)[0] : -1;
  const right = rest.slice(0, Math.ceil(rest.length / 2));
  const left = rest.slice(right.length).reverse(); // 左は下から上へ回るので、置く時は上からに直す
  const rowH = (bottom - top) / Math.max(3, right.length);
  const bh = Math.max(30, Math.min(n <= 5 ? 112 : 94, rowH - 36));
  const bw = bh / TALL;
  const y0 = top + (bh + 34) / 2;
  const y1 = bottom - (bh + 34) / 2;
  const cx = Math.max(56, W * 0.163);
  const out: Spot[] = [];
  if (first !== undefined) out[first] = spot(CX, y0, bw, 132);
  if (last >= 0) out[last] = spot(CX, y1, bw, 132);
  const column = (L: number[], x: number) =>
    L.forEach((i, j) => {
      const q = L.length === 1 ? 0.5 : L.length === 2 ? 0.2 + 0.6 * j : j / (L.length - 1);
      out[i] = spot(x, y0 + (y1 - y0) * q, bw, 116);
    });
  column(right, W - cx);
  column(left, cx);
  return out;
}

// ───────────────────────── 広げた本 ─────────────────────────

/** 書影の下に付く題名(2行)の高さ */
const titleH = (g: Geo) => (g.wide ? 40 : 33);

/** 年の順 = 左上から右下へ2段。 各本の上に年が付く */
export function yearRows(n: number, g: Geo): { w: number; at: Pt[] } {
  const { wide, W, H, CX, CY } = g;
  const { R } = dialSize(g, true);
  const top = wide ? 14 : 6;
  const bottom = H - g.foot;
  if (g.shape === "side") {
    // 背が低い = 方位盤の左右に2冊ずつ
    const rows = n > 4 ? 2 : 1;
    const w = Math.max(26, Math.min(104, (CX - R - 34) / 2, ((bottom - top) / rows - titleH(g) - 18) / TALL));
    const h = w * TALL + titleH(g) + 18;
    const at = Array.from({ length: n }, (_, i) => {
      const r = Math.floor(i / 4);
      const left = Math.ceil(Math.min(4, n - r * 4) / 2);
      const j = (i % 4) - left + 0.5; // 左 = -1.5・-0.5 / 右 = 0.5・1.5
      return { x: CX + Math.sign(j) * (R + 8) + j * (w + 12), y: rows === 1 ? CY : r ? bottom - h / 2 : top + h / 2 };
    });
    return { w, at };
  }
  const cols = Math.ceil(n / 2); // ★必ず2段まで。 3段にすると真ん中の段が方位盤に重なる(2026-12-30 本番で9冊の時に出た)
  const rows = Math.max(1, Math.ceil(n / cols));
  const gap = wide ? 26 : 12; // 下の w の 12 = 「何回目か」の札にかからないように空ける分
  const extra = titleH(g) + 18; // 題名と年
  const w = Math.max(26, Math.min(wide ? 132 : 104, (W - 20 - gap * (cols - 1)) / cols, ((bottom - top) / 2 - extra - (R + 12)) / TALL));
  const h = w * TALL + extra;
  const at = Array.from({ length: n }, (_, i) => {
    const r = Math.floor(i / cols);
    const inRow = r === rows - 1 ? n - r * cols : cols;
    // 背の低いスマホ = 本が小さい。 左右に広げて、題名の幅を取り「何回目か」の札をよける
    const j = (i % cols) - Math.ceil(inRow / 2) + 0.5;
    const x = !wide && w < 40 ? Math.sign(j) * 20 + j * 70 : ((i % cols) - (inRow - 1) / 2) * (w + gap);
    return { x: CX + x, y: r === 0 ? top + h / 2 : bottom - h / 2 };
  });
  return { w, at };
}

/** 散らす = 方位盤と重ならず、本どうし(題名も)も重ならない所へ。 入る中でいちばん大きい幅を選ぶ */
export function scatter(n: number, seed: string, g: Geo): { w: number; at: Pt[] } {
  const { wide, W, H, CX, CY } = g;
  const th = titleH(g);
  const { R } = dialSize(g, true);
  const hole = R * 2 + (wide ? 24 : 6);
  const top = wide ? 14 : 6;
  const bottom = H - g.foot;
  const tryAt = (w: number, k: number): Pt[] | null => {
    const r = rng(`${seed}:${w}:${k}`);
    const h = w * TALL + th;
    const gap = Math.max(5, w * 0.09);
    const at: Pt[] = [];
    for (let i = 0; i < n; i++) {
      let best: Pt | null = null;
      let far = -Infinity;
      // 30か所の候補から選ぶ。 PC は3冊に1冊だけ広い所・ほかは寄せる(= 均等に並ばず、散らばって見える)
      for (let c = 0, found = 0; c < 400 && found < 30; c++) {
        const x = 7 + w / 2 + r() * (W - 14 - w);
        const y = top + h / 2 + r() * (bottom - top - h);
        const onDial = Math.abs(x - CX) < (hole + w) / 2 + 2 && Math.abs(y - CY) < (hole + h) / 2 + 2;
        // 輪の下の縁の「何回目か」の札(幅70・縁から15px 下まで)
        const onRound = Math.abs(x - CX) < (70 + w) / 2 && y > CY && y - h / 2 < CY + R + 15;
        if (onDial || onRound || at.some((q) => Math.abs(q.x - x) < w + gap + 8 && Math.abs(q.y - y) < h + gap)) continue;
        found++;
        let d = Math.hypot((x - CX) / w, (y - CY) / h) * 0.9;
        for (const q of at) d = Math.min(d, Math.hypot((q.x - x) / w, (q.y - y) / h));
        if (!wide || i % 3) d = -d;
        if (d > far) {
          far = d;
          best = { x, y };
        }
      }
      if (!best) return null;
      at.push(best);
    }
    return at;
  };
  for (let w = wide ? 150 : 112; w >= 26; w -= 2)
    for (let k = 0; k < 6; k++) {
      const at = tryAt(w, k);
      if (at) return { w, at };
    }
  return yearRows(n, g); // どうしても入らない小さな画面 = 並べる
}

/** 指の向きに一番近い束 */
export function byAngle(spots: readonly Spot[], g: Geo, p: Pt): number | null {
  const a = Math.atan2(p.y - g.CY, p.x - g.CX);
  let best: number | null = null;
  let d = Infinity;
  spots.forEach((s, i) => {
    const x = Math.abs(Math.atan2(Math.sin(s.a - a), Math.cos(s.a - a)));
    if (x < d) {
      d = x;
      best = i;
    }
  });
  return best;
}

/** 針の角度(度・真上 = 0・時計回り) */
export const heading = (p: Pt, g: Geo): number => (Math.atan2(p.y - g.CY, p.x - g.CX) * 180) / Math.PI + 90;
