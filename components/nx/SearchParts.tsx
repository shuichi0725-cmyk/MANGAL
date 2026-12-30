"use client";

import Link from "next/link";
import { useEffect, useMemo, useRef, useState } from "react";
import { authorHref, loadAuthorKeys } from "@/lib/authorKey";
import { filterItems, VOLUME_BUCKETS, volumeBucket, type FilterState } from "@/lib/filters";
import { normalizeForSearch } from "@/lib/romaji";
import type { ListBundle, MangaListItem, StatusT } from "@/lib/schema";
import { useBigWindow } from "@/lib/useBigWindow";
import { Lens } from "./SearchZero";
import TypeAhead from "./TypeAhead";
import "./search.css";

/** スマホの検索窓と条件の札(2026-12-25 見直し案 12A)。 PC は左の柱(FilterRail)が受け持つ = ここは出さない(CSS)。 */

/** 検索窓。 ★確定は「検索」か Enter だけ(打っている間は、下に題名と作者の候補だけを出す = 結果と絞り込みは動かさない)・全部消しただけでは戻さない = 今までの決まりのまま。 */
export function Window({ value, onSubmit }: { value: string; onSubmit: (q: string) => void }) {
  const [v, setV] = useState(value);
  const ime = useRef(false);
  const input = useRef<HTMLInputElement>(null);
  const win = useRef<HTMLFormElement>(null);
  const box = useRef<HTMLDivElement>(null);
  const [word, setWord] = useState(""); // 候補を出す言葉 = 打った時だけ(探し終えた言葉では出さない)
  useBigWindow(win);
  const send = () => {
    input.current?.blur();
    setWord("");
    onSubmit(v.trim());
  };
  useEffect(() => setV(value), [value]);
  return (
    <div ref={box} className="qw">
      <form
        ref={win}
        role="search"
        action="/browse"
        onSubmit={(e) => {
          e.preventDefault();
          if (ime.current) return;
          send();
        }}
      >
        <Lens />
        <input ref={input} type="search" name="q" className="d3-plain" enterKeyHint="search" autoComplete="off" placeholder="題名・作者・話の中身" aria-label="漫画を探す" value={v} onChange={(e) => { setV(e.target.value); setWord(e.target.value); }} onCompositionStart={() => { ime.current = true; }} onCompositionEnd={() => { ime.current = false; }} />
        {v && (
          <button type="button" className="x" aria-label="消す" onClick={() => { setV(""); setWord(""); if (value) onSubmit(""); input.current?.focus(); }}>×</button>
        )}
        <button type="submit">検索</button>
      </form>
      <TypeAhead word={word} box={box} onAll={send} onClose={() => setWord("")} />
    </div>
  );
}

type Key = "d" | "g" | "t" | "v" | "y" | "s";
const NAME: Record<Key, string> = { d: "分野", g: "ジャンル", t: "要素", v: "巻数", y: "始まった年", s: "連載" };
const STATUS: Record<StatusT, string> = { completed: "完結", ongoing: "連載中", hiatus: "休載" };
const FIELD = { d: "demographics", g: "genres", t: "themes", v: "volumes", s: "statuses" } as const;
const year = (m: MangaListItem) => (m.first_volume_date || (m.year_started ? String(m.year_started) : "")).slice(0, 4);
const launchName = (v: string) => (v.endsWith("s") ? `${v.slice(0, 4)}年代` : v.length > 4 ? `${v.slice(0, 4)}年${Number(v.slice(5))}月` : `${v}年`);
/** 要素は約640種 = はじめは多い物だけ */
const SOME = 30;

