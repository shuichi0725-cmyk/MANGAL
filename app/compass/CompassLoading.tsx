"use client";

import { useEffect, useState, type CSSProperties } from "react";
import { COLOR } from "./compass";
import Dial from "./Dial";
import { dialSize, ringSpots, TALL, type Geo } from "./places";

const KINDS = ["needle", "threads", "frames", "dots", "ripple"] as const;
type Kind = (typeof KINDS)[number];
const THREADS = [COLOR.author, COLOR.mag, COLOR.genre, COLOR.sim, COLOR.simel, COLOR.elem, COLOR.elem, COLOR.year];
/** 1つずつ遅らせる */
const late = (i: number, sec: number) => ({ animationDelay: `${(i * sec).toFixed(2)}s` });

/**
 * 準備中の舞台。 まだ真ん中の本も無い間は、5つの動き(針がゆれる/糸がのびる/枠が順に点滅/点がはねる/網点の波)から毎回くじで1つ
 *   (2026-10-08 ユーザ「全部とても良い・ランダムで全部出せる?」)。 真ん中の本が出た後(item)は、束の出る位置の枠が点滅する。
 * ★くじは水和の後で引く(サーバーの絵と食い違わせない)。 「動きを減らす」設定の人には止めた絵(compass.css)。
 */
export default function CompassLoading({ geo, item }: { geo: Geo; item: boolean }) {
  const [kind, setKind] = useState<Kind | null>(null);
  useEffect(() => setKind(KINDS[Math.floor(Math.random() * KINDS.length)]), []);
  const { CX, CY, W, H } = geo;
  const { cw } = dialSize(geo, false);
  const at = ringSpots(8, -1, geo);
  const frame = (x: number, y: number, w: number, i: number, center = false) => (
    <span key={center ? "c" : i} className="ph" style={{ left: x, top: y, width: w, height: w * TALL, ...late(i, 0.17) }} />
  );
  const text = (dy: number) => (
    <p className="wt" style={{ top: CY + dy }}>
      <span>準備中…</span>
    </p>
  );
  if (item) return <div className="cp-ld">{at.map((p, i) => frame(p.x, p.y, p.bw, i))}</div>;
  if (kind === "needle")
    return (
      <div className="cp-ld swing">
        <svg viewBox="-140 -140 280 280" width={150} height={150} style={{ left: CX - 75, top: CY - 75 }} aria-hidden="true">
          <Dial />
        </svg>
        {text(80)}
      </div>
    );
  if (kind === "threads")
    return (
      <div className="cp-ld">
        <svg width={W} height={H} aria-hidden="true">
          {at.map((p, i) => (
            <line key={i} x1={CX} y1={CY} x2={p.x} y2={p.y} stroke={THREADS[i]} pathLength={1} style={late(i, 0.18)} />
          ))}
        </svg>
        {text(-10)}
      </div>
    );
  if (kind === "frames")
    return (
      <div className="cp-ld">
        {at.map((p, i) => frame(p.x, p.y, p.bw, i))}
        {frame(CX, CY, cw, 4, true)}
        {text((cw * TALL) / 2 + 8)}
      </div>
    );
  if (kind === "dots")
    return (
      <div className="cp-ld">
        <p className="dt" style={{ top: CY - 8 }} aria-hidden="true">
          {[0, 1, 2].map((i) => (
            <i key={i} style={late(i, 0.15)} />
          ))}
        </p>
        {text(16)}
      </div>
    );
  return (
    <div className="cp-ld">
      {kind && <div className="rp" style={{ "--x": `${CX}px`, "--y": `${CY}px` } as CSSProperties} aria-hidden="true" />}
      {text(-10)}
    </div>
  );
}
