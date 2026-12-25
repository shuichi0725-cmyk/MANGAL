"use client";

import { useState } from "react";
import { meta, vols, years, type Lite } from "@/lib/lite";
import type { Timeline } from "@/lib/timeline";
import { Amb, Book, Buy3, Cv, Row, Seg, useMore } from "./parts";
import "./author.css";

/** o = 原作を担当した作品 */
export type Work = Lite & { o?: 1 };
/** 「どれから読むか」の札 = 押すと年表のその本が光る。 w = 作品の番号 */
export type Pick = { k: string; label: string; big: string; w: number[] };

/** はじめに見せる「話つき」の作品数 */
const FIRST = 8;

/**
 * 作者の頁(2作以上・2026-12-25 見直し案 11A)。 作品を年の軸に並べた棚 = 本の下の板の長さが単行本の出ていた年数、板の色が雑誌。
 * 札か表紙を押すと、その本が下の欄に出る(PCは指すだけ)。
 * ★位置は割合で持つ(lib/timeline.ts)= サーバ描画のまま、どの幅でも置き場所が決まっている。
 * ★全部の作品のリンクは、はじめから HTML に入れておく(8作より後は隠すだけ)。
 */
export default function AuthorStage({ name, sub, works, tl, mags, picks, start, note }: {
  name: string;
  /** 名前の下の1行 */
  sub: string;
  works: Work[];
  tl: Timeline | null;
  /** 板に色をつける雑誌(多い順・6つまで) */
  mags: string[];
  picks: Pick[];
  start: number;
  /** 作品の数え方の注 */
  note?: string;
}) {
  const [sel, setSel] = useState(start);
  const [tag, setTag] = useState(() => picks.find((p) => p.k === "long")?.k ?? "");
  const [view, setView] = useState<"li" | "gr">("li");
  const [all, showAll] = useMore();
  const w = works[sel];
  const group = picks.find((p) => p.k === tag);
  const lit = group && group.w.length > 1 ? new Set(group.w) : null;
  const off = (i: number) => (lit && !lit.has(i) ? " off" : "");
  const hue = (x: Work) => {
    const i = x.m ? mags.indexOf(x.m) : -1;
    return i < 0 ? "m9" : `m${i}`;
  };

  function choose(i: number) {
    setSel(i);
    if (!picks.find((p) => p.k === tag)?.w.includes(i)) setTag(picks.find((p) => p.w.length === 1 && p.w[0] === i)?.k ?? "");
  }
  function pick(p: Pick) {
    // 同じ札をもう一度押すと、次の作品へ
    setSel(tag === p.k ? p.w[(p.w.indexOf(sel) + 1) % p.w.length] : p.w.reduce((a, b) => ((works[b].v ?? 0) > (works[a].v ?? 0) ? b : a)));
    setTag(p.k);
  }

  const one = picks.filter((p) => p.w.length === 1 && p.w[0] === sel).map((p) => p.label).join("・") || (w.n ? "アニメになった作品" : "");
  const decades: { d: number; list: number[] }[] = [];
  works.forEach((x, i) => {
    const d = x.y ? Math.floor(x.y / 10) * 10 : 0;
    const last = decades[decades.length - 1];
    if (last?.d === d) last.list.push(i);
    else decades.push({ d, list: [i] });
  });
  const lineOf = (x: Work) => (x.o ? `原作・${meta(x)}` : meta(x));

  return (
    <>
      <div className="top">
        <Amb c={w.c ?? works.find((x) => x.c)?.c} />
        <header className="ph au-h">
          <h1 className={name.length > 11 ? "m" : undefined}>{name}</h1>
          <p className="yo">{sub}</p>
          <div className="sp au-p" role="group" aria-label="どれから読むか">
            {picks.map((p) => (
              <button key={p.k} type="button" aria-pressed={tag === p.k} onClick={() => pick(p)}>
                <b>{p.big}</b>
                <small>{p.label}</small>
              </button>
            ))}
          </div>
        </header>
        {tl && (
          <section className="se tls">
            <h2 className="vh">{name}の作品の年表</h2>
            <div className="tl" style={{ "--cp": `${tl.p.cw}px`, "--cd": `${tl.d.cw}px`, "--rp": tl.p.rows, "--rd": tl.d.rows } as React.CSSProperties}>
              {tl.ticks.map((t) => (
                <u key={t.y} style={{ "--x": t.x } as React.CSSProperties}><em>{t.y}</em></u>
              ))}
              {tl.spots.map((s) => {
                const x = works[s.i];
                const cls = `${s.p ? "" : " np"}${s.d ? "" : " nd"}${off(s.i)}`;
                return (
                  <div key={s.i} className={`sb${cls}${sel === s.i ? " sel" : ""}`} style={{ "--x": s.x, "--l": s.l, "--p": s.p?.r ?? 0, "--d": s.d?.r ?? 0, "--tp": s.p?.t ?? 0, "--td": s.d?.t ?? 0 } as React.CSSProperties}>
                    <button type="button" onClick={() => choose(s.i)} onPointerEnter={(e) => { if (e.pointerType === "mouse" && s.i !== sel) choose(s.i); }} aria-pressed={sel === s.i} aria-label={`${x.t} ${years(x)}`}>
                      <Cv c={x.c} t={x.t} s={x.s} eager={s.p !== null && s.x < 0.3} />
                    </button>
                    <i className={`bd ${hue(x)}${s.go ? " go" : ""}`} />
                    {(s.p?.t || s.d?.t) && <span className={`nm${s.p?.t ? "" : " np"}${s.d?.t ? "" : " nd"}`}><span>{x.t}</span></span>}
                  </div>
                );
              })}
            </div>
            <div className="lg">
              {mags.map((m, i) => (
                <span key={m} className={i > 3 ? "np" : undefined}><i className={`m${i}`} />{m}</span>
              ))}
              <span>板の長さ=単行本が出ていた年数</span>
              {tl.p.cut > 0 && <span className="nd">{tl.p.lim}巻までの{tl.p.cut}作は、下の一覧に</span>}
              {tl.d.cut > 0 && <span className="np">{tl.d.lim}巻までの{tl.d.cut}作は、下の一覧に</span>}
            </div>
          </section>
        )}
        <div className="pk" aria-live="polite">
          <Cv c={w.c} t={w.t} s={w.s} />
          <div>
            {one && <em>{one}</em>}
            <h3>{w.t}</h3>
            <small>{lineOf(w)}</small>
            {w.p && <p>{w.p}</p>}
          </div>
          <Buy3 w={w} author={name} />
        </div>
      </div>

      <section className="se">
        <h2>全部の作品 <small>{works.length}作{note ? `(${note})` : ""}</small></h2>
        <div className="bar">
          <Seg label="作品の見せ方" list={[["li", "話つき"], ["gr", "表紙だけ"]]} on={view} set={setView} />
        </div>
        {decades.map(({ d, list }) => (
          <div key={d} hidden={view === "li" && !all && list[0] >= FIRST}>
            <h3 className="dc">{d ? `${d}年代` : "年が分からない作品"}</h3>
            {view === "li" ? (
              <div className="ls">
                {list.map((i) => <Row key={works[i].s} w={works[i]} sub={lineOf(works[i])} author={name} buy hidden={!all && i >= FIRST} />)}
              </div>
            ) : (
              <div className="gr au-g">
                {list.map((i) => <Book key={works[i].s} w={works[i]} sub={[works[i].o ? "原作" : "", works[i].y ? `${works[i].y}年` : "", vols(works[i])].filter(Boolean).join("・")} buy="kp" author={name} />)}
              </div>
            )}
          </div>
        ))}
        {view === "li" && !all && works.length > FIRST && (
          <button type="button" className="more" onClick={showAll}>残りの{works.length - FIRST}作を見る</button>
        )}
      </section>
    </>
  );
}
