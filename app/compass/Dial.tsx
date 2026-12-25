import type { Ref } from "react";

/** 目もり = 点線の円(1本の線で描く)。 n = 本数 / r = 円の半径 / h = 目もりの長さ / w = 太さ */
const Ticks = ({ n, r, h, w }: { n: number; r: number; h: number; w: number }) => (
  <circle className="tk" r={r} strokeWidth={h} strokeDasharray={`${w} ${((2 * Math.PI * r) / n - w).toFixed(3)}`} strokeDashoffset={w / 2} />
);

/** 方位盤と赤い針(半径100・中心が 0,0)。 羅針盤の頁とホームの入口で使う */
export default function Dial({ needle }: { needle?: Ref<SVGGElement> }) {
  return (
    <>
      <circle className="rim" r={100} />
      <Ticks n={40} r={96} h={6} w={1.1} />
      <Ticks n={8} r={93.5} h={11} w={2} />
      <g className="nd" ref={needle}>
        <path fill="#ff5a5a" d="M0-134L-12 0H0z" />
        <path fill="#ff8f86" d="M0-134L12 0H0z" />
        <path fill="#f2f2ec" d="M0 120L-12 0H0z" />
        <path fill="#b9bab3" d="M0 120L12 0H0z" />
      </g>
    </>
  );
}
