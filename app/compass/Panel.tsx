"use client";

import { Fragment, useMemo, useState, type CSSProperties, type ReactNode } from "react";
import type { MangaListItem } from "@/lib/schema";
import { COLOR, NO_REGENRE, regenreDoor, tagChips, type Door, type Graph, type Regenre, type Tags } from "./compass";
import { doorCap, doorName, howMany, num, type Names } from "./words";

// ★束の一覧・絞る・組み替える。 スマホ = 下から出る札 / PC = 右の欄の下半分に出たまま。

const k = (color: string) => ({ "--k": color }) as CSSProperties;
const flip = (xs: string[], x: string) => (xs.includes(x) ? xs.filter((y) => y !== x) : [...xs, x]);

function Head({ title, close, onClose }: { title: string; close: string; onClose: () => void }) {
  return (
    <h3>
      {title}
      <button type="button" className="x" onClick={onClose}>
        {close}
      </button>
    </h3>
  );
}
const MixButton = ({ onMix }: { onMix: () => void }) => (
  <button type="button" className="mx" onClick={onMix}>
    ジャンルを組み替える<small>「ホラー抜き」「歴史入り」のように探す</small>
  </button>
);
const GROUPS = { author: "同じ作者", genre: "ジャンル", elem: "要素" };
type Group = keyof typeof GROUPS;
/** 札を種類ごとに分けて並べる */
const Groups = ({ of }: { of: (kind: Group) => ReactNode[] }) =>
  (Object.keys(GROUPS) as Group[]).map((kind) => {
    const xs = of(kind);
    return (
      xs.length > 0 && (
        <Fragment key={kind}>
          <h4 style={k(COLOR[kind])}>{GROUPS[kind]}</h4>
          <div className="cs">{xs}</div>
        </Fragment>
      )
    );
  });

/** PC の右の欄: 真ん中の本からのびる道を全部 */
export function AllDoors({ doors, names, on, onPoint, onOpen, onMix }: { doors: Door[]; names: Names; on: string | null; onPoint: (key: string | null) => void; onOpen: (key: string) => void; onMix: (() => void) | null }) {
  return (
    <div onPointerLeave={() => onPoint(null)}>
      <h3>この本からのびる道</h3>
      {doors.map((d) => (
        <button key={d.key} type="button" className={`rw${on === d.key ? " on" : ""}`} style={k(COLOR[d.kind])} onPointerEnter={(e) => e.pointerType === "mouse" && onPoint(d.key)} onClick={() => onOpen(d.key)}>
          <i>{doorCap(d)}</i>
          <span>{doorName(d, names)}</span>
          <em>{howMany(d)}</em>
        </button>
      ))}
      {onMix && <MixButton onMix={onMix} />}
    </div>
  );
}

/** スマホの「ほかの入口」: 輪に入りきらなかった作者・ジャンル・要素 */
export function MoreDoors({ doors, names, onOpen, onMix, onClose }: { doors: Door[]; names: Names; onOpen: (key: string) => void; onMix: (() => void) | null; onClose: () => void }) {
  const of = (kind: Group) =>
    doors
      .filter((d) => d.kind === kind)
      .map((d) => (
        <button key={d.key} type="button" style={k(COLOR[d.kind])} onClick={() => onOpen(d.key)}>
          {doorName(d, names)}
          <em>{num(d.items.length)}</em>
        </button>
      ));
  return (
    <>
      <Head title="ほかの入口" close="閉じる" onClose={onClose} />
      <Groups of={of} />
      {onMix && <MixButton onMix={onMix} />}
    </>
  );
}

/** 広げている束を、真ん中の本のジャンル・要素でさらに絞る */
export function Narrow({ graph, door, center, tags, names, count, onTags, onMix, onClose }: { graph: Graph; door: Door; center: MangaListItem; tags: Tags; names: Names; count: number; onTags: (t: Tags) => void; onMix: (() => void) | null; onClose: () => void }) {
  const chips = useMemo(() => tagChips(graph, door, center, tags), [graph, door, center, tags]);
  const of = (kind: Group) =>
    chips
      .filter((c) => c.kind === kind)
      .map((c) => (
        <button
          key={c.value}
          type="button"
          style={k(COLOR[kind])}
          aria-pressed={c.on}
          onClick={() => onTags(kind === "genre" ? { ...tags, genres: flip(tags.genres, c.value) } : { ...tags, themes: flip(tags.themes, c.value) })}
        >
          {kind === "genre" ? names.genre(c.value) : c.value}
          <em>{num(c.n)}</em>
        </button>
      ));
  return (
    <>
      <Head title="さらに絞る" close={`${num(count)}冊を見る`} onClose={onClose} />
      {chips.length ? <Groups of={of} /> : <h4>これ以上は絞れません</h4>}
      {onMix && <MixButton onMix={onMix} />}
    </>
  );
}

/** ジャンルを組み替える: 真ん中の本のジャンルを外す・ほかのジャンルを足す */
export function Mixer({ graph, center, visited, genres, names, init, onMix, onClose }: { graph: Graph; center: MangaListItem; visited: ReadonlySet<string>; genres: string[]; names: Names; init: Regenre | null; onMix: (r: Regenre) => void; onClose: () => void }) {
  const [r, setR] = useState<Regenre>(init ?? NO_REGENRE);
  const own = [...new Set(center.genres ?? [])];
  const changed = r.drop.length + r.add.length > 0;
  const n = useMemo(() => regenreDoor(graph, center, r, visited)?.items.length ?? 0, [graph, center, r, visited]);
  const chip = (g: string, part: "drop" | "add") => (
    <button key={g} type="button" className={part} style={k(COLOR.genre)} aria-pressed={r[part].includes(g)} onClick={() => setR({ ...r, [part]: flip(r[part], g) })}>
      {names.genre(g)}
    </button>
  );
  return (
    <>
      <Head title="ジャンルを組み替える" close="やめる" onClose={onClose} />
      {own.length > 0 && <h4>この本のジャンル(押すと外れる)</h4>}
      {own.length > 0 && <div className="cs">{own.map((g) => chip(g, "drop"))}</div>}
      <h4>足すジャンル</h4>
      <div className="cs">{genres.filter((g) => !own.includes(g)).map((g) => chip(g, "add"))}</div>
      <button type="button" className="mg" disabled={!n} onClick={() => onMix(r)}>
        {!changed ? "外すか、足すジャンルを選んでください" : n ? `この組み合わせの ${num(n)}冊を広げる` : "当てはまる漫画がありません"}
      </button>
    </>
  );
}
