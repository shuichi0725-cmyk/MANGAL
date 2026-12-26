"use client";

import Link from "next/link";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { fullCover, isOpaque } from "@/lib/coverSlim";
import { askFor, meta, years, vols, type Lite } from "@/lib/lite";
import { amazonByName, amazonFor, kindleDpLink, openStoreApp } from "@/lib/storeLinks";
import { bigCover } from "@/lib/volCovers";
import ShareButtons from "@/components/ShareButtons";
import { tint } from "@/components/stageParts";
import { useDismiss } from "@/lib/useDismiss";
// ★見た目は専用CSSへ(Tailwind の新しいクラスを書くと全頁の共通CSSが変わる)。
import "./nx.css";

/** 作者・検索・雑誌・年・ジャンル・索引・新刊・コーナーの頁で共用する部品(2026-12-25 見直し案の採用)。 */

const REL = "nofollow sponsored noopener";

/** 書影。 無い・読めない時は、題名の入った布張りの本を描く(灰色の空き箱にしない)。
 *  飾り(aria-hidden)= 題名は必ずそばに文字で書くこと。
 *  ★絵の説明(alt)に題名を入れる = 画像検索と、検索エンジンが頁の中身を読む手がかり(12/25 の作り直しで一度ぜんぶ空になっていた)。
 *    t が作品の題でない時(雑誌・作者・長さの札に広げた表紙)は `fan` = 説明は空(ちがう名前を付けるより、無い方がよい) */
