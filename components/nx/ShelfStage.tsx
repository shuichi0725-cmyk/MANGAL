"use client";

import Link from "next/link";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { read, write } from "@/components/stageParts";
import { lastYear, type Lite } from "@/lib/lite";
import { byVol, SHELF_MAX, type Shelf } from "@/lib/shelf";
import Hist, { Play } from "./Hist";
import { Amb, Book } from "./parts";
import "./hub.css";

/** 生まれた年(この端末の中だけ・外へ送らない) */
const BORN_KEY = "mangal-born";
const AGES = [7, 10, 13, 16, 20, 30];
const STEP_MS = 900;

/** 動かした時に増えた本だけ、下から浮かび上がる(もう棚に在った本は動かさない) */
function Vol({ w, sub, fresh }: { w: Lite; sub?: string; fresh: boolean }) {
  const [cls] = useState(fresh ? "in" : "");
  return <Book w={w} sub={sub} cls={cls} />;
}

/**
 * あのころの本棚(雑誌・出版社の頁 2026-12-25 見直し案 13A) = 年を動かすと、その年に単行本が出ていた漫画が並ぶ。
 * ★選んだ年はアドレスの # に書く = 作品を見て戻ってきた時に、同じ年の棚が出る。
 * ★whole=false(出版社)は年ごとに巻数の多い21作だけを持っている = 残りは検索へ。
 */
