import Link from "next/link";
import type { CSSProperties } from "react";
import { visibleSectionCount } from "@/lib/aiLeagueSchedule";
import { isoOf, mdOf, mod, todayNo, weekOf } from "@/lib/homeDays";
import type { MenuData } from "@/lib/menuData";
import { seasonNow } from "@/lib/menuFetch";
import { Pic } from "./RareShelf";

/** ≡メニューの「読みもの」。 2026-12-26: 10枚とも「表紙3枚と名前」では、何のコーナーか・きょう何が在るかが分からない(ユーザ)
 *  → きょうの中身を、コーナーごとに違う形で見せる。 中身はホームと同じ本(lib/menuData.ts)。
 *  ★メニューは押してから描く = 日付は、はじめから見ている人の物でよい。 d が無い間(読み込み中・失敗)も、名前と行き先と高さは同じ */
export default function MenuRead({ d, leave }: { d: MenuData | null; leave: () => void }) {
  const no = todayNo();
  const today = isoOf(no);
  const f = d?.f.length ? d.f[mod(no - d.b, d.f.length)] : null;
  const p = d?.p.length ? d.p[mod(no - d.b, d.p.length)] : null;
  const [head] = /^.*(?:漫画の|年代)(?=.)/.exec(f?.[0] ?? "") ?? [""];
  const open = visibleSectionCount(Date.now());
  const l = d ? (d.l.filter((x) => x[0] <= open).pop() ?? d.l[0]) : undefined;
  const season = d ? seasonNow(d.a) : undefined;
  const top = d?.r[0]?.[0];
  const go = { replace: true, onClick: leave };
  return (
    <div className="mr">
      <Link href="/tokushu" {...go} className="mr-f" style={f ? ({ "--a": f[1], "--x": f[2] } as CSSProperties) : undefined}>
        <b>日替わり特集<small>{mdOf(today)}({weekOf(today)})</small></b>
        <em>{head && <>{head}<br /></>}{f?.[0].slice(head.length)}</em>
        <span aria-hidden="true">{f?.[3].map((c) => <Pic key={c} c={c} />)}</span>
      </Link>
      <Link href="/sansedai-archive" {...go} className="mr-p">
        <i aria-hidden="true">{p && <Pic c={p[2]} />}</i>
        <span>
          <b>今日の一冊{p && <small>{p[0]}({p[1]})</small>}</b>
          <q>{p?.[3]}</q>
        </span>
      </Link>
      <Link href="/column-ai-league" {...go} className="mr-t mr-l">
        <b>AI書評家リーグ</b>
        <small>{l ? `今回は『${l[1]}』` : "\u00a0"}</small>
        <span aria-hidden="true">
          {l && <Pic c={l[2]} />}
          {l?.[3].slice(0, 5).map(([face, color], i) => <i key={i} style={{ "--c": color } as CSSProperties}>{face}</i>)}
        </span>
      </Link>
      <Link href="/rankings" {...go} className="mr-t mr-r">
        <b>なんでもランキング</b>
        <small>{top ? `連載中の最長は${top}巻` : "\u00a0"}</small>
        <span aria-hidden="true">{[1, 0, 2].map((i) => <i key={i}>{d?.r[i]?.[1] && <Pic c={d.r[i][1]} />}{i + 1}</i>)}</span>
      </Link>
      <Link href="/anime" {...go} className="mr-s">
        <span>
          <b>アニメの原作</b>
          <small>{d ? `${d.y}年から季節ごと` : "季節ごと"}</small>
        </span>
        <i aria-hidden="true">{season && d?.s[season]?.map((c) => <Pic key={c} c={c} />)}</i>
      </Link>
    </div>
  );
}
