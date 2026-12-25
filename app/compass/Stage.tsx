"use client";

import { useEffect, useRef, useState, type CSSProperties, type MouseEvent, type PointerEvent, type ReactNode, type RefObject } from "react";
import Dial from "./Dial";
import { heading, type Geo, type Pt } from "./places";
import type { Needle } from "./needle";

/** 置き方: 中心の座標・大きさの倍率・傾き(度) */
export type Pose = Pt & { sc?: number; rot?: number };
/** 舞台の1つ = 本(key は b+slug)か束(key は e+真ん中のslug+|+束の鍵) */
export type Node = Pose & {
  key: string;
  cls: string;
  /** 読み上げる名前 */
  label: string;
  w?: number;
  vars?: CSSProperties;
  /** 出てくる場所と、出るまでの間(ms) */
  from: Pose;
  wait: number;
  body: ReactNode;
};
export type Line = Pt & { key: string; color: string; wait: number; bend: number; cls: string; dot?: boolean };

/** 消える本が残っている時間(compass.css の .n.out と同じ) */
const LEAVE_MS = 440;
type Held = Node & { out?: number };

const tf = ({ x, y, rot = 0, sc = 1 }: Pose) => `translate(${x.toFixed(1)}px,${y.toFixed(1)}px) translate(-50%,-50%) rotate(${rot.toFixed(2)}deg) scale(${sc})`;

/** 消える本・束も少しの間残す(消える先へ動かす)。 ★DOM の並びは変えない = 差し直されると動きが途中で切れる */
function useHeld(list: Node[], leave: (n: Node) => Pose | null): Held[] {
  const [s, set] = useState<{ list: Node[]; all: Held[]; turn: number }>({ list: [], all: [], turn: 0 });
  let now = s;
  if (s.list !== list) {
    const next = new Map(list.map((n) => [n.key, n]));
    const turn = s.turn + 1;
    const kept = s.all.map((o): Held => {
      const n = next.get(o.key);
      next.delete(o.key);
      return n ?? (o.out ? o : { ...o, ...leave(o), out: turn });
    });
    now = { list, all: [...kept, ...next.values()], turn };
    set(now);
  }
  const { turn } = now;
  const leaving = now.all.some((n) => n.out === turn);
  useEffect(() => {
    if (leaving) setTimeout(() => set((v) => ({ ...v, all: v.all.filter((n) => !n.out || n.out > turn) })), LEAVE_MS);
  }, [leaving, turn]);
  return now.all;
}

export type StageActs = {
  /** 束を指す(null = やめる)・広げる */
  point: (key: string | null) => void;
  open: (key: string) => void;
  /** 本に乗る(null = やめる)・選ぶ */
  hover: (slug: string | null) => void;
  pick: (slug: string) => void;
  center: () => void;
  empty: () => void;
  /** 輪を回した。 done = 指を離した */
  turn: (round: number, done: boolean) => void;
  /** 指でなぞり始めた */
  drag: () => void;
};

