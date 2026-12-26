"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { Cv } from "@/components/nx/parts";
import { NavSvg } from "@/components/NavSvg";
import { seasonLabel } from "@/lib/animeSeason";
import { dice, isoOf, seasonOn, shuffled, type SeasonRow } from "@/lib/homeDays";
import { visitSeed } from "./heroMount";
import { useToday } from "./useToday";

/** 出す表紙の数。 残りは「ほか○作」の1枚にまとめる(スマホは3つ×2段・PCは4つ×3段) */
const SP = 5, PC = 11;
const nameOf = (k: string) => `${seasonLabel(k).slice(-1)}アニメ`;
const Go = () => <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 5l7 7-7 7" /></svg>;

/** 一番上の8冊のすぐ下の1行(スマホ) = アニメの一覧への入口 */
export function SeasonLine({ rows, b }: { rows: Pick<SeasonRow, "k" | "n">[]; b: number }) {
  const r = seasonOn(rows, isoOf(useToday(b)));
  return (
    <Link href={`/anime/${r.k}`} className="ho-e">
      <NavSvg label="アニメ化" className={undefined} />
      <b>{nameOf(r.k)}の原作</b>
      <small>{r.n}作</small>
      <span>ぜんぶ見る<Go /></span>
    </Link>
  );
}

/** 今の季のアニメの原作。 開くたびに並べ替える(2026-07-12 ユーザ裁定)。 作品の頁から戻った時は、さっきの並びのまま */
export default function AnimeRow({ rows, today, since }: { rows: SeasonRow[]; today: string; since: number }) {
  const [seed, setSeed] = useState<number | null>(null);
  useEffect(() => setSeed(visitSeed()), []);
  const now = seasonOn(rows, today);
  const next = rows[rows.indexOf(now) + 1];
  const list = useMemo(() => (seed === null ? now.b : shuffled(now.b, dice(seed))), [now, seed]);
  const more = [
    next && { h: `/anime/${next.k}`, t: nameOf(next.k), n: `${next.n}作` },
    { h: "/anime#all", t: "過去の季節", n: `${since}年から` },
  ].filter((x) => !!x);
  return (
    <section className="ho-s">
      <h3>
        {nameOf(now.k)}の原作漫画
        <small>{now.n}作</small>
        <span>
          {more.map((x) => <Link key={x.h} href={x.h} className="ho-pc">{x.t}</Link>)}
          <Link href={`/anime/${now.k}`}>ぜんぶ見る</Link>
        </span>
      </h3>
      <div className="gr ho-a">
        {list.slice(0, PC).map(([s, t, c], i) => (
          <Link key={s} href={`/manga/${s}`} className={i < SP ? "v" : "v ho-pc"}>
            <span className="im"><Cv c={c} t={t} s={s} /></span>
            <span className="lb"><b>{t}</b></span>
          </Link>
        ))}
        {now.n > SP && (
          <Link href={`/anime/${now.k}`} className="v ho-m">
            <span className="im">
              <span className="cv" aria-hidden="true">{list.slice(PC, PC + 4).map(([s, t, c]) => <Cv key={s} c={c} t={t} s={s} />)}</span>
              <span className="ho-mo ho-sp">ほか<b>{now.n - SP}</b>作</span>
              <span className="ho-mo ho-pc">ほか<b>{Math.max(0, now.n - PC)}</b>作</span>
            </span>
            <span className="lb"><b>ぜんぶ見る</b></span>
          </Link>
        )}
      </div>
      <div className="ho-z ho-sp">
        {more.map((x) => <Link key={x.h} href={x.h}><b>{x.t}</b><small>{x.n}</small><Go /></Link>)}
      </div>
    </section>
  );
}
