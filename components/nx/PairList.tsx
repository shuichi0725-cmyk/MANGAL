"use client";

import { EXTRAS, labelText } from "@/lib/corner";
import { BookBuy, bookLinks, KanaPick, ToAmazon, useKept } from "./CornerParts";
import { Cv } from "./parts";

/** 特装版・限定版(/tokusouban 2026-12-25 見直し案 17A) = 通常版(左)と2枚並べ・何が付くかで分ける。
 *  ★表紙と題名は Amazon へ・作品の頁は「詳細」(2026-09-06 ユーザ裁定)。 特装版は紙だけ = Kindle のボタンは出さない。 */
export type PairRow = {
  s: string;
  t: string;
  a?: string;
  /** 巻(無い物 = 作品ぜんぶの箱など) */
  v?: number;
  /** 版の名 */
  l: string;
  c?: string;
  /** 通常版の表紙 */
  n?: string;
  i?: string;
  /** 発売の年 */
  d?: string;
  /** 何が付くか(EXTRAS の番号) */
  x: number;
};

const FIRST = 24;
const title = (r: PairRow) => (r.v ? `${r.t} ${r.v}巻` : r.t);

function Pair({ r }: { r: PairRow }) {
  const name = `${title(r)} ${labelText(r.l)}`;
  const link = bookLinks(r.i, r.c, [r.t, r.v, r.l, r.a?.split("・")[0]].filter(Boolean).join(" "));
  return (
    <div className="wb">
      <ToAmazon href={link.paper} t={name}>
        <span className="c-two">
          {r.n ? <Cv c={r.n} t={r.t} s={r.s} /> : <span className="c-no" aria-hidden="true">通常版の<br />画像なし</span>}
          <Cv c={r.c} t={r.t} s={r.s} />
        </span>
        <b>{title(r)}</b>
        <small>{labelText(r.l)}</small>
        <small>{[r.a, r.d && `${r.d}年`].filter(Boolean).join("・")}</small>
      </ToAmazon>
      <BookBuy s={r.s} t={name} link={link} o="dp" />
    </div>
  );
}

export default function PairList({ rows, heads }: { /** 新しい順 */ rows: PairRow[]; /** 名前の順 = 頭の文字ごとの、rows の番号 */ heads: [head: string, rows: number[]][] }) {
  // k = 何が付くか / "name" 全部を名前の順 / "new" 全部を新しい順
  const [{ k, head, n }, set] = useKept<{ k: number | "name" | "new"; head: string; n: number }>("tokusouban", { k: 0, head: "", n: FIRST });
  const list = k === "name" ? heads.filter(([h]) => !head || h === head).flatMap(([, l]) => l) : rows.map((_, i) => i).filter((i) => k === "new" || rows[i].x === k);
  const upto = k === "name" && head ? list.length : n;
  const pick = (x: number | "name" | "new", h = "") => set({ k: x, head: h, n: FIRST });
  const works = new Set(list.map((i) => rows[i].s)).size;
  return (
    <>
      <div className="ch" role="group" aria-label="何が付くか・並べ方">
        {EXTRAS.map((t, i) => <button key={t} type="button" aria-pressed={k === i} onClick={() => pick(i)}>{t}<small>{rows.filter((r) => r.x === i).length.toLocaleString()}</small></button>)}
        <button type="button" aria-pressed={k === "name"} onClick={() => pick("name")}>名前の順</button>
        <button type="button" aria-pressed={k === "new"} onClick={() => pick("new")}>新しい順</button>
      </div>
      {k === "name" && <KanaPick heads={heads} at={head} onPick={(h) => pick("name", h)} />}
      {/* 何が付くかは札に書いてある = 数だけ出す */}
      <h2 className={typeof k === "number" ? "c-nm" : "h2 c-h"} aria-live="polite">{typeof k === "number" ? <span className="vh">{EXTRAS[k]} </span> : head ? `「${head}」で始まる作品` : "全部の特装版"}<small>{list.length.toLocaleString()}点 / {works.toLocaleString()}作品・{k === "name" ? "名前の順" : "新しい順"}</small></h2>
      <div className="c-prs">
        {list.map((i, at) => {
          const r = rows[i];
          return at < upto ? <Pair key={i} r={r} /> : <a key={i} hidden href={`/manga/${r.s}`}>{title(r)} {r.l}</a>;
        })}
      </div>
      {list.length > upto && <button type="button" className="more" onClick={() => set({ k, head, n: n + 48 })}>つづきを見る(あと{(list.length - upto).toLocaleString()}点)</button>}
    </>
  );
}
