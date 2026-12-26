"use client";

import Link from "next/link";
import { useLayoutEffect, useState } from "react";
import { jstDateStr } from "@/lib/sansedai";
import { useKept } from "./CornerParts";
import { B2, Cv } from "./parts";

/** [案内人の番号, slug, 題, ひとこと, 表紙] */
export type DayPick = [who: number, s: string, t: string, text: string, c?: string];
export type PickDay = [date: string, picks: DayPick[]];

const WD = "日月火水木金土";
const FIRST = 8;

/** 今日の一冊の過去ログ = 日めくり(2026-12-25 見直し案 17A)。
 *  見えていない日も、題とひとことは初めからHTMLに在る(開くと表紙と買うボタンが付く) */
export default function DayPicks({ days: all, names, built }: { /** 新しい順(作った日の13日後まで) */ days: PickDay[]; names: string[]; /** 頁を作った日 */ built: string }) {
  const [month, setMonth] = useKept("today:m", "");
  const [n, setN] = useKept("today:n", FIRST);
  const [today, setToday] = useState("");
  useLayoutEffect(() => setToday(jstDateStr()), []);
  const days = all.filter(([d]) => d <= (today || built));
  const months = [...new Set(days.map(([d]) => d.slice(0, 7)))];
  const year = months[0]?.slice(0, 4);
  const pick = (m: string) => { setMonth(m); setN(FIRST); };
  const list = days.filter(([d]) => d.startsWith(month));
  const open = new Set(list.slice(0, n).map(([d]) => d));
  return (
    <>
      <div className="ch" role="group" aria-label="月">
        <button type="button" aria-pressed={!month} onClick={() => pick("")}>新しい順</button>
        {months.map((m) => (
          <button key={m} type="button" aria-pressed={month === m} onClick={() => pick(m)}>
            {m.slice(0, 4) !== year && `${m.slice(0, 4)}年`}{Number(m.slice(5))}月<small>{days.filter(([d]) => d.startsWith(m)).length}日分</small>
          </button>
        ))}
      </div>
      {days.map(([d, picks]) =>
        open.has(d) ? (
          <div key={d} className="c-hm">
            <time className="c-dt" dateTime={d}><small>{Number(d.slice(5, 7))}月</small><b>{Number(d.slice(8))}</b><small>{d === today ? "今日" : `${WD[new Date(`${d}T00:00:00Z`).getUTCDay()]}曜日`}</small></time>
            <div>
              {picks.map(([who, s, t, text, c]) => (
                <div key={s} className="c-hr">
                  <Link href={`/manga/${s}`}><Cv c={c} t={t} s={s} /></Link>
                  <div>
                    <Link href={`/manga/${s}`}><b>{t}</b><q>{text}</q><small>{names[who]}</small></Link>
                    <B2 w={{ s, t }} />
                  </div>
                </div>
              ))}
            </div>
          </div>
        ) : (
          <div key={d} hidden>{d}{picks.map(([who, s, t, text]) => <p key={s}><a href={`/manga/${s}`}>{t}</a> {text} {names[who]}</p>)}</div>
        ),
      )}
      {list.length > n && <button type="button" className="more" onClick={() => setN(n + 10)}>もっと前の日を見る</button>}
    </>
  );
}
