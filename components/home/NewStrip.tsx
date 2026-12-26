"use client";

import Link from "next/link";
import { useState } from "react";
import { Cv } from "@/components/nx/parts";
import { dayHref, dayTag, dayTitle, mdOf, openDay, shuffled, stripOf, weekOf, type NewBook, type NewDay } from "@/lib/homeDays";
import { groupPicks } from "@/lib/monthPicks";
import type { ShinkanMonth } from "@/lib/shinkanDates";

/** 1度に出す表紙(4つ×2段)。 残りは ‹ › でめくる(2026-12-20 ユーザ裁定「8冊ずつ」・12-15「発売日の分は全部見られる」) */
const PER = 8;

/** その日の、はじめの8枚の続き。 めくった時に初めて読む */
async function restOf(day: NewDay): Promise<NewBook[]> {
  const r = await fetch(`/shinkan/${day.d.slice(0, 7)}.json`);
  if (!r.ok) throw new Error(String(r.status));
  const m = (await r.json()) as ShinkanMonth;
  const items = m.days[day.d.slice(8)] ?? m.days[String(+day.d.slice(8))] ?? [];
  const seen = new Set(day.b.map((x) => x[0]));
  return groupPicks(shuffled(items).map((x) => ({ slug: x[0], title: x[2], authors: "", number: x[1], cover: x[3] })))
    .filter((x) => !seen.has(x.slug))
    .map((x) => [x.slug, x.title, x.cover ?? "", x.vols ?? "", x.number]);
}

/** 新刊 = 発売日の帯(棒の高さ = 冊数)と、その日の本 */
export default function NewStrip({ news, today }: { news: NewDay[]; today: string }) {
  const [picked, setPicked] = useState<string | null>(null);
  const [rest, setRest] = useState<Record<string, NewBook[]>>({});
  const [page, setPage] = useState(0);
  const [wait, setWait] = useState(false);
  const [bad, setBad] = useState(false);
  const day = news.find((d) => d.d === (picked ?? openDay(news, today)));
  if (!day) return null;
  const strip = stripOf(news, today);
  const top = Math.max(...strip.map((x) => x[1]), 1);
  const all = [...day.b, ...(rest[day.d] ?? [])];
  const pages = Math.max(1, Math.ceil((rest[day.d] ? all.length : day.g) / PER));
  const at = Math.min(page, pages - 1);
  const shown = all.slice(at * PER, at * PER + PER);
  const turn = async (n: number) => {
    if (n !== 0 && !rest[day.d]) {
      setWait(true);
      try {
        const got = await restOf(day);
        setRest((r) => ({ ...r, [day.d]: got }));
      } catch {
        setBad(true); // 読めない時は、一覧の頁へ案内する
        return;
      } finally {
        setWait(false);
      }
    }
    setPage(n);
  };
  return (
    <section className="ho-s">
      <h3>
        {dayTitle(day.d, today)}
        <small>{day.n.toLocaleString()}冊</small>
        <span><Link href={dayHref(day.d, today)}>ぜんぶ見る</Link></span>
      </h3>
      <div className="ho-d" role="group" aria-label="発売日">
        {strip.map(([d, n]) => (
          <button
            key={d}
            type="button"
            disabled={!n}
            aria-pressed={d === day.d}
            aria-label={`${mdOf(d)}(${weekOf(d)}) ${n}冊`}
            style={{ "--h": Math.round((n / top) * 42) } as React.CSSProperties}
            onClick={() => { setPicked(d); setPage(0); setBad(false); }}
          >
            <span>{dayTag(d, today)}<b>{+d.slice(8)}</b>{n || "–"}</span>
          </button>
        ))}
      </div>
      <div className="gr">
        {shown.map(([s, t, c, v, n]) => (
          <Link key={s} href={`/manga/${s}${n ? `#v${n}` : ""}`} className="v nw" data-n={v || "新刊"}>
            <span className="im"><Cv c={c} t={t} s={s} /></span>
            <span className="lb"><b>{t}</b></span>
          </Link>
        ))}
        {/* 最後の回の空きは見えない箱で埋める = めくっても下がずれない */}
        {pages > 1 && Array.from({ length: PER - shown.length }, (_, i) => <span key={i} className="v no" aria-hidden="true"><span className="im"><span className="cv" /></span><span className="lb"><b /></span></span>)}
      </div>
      {pages > 1 && !bad && (
        <div className="ho-n" aria-busy={wait}>
          <button type="button" aria-label="前の8冊" onClick={() => turn((at - 1 + pages) % pages)}>‹</button>
          <span>{at + 1} / {pages}</span>
          <button type="button" aria-label="次の8冊" onClick={() => turn((at + 1) % pages)}>›</button>
        </div>
      )}
      {bad && <p className="ho-x"><Link href={dayHref(day.d, today)}>{mdOf(day.d)}の新刊を、新刊のページで見る</Link></p>}
    </section>
  );
}
