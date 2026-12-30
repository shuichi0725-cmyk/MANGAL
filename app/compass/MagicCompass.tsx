"use client";

import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState, type CSSProperties, type ReactNode } from "react";
import type { MangaListItem } from "@/lib/schema";
import { ensureFullIndex, isCatchLoaded, isFullIndexLoaded, onIndexFailed, setIndexBase, useMangaIndex } from "@/lib/useMangaIndex";
import { BookCard, detailHref, Shop } from "./Card";
import { buildGraph, COLOR, doorsOf, hasTags, lottery, lotteryTop, NO_TAGS, regenreDoor, rng, roundRanges, tagCount, wrapRound, type Door, type Graph, type Regenre, type Tags } from "./compass";
import CompassLoading from "./CompassLoading";
import Finder from "./Finder";
import { Halftone } from "./halftone";
import KomaPage from "./KomaPage";
import { byAngle, dialSize, geoOf, heading, shapeOf, perRound, ringSpots, scatter, yearRows, type Geo, type Pt } from "./places";
import { Needle } from "./needle";
import { AllDoors, Mixer, MoreDoors, Narrow } from "./Panel";
import Stage, { type Line, type Node, type Pose, type StageActs } from "./Stage";
import { dropTripOnReturn, goOn, parseTrail, saveTrip, stepTo, takeTrip, trailUrl, type Saved, type Step } from "./trip";
import { useCompassHidden } from "./useHidden";
import { doorCap, doorName, doorTitle, howMany, inCommon, num, softTitle, type Names } from "./words";

// ★羅針盤 = 真ん中の1冊のまわりに「束」(同じ作者・同じ雑誌…)を置き、押すとその仲間の本が広がる。 1冊を選ぶと、その本が真ん中になる。
//   計算 = compass.ts / 置き場所 = places.ts / 舞台と指の操作 = Stage.tsx / 針 = needle.ts / 背景 = halftone.ts / 旅路の控え = trip.ts

// ★テスト環境だけ、本番の全件索引を読む(preview CI が public/prod-idx/ を作る。 テスト環境の索引は抜粋で、つながりがほぼ出ない)。
//   頁のJSは水和より前に評価されるので、ここで基点を変えれば最初の読み込みから /prod-idx になる。
//   module キャッシュは全頁共有 → この頁からは <a>(全頁読み込み)で出る(next/link を使わない)。
if (process.env.NEXT_PUBLIC_PREVIEW_FEATURES === "1" && typeof window !== "undefined") setIndexBase("/prod-idx");

/** 準備中の動きを最低これだけ見せる(2026-10-10 ユーザ「終わるのが早すぎて見れない・最低1秒」) */
const LOADING_MIN_MS = 1000;
/** 束を1回でも広げた人には、最初の案内を出さない */
const KNOWN = "mangal.compass.known.v1";

type State = Saved & {
  path: Step[];
  /** 束の在った所(本はここから出て、ここへ戻る)。 null = 真ん中 */
  from: Pt | null;
  /** マウスが乗っている・なぞっている 本 / 束 */
  hov: string | null;
  pt: string | null;
  panel: "more" | "narrow" | "mix" | null;
  /** 直前にした事(消える本の行き先が変わる) */
  how: "start" | "open" | "shut" | "go" | "turn";
};
const CLOSED = { open: null, re: null, tags: NO_TAGS, byYear: false, round: 0, pick: null, hov: null, pt: null, panel: null } as const;
type Doors = { id: string; ring: Door[]; more: Door[] };
/** 輪に置く1つ。 door が無い = 「ほか」 */
type Entry = { key: string; door: Door | null };

const Icon = ({ d, children }: { d: string; children?: ReactNode }) => (
  <svg viewBox="0 0 24 24" aria-hidden="true">
    {children}
    <path d={d} />
  </svg>
);
const any = <T,>(xs: readonly T[]): T => xs[Math.floor(Math.random() * xs.length)];

