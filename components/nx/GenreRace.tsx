"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import type { RaceRow } from "@/lib/genrePage";
import { Play } from "./Hist";
import { Seg } from "./parts";
import "./hub.css";

type Kind = "g" | "t" | "d";
const HREF: Record<Kind, (k: string) => string> = {
  g: (k) => `/genre/${k}`,
  t: (k) => `/browse?theme=${encodeURIComponent(k)}`,
  d: (k) => `/browse?demographic=${encodeURIComponent(k)}`,
};
const ROW = 40;
const STEP_MS = 1500;

/**
 * 動く棒グラフ(ジャンルの一覧の頁・2026-12-25 見直し案 18A) = 年代を動かすと、はやりの移り変わりが見える。 棒を押すとその漫画へ。
 * ★出番の無い行も下に隠して置いておく = 順位が替わる時に、CSSだけで滑って出入りする。
 */
export default function GenreRace({ data, decades, top }: { data: Record<Kind, RaceRow[]>; decades: number[]; top: number }) {
  const all = decades.length;
  const [kind, setKind] = useState<Kind>("g");
  const [i, setI] = useState(all);
  const [run, setRun] = useState(false);
  useEffect(() => {
    if (!run) return;
    const id = setInterval(() => setI((v) => Math.min(all - 1, v + 1)), STEP_MS);
    return () => clearInterval(id);
  }, [run, all]);
  useEffect(() => {
    if (i >= all - 1) setRun(false);
  }, [i, all]);
  const rows = data[kind];
  const val = (r: RaceRow) => r[2 + i] as number;
  const order = [...rows].sort((a, b) => val(b) - val(a) || (b[2 + all] as number) - (a[2 + all] as number));
  const rank = new Map(order.map((r, k) => [r[0], k]));
  const max = Math.max(1, val(order[0]));
  const n = Math.min(top, rows.length);
  return (
    <>
      <div className="bar"><Seg<Kind> label="数える物" list={[["g", "ジャンル"], ["t", "要素"], ["d", "分野"]]} on={kind} set={setKind} /></div>
      <div className="now" aria-live={run ? "off" : "polite"}>
        <b>{i === all ? "全部" : <>{decades[i]}<i>年代</i></>}</b>
        <span>{i === all ? "1950年代から今まで" : "この年代に始まった漫画"}</span>
        <Play on={run} set={(on) => { if (on) setI(0); setRun(on); }} label="年代を進める" />
      </div>
      <input className="sl" type="range" min={0} max={all} value={i} aria-label="年代" aria-valuetext={i === all ? "全部" : `${decades[i]}年代`} onChange={(e) => { setRun(false); setI(Number(e.target.value)); }} />
      <div className="rk" key={kind} style={{ height: n * ROW }}>
        {rows.map((r) => {
          const k = rank.get(r[0])!;
          const out = k >= n || !val(r);
          return (
            <Link key={r[0]} href={HREF[kind](r[0])} style={{ transform: `translateY(${(out ? n : k) * ROW}px)`, opacity: out ? 0 : 1 }} aria-hidden={out || undefined} tabIndex={out ? -1 : undefined} className={out ? "out" : undefined}>
              <span>{r[1]}</span>
              <i style={{ width: `${(val(r) / max) * 100}%` }} />
              <b>{val(r).toLocaleString()}</b>
            </Link>
          );
        })}
      </div>
    </>
  );
}
