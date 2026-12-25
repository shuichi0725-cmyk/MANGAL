"use client";

import Link from "next/link";
import { memo, Suspense, useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState, type ReactNode } from "react";
import MarqueeTitle from "@/components/MarqueeTitle";
import { isTextCover } from "@/lib/monthPicks";
import { asked, byDate, datesOf, FIELDS, labelName, onAmazon, openOn, packs, readFields, type DayBooks, type Pack } from "@/lib/newDays";
import { jstNow, jstYm, monthsCovering, monthSignature, weekdayOf, weekRange, ymLabel, type ShinkanItem, type ShinkanMonth } from "@/lib/shinkanDates";
import { amazonByName, amazonFor, openStoreApp } from "@/lib/storeLinks";
import { useMyShelf } from "@/lib/useMyShelf";
import { Cv, Seg, Share } from "./parts";
import "./new.css";

/** 新刊の頁 = 1日ずつ見る(2026-12-25 見直し案 15A)。 /shinkan・/shinkan/[ym]・今週・来月で共用。
 *  1巻は話が始まる本なので、くわしい行。続きの巻は表紙の並び(くわしい行にも替えられる)。
 *  ★題名と発売日の文字の一覧は、下に全部入れておく(検索エンジンに読まれるのはここ)。 */

const REL = "nofollow sponsored noopener";
const VIEW = "mangal-new-view";
type View = "cv" | "li";
type Day = [string, number];

const today = () => jstNow().toISOString().slice(0, 10);
const md = (d: string) => `${Number(d.slice(5, 7))}月${Number(d.slice(8))}日(${weekdayOf(d)})`;
/** アドレスの # = 日付と、しぼりと、全部見たか(戻った時に同じ見え方にする)。 昔の #day-25 も受ける */
function readHash(ym: string): { d: string; k: string; all: boolean } | null {
  const [a, ...r] = window.location.hash.slice(1).split(".");
  const old = /^day-(\d{1,2})$/.exec(a);
  const d = old ? `${ym}-${old[1].padStart(2, "0")}` : /^\d{4}-\d\d-\d\d$|^unknown$/.test(a) ? a : "";
  return d || r.length ? { d, k: r.find((x) => x !== "all") ?? "", all: r.includes("all") } : null;
}

function shops(x: ShinkanItem) {
  const q = asked(x);
  // ★新刊の決まり(2026-10-15): 紙の画像が在る本は、紙も Kindle もその本の頁へ。 無い本は名前で探す
  const l = onAmazon(x) ? amazonFor(x[4] ?? "", null, q, true) : amazonByName(q);
  return { p: l.paper, k: l.kindle };
}
const coverOf = (x: ShinkanItem) => (isTextCover(x[3]) ? null : x[3]);

function Buy({ x, slug }: { x: ShinkanItem; slug?: string }) {
  const l = shops(x);
  return (
    <span className="b2">
      {slug && <Link href={`/manga/${slug}`} className="d" aria-label={`${x[2]}の詳細`}>詳細</Link>}
      <a href={l.k} target="_blank" rel={REL} className="k" aria-label={`${x[2]}をKindleで見る`}>Kindle</a>
      <a href={l.p} target="_blank" rel={REL} className="p" onClick={(e) => openStoreApp(e, l.p, "amazon")} aria-label={`${x[2]}をAmazonで見る`}>Amazon</a>
    </span>
  );
}

/** くわしい行(表紙と題名は Amazon へ = 2026-08-25 からの決まり) */
function Detail({ x, known, soon }: { x: ShinkanItem; known: boolean; soon: boolean }) {
  const c = coverOf(x);
  const { p } = shops(x);
  return (
    <div className="n-sr">
      <a href={p} target="_blank" rel={REL} tabIndex={-1} aria-hidden="true"><Cv c={c} t={x[2]} s={x[0]} /></a>
      <div>
        <a href={p} target="_blank" rel={REL}>
          <MarqueeTitle text={x[2]} className="n-t" />
          {x[1] ? <em className={x[1] === 1 ? "one" : undefined}>{x[1] === 1 ? "1巻 NEW" : `${x[1]}巻`}</em> : null}
          {x[5] && <small>{x[5]}</small>}
          {x[6] && <small>{x[6]}</small>}
          {x[7] && <small>{labelName(x[7])}</small>}
          {!c && soon && <small>表紙はこれから</small>}
        </a>
        <Buy x={x} slug={known ? x[0] : undefined} />
      </div>
    </div>
  );
}

