"use client";

import { useEffect, useRef, useState } from "react";
import { kindleSearchUrl } from "@/lib/kindleLink";
import { Cv } from "./parts";
import { REL } from "./CornerParts";

/** カラー版(/color-manga 2026-12-25 見直し案 17A) = 白黒の表紙が、見えた所から色づく。
 *  ★表紙も題名も Kindle へ(2026-08-12 ユーザ裁定)。 紙の Amazon は白黒の通常版に着くので出さない。 */
export type ColorRow = {
  s: string;
  t: string;
  k?: string;
  /** 冊数 */
  v: number;
  c?: string;
  /** 店で探す言葉(カラー版の題名) */
  q: string;
  /** 分野 */
  d?: string;
  /** 完結 */
  e?: 1;
};

export default function ColorWall({ rows, names }: { /** 巻数の多い順 */ rows: ColorRow[]; /** 名前の順(rows の番号) */ names: number[] }) {
  const box = useRef<HTMLDivElement>(null);
  const [name, setName] = useState(false);
  const [dem, setDem] = useState("");
  const [end, setEnd] = useState(false);

  useEffect(() => {
    // 印は DOM に直接つける = 色づくたびに217冊を描き直さない(className は変わらないので、React は触らない)
    const io = new IntersectionObserver((E) => E.filter((e) => e.isIntersecting).forEach((e, i) => {
      window.setTimeout(() => e.target.classList.add("c-on"), i * 130);
      io.unobserve(e.target);
    }), { rootMargin: "0px 0px -26% 0px", threshold: 0.55 });
    const id = window.setTimeout(() => box.current?.querySelectorAll(".c-cl").forEach((e) => io.observe(e)), 450);
    return () => { window.clearTimeout(id); io.disconnect(); };
  }, []);

  const n = (d: string) => rows.filter((r) => r.d === d).length;
  const dems = ([["shounen", "少年"], ["shoujo", "少女"], ["seinen", "青年"], ["josei", "女性"]] as const).filter(([k]) => n(k) >= 5);
  const list = name ? names.map((i) => rows[i]) : rows;
  const show = (r: ColorRow) => (!dem || r.d === dem) && (!end || !!r.e);
  const hits = rows.filter(show).length;
  return (
    <>
      <div className="ch" role="group" aria-label="並べ方と絞り込み">
        <button type="button" aria-pressed={!name} onClick={() => setName(false)}>巻数の多い順</button>
        <button type="button" aria-pressed={name} onClick={() => setName(true)}>名前の順</button>
        {dems.map(([k, t]) => <button key={k} type="button" className="c-set" aria-pressed={dem === k} onClick={() => setDem(dem === k ? "" : k)}>{t}<small>{n(k)}</small></button>)}
        <button type="button" className="c-set" aria-pressed={end} onClick={() => setEnd(!end)}>完結<small>{rows.filter((r) => r.e).length}</small></button>
      </div>
      <p className="vh" aria-live="polite">{hits}作</p>
      <div className="gr c-cg" ref={box}>
        {list.map((r) => {
          const href = kindleSearchUrl(r.q);
          return (
            <div key={r.s} className="wb" hidden={!show(r)}>
              <a href={href} target="_blank" rel={REL} className="v c-cl" aria-label={`${r.q} をKindleで見る`}>
                <span className="im"><Cv c={r.c} t={r.t} s={r.s} cls="c-g" /><Cv c={r.c} t={r.t} s={r.s} cls="c-c" /></span>
                <span className="lb"><b>{r.t}</b><small>カラー版 {r.v}冊</small></span>
              </a>
              <span className="b2"><a href={href} target="_blank" rel={REL} className="k" aria-label={`${r.t}のカラー版をKindleで読む`}>Kindleで読む</a></span>
            </div>
          );
        })}
      </div>
      {hits === 0 && <p className="le">当てはまる作品がありません。</p>}
    </>
  );
}