export default function Stage({
  geo,
  R,
  scene,
  center,
  nodes,
  lines,
  leave,
  zoom,
  byYear,
  spots,
  rounds,
  needle,
  needleEl,
  acts,
  children,
}: {
  geo: Geo;
  /** 方位盤の半径 */
  R: number;
  /** 場面の名前。 変わるたびに糸が伸び直す */
  scene: string;
  /** 真ん中の本(slug) */
  center: string | null;
  nodes: Node[];
  lines: Line[];
  /** 消える物の行き先(null = その場で消える) */
  leave: (n: Node) => Pose | null;
  /** 選んだ本へ寄る(null = 寄らない) */
  zoom: string | null;
  /** 本の上に年を出す */
  byYear: boolean;
  /** 束の鍵と、指の向きに一番近い束を返す関数(束の輪の時だけ) */
  spots: ((p: Pt) => string | null) | null;
  /** 回せる輪(広げていて2回以上ある時だけ) */
  rounds: { now: number; total: number } | null;
  needle: RefObject<Needle | null>;
  needleEl: RefObject<SVGGElement | null>;
  acts: StageActs;
  children?: ReactNode;
}) {
  const { CX, CY } = geo;
  const held = useHeld(nodes, leave);
  const box = useRef<HTMLDivElement>(null);
  const grab = useRef<{ x: number; y: number; on: boolean; dial: boolean; key: string | null } | null>(null);
  /** なぞった直後の click は捨てる */
  const mute = useRef(false);
  const late = useRef<ReturnType<typeof setTimeout>>(undefined);
  /** 場面が替わった直後は押しても選ばない(出てくる途中の本が、押した束の上に重なっている) */
  const since = useRef(0);
  useEffect(() => {
    since.current = performance.now();
  }, [scene]);
  useEffect(() => () => clearTimeout(late.current), []);

  const at = (e: PointerEvent): Pt => {
    const r = (box.current as HTMLDivElement).getBoundingClientRect();
    return { x: e.clientX - r.left, y: e.clientY - r.top };
  };
  const nameOf = (el: Element | null | undefined) => el?.closest<HTMLElement>("[data-n]")?.dataset.n ?? "";
  const under = (e: PointerEvent) => nameOf(document.elementFromPoint(e.clientX, e.clientY));
  const doorIn = (n: string) => (n[0] === "e" ? n.slice(n.indexOf("|") + 1) : null);
  const bookIn = (n: string) => (n[0] === "b" && n.slice(1) !== center ? n.slice(1) : null);

  const down = (e: PointerEvent) => {
    if (e.button) return;
    if (!e.isPrimary) return cancel(); // 2本目の指 = 画面の拡大
    const p = at(e);
    const r = Math.hypot(p.x - CX, p.y - CY);
    grab.current = { x: e.clientX, y: e.clientY, on: false, dial: !!rounds && !zoom && r < R + 16 && r > R - 26, key: null };
    mute.current = false;
  };
  const move = (e: PointerEvent) => {
    let g = grab.current;
    if (g && e.pointerType === "mouse" && !e.buttons) g = grab.current = null; // 舞台の外で離していた
    if (!g) {
      if (e.pointerType !== "mouse") return;
      const n = nameOf(e.target as Element);
      clearTimeout(late.current);
      if (!spots) return acts.hover(bookIn(n));
      if (!needle.current?.spinning) return acts.point(doorIn(n));
      const { clientX, clientY } = e;
      late.current = setTimeout(() => acts.point(doorIn(nameOf(document.elementFromPoint(clientX, clientY)))), 420);
      return;
    }
    if (!g.on) {
      if (Math.hypot(e.clientX - g.x, e.clientY - g.y) < 10) return;
      g.on = true;
      box.current?.setPointerCapture(e.pointerId);
      acts.drag();
    }
    const p = at(e);
    if (spots) {
      g.key = doorIn(under(e)) ?? (Math.hypot(p.x - CX, p.y - CY) < 44 ? null : spots(p));
      acts.point(g.key);
    } else if (g.dial && rounds) {
      const a = heading(p, geo);
      needle.current?.to(a, { k: 260, c: 26 });
      const k = Math.floor(((((a % 360) + 360) % 360) / 360) * rounds.total);
      if (String(k) !== g.key) acts.turn(k, false);
      g.key = String(k);
    } else {
      g.key = bookIn(under(e)) ?? g.key;
      if (g.key) acts.hover(g.key);
    }
  };
  const up = () => {
    const g = grab.current;
    grab.current = null;
    if (!g?.on) return;
    mute.current = true;
    setTimeout(() => (mute.current = false), 60);
    if (!g.key) return;
    if (spots) acts.open(g.key);
    else if (g.dial) acts.turn(Number(g.key), true);
    else acts.pick(g.key);
  };
  const cancel = () => {
    grab.current = null;
    if (spots) acts.point(null);
    else acts.hover(null);
  };
  const click = (e: MouseEvent) => {
    if (mute.current) return void (mute.current = false);
    const n = nameOf(e.target as Element);
    if (!n) return acts.empty();
    if (performance.now() - since.current < 260) return;
    if (n === `b${center}`) return acts.center();
    const door = doorIn(n);
    if (door !== null) acts.open(door);
    else acts.pick(n.slice(1));
  };

  // ★触る面(.hit)と、上に重ねる物(children = 道具の列・案内)は分ける = ボタンを押した時に「空きを押した」にしない
  return (
    <div className="st">
      <div
        ref={box}
        className="hit"
        onPointerDown={down}
        onPointerMove={move}
        onPointerUp={up}
        onPointerCancel={cancel}
        onPointerLeave={(e) => {
          clearTimeout(late.current);
          if (e.pointerType === "mouse" && !grab.current) cancel();
        }}
        onClick={click}
      >
        <div className={`wd${zoom ? " z" : ""}${byYear ? " byyear" : ""}`} style={zoom ? { transform: zoom } : undefined}>
          <svg className="sv" aria-hidden="true">
            <g key={scene}>
              {lines.map((l) => {
                // 輪の縁から、少し曲げて
                const a = Math.atan2(l.y - CY, l.x - CX);
                const x0 = CX + R * Math.cos(a);
                const y0 = CY + R * Math.sin(a);
                const mx = (x0 + l.x) / 2 - Math.sin(a) * l.bend;
                const my = (y0 + l.y) / 2 + Math.cos(a) * l.bend;
                const d = `M${x0.toFixed(1)} ${y0.toFixed(1)}Q${mx.toFixed(1)} ${my.toFixed(1)} ${l.x.toFixed(1)} ${l.y.toFixed(1)}`;
                return (
                  <g key={l.key} style={{ "--k": l.color, "--w": `${l.wait}ms` } as CSSProperties}>
                    <path className="un" pathLength={1} d={d} />
                    <path className={`th ${l.cls}`} pathLength={1} d={d} />
                  </g>
                );
              })}
            </g>
            <g className="dial" style={{ transform: `translate(${CX}px,${CY}px) scale(${R / 100})` }}>
              <Dial needle={needleEl} />
            </g>
            {lines.map((l) => {
              const a = Math.atan2(l.y - CY, l.x - CX);
              return l.dot && <circle key={l.key} r={3.6} cx={CX + R * Math.cos(a)} cy={CY + R * Math.sin(a)} fill={l.color} stroke="#0b0b0b" strokeWidth={1.4} />;
            })}
          </svg>
          {held.map((n) => (
            <button
              key={n.key}
              type="button"
              data-n={n.key}
              className={`n ${n.cls}${n.out ? " out" : ""}`}
              aria-label={n.label}
              aria-hidden={n.out ? true : undefined}
              tabIndex={n.out ? -1 : undefined}
              style={{ ...n.vars, width: n.w, transform: tf(n), "--fr": tf(n.from), "--w": `${n.wait}ms` } as CSSProperties}
            >
              {n.body}
            </button>
          ))}
          {rounds && (
            <span className="rd" style={{ left: CX, top: CY + R }}>
              {(rounds.now + 1).toLocaleString("ja-JP")} / {rounds.total.toLocaleString("ja-JP")}回
            </span>
          )}
        </div>
      </div>
      {children}
    </div>
  );
}
