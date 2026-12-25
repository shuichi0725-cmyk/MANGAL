"use client";

import Link from "next/link";
import type { CSSProperties } from "react";
import { barStep } from "@/lib/corner";
import { years } from "@/lib/lite";
import type { RankAxis } from "@/lib/ranking";
import { useKept } from "./CornerParts";
import { B2, Cv } from "./parts";

/** なんでもランキング(/rankings 2026-12-25 見直し案 17A) = 札で軸を切り替え・1位を大きく・巻数は帯の長さ。
 *  全部の軸を HTML に入れておき、選んだ軸だけ見せる。 */
export default function RankTabs({ axes }: { axes: RankAxis[] }) {
  const [k, setK] = useKept("rankings", 0);
  return (
    <>
      <div className="ch" role="group" aria-label="ランキングの種類">
        {axes.map((a, i) => <button key={a.t} type="button" aria-pressed={i === k} onClick={() => setK(i)}>{a.t}</button>)}
        <Link href="/genre">ジャンルの移り変わり</Link>
      </div>
      {axes.map((a, i) => {
        const max = Math.max(1, ...a.rows.map((r) => r.n ?? 0));
        return (
          <section key={a.t} hidden={i !== k} aria-label={a.t}>
            <h2 className="h2 c-h">{a.t}<small>{a.note}</small></h2>
            <ol className="c-rk">
              {a.rows.map(({ w, v, n, by, sm, d }, at) => (
                <li key={w.s} className={at === 0 && !sm ? "c-top" : undefined}>
                  <Link href={`/manga/${w.s}`} className="c-rc"><Cv c={w.c} t={w.t} s={w.s} big={at === 0 && !sm && i === k} /><i>{at + 1}<span className="vh">位</span></i></Link>
                  <div>
                    <Link href={`/manga/${w.s}`}>
                      <strong>{v[0] && <i>{v[0]}</i>}{v[1]}<i>{v[2]}</i></strong>
                      <b>{w.t}</b>
                      <small>{[w.a, d ?? years(w)].filter(Boolean).join("・")}</small>
                    </Link>
                    {!!n && <span className="c-cp" aria-hidden="true" style={{ "--m": max, "--n": n, "--g": barStep(max) } as CSSProperties}><i /></span>}
                    <B2 w={w} author={by} o="kp" />
                  </div>
                </li>
              ))}
            </ol>
          </section>
        );
      })}
    </>
  );
}
