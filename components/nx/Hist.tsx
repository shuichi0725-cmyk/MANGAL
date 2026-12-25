"use client";

import { useEffect, useRef } from "react";
import "./hub.css";

/** 棒の列 = 年を動かすつまみ(雑誌・出版社・年の頁)。 bars は年の抜けなし。 end = 離した時の年(年の頁へ移る時に使う) */
export default function Hist({ bars, y, set, end, label = "年" }: { bars: [number, number, ...number[]][]; y: number; set: (y: number) => void; end?: (y: number) => void; label?: string }) {
  const input = useRef<HTMLInputElement>(null);
  const a = bars[0][0];
  const n = bars.length;
  const max = Math.max(1, ...bars.map((x) => x[1]));
  useEffect(() => {
    const el = input.current;
    if (!el || !end) return;
    const f = () => end(Number(el.value));
    el.addEventListener("change", f); // React の onChange は動かしている間ずっと来る = 離した時だけ欲しいので生の change
    return () => el.removeEventListener("change", f);
  }, [end]);
  return (
    <div className="hs" style={{ "--p": `${((y - a + 0.5) / n) * 100}%` } as React.CSSProperties}>
      <ol aria-hidden="true">
        {bars.map(([v, c]) => <li key={v} className={v === y ? "on" : undefined} style={{ height: `${(c / max) * 100}%` }} />)}
      </ol>
      {bars.filter(([v]) => v % 10 === 0 && v < a + n - 3).map(([v]) => (
        <em key={v} aria-hidden="true" className={n > 60 && v % 20 ? "np" : undefined} style={{ left: `${((v - a) / n) * 100}%` }}>{v}</em>
      ))}
      <input ref={input} type="range" min={a} max={a + n - 1} value={y} aria-label={label} aria-valuetext={`${y}年`} onChange={(e) => set(Number(e.target.value))} />
    </div>
  );
}

/** ▶ / ■ */
export function Play({ on, set, label }: { on: boolean; set: (on: boolean) => void; label: string }) {
  return (
    <button type="button" className="pl" aria-label={on ? "止める" : label} onClick={() => set(!on)}>
      <svg viewBox="0 0 20 20" aria-hidden="true"><path d={on ? "M4 3h4v14H4zM12 3h4v14h-4z" : "M5 3l12 7-12 7z"} /></svg>
    </button>
  );
}