export default function MagicCompass({ magazines, genres, demographics }: { magazines: Record<string, string>; genres: Record<string, string>; demographics: Record<string, string> }) {
  // ───────── 索引 ─────────
  const index = useMangaIndex({ withCatch: true });
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    ensureFullIndex(); // つながりは全件で数える = 手すきを待たずに今すぐ
    return onIndexFailed(() => setFailed(true));
  }, []);
  const full = index && isFullIndexLoaded() ? index : null;
  const loaded = isCatchLoaded();
  // ★隠し要素は、届く・無い・待ち切れない のどれかが決まってから使う(後から足すと、まわりの本のくじを引き直してしまう)
  const hidden = useCompassHidden();
  const graph = useMemo<Graph | null>(() => (full && loaded && hidden.settled ? buildGraph(full, hidden.map) : null), [full, loaded, hidden]);
  const names = useMemo<Names>(() => ({ mag: (k) => magazines[k] ?? k, genre: (k) => genres[k] ?? k }), [magazines, genres]);

  // ───────── 旅 ─────────
  const [s, set] = useState<State>({ ...CLOSED, path: [], from: null, how: "start" });
  const to = useCallback((p: Partial<State>) => set((v) => ({ ...v, ...p })), []);
  /** いつも最新の状態(時間をおいてする事・指の操作で使う) */
  const now = useRef(s);
  now.current = s;
  const [find, setFind] = useState(false);
  const [koma, setKoma] = useState(false);
  const [hint, setHint] = useState<"first" | "help" | null>(null);
  const [toast, setToast] = useState("");
  const calm = useCalm();

  const step = s.path[s.path.length - 1] as Step | undefined;
  const cur = step?.slug ?? null;
  const pathId = s.path.map((p) => p.slug).join();
  // eslint-disable-next-line react-hooks/exhaustive-deps -- 通った本の並び(pathId)が同じなら同じ
  const visited = useMemo(() => new Set(s.path.map((p) => p.slug)), [pathId]);
  const item = useMemo(() => (cur ? (graph?.all.get(cur) ?? index?.find((m) => m.slug === cur) ?? null) : null), [cur, graph, index]);

  // ───────── 画面の大きさ ─────────
  const root = useRef<HTMLDivElement>(null);
  const card = useRef<HTMLDivElement>(null);
  /** 束を指しても下の札の高さが変わらないように覚える */
  const cardH = useRef(0);
  const [geo, setGeo] = useState<Geo>(() => geoOf(390, 480, "tall"));
  const measure = useCallback(() => {
    const r = root.current;
    const st = r?.querySelector(".st");
    if (!r || !st) return;
    const g = geoOf(st.clientWidth, st.clientHeight, shapeOf(r.clientWidth, r.clientHeight));
    setGeo((o) => (o.W === g.W && o.H === g.H && o.shape === g.shape ? o : g));
  }, []);
  useEffect(() => {
    const ro = new ResizeObserver(measure);
    if (root.current) ro.observe(root.current);
    return () => ro.disconnect();
  }, [measure]);
  const { wide, shape } = geo;
  /** 札が右に在る(PC・横向きのスマホ)= 道具の列も札の中 */
  const beside = shape !== "tall";

  // ───────── 束 ─────────
  const [doors, setDoors] = useState<Doors | null>(null);
  const known = useRef(new Map<string, Doors>());
  const count = useCallback((g: Graph, path: Step[]): Doors => {
    const id = path.map((p) => p.slug).join();
    let d = known.current.get(id);
    if (!d) {
      const m = g.all.get(path[path.length - 1].slug);
      d = { id, ...(m ? doorsOf(g, m, new Set(path.map((p) => p.slug))) : { ring: [], more: [] }) };
      if (known.current.size > 40) known.current.clear();
      known.current.set(id, d);
    }
    return d;
  }, []);
  useEffect(() => {
    if (!graph || !s.path.length) return;
    // 真ん中の本が動き出してから数える(動きを止めない)
    const t = setTimeout(() => setDoors(count(graph, s.path)), known.current.has(pathId) ? 0 : 40);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- 同上
  }, [graph, pathId, count]);
  const live = doors?.id === pathId ? doors : null;
  const per = perRound(geo);
  const seedOf = (key: string) => rng(`${step?.seed}:${key}`);

  const ring = useMemo<Entry[]>(() => {
    const xs: Entry[] = (live?.ring ?? []).map((door) => ({ key: door.key, door }));
    if (live?.more.length && !wide) {
      const at = xs.findIndex((e) => ["simel", "elem", "year"].includes(e.door?.kind ?? ""));
      xs.splice(at < 0 ? xs.length : at, 0, { key: "more", door: null });
    }
    return xs;
  }, [live, wide]);
  const spots = useMemo(() => ringSpots(ring.length, ring.findIndex((e) => !e.door), geo), [ring, geo]);
  const spotOf = (key: string | null) => spots[ring.findIndex((e) => e.key === key)] as (typeof spots)[number] | undefined;
  /** 束ごとの、広げた時に最初の回で出る本 */
  const decks = useMemo(() => {
    const out = new Map<string, MangaListItem[]>();
    if (graph) for (const d of [...(live?.ring ?? []), ...(live?.more ?? [])]) out.set(d.key, lotteryTop(d.items, seedOf(d.key), roundRanges(d.items.length, per)[0][1]).map((x) => graph.items[x.i]));
    return out;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [graph, live, per]);

  // ───────── 広げた束 ─────────
  const door = useMemo<Door | null>(() => {
    if (!s.open || !live || !graph || !item) return null;
    return s.re ? regenreDoor(graph, item, s.re, visited) : ([...live.ring, ...live.more].find((d) => d.key === s.open) ?? null);
  }, [s.open, s.re, live, graph, item, visited]);
  const pool = useMemo(() => {
    if (!door || !graph) return [];
    const xs = lottery(door.items, seedOf(door.key))
      .map((x) => graph.items[x.i])
      .filter((m) => hasTags(m, s.tags));
    return s.byYear ? xs.sort((a, b) => (a.year_started || 9999) - (b.year_started || 9999)) : xs;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [door, graph, s.tags, s.byYear]);
  const ranges = useMemo(() => roundRanges(pool.length, per), [pool, per]);
  const round = wrapRound(s.round, ranges.length);
  const books = useMemo(() => (ranges.length ? pool.slice(...ranges[round]) : []), [pool, ranges, round]);
  const tagKey = [...s.tags.genres, ...s.tags.themes].join();
  const scene = `${pathId}|${door?.key ?? (live ? "ring" : "")}|${round}|${s.byYear}|${tagKey}`;
  const place = useMemo(() => (s.byYear ? yearRows(books.length, geo) : scatter(books.length, scene, geo)), [books, geo, scene, s.byYear]);
  const pick = door ? s.pick : null;
  const hov = door ? s.hov : null;
  const spotOfBook = (slug: string | null) => place.at[books.findIndex((m) => m.slug === slug)] as Pt | undefined;

  // ───────── 針と背景 ─────────
  const needleEl = useRef<SVGGElement>(null);
  const needle = useRef<Needle | null>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const tone = useRef<Halftone | null>(null);
  useEffect(() => {
    const n = (needle.current = new Needle(() => needleEl.current));
    const t = (tone.current = new Halftone(canvas.current as HTMLCanvasElement));
    n.paint();
    const shiver = setInterval(() => !document.hidden && n.shiver(), 5200);
    return () => {
      clearInterval(shiver);
      n.stop();
      t.destroy();
    };
  }, []);
  useEffect(() => {
    if (needle.current) needle.current.calm = calm;
  }, [calm]);
  useEffect(() => tone.current?.size(geo.W, geo.H, geo.CX, geo.CY, wide ? { max: 0.27, min: 0.13 } : { max: 0.31, min: 0.17 }), [geo, wide]);
  useEffect(() => {
    if (item) tone.current?.show(item.cover, calm);
  }, [item, calm]);
  // 針 = 指した束・選んだ本の方を向く
  const aim = door ? (pick ?? hov) : s.pt;
  useEffect(() => {
    const p = door ? spotOfBook(aim) : spotOf(aim);
    if (p) needle.current?.to(heading(p, geo));
    // eslint-disable-next-line react-hooks/exhaustive-deps -- 指した物が替わった時だけ
  }, [aim]);
  useEffect(() => {
    if (now.current.how === "turn" && ranges.length) needle.current?.to((round / ranges.length) * 360);
  }, [round, ranges.length]);
  // 着いた時・閉じた時は、ゆっくり どれか1つの束の方を向く
  useEffect(() => {
    if (!live || door) return;
    const t = setTimeout(() => {
      const xs = spots.filter((_, i) => ring[i].door);
      if (xs.length && !now.current.pt) needle.current?.to(heading(any(xs), geo), { k: 34, c: 4.2 });
    }, 420);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- 着いた時・閉じた時だけ
  }, [live, !door]);

  // ───────── 旅の始まり ─────────
  const [hold, setHold] = useState(true);
  const wantOpen = useRef<string | null>(null);
  useEffect(() => {
    const qs = new URLSearchParams(window.location.search);
    if (qs.has("find")) setFind(true);
    wantOpen.current = qs.get("open");
    const t = setTimeout(() => setHold(false), window.matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : LOADING_MIN_MS);
    const off = dropTripOnReturn();
    return () => {
      clearTimeout(t);
      off();
    };
  }, []);
  useEffect(() => {
    if (cur || hold || !index?.length) return;
    // 二重に始めない(始まっていたら何もしない)
    const start = (p: Partial<State>) => set((v) => (v.path.length ? v : { ...v, ...p }));
    const saved = takeTrip();
    if (saved) return start(saved);
    const qs = new URLSearchParams(window.location.search);
    const known = (slug: string) => index.some((m) => m.slug === slug);
    // 送られた旅路(?trail=)→ ?from= → くじ。 先頭100件の索引に無い本がある間は、全件を待つ
    const trail = parseTrail(qs.get("trail")).filter((t) => full === null || known(t.slug));
    if (trail.length && (full || trail.every((t) => known(t.slug)))) return start({ path: trail });
    const from = qs.get("from");
    if (from && known(from)) return start({ path: [stepTo(from)] });
    // ★くじ = 書影と紹介文のある全作品から1冊(人気で選ばない)
    if (graph?.items.length) start({ path: [stepTo(any(graph.items).slug)] });
  }, [cur, hold, index, full, graph]);

  // ───────── する事 ─────────
  const shown = useRef(books);
  shown.current = books;
  const next = useRef<ReturnType<typeof setTimeout>>(undefined);
  /** 少し後でする(次の操作が来たら取り消す) */
  const after = (ms: number, f: () => void) => {
    clearTimeout(next.current);
    next.current = setTimeout(f, calm ? 40 : ms);
  };
  useEffect(() => () => clearTimeout(next.current), []);
  const say = useCallback((msg: string) => setToast(msg), []);
  useEffect(() => {
    if (!toast) return;
    const t = setTimeout(() => setToast(""), 2600);
    return () => clearTimeout(t);
  }, [toast]);

  const point = (key: string | null) => {
    if (now.current.pt !== key) to({ pt: key });
  };
  const openNow = (key: string) => {
    const p = spotOf(key);
    to({ ...CLOSED, open: key, from: p ? { x: p.x, y: p.y } : null, how: "open" });
    try {
      window.localStorage.setItem(KNOWN, "1");
    } catch {
      /* 覚えられなくても動く */
    }
  };
  const open = (key: string) => {
    setHint(null);
    if (key === "more") return to({ panel: "more", pt: null });
    to({ pt: key, panel: null });
    after(170, () => openNow(key)); // 針が向くのを見せてから
  };
  const shut = () => to({ ...CLOSED, how: "shut" });
  const viewNow = (): Saved => ({ open: s.open, re: s.re, tags: s.tags, byYear: s.byYear, round, pick });
  const go = (slug: string) => {
    setHint(null);
    setKoma(false);
    const view = door ? { ...viewNow(), pick: null } : undefined;
    set((v) => ({ ...v, ...CLOSED, path: goOn(v.path, view, stepTo(slug, door?.kind)), how: "go" }));
  };
  /** 旅路の i 番目の本へ戻る。 そこで広げていた束と回も開き直す */
  const jump = (i: number) => set((v) => ({ ...v, ...CLOSED, ...v.path[i]?.view, from: null, path: v.path.slice(0, i + 1), how: "start" }));
  const start = (slug: string) => {
    setFind(false);
    set((v) => ({ ...v, ...CLOSED, path: [stepTo(slug)], how: "start" }));
  };
  const turn = (k: number) => to({ round: wrapRound(k, ranges.length), pick: null, hov: null, from: null, how: "turn" });
  const choose = (slug: string) => (now.current.pick === slug ? go(slug) : to({ pick: slug, hov: null }));
  /** 針にまかせる: 針が回って束を1つ選び、広げて、その中の1冊を指す */
  const spin = () => {
    setHint(null);
    const all = ring.filter((e) => e.door);
    const many = all.filter((e) => (e.door as Door).items.length > 1);
    if (!all.length) return;
    const { key } = any(many.length ? many : all);
    to({ pt: null, panel: null });
    needle.current?.to(heading(spotOf(key) as Pt, geo), { turns: 3, k: 15, c: 4.6 });
    after(1500, () => {
      to({ pt: key });
      after(520, () => {
        openNow(key);
        after(1150, () => shown.current.length && to({ pick: any(shown.current).slug, hov: null }));
      });
    });
  };
  const exit = () => {
    const inside = document.referrer.startsWith(`${window.location.origin}/`) && window.history.length > 1;
    if (inside) window.history.back();
    else window.location.assign("/");
  };
  const back = () => {
    clearTimeout(next.current);
    if (s.panel) to({ panel: null });
    else if (pick) to({ pick: null, hov: null });
    else if (door) shut();
    else if (s.path.length > 1) jump(s.path.length - 2);
    else return false;
    return true;
  };
  const share = async () => {
    if (!s.path.length) return;
    const url = trailUrl(s.path);
    try {
      if (navigator.share) await navigator.share({ title: `『${item?.title ?? ""}』から羅針盤で次の一冊を探す - MANGAL`, url });
      else {
        await navigator.clipboard.writeText(url);
        say("旅路のリンクをコピーしました");
      }
    } catch (e) {
      if ((e as Error).name !== "AbortError") say("送れませんでした");
    }
  };
  const leaveForDetail = () => saveTrip(s.path, viewNow());

  const [dialAt, setDialAt] = useState<number | null>(null);
  const acts: StageActs = {
    point,
    open: (key) => (clearTimeout(next.current), open(key)),
    hover: (slug) => now.current.hov !== slug && to({ hov: slug }),
    pick: (slug) => (clearTimeout(next.current), choose(slug)),
    center: () => {
      clearTimeout(next.current);
      if (pick) to({ pick: null, hov: null });
      else if (door) shut();
      else setKoma(true);
    },
    empty: () => {
      clearTimeout(next.current);
      if (s.panel) to({ panel: null });
      else if (pick) to({ pick: null, hov: null });
      else if (door) shut();
      else point(null);
    },
    turn: (k, done) => {
      setDialAt(done ? null : k);
      if (done) turn(k);
    },
    drag: () => {
      clearTimeout(next.current);
      setHint(null);
    },
  };

  // ───────── 鍵盤 ─────────
  useEffect(() => {
    const on = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        if (find) setFind(false);
        else if (koma) setKoma(false);
        else back();
        return;
      }
      if (find || koma || (e.target as HTMLElement).matches("input")) return;
      const d = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
      if (d && !door && ring.length) {
        const i = ring.findIndex((x) => x.key === s.pt);
        point(ring[(i < 0 ? (d > 0 ? 0 : ring.length - 1) : i + d + ring.length) % ring.length].key);
      } else if (d && books.length) {
        // 方位盤を回る順
        const xs = books.map((m, i) => ({ slug: m.slug, a: (heading(place.at[i], geo) + 360) % 360 })).sort((a, b) => a.a - b.a);
        const i = xs.findIndex((x) => x.slug === (pick ?? hov));
        to({ pick: null, hov: xs[(i < 0 ? (d > 0 ? 0 : xs.length - 1) : i + d + xs.length) % xs.length].slug });
      } else if (e.key === "Enter" && document.activeElement === document.body) {
        if (!door && s.pt) open(s.pt);
        else if (pick ?? hov) choose((pick ?? hov) as string);
      } else return;
      e.preventDefault();
    };
    window.addEventListener("keydown", on);
    return () => window.removeEventListener("keydown", on);
  });

  // ───────── その他の仕掛け ─────────
  // 全画面の間は下の頁を動かさない。 引っ張って再読み込みも止める
  useEffect(() => {
    const st = document.documentElement.style;
    const { overflow, overscrollBehavior } = st;
    Object.assign(st, { overflow: "hidden", overscrollBehavior: "none" });
    return () => void Object.assign(st, { overflow, overscrollBehavior });
  }, []);
  // ?open=(ホームの入口の束)= 着いたら広げる / はじめての人には案内を出す
  useEffect(() => {
    if (!live?.ring.length) return;
    const want = wantOpen.current;
    wantOpen.current = null;
    if (want && !now.current.open && [...live.ring, ...live.more].some((d) => d.key === want)) return after(900, () => open(want));
    try {
      if (window.localStorage.getItem(KNOWN)) return;
    } catch {
      return;
    }
    setHint((h) => h ?? "first");
    // eslint-disable-next-line react-hooks/exhaustive-deps -- 束が出た時だけ
  }, [live]);
  useEffect(() => {
    if (hint !== "first") return;
    const t = setTimeout(() => setHint(null), 6500);
    return () => clearTimeout(t);
  }, [hint]);
  // 選んだ本のまわりを先に数えておく(進んだ時に待たせない)
  useEffect(() => {
    if (!pick || !graph) return;
    const t = setTimeout(() => count(graph, [...now.current.path, stepTo(pick)]), 700);
    return () => clearTimeout(t);
  }, [pick, graph, count]);
  // 旅路の右端(いまの本)を見せる
  const trail = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (trail.current) trail.current.scrollLeft = 1e5;
  }, [pathId]);
  // ★舞台は、真ん中の本・広げた束が替わった時だけ測り直す(選ぶたびに札の高さが変わっても、本を動かさない)
  useLayoutEffect(() => {
    if (!door && !s.pt && card.current) cardH.current = card.current.offsetHeight;
    measure();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [measure, item, loaded, door?.key, shape]);

  // ───────── 舞台に置く物 ─────────
  const { R, cw } = dialSize(geo, !!door);
  const mid = { x: geo.CX, y: geo.CY };
  const book = (m: MangaListItem): ReactNode => (
    <>
      <span className="yr">{m.year_started ? `${m.year_started}年` : ""}</span>
      <span className="cv">
        {/* eslint-disable-next-line @next/next/no-img-element -- 外部CDN直リンク */}
        {m.cover ? <img src={m.cover} alt="" className="bg-white" decoding="async" draggable={false} /> : <i>{m.title}</i>}
      </span>
      <span className="tt">{softTitle(m.title)}</span>
    </>
  );
  const nodes: Node[] = [];
  const lines: Line[] = [];
  if (item) nodes.push({ key: `b${item.slug}`, cls: `bk ctr${pick ? " dim" : ""}`, label: `真ん中の本『${item.title}』${door ? "へ戻る" : "の紹介を開く"}`, w: cw, ...mid, from: { ...mid, sc: 0.6 }, wait: 0, body: book(item) });
  if (item && !door) {
    const used = new Set([item.slug]);
    const late = s.how === "go" ? 160 : 100;
    ring.forEach((e, i) => {
      const p = spots[i];
      const color = COLOR[e.door?.kind ?? "more"];
      const on = !s.pt ? "" : s.pt === e.key ? " on" : " off";
      const n = live?.more.length ?? 0;
      // 見せる表紙 = 広げると出る本のうち3冊。 いちばん上の1冊は、ほかの束と重ならない本
      const deck = decks.get(e.key) ?? [];
      const fresh = deck.filter((m) => !used.has(m.slug));
      const fan = (fresh.length ? fresh : deck).slice(0, fresh.length ? 3 : 1);
      if (fan[0]) used.add(fan[0].slug);
      const wait = late + i * 45;
      lines.push({ key: e.key, x: p.x, y: p.y, color, wait, bend: i % 2 ? 13 : -13, cls: on, dot: true });
      nodes.push({
        key: `e${item.slug}|${e.key}`,
        cls: `et ${p.side ?? ""}${e.door ? "" : " mo"}${on}`,
        label: e.door ? `${doorCap(e.door)} ${doorName(e.door, names)} ${howMany(e.door)}を広げる` : `ほかの入口 あと${n}`,
        x: p.x + (p.side === "r" ? 58 : p.side === "l" ? -58 : 0),
        y: p.y,
        vars: { "--k": color, "--bw": `${p.bw.toFixed(1)}px`, "--lw": `${p.lw}px` } as CSSProperties,
        from: { ...mid, sc: 0.4 },
        wait,
        body: (
          <>
            <span className={`bd${fan.length < 2 ? " solo" : ""}`}>
              {/* eslint-disable-next-line @next/next/no-img-element -- 外部CDN直リンク */}
              {[...fan].reverse().map((m) => m.cover && <img key={m.slug} src={m.cover} alt="" className="bg-white" decoding="async" draggable={false} />)}
              {!e.door && (live?.more ?? []).slice(0, 9).map((d) => <s key={d.key} style={{ background: COLOR[d.kind] }} />)}
            </span>
            <span className="lb">
              <i>
                {e.door ? doorCap(e.door) : "ほかの入口"}
                {e.door && <em>{howMany(e.door)}</em>}
              </i>
              <b>{e.door ? doorName(e.door, names) : `あと${n}`}</b>
            </span>
          </>
        ),
      });
    });
  }
  if (door) {
    const r = rng(scene);
    books.forEach((m, i) => {
      const p = place.at[i];
      const cls = pick === m.slug ? " pk" : pick ? " dim" : hov === m.slug ? " hv" : "";
      const sc = pick === m.slug ? (wide ? 1.22 : 1.24) : !pick && hov === m.slug ? 1.14 : 1;
      const lean = (r() - 0.5) * 3.4;
      lines.push({ key: m.slug, ...p, color: COLOR[door.kind], wait: 80 + i * 30, bend: i % 2 ? 10 : -10, cls: "bk" });
      nodes.push({
        key: `b${m.slug}`,
        cls: `bk${cls}`,
        label: pick === m.slug ? `『${m.title}』を真ん中に置く` : `『${m.title}』を選ぶ`,
        w: place.w,
        ...p,
        rot: s.byYear ? 0 : lean,
        sc,
        from: s.from ? { ...s.from, sc: 0.62, rot: (i - 4) * 5 } : { ...mid, sc: 0.5 },
        wait: 40 + i * 34,
        body: book(m),
      });
    });
  }
  const leave = (n: Node): Pose | null => {
    if (s.how === "shut") return n.key[0] === "b" ? { ...(s.from ?? mid), sc: 0.55 } : null;
    // 進む前の真ん中の本 = 上の旅路へ
    if (s.how === "go") return n.key === `b${s.path[s.path.length - 2]?.slug}` ? { x: Math.min(geo.W - 150, 60 + s.path.length * 44), y: -40, sc: 0.35 } : null;
    if (s.how === "turn") return { x: n.x + (n.x - geo.CX) * 0.9, y: n.y + (n.y - geo.CY) * 0.9, sc: 0.8 };
    return null;
  };
  // 選んだ本へ寄る
  const zp = spotOfBook(pick);
  const zoom = zp
    ? (() => {
        const k = wide ? 1.12 : 1.16;
        const f = wide ? 0.3 : 0.42;
        return `translate(${(zp.x + (geo.CX - zp.x) * f - k * zp.x).toFixed(1)}px,${(zp.y + (geo.CY - (wide ? 0 : 8) - zp.y) * f - k * zp.y).toFixed(1)}px) scale(${k})`;
      })()
    : null;

  // ───────── 下の札(PC = 右の欄) ─────────
  const bookOf = (slug: string | null) => (slug ? (books.find((m) => m.slug === slug) ?? null) : null);
  const seen = bookOf(pick ?? hov);
  const ptDoor = door ? null : (live ? [...live.ring, ...live.more] : []).find((d) => d.key === s.pt);
  const kc = door ? COLOR[door.kind] : ptDoor ? COLOR[ptDoor.kind] : COLOR.more;
  const total = pool.length;
  const canMix = !!graph && !!item?.genres?.length;
  const mix = () => to({ panel: "mix", pt: null });
  const cardBody = seen && item ? (
    <BookCard key={seen.slug} m={seen} common={inCommon(item, seen, names)} loaded={loaded} onSay={say} />
  ) : door ? (
    <>
      <h2>
        {[doorTitle(door, names, s.re), ...s.tags.genres.map(names.genre), ...s.tags.themes].join(" × ")} <em>{num(total)}冊</em>
      </h2>
      <p className="ht">
        {total ? "気になる表紙を押すと、どんな話かが出ます。" : "この組み合わせの本は、ありません。"}
        {ranges.length > 1 && <span>真ん中の輪を回すと、別の本に替わります。</span>}
      </p>
      <p className="nt">人気の順ではありません。近い本ほど先に出やすい、くじです。</p>
      {wide && (
        <ol className="tl" onPointerLeave={() => !pick && to({ hov: null })}>
          {books.map((m) => (
            <li key={m.slug}>
              <button type="button" onClick={() => choose(m.slug)}>
                {m.title}
              </button>
            </li>
          ))}
        </ol>
      )}
    </>
  ) : ptDoor ? (
    <>
      <h2>
        {doorTitle(ptDoor, names)} <em>{num(ptDoor.items.length)}冊</em>
      </h2>
      <div className="pv">
        {(decks.get(ptDoor.key) ?? []).slice(0, wide ? 8 : 7).map((m) => (
          <span key={m.slug}>
            {/* eslint-disable-next-line @next/next/no-img-element -- 外部CDN直リンク */}
            {m.cover && <img src={m.cover} alt="" className="bg-white" decoding="async" />}
            <b>{m.title}</b>
          </span>
        ))}
      </div>
    </>
  ) : s.pt === "more" ? (
    <>
      <h2>ほかの入口 あと{live?.more.length}</h2>
      <p className="ht">残りの入口を、まとめて出します。</p>
    </>
  ) : item ? (
    <BookCard key={item.slug} m={item} loaded={loaded} onSay={say} />
  ) : (
    <>
      <h2>好きな1冊から、となりの漫画へ。</h2>
      <p className="ht">真ん中の漫画のまわりに、作者・雑誌・年・ジャンル・要素のつながる漫画が出ます。</p>
    </>
  );
  const count8 = (k: number) => ranges[k][1] - ranges[k][0];
  const tools = (
    <div className="tb">
      {pick && seen ? (
        <>
          <button type="button" className="bt go" onClick={() => go(pick)}>
            この本を真ん中に →
          </button>
          <s />
          <Shop m={seen} onLeave={leaveForDetail} />
        </>
      ) : door ? (
        <>
          <button type="button" className="bt" onClick={shut}>
            × 閉じる
          </button>
          {!wide && (
            <button type="button" className="bt" aria-pressed={tagCount(s.tags) > 0} onClick={() => to({ panel: "narrow" })}>
              絞る{tagCount(s.tags) || ""}
            </button>
          )}
          <button type="button" className="bt" aria-pressed={s.byYear} onClick={() => to({ byYear: !s.byYear, round: 0, from: null, hov: null, how: "turn" })}>
            年の順
          </button>
          <s />
          {ranges.length > 1 && (
            <span className="pn">
              {/* 1回目でも場所は空けておく = 「次の」の位置が動かない */}
              <button type="button" className="bt" aria-label={round ? `前の${count8(round - 1)}冊へ戻る` : "前の本はありません"} disabled={!round} onClick={() => turn(round - 1)}>
                ←
              </button>
              <button type="button" className="bt go" onClick={() => turn(round + 1)}>
                {round + 1 < ranges.length ? `次の${count8(round + 1)}冊 →` : "最初に戻る"}
              </button>
            </span>
          )}
        </>
      ) : (
        item && (
          <>
            <button type="button" className="bt cta" disabled={!ring.length} onClick={spin}>
              <svg viewBox="0 0 24 24" aria-hidden="true">
                <circle cx={12} cy={12} r={10} fill="none" stroke="currentColor" strokeWidth={1.8} />
                <path d="M12 3.6l3 8.4H9z" fill="currentColor" />
                <path d="M12 20.4l3-8.4H9z" fill="none" stroke="currentColor" strokeWidth={1.4} />
              </svg>
              針にまかせる
            </button>
            <s />
            <Shop m={item} onLeave={leaveForDetail} />
          </>
        )
      )}
    </div>
  );
  const closePanel = () => to({ panel: null });
  const panel = !graph || !item || !live ? null : s.panel === "mix" ? (
    <Mixer
      graph={graph}
      center={item}
      visited={visited}
      genres={Object.keys(genres)}
      names={names}
      init={s.re}
      onClose={closePanel}
      onMix={(re) => to({ ...CLOSED, open: "re", re, from: null, how: "open" })}
    />
  ) : door ? (
    <Narrow
      graph={graph}
      door={door}
      center={item}
      tags={s.tags}
      names={names}
      count={total}
      onTags={(tags) => to({ tags, round: 0, pick: null, hov: null, from: null, how: "turn" })}
      onMix={canMix && (door.kind === "sim" || door.kind === "genre") ? mix : null}
      onClose={closePanel}
    />
  ) : wide ? (
    <AllDoors doors={[...live.ring, ...live.more]} names={names} on={s.pt} onPoint={point} onOpen={open} onMix={canMix ? mix : null} />
  ) : (
    <MoreDoors doors={live.more} names={names} onOpen={openNow} onMix={canMix ? mix : null} onClose={closePanel} />
  );

  return (
    <div ref={root} className={`cp-root ${shape}`} data-reduce={calm || undefined}>
      <div className={`cp${s.panel === "mix" ? " mixing" : ""}`} style={{ "--kc": kc } as CSSProperties}>
        <header className="tr">
          <a className="hl" href="/">
            MANGAL.
          </a>
          <button type="button" onClick={() => back() || exit()} aria-label={s.path.length > 1 || door ? "1つ戻る" : "羅針盤を出る"}>
            <Icon d="M15 5l-7 7 7 7" />
          </button>
          <div className="path" ref={trail}>
            {s.path.length < 2 ? (
              <>
                <h1>羅針盤</h1>
                <small>1冊から、となりの漫画へ</small>
              </>
            ) : (
              s.path.map((p, i) => {
                const m = graph?.all.get(p.slug) ?? (p.slug === cur ? item : null);
                const last = i === s.path.length - 1;
                return (
                  <span key={i}>
                    {i > 0 && <i style={{ background: COLOR[p.kind] }} />}
                    <button type="button" className={last ? "on" : undefined} aria-current={last || undefined} aria-label={last ? `いまの真ん中『${m?.title ?? ""}』` : `『${m?.title ?? ""}』へ戻る`} onClick={() => !last && jump(i)}>
                      {/* eslint-disable-next-line @next/next/no-img-element -- 外部CDN直リンク */}
                      {m?.cover && <img src={m.cover} alt="" className="bg-white" draggable={false} />}
                    </button>
                  </span>
                );
              })
            )}
          </div>
          <button type="button" onClick={() => setFind(true)} aria-label="題名から始める">
            <Icon d="M15.5 15.5L21 21">
              <circle cx={10.5} cy={10.5} r={6.5} />
            </Icon>
          </button>
          <button type="button" onClick={() => setHint(hint ? null : "help")} aria-label="使い方" aria-expanded={hint === "help"}>
            <Icon d="M9.2 9.3a2.9 2.9 0 115 2c-1.3 1.1-2.2 1.6-2.2 3.1M12 17.6v.1">
              <circle cx={12} cy={12} r={9.2} />
            </Icon>
          </button>
          <button type="button" onClick={share} aria-label="旅路を送る">
            <Icon d="M12 15V3.5M8 7l4-4 4 4M5 12v8h14v-8" />
          </button>
        </header>

        <Stage
          geo={geo}
          R={R}
          scene={scene}
          center={cur}
          nodes={nodes}
          lines={lines}
          leave={leave}
          zoom={zoom}
          byYear={!!door && s.byYear}
          spots={
            door
              ? null
              : (p) => {
                  const i = byAngle(spots, geo, p);
                  return i === null ? null : ring[i].key;
                }
          }
          rounds={ranges.length > 1 ? { now: dialAt ?? round, total: ranges.length } : null}
          needle={needle}
          needleEl={needleEl}
          acts={acts}
        >
          <canvas ref={canvas} aria-hidden="true" style={{ width: geo.W, height: geo.H }} />
          {failed && !graph ? (
            <div className="ng">
              <p>作品の一覧が読み込めませんでした。</p>
              <button type="button" className="bt" onClick={() => window.location.reload()}>
                もう一度読み込む
              </button>
            </div>
          ) : (
            !live && !door && <CompassLoading geo={geo} item={!!item} />
          )}
          {live && !ring.length && !door && (
            <div className="ng" style={{ top: geo.CY + R * 1.4 }}>
              <p>この本からのびる道は、まだ見つかっていません。</p>
              <button type="button" className="bt" onClick={() => setFind(true)}>
                題名から始める
              </button>
            </div>
          )}
          {!beside && tools}
          {hint && (
            <div className={`hn ${hint}`}>
              <p>まわりの束{wide ? "に乗せると、針がそちらを向きます。押すと、" : "を押すと、"}その仲間の本が広がります。</p>
              {!wide && <p>指でなぞると、針がついてきます。</p>}
              {hint === "help" && (
                <>
                  <p>広がった本は、押すと話の中身が出て、もう一度押すと真ん中になります。</p>
                  <p>
                    <a href="/guide#compass">くわしい使い方</a>
                    <button type="button" onClick={() => setHint(null)}>
                      閉じる
                    </button>
                  </p>
                </>
              )}
            </div>
          )}
        </Stage>

        <div
          ref={card}
          className={`sh${ptDoor && !door ? " dr" : ""}`}
          aria-live="polite"
          style={beside ? undefined : door ? { minHeight: 150 } : s.pt ? { minHeight: cardH.current } : undefined}
        >
          <div className="in">{cardBody}</div>
          {beside && tools}
        </div>
        {/* 中身が替わったら、一番上から見せる(key) */}
        <div key={s.panel === "mix" ? "mix" : (door?.key ?? pathId)} className={`ls${s.panel ? " on" : ""}`}>
          {(wide || s.panel) && panel}
        </div>

        {koma && item && (
          <KomaPage item={item} magName={names.mag} genreName={names.genre} demoName={(k) => demographics[k] ?? k} href={detailHref(item.slug)} onDetail={leaveForDetail} onClose={() => setKoma(false)} />
        )}
        {find && <Finder index={full} graph={graph} onStart={start} onClose={() => setFind(false)} />}
        <div className={`ts${toast ? " on" : ""}`} role="status">
          {toast}
        </div>
      </div>
    </div>
  );
}

/** 「動きを減らす」の設定 */
function useCalm(): boolean {
  const [calm, setCalm] = useState(false);
  useEffect(() => {
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    const f = () => setCalm(mq.matches);
    f();
    mq.addEventListener("change", f);
    return () => mq.removeEventListener("change", f);
  }, []);
  return calm;
}
