"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import type { ReactNode } from "react";
import HomeEntry from "@/app/compass/HomeEntry";
import type { EntryBook } from "@/app/compass/homePicks";
import { Cv } from "@/components/nx/parts";
import SaleBanner from "@/components/SaleBanner";
import { visibleSectionCount } from "@/lib/aiLeagueSchedule";
import { isoOf, mdOf, mod, weekOf, type Voice } from "@/lib/homeDays";
import type { HomeData } from "@/lib/homeData";
import AnimeRow from "./AnimeRow";
import NewStrip from "./NewStrip";
import { useToday } from "./useToday";

/** 章の見出し */
const Chapter = ({ t, s }: { t: string; s: string }) => <h2 className="ho-c">{t}<small>{s}</small></h2>;

/** 今日の一冊 = 表紙と、ふきだし。 ★3人は離して置く(ユーザ裁定)・年代は書かない(2026-07-06) */
function Person({ v }: { v: Voice | undefined }) {
  if (!v) return null;
  return (
    <Link href={`/manga/${v.s}`} className="ho-p">
      <Cv c={v.c} t={v.t} s={v.s} />
      <span>
        <b className="who">{v.w}の今日の一冊 <small>{v.j}</small></b>
        <q>{v.m}</q>
        <b>{v.t}</b>
      </span>
    </Link>
  );
}

/** 表紙と、大きい一文の札 */
const Note = ({ href, c, t, who, small, children, foot }: { href: string; c: string; t: string; who: string; small?: string; children: ReactNode; foot: string }) => (
  <Link href={href} className="ho-p ho-t">
    <Cv c={c} t={t} />
    <span>
      <b className="who">{who} {small && <small>{small}</small>}</b>
      <em>{children}</em>
      <b>{foot}</b>
    </span>
  </Link>
);

/** ホームの中身 = 3つの章(きょう・さがす・めぐる)。 2026-12-26 見直し案の採用(案1)。
 *  ★日替わりの物は14日ぶん持っていて、見ている人の日付で選ぶ(本番は週に1度しか作り直さない)。 */
export default function HomeBody({ d, compass }: { d: Omit<HomeData, "hero">; compass: EntryBook[] }) {
  const no = useToday(d.b);
  const router = useRouter();
  const today = isoOf(no);
  const i = mod(no - d.b, d.feature.length);
  const f = d.feature[i];
  const [v1, v2, v3] = d.voices[i] ?? [];
  const born = d.birthday[i];
  const week = d.weekend.find((w) => w.w === Math.floor(no / 7)) ?? d.weekend[0];
  // 課題図書 = もう公開された一番新しい節(公開の日は端末の時計で決まる)
  const open = visibleSectionCount(no === d.b ? Date.parse(`${d.base}T03:00Z`) : Date.now());
  const ai = d.league.filter((x) => x.n <= open).pop() ?? d.league[0];
  const [head, tail] = f ? [/^.*(?:漫画の|年代)(?=.)/.exec(f.t)?.[0] ?? "", f.t] : ["", ""];
  return (
    <div className="ho-w">
      <SaleBanner className="ho-s" />
      <Chapter t="きょう" s={`${mdOf(today)}(${weekOf(today)})`} />
      <div className="ho-2">
        <NewStrip news={d.news} today={today} />
        <AnimeRow rows={d.anime} today={today} since={d.since} />
        {f && (
          <Link href="/tokushu" className="ho-f" style={{ "--a": f.a, "--x": f.x } as React.CSSProperties}>
            <small>今日の特集　{mdOf(today)}({weekOf(today)})</small>
            <h3>{head && <>{head}<br /></>}{tail.slice(head.length)}</h3>
            <span>{f.b.map(([s, t, c]) => <Cv key={s} c={c} t={t} s={s} />)}</span>
          </Link>
        )}
        <Person v={v1} />
      </div>

      <Chapter t="さがす" s={`${d.total.toLocaleString()}作の中から`} />
      {/* 羅針盤の入口は 新刊 → アニメ化 → 特集 の次(2026-12-25) */}
      {compass.length > 0 && <HomeEntry books={compass} />}
      <div className="ho-2 ho-g">
        <section className="ho-s">
          <h3>読みたい話から</h3>
          <div className="ho-r">
            {d.words.map((w) => (
              <Link key={w.q} href={`/browse?q=${encodeURIComponent(w.q)}`}>
                <b>{w.q}</b>
                <small>{w.n.toLocaleString()}作</small>
                <span>{w.b.map(([s, t, c]) => <Cv key={s} c={c} t={t} s={s} />)}</span>
              </Link>
            ))}
          </div>
        </section>
        <div>
          <section className="ho-s">
            <h3>一覧から</h3>
            <div className="ho-l">{d.doors.map((x) => <Link key={x.h} href={x.h}><b>{x.t}</b><small>{x.n}</small></Link>)}</div>
          </section>
          <Person v={v2} />
        </div>
      </div>

      <Chapter t="めぐる" s="いつもの本屋に無い棚" />
      <div className="ho-s ho-b">
        {d.shelves.map((x) => (
          <Link key={x.h} href={x.h}>
            <b>{x.t}</b>
            <small>{x.n}</small>
            <span>{x.c.map((c) => <Cv key={c} c={c} t={x.t} />)}</span>
          </Link>
        ))}
      </div>
      <section className="ho-s">
        <h3>週末で読み切る<small>3〜5巻で完結・週がわり</small></h3>
        <div className="ho-k">
          {week.b.map(([s, t, c, n]) => (
            <Link key={s} href={`/manga/${s}`}>
              <Cv c={c} t={t} s={s} />
              <b>{t}</b>
              <small>全{n}巻</small>
            </Link>
          ))}
        </div>
      </section>
      <div className="ho-3">
        <Person v={v3} />
        {ai && <Note href="/column-ai-league" c={ai.c} t={ai.t} who="AI書評家リーグ" small="毎週" foot={`今週の課題図書　${ai.t}`}>AI{ai.ai}人が、<br />同じ一冊を読む。</Note>}
        {born && <Note href={`/manga/${born.s}`} c={born.c} t={born.t} who={`きょうで${+today.slice(0, 4) - born.y}周年`} foot={born.t}>{born.y}年{mdOf(today)}、<br />1巻が発売。</Note>}
      </div>
      <p className="ho-y">
        まだ決まらない時は
        <Link
          href={`/manga/${d.any[0]}`}
          prefetch={false}
          onClick={(e) => {
            if (e.metaKey || e.ctrlKey || e.shiftKey) return;
            e.preventDefault();
            router.push(`/manga/${d.any[Math.floor(Math.random() * d.any.length)]}`);
          }}
        >
          でたらめに1冊
        </Link>
      </p>
    </div>
  );
}
