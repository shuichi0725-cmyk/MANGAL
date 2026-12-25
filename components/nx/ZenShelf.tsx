"use client";

import Link from "next/link";
import { useEffect, useRef, type MouseEvent } from "react";
import { REST, zenQuery, type Spine, type ZenWork } from "@/lib/zenShelf";
import { amazonByName, openStoreApp } from "@/lib/storeLinks";
import { bookLinks, REL, useKept } from "./CornerParts";
import { Cv } from "./parts";
import "./hub.css";

/** 10種の全集の札。 今の全集が見える所まで送っておく */
export function ZenTabs({ list, at }: { list: [key: string, name: string, total: number][]; at: string }) {
  const nav = useRef<HTMLElement>(null);
  useEffect(() => {
    const el = nav.current;
    const on = el?.querySelector<HTMLElement>("[aria-current]");
    if (el && on) el.scrollLeft = on.offsetLeft - 16;
  }, [at]);
  return (
    <nav className="ch" aria-label="全集" ref={nav}>
      {list.map(([k, t, n]) => <Link key={k} href={`/zenshuu/${k}`} aria-current={k === at ? "page" : undefined}>{t}<small>{n}</small></Link>)}
    </nav>
  );
}

/** 全集の棚 = 背表紙を並べ、押すと中身を下の帯に出す(2026-12-25 見直し案 17A)。
 *  背は作品の頁への本物のリンク(別の窓で開く・検索エンジンが辿る)。 ふつうに押した時だけ、頁を移らずに中身を出す */
export default function ZenShelf({ id, name, works, spines, num }: { id: string; name: string; works: ZenWork[]; spines: Spine[]; /** 巻の番号のある全集 */ num: boolean }) {
  const [on, set] = useKept(`zen:${id}`, 0);
  const box = useRef<HTMLDivElement>(null);
  const find = useRef<HTMLDetailsElement>(null);
  const v = spines[on];
  const w = works[v.g];
  const q = zenQuery(v, w.t, name);
  // 紙 = その巻の商品ページ / Kindle = 「作品名 全集名」で探す(紙の古い全集の商品ページには Kindle 版が付いていない)
  const paper = bookLinks(v.i, v.c, q).paper;
  const named = works.filter((x) => x.t !== REST);
  const pick = (e: MouseEvent) => {
    const el = (e.target as Element).closest(".c-sp");
    if (!el || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    e.preventDefault();
    set([...box.current!.children].indexOf(el));
  };
  const jump = (at: number) => {
    set(at);
    if (find.current) find.current.open = false;
    requestAnimationFrame(() => box.current?.children[at]?.scrollIntoView({ block: "center", behavior: "smooth" }));
  };
  return (
    <>
      {named.length > 3 && (
        <details className="dd c-find" ref={find}>
          <summary><b>作品の名前で探す</b><small>{named.length}作品</small><i /></summary>
          <div className="ch w">
            {works.map((x) => <button key={x.t} type="button" aria-pressed={x === w} onClick={() => jump(x.at)}>{x.t}<small>{x.n}冊</small></button>)}
          </div>
        </details>
      )}
      <div className="c-sps" ref={box} onClick={pick}>
        {spines.map((x, i) => {
          const p = {
            className: `c-sp c-k${x.g % 8}${i === on ? " c-on" : ""}${x.g === v.g && w.n > 1 ? " c-same" : ""}`,
            title: x.t,
            "aria-current": i === on ? ("true" as const) : undefined,
            children: <><b>{x.n}</b><span>{x.b}</span>{x.m && <i>{x.m}</i>}</>,
          };
          return x.s ? <a key={i} href={`/manga/${x.s}`} {...p} /> : <button key={i} type="button" {...p} />;
        })}
      </div>
      <div className="c-dk" aria-live="polite">
        <Cv c={v.c} t={v.b} s={w.t} />
        <div>
          <em>{num && v.n ? `第${v.n}巻` : name}</em>
          <h3>{v.t}</h3>
          <small>{[w.n > 1 && w.t !== REST && `${w.t} ${w.n}冊`, v.d, v.x && "非漫画巻(特例掲載)", !v.s && "作品のページはありません"].filter(Boolean).join("・")}</small>
        </div>
        <div className="ac">
          <a href={amazonByName(q).kindle} target="_blank" rel={REL} className="b k">Kindleで読む</a>
          <a href={paper} target="_blank" rel={REL} className="b p" onClick={(e) => openStoreApp(e, paper, "amazon")}>紙の本</a>
          {v.s && <Link href={`/manga/${v.s}`} className="b w">詳細</Link>}
        </div>
      </div>
    </>
  );
}