/** 条件の札(1列)。 押すと下に選ぶ欄が開く。 数字は「押したら何作になるか」。 */
export function Conds({ data, manga, state, slugs, set, more, loading }: {
  data: ListBundle;
  manga: MangaListItem[];
  state: FilterState;
  /** 探した言葉に当たった作品(言葉が無い時は null) */
  slugs: Set<string> | null;
  set: (next: FilterState) => void;
  /** 「ほかの条件」= 全部入りのフィルター */
  more: () => void;
  loading: boolean;
}) {
  const [open, setOpen] = useState<Key | null>(null);
  const [all, setAll] = useState(false);
  const label = (k: Key, v: string) =>
    k === "d" ? (data.demographics.find((x) => x.key === v)?.name ?? v)
    : k === "g" ? (data.genres.find((x) => x.key === v)?.name ?? v)
    : k === "v" ? (VOLUME_BUCKETS.find((b) => b.key === v)?.label ?? v)
    : k === "s" ? (STATUS[v as StatusT] ?? v)
    : k === "y" ? launchName(v) : v;
  const chosen = (k: Key): string[] => (k === "y" ? (state.launch ? [state.launch] : []) : state[FIELD[k]]);
  const toggle = (k: Key, v: string) => {
    const on = chosen(k).includes(v);
    set(k === "y" ? { ...state, launch: on ? null : v } : { ...state, [FIELD[k]]: on ? chosen(k).filter((x) => x !== v) : [...chosen(k), v] });
    setOpen(null);
  };
  const clear = (k: Key) => {
    set(k === "y" ? { ...state, launch: null } : { ...state, [FIELD[k]]: [] });
    setOpen(null);
  };
  // 開いている欄だけ数える。 1つしか選べない物(分野・巻数・年・連載)は、その条件を外して数える
  const list = useMemo((): [string, number][] => {
    if (!open) return [];
    const base = filterItems(manga, { ...state, ...(open === "y" ? { launch: null } : open === "g" || open === "t" ? {} : { [FIELD[open]]: [] }) }, slugs);
    const n = new Map<string, number>();
    const add = (v: string | null | undefined) => v && n.set(v, (n.get(v) ?? 0) + 1);
    const dec = state.launch?.slice(0, 3);
    for (const m of base) {
      if (open === "d") add(m.demographic);
      else if (open === "g") m.genres.forEach(add);
      else if (open === "t") m.themes?.forEach(add);
      else if (open === "v") add(volumeBucket(m));
      else if (open === "s") add(m.status);
      else {
        const y = year(m);
        if (y) add(`${y.slice(0, 3)}0s`);
        if (dec && y.startsWith(dec)) add(y);
      }
    }
    const keys = open === "d" ? data.demographics.map((x) => x.key) : open === "v" ? VOLUME_BUCKETS.map((b) => b.key) : open === "s" ? Object.keys(STATUS) : null;
    if (keys) return keys.map((k) => [k, n.get(k) ?? 0]);
    if (open === "y") return [...n].sort((a, b) => Number(b[0].endsWith("s")) - Number(a[0].endsWith("s")) || b[0].localeCompare(a[0]));
    return [...n].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0], "ja"));
  }, [open, manga, state, slugs, data.demographics]);
  const shown = open === "t" && !all ? list.slice(0, SOME) : list;
  const any = (Object.keys(NAME) as Key[]).some((k) => chosen(k).length);

  return (
    <>
      <div className="ch cond" role="group" aria-label="条件">
        {(Object.keys(NAME) as Key[]).map((k) => {
          const c = chosen(k);
          return (
            <button key={k} type="button" className={`${c.length ? "set" : ""}${open === k ? " opn" : ""}`} aria-expanded={open === k} onClick={() => { setOpen(open === k ? null : k); setAll(false); }}>
              {c.length ? label(k, c[0]) + (c.length > 1 ? ` +${c.length - 1}` : "") : NAME[k]}<i />
            </button>
          );
        })}
        <button type="button" onClick={() => { setOpen(null); more(); }}>ほかの条件</button>
      </div>
      {open && (
        <div className="pan">
          <div className="ch w">
            {chosen(open).length > 0 && <button type="button" onClick={() => clear(open)}>「{chosen(open).map((v) => label(open, v)).join("・")}」をはずす</button>}
            {loading && !list.length && <p className="note">作品データを読み込み中…</p>}
            {shown.filter(([v, n]) => n > 0 || chosen(open).includes(v)).map(([v, n]) => (
              <button key={v} type="button" aria-pressed={chosen(open).includes(v)} onClick={() => toggle(open, v)}>
                {label(open, v)}{!loading && <small>{n.toLocaleString()}</small>}
              </button>
            ))}
            {shown.length < list.length && <button type="button" onClick={() => setAll(true)}>ほかの要素も見る<small>{list.length - shown.length}</small></button>}
          </div>
          {any && <button type="button" className="tx1" onClick={() => { set({ ...state, demographics: [], genres: [], themes: [], volumes: [], launch: null, statuses: [] }); setOpen(null); }}>条件を全部はずす</button>}
        </div>
      )}
    </>
  );
}