/** 表紙だけの1冊(表紙は Amazon・題名は作品の頁) */
function Tile({ q: { x, no }, known, soon }: { q: Pack; known: boolean; soon: boolean }) {
  const c = coverOf(x);
  const lb = <><b>{x[2]}</b><small>{!c && soon ? "表紙はこれから" : x[5]}</small></>;
  return (
    <div className="wb">
      <div className={no ? "v nw" : "v"} data-n={no || undefined}>
        <a href={shops(x).p} target="_blank" rel={REL} className="im" aria-label={`${x[2]} ${no}をAmazonで見る`}><Cv c={c} t={x[2]} s={x[0]} /></a>
        {known ? <Link href={`/manga/${x[0]}`} className="lb">{lb}</Link> : <span className="lb">{lb}</span>}
      </div>
      <Buy x={x} />
    </div>
  );
}

/** 文字の一覧の1日ぶん。 ★日ごとに Suspense で包む = 1,000冊ぶんの文字を1日ずつ動くようにして、開いた直後に固まらせない */
const TextDay = memo(function TextDay({ d, items, miss }: { d: string; items: ShinkanItem[]; miss: Set<string> }) {
  return (
    <details>
      <summary><b>{d === "unknown" ? "日付未定" : md(d)}</b><small>{items.length}冊</small><i /></summary>
      <ul>
        {items.map((x, i) => {
          const t = <>{x[2]}{x[1] ? ` ${x[1]}巻` : ""}</>;
          return <li key={i}>{miss.has(x[0]) ? <span>{t}</span> : <Link href={`/manga/${x[0]}`}>{t}</Link>}{x[5] && <small>{x[5]}</small>}</li>;
        })}
      </ul>
    </details>
  );
});

export type NewDaysProps = {
  title: string;
  /** この頁の月(YYYY-MM) */
  ym: string;
  /** 帯に出す日と冊数(組み立てた時点) */
  days: Day[];
  /** 組み立てた時に入れておく本 = 文字の一覧にも出す分 */
  books: DayBooks;
  unknown?: ShinkanItem[];
  /** 組み立てた日と、その時に見せる日 */
  built: string;
  first: string;
  /** 見た時にデータが新しくなっていないか確かめるための印 */
  sig?: string;
  /** 今週の頁 = 週が進んでいたら帯ごと替える */
  week?: boolean;
  /** 頁の無い作品(リンクにしない) */
  miss: string[];
  /** 分野(packFields) */
  fields: string;
  /** 帯の前と後の月 */
  prev?: string | null;
  next?: string | null;
  /** 頁の在る月の最初と最後 */
  range: [string, string];
  /** 文字の一覧の見出し */
  list: string;
  /** 帯の位置を合わせる、描く前に走る短い script(NewPage の probe) */
  probe?: ReactNode;
  /** 来月の頁 = 月が替わった後に古い頁を開いた人へ、案内を出す */
  ahead?: boolean;
};

