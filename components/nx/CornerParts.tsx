"use client";

import Link from "next/link";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { fullCover } from "@/lib/coverSlim";
import { headText, KANA_GYO } from "@/lib/kanaIndex";
import { amazonFor, openStoreApp } from "@/lib/storeLinks";
import "./nx.css";
import "./corner.css";

/** コーナーの頁(愛蔵版・特装版・画集・全集…)で共用する小さい部品(2026-12-25 見直し案 17A)。 */

export const REL = "nofollow sponsored noopener";

/** 紙の本1冊の行き先 = 新刊と同じ決まり(書影が楽天ブックスの紙の画像なら ISBN の商品ページ、無い本は「題名 作者」で探す) */
export function bookLinks(isbn: string | undefined, c: string | null | undefined, q: string): { paper: string; kindle: string; dp: boolean } {
  return amazonFor(isbn ?? "", fullCover(c), q);
}

/** 表紙・題名を押すと Amazon(愛蔵版・特装版の決まり) */
export function ToAmazon({ href, t, className, children }: { href: string; t: string; className?: string; children: ReactNode }) {
  return (
    <a href={href} target="_blank" rel={REL} className={className} title={`${t} をAmazonで見る`} onClick={(e) => openStoreApp(e, href, "amazon")}>{children}</a>
  );
}

/** 詳細・Kindle・Amazon の小さい組(行き先が決まっている本用。 作品だけ分かる時は parts.tsx の B2) */
export function BookBuy({ s, t, link, o = "dkp" }: { /** 作品の頁(slug か、その先の #vN まで) */ s?: string | null; t: string; link: { paper: string; kindle: string }; o?: string }) {
  return (
    <span className="b2">
      {s && o.includes("d") && <Link href={`/manga/${s}`} className="d" aria-label={`${t}の詳細`}>詳細</Link>}
      {o.includes("k") && <a href={link.kindle} target="_blank" rel={REL} className="k" aria-label={`${t}をKindleで見る`}>Kindle</a>}
      {o.includes("p") && <a href={link.paper} target="_blank" rel={REL} className="p" onClick={(e) => openStoreApp(e, link.paper, "amazon")} aria-label={`${t}をAmazonで見る`}>Amazon</a>}
    </span>
  );
}

const KEPT: Record<string, unknown> = {};
/** 選んだ札・開いた分を、作品の頁から「戻る」で帰った時まで覚えておく(読み込み直すと初めに戻る)。
 *  覚える所は画面の側にしか無い = 初めの描画はサーバーと必ず同じになる */
export function useKept<T>(key: string, def: T): [T, (v: T) => void] {
  const [v, setV] = useState<T>(() => (key in KEPT ? (KEPT[key] as T) : def));
  return [v, (x) => { KEPT[key] = x; setV(x); }];
}

/** 五十音の表での場所 [列, 段] */
const PLACE = new Map(KANA_GYO.filter((g) => g.has).flatMap((g, x) => [...g.has].map((k, y): [string, [number, number]] => [headText(k), [x + 1, g.key === "ya" ? y * 2 + 1 : k === "ン" ? 5 : y + 1]])));
/** 名前の順の札 = 頭の1文字を五十音の表に置く。 もう一度押すと全部に戻る */
export function KanaPick({ heads, at, onPick }: { heads: [head: string, rows: number[]][]; at: string; onPick: (h: string) => void }) {
  const box = useRef<HTMLDivElement>(null);
  const was = useRef(at);
  useEffect(() => {
    if (was.current === at) return;
    was.current = at;
    // 選んだ字の一覧が画面の下に隠れている時は、頭が見える所まで送る
    const y = box.current?.getBoundingClientRect().bottom ?? 0;
    if (at && y > innerHeight * 0.6) window.scrollBy({ top: y - innerHeight * 0.45, behavior: "smooth" });
  }, [at]);
  return (
    <div className="c-kn" role="group" aria-label="頭の文字" ref={box}>
      {heads.map(([h, l]) => {
        const p = PLACE.get(h);
        return (
          <button key={h} type="button" style={p ? { gridArea: `${p[1]} / ${p[0]}` } : { gridArea: "6 / 1 / auto / span 4" }} aria-pressed={at === h} aria-label={`${h} ${l.length}件`} onClick={() => onPick(at === h ? "" : h)}>{h}<small>{l.length}</small></button>
        );
      })}
    </div>
  );
}

/** 頁の終わり = パンくず */
export function Crumb({ children }: { children: ReactNode }) {
  return <nav className="bc" aria-label="パンくず"><Link href="/">ホーム</Link> › {children}</nav>;
}
