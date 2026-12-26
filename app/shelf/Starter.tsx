"use client";

import { Fragment, useEffect, useRef, useState } from "react";
import { Cv } from "@/components/nx/parts";
import { type ShelfItem, SHELVES } from "@/lib/myShelf";
import { type Soon, soonOf } from "@/lib/shelfSoon";
import type { Starter as Pick } from "@/lib/shelfStarters";
import { type NewBook, PutBook, type PutTo } from "./parts";

/**
 * 空の棚(初めての人が必ず最初に見る画面・2026-12-27)。 旧 = 「0冊・0・0」と空の箱と、ほかの頁への行き先だけだった。
 * 棚を説明するより、最初の1冊をその場で入れてもらう = いま続いている長い漫画を並べて、押すと「何巻まで?」。
 * 並べる本は頁の HTML に入っている(lib/shelfStarters)= 約3.4MBの一覧を待たない。
 */
export default function Starter({ picks, items, latest, soon, today, cols, onPut }: { picks: Pick[]; items: ShelfItem[]; /** 索引が届いた後の今の巻数 */ latest: (slug: string) => { max_edition_volumes: number; latest_date?: string | null } | undefined; soon: Map<string, Soon[]> | null; today: string; cols: number; onPut: PutTo }) {
  const [open, setOpen] = useState<string | null>(null);
  const box = useRef<HTMLDivElement>(null);
  // 下の方の本を押した時、札が画面の外に開かないように
  useEffect(() => {
    if (open) box.current?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }, [open]);
  const at = picks.findIndex((p) => p[0] === open);
  const after = at < 0 ? -1 : Math.min(picks.length, (Math.floor(at / cols) + 1) * cols) - 1;
  const book = ([slug, title, cover, author, vols]: Pick): NewBook => {
    const m = { slug, ...(latest(slug) ?? { max_edition_volumes: vols }) };
    return { slug, title, cover, author, total: m.max_edition_volumes, soon: soonOf(m, soon, today) };
  };
  return (
    <section className="sh-b">
      <h2>
        この中に、持っている漫画は?<small>アニメになった、いま続いている漫画を、長い順に</small>
      </h2>
      <ul className="sh-g nm" style={{ "--c": cols } as React.CSSProperties}>
        {picks.map(([slug, title, cover], i) => {
          const mine = items.find((x) => x.slug === slug);
          return (
            <Fragment key={slug}>
              <li className={`sh-v${open === slug ? " on" : ""}${mine ? " in" : ""}`}>
                <button type="button" title={title} aria-expanded={open === slug} aria-label={title} onClick={() => setOpen((o) => (o === slug ? null : slug))}>
                  <Cv c={cover} t={title} cls="im" />
                  <span className="lb">
                    <b>{mine ? (mine.shelf === "own" ? `${mine.owned}巻まで` : SHELVES.find((s) => s.id === mine.shelf)!.label) : title}</b>
                  </span>
                </button>
              </li>
              {i === after && open && (
                <li className="sh-pl">
                  <div className="sh-p" ref={box} style={{ "--x": `${(100 * ((at % cols) + 0.5)) / cols}%` } as React.CSSProperties}>
                    <button type="button" className="x" aria-label="閉じる" onClick={() => setOpen(null)}>
                      ×
                    </button>
                    <h3>{picks[at][1]}</h3>
                    <p>{picks[at][3]}</p>
                    <PutBook
                      key={open}
                      b={book(picks[at])}
                      onPut={(...a) => {
                        onPut(...a);
                        setOpen(null);
                      }}
                    />
                  </div>
                </li>
              )}
            </Fragment>
          );
        })}
      </ul>
    </section>
  );
}