export default function NewDays(o: NewDaysProps) {
  const { title, ym, built, first, range, week } = o;
  const [days, setDays] = useState(o.days);
  const [books, setBooks] = useState(o.books);
  const [day, setDay] = useState(first);
  /** 今日(見ている人の時計)。 サーバ描画では決めない */
  const [now, setNow] = useState("");
  const [kind, setKind] = useState("");
  const [all, setAll] = useState(false);
  const [view, setView] = useState<View>("cv");
  const [fail, setFail] = useState(false);
  const [moved, setMoved] = useState("");
  const { items: shelf } = useMyShelf();
  const box = useRef<HTMLDivElement>(null);
  const strip = useRef<HTMLDivElement>(null);
  const head = useRef<HTMLDivElement>(null);
  const got = useRef(new Set(week ? [] : [ym]));
  const start = useRef("");
  const miss = useMemo(() => new Set(o.miss), [o.miss]);
  const fieldOf = useMemo(() => readFields(o.fields), [o.fields]);
  const unknown = o.unknown ?? NONE;

  /** その月のデータを取って、帯の冊数と本を差し替える(fresh = 手元の物の印。 同じなら何もしない) */
  const load = useCallback(async (m: string, fresh?: string): Promise<DayBooks> => {
    const r = await fetch(`/shinkan/${m}.json`, fresh === undefined ? undefined : { cache: "no-cache" });
    if (!r.ok) throw new Error(String(r.status));
    const j = (await r.json()) as ShinkanMonth;
    got.current.add(m);
    if (fresh !== undefined && monthSignature(j) === fresh) return {};
    const b = byDate(m, j);
    setBooks((x) => ({ ...Object.fromEntries(Object.entries(x).filter(([d]) => !d.startsWith(m))), ...b }));
    setDays((x) => x.map(([d, n]): Day => [d, d.startsWith(m) ? (b[d]?.length ?? 0) : n]));
    return b;
  }, []);

  // ── 開いた時: 今日(または # の日)を選ぶ
  useLayoutEffect(() => {
    // 昔のアドレス /shinkan?m=2026-09
    const m = new URLSearchParams(window.location.search).get("m");
    if (m && m !== ym && /^\d{4}-\d\d$/.test(m)) return window.location.replace(`/shinkan/${m}`);
    const t = today();
    setNow(t);
    if (localStorageGet(VIEW) === "li") setView("li");
    if (o.ahead && jstYm(1) !== ym) setMoved(jstYm(1));
    let list = o.days;
    const w = week ? weekRange() : null;
    if (w && w.start !== o.days[0][0]) {
      list = datesOf(w.start, w.end).map((d): Day => [d, 0]);
      setDays(list);
      start.current = t;
      Promise.all(monthsCovering(w.start, w.end).map((x) => load(x))).then((bs) => {
        const b: DayBooks = Object.assign({}, ...bs);
        start.current = openOn(list.map(([d]): Day => [d, b[d]?.length ?? 0]), t);
        setDay((x) => (x === t ? start.current : x));
      }).catch(() => setFail(true));
    } else start.current = openOn(list, t);
    const read = () => {
      const h = readHash(ym);
      const here = !!h?.d && (h.d === "unknown" || list.some((d) => d[0] === h.d));
      const hm = h?.d.slice(0, 7) ?? "";
      if (hm && !here && h?.d !== "unknown" && (week || hm !== ym) && hm >= range[0] && hm <= range[1]) return window.location.replace(`/shinkan/${hm}#${h!.d}`);
      setDay(here ? h!.d : start.current);
      setKind(h?.k ?? "");
      setAll(!!h?.all);
      box.current?.removeAttribute("data-wait");
    };
    read();
    addEventListener("popstate", read);
    return () => removeEventListener("popstate", read);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  // 組み立てた後にデータだけ新しくなっていないか
  useEffect(() => {
    if (o.sig !== undefined) load(ym, o.sig).catch(() => {});
  }, [load, ym, o.sig]);
  // 帯の中の、まだ持っていない月
  const need = day !== "unknown" && !books[day] && !got.current.has(day.slice(0, 7)) ? day.slice(0, 7) : "";
  useEffect(() => {
    if (!need) return;
    setFail(false);
    load(need).catch(() => setFail(true));
  }, [need, load]);
  // 選んだ日を、帯の真ん中へ
  const slid = useRef(false);
  useLayoutEffect(() => {
    const s = strip.current;
    const b = s?.querySelector<HTMLElement>('[aria-pressed="true"]');
    if (s && b && now) {
      s.scrollTo({ left: b.offsetLeft - (s.clientWidth - b.offsetWidth) / 2, behavior: slid.current ? "smooth" : "instant" });
      slid.current = true;
    }
  }, [day, now, days]);

  const write = (d: string, k: string, a: boolean) => {
    const h = [d === start.current ? "" : d, k, a ? "all" : ""];
    const s = h[0] + h.slice(1).filter(Boolean).map((x) => `.${x}`).join("");
    window.history.replaceState(window.history.state, "", s ? `#${s}` : window.location.pathname + window.location.search);
  };
  const go = (d: string) => {
    setDay(d);
    setAll(false);
    write(d, kind, false);
    // 下の方で日を替えたら、その日の頭へ
    const s = head.current?.parentElement;
    if (s && s.getBoundingClientRect().top < 90) requestAnimationFrame(() => s.scrollIntoView({ block: "start", behavior: "instant" }));
  };
  const sift = (k: string) => { setKind(k); setAll(false); write(day, k, false); };
  const more = () => { setAll(true); write(day, kind, true); };

  // ── この日の本
  const items = day === "unknown" ? unknown : books[day];
  const mine = useMemo(() => new Map(shelf.map((s) => [s.slug, s.shelf === "own" ? (s.owned ?? 0) : 0])), [shelf]);
  const next = (x: ShinkanItem) => mine.has(x[0]) && (x[1] ?? 999) > mine.get(x[0])!;
  const ok = (x: ShinkanItem, k: string) => !k || (k === "one" ? x[1] === 1 : k === "my" ? next(x) : fieldOf(x[0]) === k);
  const list = (items ?? NONE).filter((x) => ok(x, kind));
  const one = list.filter((x) => x[1] === 1);
  const rest = list.filter((x) => x[1] !== 1);
  const tiles = useMemo(() => packs(rest), [items, kind, shelf]); // eslint-disable-line react-hooks/exhaustive-deps
  const chips: [string, string][] = [["", "すべて"], ["one", "1巻だけ"], ["my", "本棚の続き"], ...FIELDS.map((f): [string, string] => [f[0], f[2]])];
  const soon = day === "unknown" || day >= (now || built);
  const n = items?.length ?? days.find((d) => d[0] === day)?.[1] ?? 0;
  const name = day === "unknown" ? "日付未定" : md(day);
  const max = Math.max(1, ...days.map((d) => d[1]));
  const on = days.filter((d) => d[1] > 0).map((d) => d[0]);
  const at = on.indexOf(day);
  const before = at > 0 ? on[at - 1] : null;
  const after = at >= 0 && at < on.length - 1 ? on[at + 1] : null;
  const known = (x: ShinkanItem) => !miss.has(x[0]);
  const two = days[0][0].slice(0, 7) !== days[days.length - 1][0].slice(0, 7) && !week;
  /** はじめに隠れている冊数(スマホ・広い画面) */
  const cards = view === "cv" ? tiles.map((q) => q.n) : rest.map(() => 1);
  const left = (a: number, b: number) => Math.max(0, one.length - a) + cards.slice(b).reduce((s, c) => s + c, 0);
  const lm = left(4, view === "cv" ? 12 : 8);
  const lp = left(6, view === "cv" ? 24 : 8);

  return (
    <div ref={box} className="n-box" suppressHydrationWarning>
      <header className="ph n-h">
        <h1 className="m">{title}</h1>
        <Share title={`${day === "unknown" ? "発売日未定" : `${Number(day.slice(0, 4))}年${md(day)}発売`}の漫画 ${n}冊 - MANGAL`} url={() => `${window.location.origin}/shinkan/${day === "unknown" ? ym : day.slice(0, 7)}#${day}`} />
      </header>
      {moved && <p className="n-no">月が替わりました。いまの来月の新刊は <Link href={`/shinkan/${moved}`}>{ymLabel(moved)}の新刊</Link> へ。</p>}
      <section className="se t n-top">
        <div className="n-st">
          <button type="button" className="np" aria-label="前の週を見る" onClick={() => strip.current?.scrollBy({ left: -350, behavior: "smooth" })}>‹</button>
          <div ref={strip} className="n-dy" id="n-dy" role="group" aria-label="発売日を選ぶ">
            {days.map(([d, c], i) => {
              const w = weekdayOf(d);
              return (
                <span key={d} className={two && (i === 0 || d.endsWith("-01")) ? "mo" : undefined} data-m={`${Number(d.slice(5, 7))}月`}>
                  <button type="button" data-d={d} aria-pressed={d === day} aria-label={`${md(d)} ${c}冊`} disabled={!c} className={w === "日" ? "su" : w === "土" ? "sa" : undefined} onClick={() => go(d)}>
                    <i style={{ "--h": `${(c / max) * 100}%` } as React.CSSProperties} />
                    <b>{Number(d.slice(8))}</b>
                    <small>{d === now ? "今日" : w}</small>
                    <em>{c || ""}</em>
                  </button>
                </span>
              );
            })}
            {unknown.length > 0 && <span><button type="button" data-d="unknown" aria-pressed={day === "unknown"} onClick={() => go("unknown")}><i /><b>未定</b><small>日付</small><em>{unknown.length}</em></button></span>}
          </div>
          <button type="button" className="np" aria-label="次の週を見る" onClick={() => strip.current?.scrollBy({ left: 350, behavior: "smooth" })}>›</button>
        </div>
        {o.probe}
        <div className="ch" role="group" aria-label="しぼる">
          {chips.map(([k, t]) => {
            const c = (items ?? NONE).filter((x) => ok(x, k)).length;
            return c || k === kind || !k ? <button key={k} type="button" aria-pressed={k === kind} onClick={() => sift(k)}>{t}<small>{c}</small></button> : null;
          })}
        </div>
      </section>
      <section className="se t n-day">
        <div ref={head} className="n-dh">
          <h2 aria-live="polite">{name}<small>{n}冊</small></h2>
          <button type="button" disabled={!before} onClick={() => before && go(before)} aria-label={before ? `前の発売日 ${md(before)}` : "前の発売日は無い"}>‹ 前の日</button>
          <button type="button" disabled={!after} onClick={() => after && go(after)} aria-label={after ? `次の発売日 ${md(after)}` : "次の発売日は無い"}>次の日 ›</button>
        </div>
        {!items && need ? (
          fail ? <p className="le">読み込めませんでした。電波の良い所で、もう一度日付を押してください。</p> : <p className="n-w">{name}の新刊を開いています…</p>
        ) : !list.length ? (
          <p className="le">{kind ? "この条件の新刊は、この日にはありません。" : "この日の新刊は、まだ登録されていません。"}</p>
        ) : null}
        {one.length > 0 && (
          <>
            <h3 className="dc">この日から始まる漫画 <small>1巻・{one.length}作</small></h3>
            <div className={all ? "ls" : "ls n-a"}>{one.slice(0, all ? undefined : 6).map((x, i) => <Detail key={`${x[0]}${i}`} x={x} known={known(x)} soon={soon} />)}</div>
          </>
        )}
        {rest.length > 0 && (
          <>
            <h3 className="dc n-r">続きの巻 <small>{rest.length}冊</small><Seg label="見せ方" list={[["cv", "表紙"], ["li", "くわしく"]]} on={view} set={(v) => { setView(v); localStorageSet(VIEW, v); }} /></h3>
            {view === "cv" ? (
              <div className={all ? "gr n-g" : "gr n-g n-b"}>{tiles.slice(0, all ? undefined : 24).map((q, i) => <Tile key={`${q.x[0]}${i}`} q={q} known={known(q.x)} soon={soon} />)}</div>
            ) : (
              <div className="ls">{rest.slice(0, all ? undefined : 8).map((x, i) => <Detail key={`${x[0]}${i}`} x={x} known={known(x)} soon={soon} />)}</div>
            )}
          </>
        )}
        {!all && lm > 0 && <button type="button" className={lp ? "more" : "more nd"} onClick={more}>この日の残り<span className="nd">{lm}</span><span className="np">{lp}</span>冊を見る</button>}
        <nav className="n-pv" aria-label="前と次の発売日">
          {before ? <button type="button" onClick={() => go(before)}><small>← 前の日</small>{md(before)}</button> : o.prev ? <Link href={`/shinkan/${o.prev}`}><small>← 前の月</small>{Number(o.prev.slice(5))}月の新刊</Link> : <span />}
          {after ? <button type="button" onClick={() => go(after)}><small>次の日 →</small>{md(after)}</button> : o.next ? <Link href={`/shinkan/${o.next}`}><small>次の月 →</small>{Number(o.next.slice(5))}月の新刊</Link> : <span />}
        </nav>
      </section>
      <Texts list={o.list} ym={week ? "" : ym} days={days} books={books} unknown={unknown} miss={miss} />
    </div>
  );
}
const NONE: ShinkanItem[] = [];
const localStorageGet = (k: string) => { try { return localStorage.getItem(k); } catch { return null; } };
const localStorageSet = (k: string, v: string) => { try { localStorage.setItem(k, v); } catch { /* 覚えられない端末 */ } };

/** 題名と発売日の文字の一覧(この頁の月ぜんぶ) */
const Texts = memo(function Texts({ list, ym, days, books, unknown, miss }: { list: string; ym: string; days: Day[]; books: DayBooks; unknown: ShinkanItem[]; miss: Set<string> }) {
  const on = days.filter(([d]) => d.startsWith(ym) && books[d]?.length);
  const n = on.reduce((s, [d]) => s + books[d].length, unknown.length);
  if (!n) return null;
  return (
    <section className="se">
      <h2>{list} <small>{n.toLocaleString()}冊</small></h2>
      <p className="note">日付を押すと、その日の新刊が文字だけの一覧で開きます。題名を押すと、作品のページへ進みます。</p>
      <div className="n-tx">
        {on.map(([d]) => <Suspense key={d} fallback={null}><TextDay d={d} items={books[d]} miss={miss} /></Suspense>)}
        {unknown.length > 0 && <TextDay d="unknown" items={unknown} miss={miss} />}
      </div>
    </section>
  );
});