/** 探した言葉と同じ名前の 作者・雑誌・要素・ジャンル(頁か、絞った結果へ)。
 *  ★よみは頭から合う時だけ(途中でもよいことにすると「ハンター」で 木下半太[キノシタハンタ]が出る)。 */
export function Suggest({ q, hits, manga, data }: { q: string; hits: MangaListItem[]; manga: MangaListItem[]; data: ListBundle }) {
  const [, force] = useState(0);
  useEffect(() => {
    void loadAuthorKeys().then(() => force((v) => v + 1));
  }, []);
  const list = useMemo(() => {
    const T = normalizeForSearch(q);
    if (!T) return [];
    const out: { c: string; kind: string; name: string; n: number; href?: string; kana?: string }[] = [];
    const au = new Map<string, { n: number; kana?: string }>();
    for (const m of hits)
      for (const a of [...m.authors, ...m.original_authors])
        if (a.name && (normalizeForSearch(a.name).includes(T) || (T.length > 1 && a.kana && normalizeForSearch(a.kana).startsWith(T)))) {
          const x = au.get(a.name);
          if (x) x.n++;
          else au.set(a.name, { n: 1, kana: a.kana });
        }
    // 1作の中で原作と作画の両方に載る人がいる = 作品の数で数え直す
    [...au].sort((a, b) => b[1].n - a[1].n).slice(0, 2).forEach(([name, x]) => out.push({ c: "#f2c14e", kind: "作者", name, kana: x.kana, n: hits.filter((m) => m.authors.some((a) => a.name === name) || m.original_authors.some((a) => a.name === name)).length }));
    const count = (f: (m: MangaListItem) => boolean) => { let n = 0; for (const m of manga) if (f(m)) n++; return n; };
    if (T.length > 1)
      data.magazines.filter((x) => normalizeForSearch(x.name).includes(T)).map((x) => ({ x, n: count((m) => m.magazine === x.key) })).sort((a, b) => b.n - a.n).slice(0, 2)
        .forEach(({ x, n }) => n && out.push({ c: "#4fc28e", kind: "雑誌", name: x.name, n, href: n >= 3 ? `/magazine/${x.key}` : `/browse?magazine=${encodeURIComponent(x.key)}` }));
    const th = new Map<string, number>();
    for (const m of manga) if (m.themes) for (const t of m.themes) { const k = normalizeForSearch(t); if (k === T || (T.length > 1 && k.startsWith(T))) th.set(t, (th.get(t) ?? 0) + 1); }
    [...th].sort((a, b) => b[1] - a[1]).slice(0, 2).forEach(([name, n]) => out.push({ c: "#6ea8ff", kind: "要素", name, n, href: `/browse?theme=${encodeURIComponent(name)}` }));
    data.genres.filter((x) => T.length > 1 && normalizeForSearch(x.name).startsWith(T)).slice(0, 1).forEach((x) => out.push({ c: "#ff9f5a", kind: "ジャンル", name: x.name, n: count((m) => m.genres.includes(x.key)), href: `/genre/${x.key}` }));
    return out;
  }, [q, hits, manga, data]);
  if (!list.length) return null;
  return (
    <div className="sg">
      {list.map((x) => (
        <Link key={x.kind + x.name} href={x.href ?? authorHref(x.name, x.kana)} style={{ "--c": x.c } as React.CSSProperties}>
          <em>{x.kind}</em>{x.name}<small>{x.n.toLocaleString()}作</small>
        </Link>
      ))}
    </div>
  );
}
