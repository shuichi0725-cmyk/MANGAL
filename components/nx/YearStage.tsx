"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useState } from "react";
import { lastYear, vols } from "@/lib/lite";
import type { YearData } from "@/lib/yearPage";
import Hist from "./Hist";
import { Amb, Book, Card, Row } from "./parts";
import "./hub.css";

type Bars = [number, number, 0 | 1][];
/** 頁の在る、いちばん近い年 */
const near = (bars: Bars, y: number) => bars.filter((b) => b[2]).reduce((a, b) => (Math.abs(b[0] - y) < Math.abs(a[0] - y) ? b : a))[0];

/** 年の棒 = 動かして離すと、その年の頁へ移る(年の頁と、年の一覧の頁) */
function useYear(bars: Bars, y: number) {
  const router = useRouter();
  const [v, setV] = useState(y);
  const end = useCallback((to: number) => {
    const t = near(bars, to);
    setV(t);
    if (t !== y) router.push(`/year/${t}`);
  }, [bars, router, y]);
  return { v, setV, end };
}

/** 年の頁(2026-12-25 見直し案 13A) */
export default function YearStage({ y, now, bars, data, count }: { y: number; now: number; bars: Bars; data: YearData; count: number }) {
  const { v, setV, end } = useYear(bars, y);
  const [dem, setDem] = useState("");
  const i = bars.findIndex((b) => b[0] === y);
  const prev = bars.slice(0, i).reverse().find((b) => b[2]);
  const next = bars.slice(i + 1).find((b) => b[2]);
  const before = bars[i - 1]?.[1] ?? 0;
  const diff = count - before;
  const { long, on, anime, months, pool, dems } = data;
  const n = v === y ? count : (bars.find((b) => b[0] === v)?.[1] ?? 0);
  return (
    <>
      <div className="top">
        <Amb c={(anime[0] ?? long[1] ?? long[0] ?? pool[0])?.c} />
        <header className="ph yh">
          <h1><b>{v}</b>年の漫画</h1>
          <p className="le" aria-live="polite">
            {v > now ? "1巻が出る予定の漫画は " : "1巻が出た漫画は "}<strong>{n.toLocaleString()}作</strong>。
            {/* 今年と去年は、登録の増え方が違うので比べない */}
            {v === y && y < now - 1 && before > 0 && diff !== 0 && `前の年より${Math.abs(diff).toLocaleString()}作${diff > 0 ? "多い" : "少ない"}年です。`}
          </p>
        </header>
        <section className="se yt">
          <Hist bars={bars} y={v} set={setV} end={end} label="見る年(離すと、その年のページへ移ります)" />
          <div className="ch w">
            {prev && <Link href={`/year/${prev[0]}`}>← {prev[0]}年</Link>}
            {next && <Link href={`/year/${next[0]}`}>{next[0]}年 →</Link>}
          </div>
          <p className="note">棒を動かして離しても、その年のページへ移ります。</p>
        </section>
      </div>
      {long.length > 2 && (
        <section className="se">
          <h2>この年に始まって、{now - y >= 5 ? "長く続いた" : "巻数の多い"}漫画</h2>
          <div className="rl">{long.map((w) => <Card key={w.s} w={w} sub={now - y >= 5 ? `${w.g === 1 ? "いまも連載中" : `${lastYear(w, now)}年まで`}・${w.v}巻` : vols(w)} />)}</div>
        </section>
      )}
      {on.length > 0 && (
        <section className="se">
          <h2>いまも続いている <small>{now - y}年目</small></h2>
          <div className="ls">{on.map((w) => <Row key={w.s} w={w} sub={[w.a, vols(w)].filter(Boolean).join("・")} />)}</div>
        </section>
      )}
      {anime.length > 1 && (
        <section className="se">
          <h2>{y}年にアニメに{y > now ? "なる" : "なった"}漫画</h2>
          <div className="rl">{anime.map((w) => <Card key={w.s} w={w} sub={w.a ?? ""} />)}</div>
        </section>
      )}
      <section className="se">
        <h2>月ごとに見る <small>この年に{y > now ? "始まる" : "始まった"}漫画</small></h2>
        {dems.length > 1 && (
          <div className="ch" role="group" aria-label="分野">
            <button type="button" aria-pressed={!dem} onClick={() => setDem("")}>すべて<small>{count.toLocaleString()}</small></button>
            {dems.map(([k, t, c]) => <button key={k} type="button" aria-pressed={dem === k} onClick={() => setDem(k)}>{t}<small>{c.toLocaleString()}</small></button>)}
          </div>
        )}
        {months.filter((m) => m.n[dem]).map((m) => (
          <div key={m.m}>
            <h3 className="dc">
              {m.m ? `${m.m}月` : "月が分からない本"}
              <small>{m.n[dem].toLocaleString()}作</small>
              {m.m > 0 && m.n[dem] > 4 && (
                <Link href={`/browse?launch=${y}-${String(m.m).padStart(2, "0")}${dem ? `&demographic=${dem}` : ""}`} className={m.n[dem] > 7 ? "all" : "all nd"}>ぜんぶ見る</Link>
              )}
            </h3>
            <div className="gr mo">{m.w[dem].map((i) => <Book key={pool[i].s} w={pool[i]} sub={pool[i].a ?? ""} />)}</div>
          </div>
        ))}
      </section>
    </>
  );
}

/** 年の一覧の頁(/year)の上 */
export function YearPicker({ bars, now, children }: { bars: Bars; now: number; children: React.ReactNode }) {
  const start = near(bars, now);
  const { v, setV, end } = useYear(bars, 0);
  const y = v || start;
  return (
    <div className="top">
      <header className="ph">{children}</header>
      <section className="se t">
        <div className="now"><b>{y}<i>年</i></b><span>1巻が出た漫画<br /><strong>{(bars.find((b) => b[0] === y)?.[1] ?? 0).toLocaleString()}作</strong></span></div>
        <Hist bars={bars} y={y} set={setV} end={end} label="見る年(離すと、その年のページへ移ります)" />
        <p className="note">棒を動かして離すと、その年のページへ移ります。</p>
      </section>
    </div>
  );
}
