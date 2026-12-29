"use client";

import type { CSSProperties } from "react";
import { barStep, EDITION_NAME, editionLine } from "@/lib/corner";
import { BookBuy, bookLinks, KanaPick, ToAmazon, useKept } from "./CornerParts";
import { Cv } from "./parts";

/** 愛蔵版・完全版(/aizouban 2026-12-25 見直し案 17A) = どれだけ少ない冊数になるかを、本の背の長さで見せる。
 *  ★表紙と題名は Amazon へ・作品の頁は「詳細」(2026-09-06 ユーザ裁定)。 表紙は新刊と同じ 105×150。 */
export type BoundRow = {
  s: string;
  t: string;
  a?: string;
  /** 版の種類 */
  e: string;
  /** レーベル */
  l?: string;
  /** この版の冊数 */
  v: number;
  /** 通常版の冊数 */
  sv: number;
  c?: string;
  i?: string;
  /** 始まりの年 */
  d?: string;
};

const FIRST = 10;
/** 店で探す言葉の、版の名(ここまでの頁と同じ) */
const ASK: Record<string, string> = { ...EDITION_NAME, other: "特装" };

function Bar({ m, n, label, on }: { m: number; n: number; label: string; on?: boolean }) {
  return (
    <span className={on ? "c-cp on" : "c-cp"} style={{ "--m": m, "--n": n, "--g": barStep(m) } as CSSProperties}>
      <em>{label} <strong>{n}</strong>冊</em><i aria-hidden="true" />
    </span>
  );
}

function Row({ r }: { r: BoundRow }) {
  const link = bookLinks(r.i, r.c, [r.t, ASK[r.e], r.a?.split("・")[0]].filter(Boolean).join(" "));
  const line = editionLine(r.e, r.d, r.l);
  return (
    <div className="c-az">
      <ToAmazon href={link.paper} t={`${r.t} ${EDITION_NAME[r.e] ?? ""}`}><Cv c={r.c} t={r.t} s={r.s} /></ToAmazon>
      <div>
        <ToAmazon href={link.paper} t={`${r.t} ${EDITION_NAME[r.e] ?? ""}`}><b>{r.t}</b>{r.a && <small>{r.a}</small>}<small>{line}</small></ToAmazon>
        <Bar m={r.sv} n={r.sv} label="通常版" />
        <Bar m={r.sv} n={r.v} label="この版" on />
        <BookBuy s={r.s} t={`${r.t} ${EDITION_NAME[r.e] ?? ""}`} link={link} />
      </div>
    </div>
  );
}

export default function BoundList({ rows, heads }: { /** 減る冊数の多い順 */ rows: BoundRow[]; /** 名前の順 = 頭の文字ごとの、rows の番号 */ heads: [head: string, rows: number[]][] }) {
  const [{ name, type, head, n }, set] = useKept("aizouban", { name: false, type: "", head: "", n: FIRST });
  const types = Object.keys(EDITION_NAME).map((k) => [k, rows.filter((r) => r.e === k).length] as const).filter(([, c]) => c > 0);
  const ok = (i: number) => !type || rows[i].e === type;
  const kana = heads.map(([h, l]): [string, number[]] => [h, l.filter(ok)]).filter(([, l]) => l.length > 0);
  const list = name ? kana.filter(([h]) => !head || h === head).flatMap(([, l]) => l) : rows.map((_, i) => i).filter(ok);
  // 1つの字だけを開いた時は全部見せる
  const upto = name && head ? list.length : n;
  const pick = (x: Partial<{ name: boolean; type: string; head: string }>) => set({ name, type, head: "", n: FIRST, ...x });
  return (
    <>
      <div className="ch" role="group" aria-label="並べ方と版の種類">
        <button type="button" aria-pressed={!name} onClick={() => pick({ name: false })}>減る冊数の順</button>
        <button type="button" aria-pressed={name} onClick={() => pick({ name: true })}>名前の順</button>
        {types.map(([k, c]) => <button key={k} type="button" className="c-set" aria-pressed={type === k} onClick={() => pick({ type: type === k ? "" : k })}>{EDITION_NAME[k]}<small>{c}</small></button>)}
      </div>
      {name && <KanaPick heads={kana} at={head} onPick={(h) => pick({ head: h })} />}
      <p className="vh" aria-live="polite">{list.length}件</p>
      <div className="c-azs">
        {list.map((i, at) => {
          const r = rows[i];
          return at < upto
            ? <Row key={i} r={r} />
            : <a key={i} hidden href={`/manga/${r.s}`}>{r.t} {EDITION_NAME[r.e]} 通常版{r.sv}冊→{r.v}冊</a>;
        })}
      </div>
      {list.length > upto && <button type="button" className="more" onClick={() => set({ name, type, head, n: n + 20 })}>つづきを見る(あと{list.length - upto}件)</button>}
    </>
  );
}
