"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { meta, type Lite } from "@/lib/lite";
import { Book, Cv, useMore } from "./parts";
import "./hub.css";

/** 小さい表紙つきの1行(雑誌・出版社・年・題名索引の全作品の一覧)。 行ぜんぶが作品頁へのリンク */
export function Line({ w, hidden }: { w: Lite; hidden?: boolean }) {
  return (
    <Link href={`/manga/${w.s}`} className="tr2" hidden={hidden}>
      <Cv c={w.c} t={w.t} s={w.s} />
      <b>{w.t}</b>
      <small>{[w.a, meta(w, false)].filter(Boolean).join("・")}</small>
    </Link>
  );
}

/** はじめは first 作だけ見せて、残りは押したら(HTML には全部入れておく) */
export function Lines({ works, first = 24, label }: { works: Lite[]; first?: number; label?: string }) {
  const [all, showAll] = useMore();
  return (
    <>
      <div className="ls tls2">{works.map((w, i) => <Line key={w.s} w={w} hidden={!all && i >= first} />)}</div>
      {!all && works.length > first && <button type="button" className="more" onClick={showAll}>{label ?? `残りの${(works.length - first).toLocaleString()}作を見る`}</button>}
    </>
  );
}

/** 表紙だけの並び。 はじめは4段(スマホ16作・PC28作)、残りは押したら(HTML には全部入れておく) */
export function Grid({ works }: { works: Lite[] }) {
  const [all, showAll] = useMore();
  return (
    <>
      <div className={all ? "gr fold all" : "gr fold"}>{works.map((w) => <Book key={w.s} w={w} sub={w.a ?? ""} />)}</div>
      {!all && works.length > 16 && <button type="button" className={works.length > 28 ? "more" : "more nd"} onClick={showAll}>もっと見る</button>}
    </>
  );
}

/** 年代ごとに畳んだ一覧(雑誌の頁)。 はじめの upto 作は HTML に入れておき(検索エンジン用)、その先は開いた時に描く。
 *  works = 棚と同じ物(二重に持たない) / rest = これから始まる作品など、棚に無い分 */
export function Decades({ works, rest, upto }: { works: Lite[]; rest: Lite[]; upto: number }) {
  const [open, setOpen] = useState<Set<number>>(() => new Set());
  const groups: { d: number; from: number; list: Lite[] }[] = [];
  [...works, ...rest].forEach((w, i) => {
    const d = w.y ? Math.floor(w.y / 10) * 10 : 0;
    const g = groups.find((x) => x.d === d);
    if (g) g.list.push(w);
    else groups.push({ d, from: i, list: [w] });
  });
  return (
    <div className="dds">
      {groups.map(({ d, from, list }) => (
        <details key={d} className="dd" id={`y${d}`} onToggle={(e) => { if (e.currentTarget.open && !open.has(d)) setOpen(new Set(open).add(d)); }}>
          <summary><b>{d ? `${d}年代` : "年が分からない作品"}</b><small>{list.length.toLocaleString()}作</small><i /></summary>
          <div className="ls tls2">{(open.has(d) ? list : list.slice(0, Math.max(0, upto - from))).map((w) => <Line key={w.s} w={w} />)}</div>
        </details>
      ))}
    </div>
  );
}

/** 雑誌・出版社の一覧の1行 */
export type Hub = {
  k: string;
  n: string;
  /** 出版社の名前(数の前) */
  p?: string;
  /** 数の後ろに書く言葉 */
  q?: string;
  c: number;
  /** 表紙(可変部) */
  f: string[];
  /** 5年ごとの数 */
  h: number[];
};
/** はじめから表紙と棒まで HTML に入れる行の数。 その先は名前と数だけ入れておき、近づいたら描く */
const RICH = 24;

export function HubTable({ kind, rows, pubs }: { kind: "magazine" | "publisher" | "genre"; rows: Hub[]; /** 絞り込みの札(出版社の名前) */ pubs?: string[] }) {
  const [sort, setSort] = useState<"n" | "k">("n");
  const [pub, setPub] = useState("");
  const [rich, setRich] = useState(RICH);
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = box.current?.children[rich - 6];
    if (!el) return;
    const io = new IntersectionObserver((e) => { if (e[0].isIntersecting) setRich((v) => v + RICH * 2); }, { rootMargin: "700px" });
    io.observe(el);
    return () => io.disconnect();
  }, [rich, sort, pub]);
  const list = rows.filter((r) => !pub || r.p === pub);
  if (sort === "k") list.sort((a, b) => a.n.localeCompare(b.n, "ja"));
  return (
    <>
      <div className="ch" role="group" aria-label="並べ方と絞り込み">
        <button type="button" aria-pressed={sort === "n"} onClick={() => setSort("n")}>作品の多い順</button>
        <button type="button" aria-pressed={sort === "k"} onClick={() => setSort("k")}>名前の順</button>
        {pubs?.map((p) => <button key={p} type="button" className={pub === p ? "set" : undefined} aria-pressed={pub === p} onClick={() => setPub(pub === p ? "" : p)}>{p}</button>)}
      </div>
      <div className="ls" ref={box}>
        {list.map((r, i) => {
          const max = Math.max(1, ...r.h);
          return (
            <Link key={r.k} href={`/${kind}/${r.k}`} className="mr">
              <b>{r.n}</b>
              {i < rich && <span className="fan">{r.f.map((c, j) => <Cv key={c} c={c} t={r.n} cls={j > 3 ? "np" : ""} fan />)}</span>}
              <small>
                {[r.p, `${r.c.toLocaleString()}作${r.q ?? ""}`].filter(Boolean).join("・")}
                {i < rich && <span className="mini" aria-hidden="true">{r.h.map((v, j) => <i key={j} style={{ height: `${(v / max) * 100}%` }} />)}</span>}
              </small>
            </Link>
          );
        })}
      </div>
    </>
  );
}
