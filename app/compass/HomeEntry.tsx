"use client";

import { useEffect, useRef, useState, type CSSProperties } from "react";
import { fullCover } from "@/lib/coverSlim";
import Dial from "./Dial";
import type { Halftone } from "./halftone";
import type { EntryBook } from "./homePicks";

/**
 * ホームに置く、羅針盤への入口(2026-12-25 見直し案の採用)。 真ん中の1冊と4つの束。 見えている間、針が順に束を指す。
 * ★入る時は頁を丸ごと読み直す <a>(理由 = components/CompassLink.tsx)
 */
export default function HomeEntry({ books }: { books: EntryBook[] }) {
  const [n, setN] = useState(0);
  const [turn, setTurn] = useState(0);
  const [seen, setSeen] = useState(false);
  const box = useRef<HTMLElement>(null);
  const dial = useRef<HTMLDivElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const needle = useRef<SVGGElement>(null);
  const book = books[n];
  const cover = fullCover(book.cover) as string;

  useEffect(() => {
    setN(Math.floor(Math.random() * books.length)); // 開くたびに別の本(配信するHTMLは1冊目)
    const io = new IntersectionObserver(([e]) => setSeen(e.isIntersecting), { rootMargin: "120px" });
    io.observe(box.current as HTMLElement);
    return () => io.disconnect();
  }, [books.length]);
  useEffect(() => {
    if (!seen || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const t = setInterval(() => !document.hidden && setTurn((v) => v + 1), 2600);
    return () => clearInterval(t);
  }, [seen]);
  useEffect(() => {
    if (needle.current) needle.current.style.transform = `rotate(${turn * 90}deg)`;
  }, [turn]);
  // 背景の網点は、見える所まで来てから読み込んで描く
  useEffect(() => {
    if (!seen) return;
    let tone: Halftone | undefined;
    const fit = () => {
      const a = (box.current as HTMLElement).getBoundingClientRect();
      const b = (dial.current as HTMLElement).getBoundingClientRect();
      tone?.size(a.width, a.height, b.left - a.left + b.width / 2, b.top - a.top + b.height / 2, { max: 0.2, min: 0.1 });
    };
    const ro = new ResizeObserver(fit);
    let live = true;
    import("./halftone").then((m) => {
      if (!live) return;
      tone = new m.Halftone(canvas.current as HTMLCanvasElement);
      ro.observe(box.current as HTMLElement);
      tone.show(cover, true);
    });
    return () => {
      live = false;
      ro.disconnect();
      tone?.destroy();
    };
  }, [seen, cover]);

  const from = `/compass?from=${encodeURIComponent(book.slug)}`;
  // eslint-disable-next-line @next/next/no-img-element -- 外部CDN直リンク
  const img = (c: string) => <img key={c} src={fullCover(c) as string} alt="" className="bg-white" loading="lazy" decoding="async" />;
  return (
    <section ref={box} className="hm" aria-labelledby="hm-h">
      <canvas ref={canvas} aria-hidden="true" />
      <div className="hx">
        <p className="ey">
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <circle cx={12} cy={12} r={9.5} />
            <path d="M15.5 8.5l-2 5-5 2 2-5z" />
          </svg>
          羅針盤
        </p>
        <h2 id="hm-h">
          好きな1冊から、
          <br />
          となりの漫画へ。
        </h2>
        <p>作者、雑誌、年、ジャンル、要素。真ん中の1冊から針の向くほうへ進むと、知らなかった漫画に会えます。</p>
        <p className="hb">
          <a className="go" href={from}>
            この本から始める
          </a>
          <a href="/compass?find=1">題名から始める</a>
        </p>
      </div>
      <div className="hd" ref={dial}>
        <svg viewBox="-200 -200 400 400" aria-hidden="true">
          <g className="dial">
            <Dial needle={needle} />
          </g>
        </svg>
        <a className="cv" href={from} aria-label={`『${book.title}』から羅針盤を始める`}>
          {img(book.cover)}
        </a>
        {book.doors.map((d, i) => (
          <a
            key={d.key}
            className={`et${i === turn % 4 ? " on" : ""}`}
            href={`${from}&open=${encodeURIComponent(d.key)}`}
            aria-label={`『${book.title}』と${d.cap} ${d.name} ${d.count}を羅針盤で広げる`}
            style={{ "--k": d.color } as CSSProperties}
          >
            <span className="bd">{d.covers.map(img)}</span>
            <span className="lb">
              <i>
                {d.cap}
                <em>{d.count}</em>
              </i>
              <b>{d.name}</b>
            </span>
          </a>
        ))}
      </div>
    </section>
  );
}