export function Cv({ c, t, s = t, big, cls = "", eager, fan }: { /** 可変部か URL */ c?: string | null; t: string; /** 布の色を決める言葉 */ s?: string; big?: boolean; cls?: string; eager?: boolean; fan?: boolean }) {
  const [bad, setBad] = useState<string | null>(null);
  const src = big ? bigCover(fullCover(c)) : fullCover(c);
  if (src && bad !== src)
    return (
      <span className={`cv ${cls}`} aria-hidden="true">
        {/* eslint-disable-next-line @next/next/no-img-element -- 外部CDN直リンク(images.unoptimized) */}
        <img ref={(el) => { if (el?.complete && !el.naturalWidth) setBad(src); }} src={src} alt={fan ? "" : `${t} 表紙`} className={isOpaque(src) ? undefined : "bg-white"} draggable={false} decoding="async" onError={() => setBad(src)} {...(eager || big ? {} : { loading: "lazy" as const })} />
      </span>
    );
  // 副題やかっこの前まで
  const head = t.replace(/[\s　]*[(（【[].*$/, "") || t;
  const l = [...head];
  return (
    <span className={`cv tc ${cls}`} aria-hidden="true" style={{ "--k": tint(s), "--l": Math.max(5, Math.min(26, l.length)) } as React.CSSProperties}>
      <span>{l.length > 26 ? `${l.slice(0, 25).join("")}…` : head}</span>
    </span>
  );
}

/** 頁の色 = 主役の表紙の色。 替わる時は2枚を重ねて入れ替える */
export function Amb({ c }: { c?: string | null }) {
  const src = fullCover(c);
  const [a, setA] = useState<{ u: [string | null, string | null]; on: 0 | 1 }>({ u: [src, null], on: 0 });
  useEffect(() => {
    setA((x) => (x.u[x.on] === src ? x : x.on ? { u: [src, x.u[1]], on: 0 } : { u: [x.u[0], src], on: 1 }));
  }, [src]);
  return (
    <div className="amb" aria-hidden="true">
      {a.u.map((u, i) => (
        <i key={i} className={u && a.on === i ? "on" : undefined} style={u ? { backgroundImage: `url("${u}")` } : undefined} />
      ))}
      <u />
    </div>
  );
}

function storeOf(w: Lite, author?: string | null) {
  const q = askFor(w, author);
  return { k: w.k ? kindleDpLink(w.k) : amazonByName(q).kindle, p: amazonFor(w.i ?? "", null, q, !!w.i).paper };
}

/** 小さい買うボタンの組(今の決まり = 詳細・Kindle・Amazon)。 o = 並べる物("dkp" / "kp" / "k") */
export function B2({ w, author, o = "kp" }: { w: Lite; author?: string | null; o?: string }) {
  const l = storeOf(w, author);
  return (
    <span className="b2">
      {o.includes("d") && <Link href={`/manga/${w.s}`} className="d" aria-label={`${w.t}の詳細`}>詳細</Link>}
      {o.includes("k") && <a href={l.k} target="_blank" rel={REL} className="k" aria-label={`${w.t}をKindleで${w.k ? "見る" : "探す"}`}>Kindle</a>}
      {o.includes("p") && <a href={l.p} target="_blank" rel={REL} className="p" onClick={(e) => openStoreApp(e, l.p, "amazon")} aria-label={`${w.t}をAmazonで${w.i ? "見る" : "探す"}`}>Amazon</a>}
    </span>
  );
}

/** 選んだ1冊の大きいボタン */
export function Buy3({ w, author }: { w: Lite; author?: string | null }) {
  const l = storeOf(w, author);
  return (
    <div className="ac">
      <a href={l.k} target="_blank" rel={REL} className="b k">Kindleで読む</a>
      <a href={l.p} target="_blank" rel={REL} className="b p" onClick={(e) => openStoreApp(e, l.p, "amazon")}>紙の本</a>
      <Link href={`/manga/${w.s}`} className="b w">詳細</Link>
    </div>
  );
}

/** 話つきの行。 tag = 題名の下の1行の前に書く言葉 / why = 薦める理由 / buy = 買うボタンも付ける */
export function Row({ w, sub, why, buy, author, title, text, hidden }: { w: Lite; sub?: string; why?: string; buy?: boolean; author?: string | null; title?: ReactNode; text?: ReactNode; hidden?: boolean }) {
  const p = text ?? w.p;
  const li = (
    <Link href={`/manga/${w.s}`} className="li" hidden={buy ? undefined : hidden}>
      <Cv c={w.c} t={w.t} s={w.s} />
      <b>{title ?? w.t}</b>
      <small>{sub ?? meta(w)}</small>
      {why && <span className="why">{why}</span>}
      {p && <p>{p}</p>}
    </Link>
  );
  return buy ? (
    <div className="lw" hidden={hidden}>
      {li}
      <B2 w={w} author={author} />
    </div>
  ) : (
    li
  );
}

/** 棚板の上の1冊(表紙だけの並び)。 no = 角の札 */
export function Book({ w, sub, buy, author, no, cls }: { w: Lite; sub?: string; buy?: string; author?: string | null; no?: string; cls?: string }) {
  const v = (
    <Link href={`/manga/${w.s}`} className={["v", no && "nw", cls].filter(Boolean).join(" ")} data-n={no}>
      <span className="im"><Cv c={w.c} t={w.t} s={w.s} /></span>
      <span className="lb"><b>{w.t}</b><small>{sub ?? [years(w), vols(w)].filter(Boolean).join("・")}</small></span>
    </Link>
  );
  return buy ? <div className="wb">{v}<B2 w={w} author={author} o={buy} /></div> : v;
}

/** 横に流れる棚の1冊 */
export function Card({ w, sub, text, buy, wide }: { w: Lite; sub?: string; text?: boolean; buy?: string; wide?: boolean }) {
  const c = (
    <Link href={`/manga/${w.s}`} className={`rc${wide ? " wd" : ""}`}>
      <Cv c={w.c} t={w.t} s={w.s} />
      <b>{w.t}</b>
      <small>{sub ?? meta(w, false)}</small>
      {text && w.p && <p>{w.p}</p>}
    </Link>
  );
  return buy ? <div className="wb">{c}<B2 w={w} o={buy} /></div> : c;
}

/** 「話つき / 表紙だけ」などの切り替え */
export function Seg<T extends string>({ list, on, set, label }: { list: [T, string][]; on: T; set: (v: T) => void; label: string }) {
  return (
    <span className="seg" role="group" aria-label={label}>
      {list.map(([v, t]) => (
        <button key={v} type="button" aria-pressed={on === v} onClick={() => set(v)}>{t}</button>
      ))}
    </span>
  );
}

/** 押したら残りを見せる(初めはサーバ描画のHTMLに全部入れておき、隠しておくだけ) */
export function useMore(): [boolean, () => void] {
  const [all, setAll] = useState(false);
  return [all, () => setAll(true)];
}

/** 画面の中に入ったか(動く物は見えている間だけ動かす) */
export function useSeen<T extends HTMLElement>(): [React.RefObject<T | null>, boolean] {
  const ref = useRef<T>(null);
  const [seen, setSeen] = useState(false);
  useEffect(() => {
    if (!ref.current) return;
    const io = new IntersectionObserver((e) => setSeen(e[0].isIntersecting));
    io.observe(ref.current);
    return () => io.disconnect();
  }, []);
  return [ref, seen];
}

/** 共有 = 押すと ポスト・LINE・共有 が出る(作品頁の ShareMenu と同じ)。 送る先は、押した時のアドレス(絞り込みつき)か、url が返す物 */
export function Share({ title, url }: { title: string; url?: () => string }) {
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  useDismiss(box, open, () => setOpen(false));
  return (
    <div ref={box} className="shr">
      <button type="button" aria-expanded={open} onClick={() => setOpen((v) => !v)}>
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 15V4M8 7.5L12 3.5l4 4M7 11H4.5v9.5h15V11H17" /></svg>
        共有
      </button>
      {open && <div><ShareButtons title={title} titleSuffix={false} url="https://mangal-db.com" getUrl={url ?? (() => window.location.href)} className="" /></div>}
    </div>
  );
}
