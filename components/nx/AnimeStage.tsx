"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useState } from "react";
import { seasonAt, SEASONS, yearSum, type AnimeYear } from "@/lib/animePage";
import Hist from "./Hist";

/** アニメの原作漫画の頭 = 年の棒と季節の札(2026-12-25 見直し案 17A)。
 *  棒は動かしている間は数だけ替わり、離すとその年の頁へ移る(年の頁 /year と同じ)。 季節の札は、その季の頁へのリンク */
export default function AnimeStage({ at, years, now, index }: { /** 見ている季("2026-fall") */ at: string; years: AnimeYear[]; /** 今年 */ now: number; /** 入口の頁(/anime) = 年を大きく出す */ index?: boolean }) {
  const router = useRouter();
  const [ys, ss] = at.split("-");
  const y = Number(ys);
  const s = SEASONS.findIndex((x) => x[0] === ss);
  const [v, setV] = useState(y);
  const row = years.find((r) => r[0] === v)!;
  const end = useCallback((to: number) => {
    const next = seasonAt(years, to, s);
    setV(Number(next.split("-")[0]));
    if (to !== y) router.push(`/anime/${next}`);
  }, [years, s, y, router]);
  const what = `アニメに${v > now ? "なる" : "なった"}漫画`;
  const total = <strong>{yearSum(row).toLocaleString()}作</strong>;
  return (
    <>
      {index ? (
        <header className="ph"><h1>アニメの原作漫画</h1></header>
      ) : (
        <header className="ph yh">
          <h1><b>{v}</b>年{v === y ? SEASONS[s][1] : ""}アニメの原作漫画</h1>
          <p className="le" aria-live="polite">
            {v === y ? <>この季に放送・配信が始まったアニメの原作漫画・コミカライズは <strong>{row[s + 1]}作</strong>です。</> : <>{v}年に{what}は {total}です。</>}
          </p>
        </header>
      )}
      <section className="se c-an">
        {index && <div className="now"><b>{v}<i>年</i></b><span aria-live="polite">{what}<br />{total}</span></div>}
        <Hist bars={years.map((r) => [r[0], yearSum(r)])} y={v} set={setV} end={end} label="見る年(離すと、その年のアニメへ移ります)" />
        <nav className="ch" aria-label="季節">
          {SEASONS.map(([k, t], i) => row[i + 1] > 0 && (
            <Link key={k} href={`/anime/${v}-${k}`} aria-current={v === y && i === s ? "true" : undefined}>{t}<small>{row[i + 1]}</small></Link>
          ))}
        </nav>
      </section>
    </>
  );
}
