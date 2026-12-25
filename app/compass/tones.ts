// ★網点の出方(純関数)= 真ん中の本が替わる時、どの点から入れ替わるか。 11種から毎回くじ。 描く側 = halftone.ts。

export type ToneKey =
  | "inner"
  | "outer"
  | "outerSpin"
  | "innerSpin"
  | "scatter"
  | "radar"
  | "radarCcw"
  | "diagonal"
  | "diagTR"
  | "diagBL"
  | "diagBR";

export const TONES: readonly { key: ToneKey; name: string }[] = [
  { key: "inner", name: "内周から" },
  { key: "outer", name: "外周から" },
  { key: "outerSpin", name: "外周から回る" },
  { key: "innerSpin", name: "内周から回る" },
  { key: "scatter", name: "ばらばら" },
  { key: "radar", name: "時計回り" },
  { key: "radarCcw", name: "反時計回り" },
  { key: "diagonal", name: "左上から" },
  { key: "diagTR", name: "右上から" },
  { key: "diagBL", name: "左下から" },
  { key: "diagBR", name: "右下から" },
];

/** 入れ替わりにかかる時間 */
export const TONE_MS = 1000;
/** 1つの点が入れ替わるのにかかる時間(全体に対する割合) */
export const TONE_SPAN = 0.32;

/** 各点が入れ替わり始める順番 v (0..1)。 cx,cy = 羅針盤の中央(点の列・行の単位)。 */
export function toneOrder(
  key: ToneKey,
  W: number,
  H: number,
  cx: number,
  cy: number,
  rand: () => number = Math.random,
): Float32Array {
  const o = new Float32Array(W * H);
  let maxD = 0;
  for (const [i, j] of [
    [0, 0],
    [W - 1, 0],
    [0, H - 1],
    [W - 1, H - 1],
  ])
    maxD = Math.max(maxD, Math.hypot(i - cx, j - cy));
  maxD = maxD || 1;
  const TAU = Math.PI * 2;
  for (let j = 0; j < H; j++)
    for (let i = 0; i < W; i++) {
      const d = Math.min(1, Math.hypot(i - cx, j - cy) / maxD);
      // 真上を0として時計回り(画面は y が下向きなので atan2 の角度がそのまま時計回り)
      const a =
        (((Math.atan2(j - cy, i - cx) + Math.PI / 2 + TAU * 2) % TAU) / TAU) %
        1;
      let v: number;
      switch (key) {
        case "inner":
          v = d;
          break;
        case "outer":
          v = 1 - d;
          break;
        case "outerSpin":
          v = ((1 - d) * 3 + a) / 4;
          break;
        case "innerSpin":
          v = (d * 3 + a) / 4;
          break;
        case "scatter":
          v = rand();
          break;
        case "radar":
          v = a;
          break;
        case "radarCcw":
          v = a === 0 ? 0 : 1 - a;
          break;
        case "diagTR":
          v = ((W - 1 - i) / W + j / H) / 2;
          break;
        case "diagBL":
          v = (i / W + (H - 1 - j) / H) / 2;
          break;
        case "diagBR":
          v = ((W - 1 - i) / W + (H - 1 - j) / H) / 2;
          break;
        default:
          v = (i / W + j / H) / 2; // 左上から
      }
      o[j * W + i] = Math.min(1, Math.max(0, v));
    }
  return o;
}

/** 点 k の進み q(0..1・なめらかな加減速)。 p = 全体の進み、v = その点の順番。 */
export function toneQ(p: number, v: number): number {
  let q = (p - v * (1 - TONE_SPAN)) / TONE_SPAN;
  q = q < 0 ? 0 : q > 1 ? 1 : q;
  return q * q * (3 - 2 * q);
}

/** 出方をランダムに1つ(同じ出方を2回続けない)。 */
export function pickTone(
  last: ToneKey | null,
  rand: () => number = Math.random,
): ToneKey {
  const ks = TONES.map((t) => t.key).filter((k) => k !== last);
  return ks[Math.min(ks.length - 1, Math.floor(rand() * ks.length))];
}
