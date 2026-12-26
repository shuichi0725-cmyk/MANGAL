"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { Cv } from "@/components/nx/parts";
import { FixForm } from "@/components/ShelfParts";
import { type ShelfId, cellLabel, volRange, volumeTiles } from "@/lib/myShelf";
import { soonDay } from "@/lib/shelfSoon";
import { type Card, Buy } from "./parts";
import VolPeek from "./VolPeek";

const md = (t: number) => {
  const d = new Date(t);
  return `${d.getMonth() + 1}/${d.getDate()}`;
};

/** 番号の札。 41巻以上は、持っている前半を帯に畳む(lib/myShelf volumeTiles)。 押す = その巻の表紙を下に開く */
function Tiles({ c, on, onPick }: { c: Card; on: number | null; onPick: (n: number) => void }) {
  const t = volumeTiles(c.item.owned ?? 0, c.note?.total ?? null);
  if (!t) return null;
  const up = c.note?.soon;
  const tile = (n: number, cls: string, what: string) => (
    <button key={n} type="button" className={`${cls}${on === n ? " on" : ""}`} aria-label={`${n}巻(${what})の表紙を見る`} onClick={() => onPick(n)}>
      {n}
    </button>
  );
  return (
    <div className="sh-n" role="group" aria-label="巻ごと">
      {t.band && (
        <button type="button" className="f" onClick={() => onPick(t.band!.from)}>
          {volRange(t.band.from, t.band.to)} 持っています
        </button>
      )}
      {t.tiles.map((x) => tile(x.n, x.state === "owned" ? "" : "m", x.state === "owned" ? "持っている" : "まだ"))}
      {t.tail && (
        <button type="button" className="f m" onClick={() => onPick(t.tail!.from)}>
          {volRange(t.tail.from, t.tail.to)} まだ
        </button>
      )}
      {up && !t.tail && tile(up[0], "u", `${soonDay(up[1])}発売`)}
    </div>
  );
}

/** 取り出した本の札。 押した先に全部そろえる(買う・買った・巻ごと・巻数を直す・棚を移す・取り出す) */
export default function Book({
  c,
  x,
  readOnly,
  onClose,
  onOwned,
  onBought,
  onMove,
  onRemove,
}: {
  c: Card;
  /** 印(▲)の横の位置。 PC の右の札には無い */
  x?: string;
  readOnly: boolean;
  onClose?: () => void;
  onOwned: (n: number) => void;
  onBought: () => void;
  onMove: (s: ShelfId) => void;
  onRemove: () => void;
}) {
  const { item, m, note, title, author } = c;
  const own = item.shelf === "own";
  const owned = item.owned ?? 0;
  const next = note?.next[0];
  const soon = note?.soon;
  const [a, b] = cellLabel(item, note, m?.status, c.total, c.soon);
  const [vol, setVol] = useState<number | null>(null);
  const [fix, setFix] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  // スマホ: 下の方の本を押した時、札が画面の外に開かないように
  useEffect(() => {
    if (x !== undefined) box.current?.scrollIntoView({ block: "nearest", behavior: "smooth" });
    // eslint-disable-next-line react-hooks/exhaustive-deps -- 開いた時の1回だけ
  }, []);
  const name = <h3>{title}</h3>;
  return (
    <div className="sh-p" ref={box} style={x ? ({ "--x": x } as React.CSSProperties) : undefined} role="region" aria-label={title}>
      {onClose && (
        <button type="button" className="x" aria-label="閉じる" onClick={onClose}>
          ×
        </button>
      )}
      <div className="r">
        {c.lost ? <Cv c={c.cover} t={title} /> : <Link href={`/manga/${item.slug}`} prefetch={false} tabIndex={-1} aria-hidden="true"><Cv c={c.cover} t={title} /></Link>}
        <div>
          {c.lost ? name : <Link href={`/manga/${item.slug}`} prefetch={false}>{name}</Link>}
          <p>{[item.edition, author].filter(Boolean).join("・")}</p>
          {c.lost ? (
            <p>この作品は見つからなくなりました</p>
          ) : note ? (
            <>
              <p className="st">{owned ? `${owned}巻まで持っています` : "まだ1冊も持っていません"}</p>
              {next ? (
                <p className="hot">{volRange(next, note.next[note.next.length - 1])}が出ています</p>
              ) : (
                !soon && note.kind !== "unknown" && <p className="hot k">{note.kind === "complete" ? "全巻そろいました" : m?.status === "hiatus" ? "最新まで・休載中です" : "出ている巻は、ぜんぶ持っています"}</p>
              )}
              {soon && <p className={next ? undefined : "hot"}>{soon[0]}巻は {soonDay(soon[1])} 発売</p>}
              {note.fixedEdition && <p>この版は、しまった時の{note.total}巻と比べています</p>}
            </>
          ) : (
            <>
              {(a || b) && <p className="st">{[a, b].filter(Boolean).join("・")}</p>}
              {m?.catch && <p className="ca">{m.catch}</p>}
            </>
          )}
          {!readOnly && <p className="dt">{md(item.addedAt)} から棚に</p>}
        </div>
      </div>
      {!c.lost && (own ? !!(next ?? soon) : true) && <Buy title={title} author={author} n={own ? (next ?? soon![0]) : undefined} />}
      {!readOnly && !c.lost && (!own || next) && (
        <button type="button" className="got" onClick={onBought}>
          {own ? `${next}巻を買った` : "1巻を買った → もってる へ"}
        </button>
      )}
      {!c.lost && own && <Tiles c={c} on={vol} onPick={(n) => setVol((v) => (v === n ? null : n))} />}
      {vol !== null && !c.lost && (
        <VolPeek
          slug={item.slug}
          edition={item.edition}
          title={title}
          author={author}
          n={vol}
          owned={owned}
          released={note?.total ?? null}
          onOwned={readOnly ? undefined : onOwned}
          onN={setVol}
          onClose={() => setVol(null)}
        />
      )}
      <div className="sh-o">
        {!c.lost && (
          <Link href={`/manga/${item.slug}`} prefetch={false}>
            漫画のページ
          </Link>
        )}
        {!readOnly && (
          <button type="button" aria-expanded={fix} onClick={() => setFix((v) => !v)}>
            {own ? "巻数・棚を直す" : "棚を移す"}
          </button>
        )}
      </div>
      {fix && !readOnly && <FixForm item={item} max={note?.total ?? null} onOwned={onOwned} onMove={onMove} onRemove={onRemove} />}
    </div>
  );
}
