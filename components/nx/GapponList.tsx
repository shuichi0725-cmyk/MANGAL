"use client";

import Link from "next/link";
import type { CSSProperties, ReactNode } from "react";
import { gapponFill, type GapponRow } from "@/lib/corner";
import { kindleSearchUrl } from "@/lib/kindleLink";
import { kindleDpLink, koboLink, openStoreApp } from "@/lib/storeLinks";
import { bookLinks, KanaPick, REL, useKept } from "./CornerParts";
import { Cv } from "./parts";

/** 合本(/gappon 2026-12-29 新設) = 上の細い背が元の巻、下の太い背が合本。 太さ = 入っている巻の数で、上の背と端がそろう。
 *  ★表紙と題名は店へ(カラー版・愛蔵版と同じ)。 電子は Kindle、紙で「合本」と明記された本は Amazon。
 *  ★Kindle の番号が分かる物は /dp/(ブラウザで開く)、分からない物は題で探す。 */
const FIRST = 10;
const DEMS = [["shounen", "少年"], ["seinen", "青年"], ["shoujo", "少女"], ["josei", "女性"]] as const;

/** 元の巻(細い背)と合本(太い背)。 絵なので読み上げない(同じ中身を、すぐ上に字で書いている) */
function Spines({ r }: { r: GapponRow }) {
  const all = r.u ?? r.n; // 上に並べる元の巻の数
  const w = all ?? r.m * 2;
  let from = r.z ? 0 : 1;
  const thick = r.b?.map((to, i): [count: number, label: string] => {
    const a = i && r.x ? r.b![i - 1] : from; // 巻の途中で次の冊へ移る組は、同じ巻が2冊にまたがる
    const count = to - from + 1;
    from = to + 1;
    return [count, r.w ? "" : a === to ? `${to}` : `${a}–${to}`]; // 2作以上の組は、通しの番号が元の巻の番号と合わない
  }) ?? Array.from({ length: r.m }, (): [number, string] => [(r.n ?? w) / r.m, ""]);
  return (
    <span className="c-gs" aria-hidden="true" style={{ "--w": w } as CSSProperties}>
      {all && <i className="c-gt" />}
      <span className="c-gb">
        {thick.map(([c, t], i) => <i key={i} style={{ flexGrow: c }}><em className={t.length < 4 ? "c-ge" : undefined}>{t}</em></i>)}
        {r.u && r.n && <i className="c-gn" style={{ flexGrow: r.u - r.n }} />}
      </span>
    </span>
  );
}

function Row({ r }: { r: GapponRow }) {
  const name = `${r.t} ${r.l}`;
  const paper = r.y ? bookLinks(r.y, r.c, r.q).paper : null;
  const kindle = r.i ? kindleDpLink(r.i) : kindleSearchUrl(r.q);
  const go = (children: ReactNode, cls?: string) => paper
    ? <a href={paper} target="_blank" rel={REL} className={cls} title={`${name} をAmazonで見る`} onClick={(e) => openStoreApp(e, paper, "amazon")}>{children}</a>
    : <a href={kindle} target="_blank" rel={REL} className={cls} title={`${name} をKindleで見る`}>{children}</a>;
  const fill = gapponFill(r);
  return (
    <div className="c-az c-gp">
      {go(<Cv c={r.c} t={r.t} s={r.s} />)}
      <div>
        {go(<><b>{r.t}</b><small>{r.a}</small><small>{r.l}・{r.p}{r.y && <span className="c-pp">紙の本</span>}</small></>)}
        <p className="c-gq">{r.n ? <>元の<strong>{r.n}</strong>巻が<strong className="on">{r.m}</strong>冊に</> : <>合本で<strong className="on">{r.m}</strong>冊</>}</p>
        <Spines r={r} />
        {fill && <small>{fill}</small>}
        {r.w && <small className="c-gw">いっしょに入っている作品: {r.w.map(([s, t]) => <Link key={s} href={`/manga/${s}`}>{t}</Link>)}</small>}
        <span className="b2">
          <Link href={`/manga/${r.s}`} className="d" aria-label={`${r.t}の詳細`}>詳細</Link>
          {(!paper || r.i) && <a href={kindle} target="_blank" rel={REL} className="k" aria-label={`${name}をKindleで見る`}>Kindle</a>}
          {r.o && <a href={koboLink(`https://books.rakuten.co.jp/rk/${r.o}/`, r.q)} target="_blank" rel={REL} className="c-ko" aria-label={`${name}を楽天Koboで見る`}>楽天Kobo</a>}
          {paper && <a href={paper} target="_blank" rel={REL} className="p" onClick={(e) => openStoreApp(e, paper, "amazon")} aria-label={`${name}をAmazonで見る`}>Amazon</a>}
        </span>
      </div>
    </div>
  );
}

export default function GapponList({ rows, heads }: { /** 減る冊数の多い順 */ rows: GapponRow[]; /** 名前の順 = 頭の文字ごとの、rows の番号 */ heads: [head: string, rows: number[]][] }) {
  const [{ name, type, head, n }, set] = useKept("gappon", { name: false, type: "", head: "", n: FIRST });
  const is: [key: string, label: string, ok: (r: GapponRow) => boolean][] = [
    ["one", "1冊で全巻", (r) => r.m === 1 && !!r.n && !r.u],
    ...DEMS.map(([k, t]): [string, string, (r: GapponRow) => boolean] => [k, t, (r) => r.d === k]),
    ["paper", "紙の本", (r) => !!r.y],
  ];
  const now = is.find(([k]) => k === type)?.[2];
  const ok = (i: number) => !now || now(rows[i]);
  const kana = heads.map(([h, l]): [string, number[]] => [h, l.filter(ok)]).filter(([, l]) => l.length > 0);
  const list = name ? kana.filter(([h]) => !head || h === head).flatMap(([, l]) => l) : rows.map((_, i) => i).filter(ok);
  // 1つの字だけを開いた時は全部見せる
  const upto = name && head ? list.length : n;
  const pick = (x: Partial<{ name: boolean; type: string; head: string }>) => set({ name, type, head: "", n: FIRST, ...x });
  return (
    <>
      <div className="ch" role="group" aria-label="並べ方と絞り込み">
        <button type="button" aria-pressed={!name} onClick={() => pick({ name: false })}>減る冊数の順</button>
        <button type="button" aria-pressed={name} onClick={() => pick({ name: true })}>名前の順</button>
        {is.map(([k, t, f]) => <button key={k} type="button" className="c-set" aria-pressed={type === k} onClick={() => pick({ type: type === k ? "" : k })}>{t}<small>{rows.filter(f).length}</small></button>)}
      </div>
      {name && <KanaPick heads={kana} at={head} onPick={(h) => pick({ head: h })} />}
      <p className="vh" aria-live="polite">{list.length}作</p>
      <div className="c-azs">
        {list.map((i, at) => {
          const r = rows[i];
          return at < upto
            ? <Row key={i} r={r} />
            : <a key={i} hidden href={`/manga/${r.s}`}>{r.t} {r.l} {r.n ? `${r.n}巻→` : ""}{r.m}冊</a>;
        })}
      </div>
      {list.length > upto && <button type="button" className="more" onClick={() => set({ name, type, head, n: n + 20 })}>つづきを見る(あと{list.length - upto}作)</button>}
    </>
  );
}