export default function ShelfStage({ shelf, now, whole, find, children }: {
  shelf: Shelf;
  now: number;
  whole: boolean;
  /** whole=false の時の、その年に始まった漫画を全部見る先(年を足す) */
  find?: string;
  /** 題と事実(サーバ描画) */
  children: ReactNode;
}) {
  const { works, bars } = shelf;
  const first = bars[0][0];
  const last = bars[bars.length - 1][0];
  const [y, setY] = useState(last);
  const [all, setAll] = useState(false);
  const [born, setBorn] = useState(0);
  const [ask, setAsk] = useState(false);
  const [run, setRun] = useState(false);
  const moved = useRef(false);
  const had = useRef(new Set<string>());

  useEffect(() => {
    setBorn(Number(read(BORN_KEY)) || 0);
    const h = Number(window.location.hash.slice(1));
    if (h >= first && h <= last) setY(h);
  }, [first, last]);
  useEffect(() => {
    if (!run) return;
    const id = setInterval(() => setY((v) => Math.min(last, v + 1)), STEP_MS);
    return () => clearInterval(id);
  }, [run, last]);
  useEffect(() => {
    if (y >= last) setRun(false);
    if (!moved.current) return;
    // つまみを動かしている間は書かない(続けて書くと iPhone が止める)
    const id = setTimeout(() => window.history.replaceState(window.history.state, "", y === last ? window.location.pathname + window.location.search : `#${y}`), 350);
    return () => clearTimeout(id);
  }, [y, last]);

  const go = (v: number) => {
    moved.current = true;
    setRun(false);
    setAll(false);
    setY(Math.max(first, Math.min(last, v)));
  };
  const play = (on: boolean) => {
    moved.current = true;
    setAll(false);
    if (on && y >= last) setY(first);
    setRun(on);
  };

  const on = works.filter((w) => w.y! <= y && lastYear(w, now) >= y);
  const neu = on.filter((w) => w.y === y);
  const old = on.filter((w) => w.y! < y);
  if (!whole) old.sort(byVol);
  const [, n, nNew] = bars[y - first];
  const nOld = n - nNew;
  const lead = neu.find((w) => w.n && w.c) ?? old.find((w) => w.c) ?? neu.find((w) => w.c);
  const prev = had.current;
  useEffect(() => {
    had.current = new Set(on.map((w) => w.s));
  });

  const rows = (list: Lite[], sub: (w: Lite) => string | undefined) => (
    <div className={all ? "gr sh all" : "gr sh"}>
      {(all ? list : list.slice(0, SHELF_MAX)).map((w) => <Vol key={w.s} w={w} sub={sub(w)} fresh={moved.current && !prev.has(w.s)} />)}
    </div>
  );
  const cut = whole ? "" : `・巻数の多い${SHELF_MAX}作`;
  const most = Math.max(nOld, nNew);
  const decade = Math.floor((now - 15) / 10) * 10 + 5;
  const jumps: [number, string, string?][] = born
    ? AGES.map((a) => [born + a, `${a}歳`, `${born + a}`] as [number, string, string])
    : [0, 10, 20, 30, 40].map((d) => [decade - d, `${decade - d}年`] as [number, string]);

  return (
    <>
      <div className="top">
        <Amb c={lead?.c} />
        {children}
        <section className="se t">
          <h2>あのころの本棚</h2>
          <div className="now" aria-live={run ? "off" : "polite"}>
            <b>{y}<i>年</i></b>
            <span>
              {born > 0 && y !== now && y >= born ? <em>{y - born}歳のころ</em> : y === now ? "単行本が出ている漫画" : "単行本が出ていた漫画"}
              <br />
              <strong>{n.toLocaleString()}作</strong>{born > 0 && y !== now && y >= born ? "が続いていた" : ""}
            </span>
            <Play on={run} set={play} label="年を進める" />
          </div>
          <Hist bars={bars} y={y} set={go} />
          <div className="ch dec" role="group" aria-label="年へ飛ぶ">
            <button type="button" aria-pressed={y === last} onClick={() => go(last)}>{last === now ? "いま" : `${last}年`}</button>
            <button type="button" className={born ? "set" : undefined} aria-expanded={ask} onClick={() => setAsk(!ask)}>{born ? `${born}年生まれ` : "何歳のころ?"}</button>
            {jumps.filter(([v]) => v >= first && v < last).map(([v, t, s]) => (
              <button key={v} type="button" aria-pressed={v === y} onClick={() => go(v)}>{t}{s && <small>{s}</small>}</button>
            ))}
          </div>
          {ask && (
            <div className="agep">
              <label>
                生まれた年
                <select
                  value={born || ""}
                  onChange={(e) => {
                    const b = Number(e.target.value) || 0;
                    setBorn(b);
                    write(BORN_KEY, b ? String(b) : "");
                    setAsk(false);
                    if (b) go(b + 10);
                  }}
                >
                  <option value="">えらぶ</option>
                  {Array.from({ length: 76 }, (_, i) => now - 8 - i).map((v) => <option key={v}>{v}</option>)}
                </select>
              </label>
              <small>この端末の中だけで使います。外へは送りません。</small>
            </div>
          )}
        </section>
      </div>
      <section className="se t">
        {nOld > 0 && (
          <>
            <h2 className="h2">{y === now ? "続いている漫画" : "続いていた漫画"} <small>{nOld.toLocaleString()}作{nOld > SHELF_MAX ? cut : ""}</small></h2>
            {rows(old, (w) => `${w.y}年〜`)}
          </>
        )}
        {nNew > 0 && (
          <div className={nOld ? "sh2" : undefined}>
            <h2 className="h2">この年に始まった漫画 <small>{nNew.toLocaleString()}作{nNew > SHELF_MAX ? cut : ""}</small></h2>
            {rows(neu, (w) => w.a ?? "")}
          </div>
        )}
        {n === 0 && <p className="le">この年に単行本が出ていた漫画は、登録がありません。</p>}
        {!all && most > 12 && (whole || most <= SHELF_MAX || nOld > 12 || nNew > 12) && (
          <button type="button" className={(whole ? most : 0) > SHELF_MAX ? "more" : "more nd"} onClick={() => setAll(true)}>この年の漫画を{whole ? "ぜんぶ" : "もっと"}見る</button>
        )}
        {!whole && find && nNew > SHELF_MAX && (
          <Link href={`${find}${y}`} className="more">{y}年に始まった{nNew.toLocaleString()}作を、検索で見る</Link>
        )}
      </section>
    </>
  );
}
