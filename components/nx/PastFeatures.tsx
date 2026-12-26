"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Cv } from "./parts";
import "./corner.css";

/** [日付, 題, 色, 表紙(3枚まで)] */
export type PastDay = [date: string, t: string, c: string, covers: (string | undefined)[]];

/** これまでの特集(2026-12-25 見直し案 17A)= その日の色の札に、表紙の扇。
 *  ★頁を作った日と見る日は違うので、少し先の日までの材料を持っておき、開いた後に「今日より前」で切り直す
 *    (初めの描画はサーバーと同じ) */
export default function PastFeatures({ days, built }: { /** 新しい順。 頁を作った日より後の日も入っている */ days: PastDay[]; /** 頁を作った日 */ built: string }) {
  const [today, setToday] = useState(built);
  const [all, setAll] = useState(false);
  useEffect(() => {
    setToday(new Date(Date.now() + 9 * 3600 * 1000).toISOString().slice(0, 10));
  }, []);
  const list = days.filter((d) => d[0] < today).slice(0, 30);
  if (!list.length) return null;
  return (
    <div className="nx c-past">
      <section className="se">
        <h2>これまでの特集<small>見のがした日も読めます</small></h2>
        <div className="c-pt">
          {list.map(([d, t, c, covers], i) => (
            <Link key={d} href={`/tokushu?d=${d}`} style={{ "--k": c } as React.CSSProperties} hidden={!all && i >= 8}>
              {(all || i < 8) && <span className="c-fan">{covers.map((x, j) => <Cv key={j} c={x} t={t} fan />)}</span>}
              <small>{Number(d.slice(5, 7))}月{Number(d.slice(8))}日</small>
              <b>{t}</b>
            </Link>
          ))}
        </div>
        {!all && list.length > 8 && <button type="button" className="more" onClick={() => setAll(true)}>つづきを見る</button>}
      </section>
    </div>
  );
}
