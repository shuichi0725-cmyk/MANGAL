"use client";

import { Fragment, type ReactNode } from "react";
import { Cv } from "@/components/nx/parts";
import { cellLabel } from "@/lib/myShelf";
import type { Card } from "./parts";

export type View = "grid" | "rows";

/** 棚板の、持っている分の長さ(%)。 残り = まだの巻(黄緑)。 1冊だけの時も見えるように 9割まで */
const wood = (c: Card) => (c.note?.next.length && c.note.total ? Math.min(90, (100 * (c.item.owned ?? 0)) / c.note.total) : 100);

/**
 * 棚の1段。 表紙が棚板の上に立ち、棚板は「持っている分 = 木の色 / 出ているのにまだの分 = 黄緑」。
 * 本を押すと、その行の下に札(panel)が開く。 PCでは札は右の列に出るので、ここには差し込まない(panel = null)。
 */
export function Board({
  cards,
  view,
  cols,
  small,
  open,
  onOpen,
  pick,
  panel,
}: {
  cards: Card[];
  view: View;
  cols: number;
  small?: boolean;
  open: string | null;
  onOpen: (c: Card) => void;
  /** 人にすすめる本を選んでいる間 */
  pick: { has: (key: string) => boolean; toggle: (key: string) => void } | null;
  panel: ((c: Card, x: string) => ReactNode) | null;
}) {
  const n = view === "rows" ? 1 : cols;
  const at = panel && !pick ? cards.findIndex((c) => c.key === open) : -1;
  const after = at < 0 ? -1 : Math.min(cards.length, (Math.floor(at / n) + 1) * n) - 1;
  // 棚板は端まで通す = 本の無い所にも板を敷く
  const blank = view === "rows" ? 0 : (n - (cards.length % n)) % n;
  return (
    <ul className={view === "rows" ? "sh-l" : `sh-g${small ? " sm" : ""}`} style={{ "--c": cols } as React.CSSProperties}>
      {cards.map((c, i) => {
        const on = pick ? pick.has(c.key) : c.key === open;
        const [a, b] = c.lost ? ["見つかりません", ""] : cellLabel(c.item, c.note, c.m?.status, c.total, c.soon);
        const go = !!c.note?.next.length;
        const last = i === cards.length - 1;
        return (
          <Fragment key={c.key}>
            <li className={`sh-v${go ? " go" : ""}${on ? " on" : ""}`} style={{ "--p": `${wood(c)}%` } as React.CSSProperties}>
              <button
                type="button"
                title={view === "grid" ? c.title : undefined}
                aria-label={`${c.title}${c.item.edition ? ` ${c.item.edition}` : ""}(${c.note?.text ?? [a, b].filter(Boolean).join("・")})`}
                {...(pick ? { "aria-pressed": on } : { "aria-expanded": on })}
                onClick={() => (pick ? pick.toggle(c.key) : onOpen(c))}
              >
                <Cv c={c.cover} t={c.title} cls="im" />
                {view === "rows" && (
                  <span className="tt">
                    <b>{c.title}</b>
                    <small>{[c.item.edition, c.author].filter(Boolean).join("・")}</small>
                    {c.item.shelf !== "own" && c.m?.catch && <em>{c.m.catch}</em>}
                  </span>
                )}
                <span className="lb">
                  <b>{a || "\u00a0"}</b>
                  {b && <small>{b}</small>}
                </span>
              </button>
            </li>
            {last && Array.from({ length: blank }, (_, k) => <li key={k} className="sh-v e" aria-hidden="true" />)}
            {i === after && <li className="sh-pl">{panel!(cards[at], view === "rows" ? "29px" : `${(100 * ((at % n) + 0.5)) / n}%`)}</li>}
          </Fragment>
        );
      })}
    </ul>
  );
}
