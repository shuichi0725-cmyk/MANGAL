import { Crumb } from "@/components/nx/CornerParts";
import PairList, { type PairRow } from "@/components/nx/PairList";
import { byName, extraOf, kanaGroups, slim } from "@/lib/corner";
import { loadTokusoubanStock, volCoverReader } from "@/lib/cornerData";
import { PR_NOTE } from "@/lib/lite";

/** 特装版・限定版の一覧(2026-09-06 新設 → 2026-12-25 見直し案 17A で作り直し)。
 *  データ=public/data/tokusouban-stock.json(_gen-corner-auto.py が週次再生成。
 *  楽天で売り切れでも書影が在れば載せる=2026-09-06 ユーザ裁定)。 通常版の表紙は本棚と同じ索引(vc/)から。 */
export const metadata = {
  alternates: { canonical: "/tokusouban" },
  title: "特装版・限定版が出ている漫画",
  description:
    "小冊子・グッズつきなど、特別仕様で刊行された漫画の特装版・限定版の一覧。作品ごとに何巻の特装版が出ているかを書影つきで一覧できます。",
};

export default function TokusoubanPage() {
  const stock = loadTokusoubanStock().sort((a, b) => (b.d ?? "").slice(0, 4).localeCompare((a.d ?? "").slice(0, 4)) || byName(a, b) || (b.v ?? 0) - (a.v ?? 0));
  const normal = volCoverReader();
  const rows = stock.map((x): PairRow => {
    const c = slim(x.c);
    const n = x.v ? slim(normal(x.s, x.v)) : undefined;
    return {
      s: x.s, t: x.t, l: x.l, x: extraOf(x.l),
      ...(x.v && { v: x.v }),
      ...(c && { c }), ...(n && n !== c && { n }),
      ...(x.a && { a: x.a }), ...(x.i && { i: x.i }), ...(x.d && { d: x.d.slice(0, 4) }),
    };
  });
  const heads = kanaGroups(stock.map((x, i) => ({ t: x.t, k: x.k, i }))).map(([h, l]): [string, number[]] => [h, l.map((x) => x.i)]);
  return (
    <div className="nx">
      <header className="ph">
        <h1>特装版・限定版</h1>
        <p className="le">左が通常版、右が特装版。何が付くかで分けました。</p>
      </header>
      <section className="se t">
        <PairList rows={rows} heads={heads} />
        <p className="note c-end">小冊子・ドラマCD・グッズつきなど、特別仕様で出た巻を集めました。在庫は店によって違います。中古だけの本もあります。付く物の記載が無い特装版・限定版は「表紙や装丁がちがう」に入れています。</p>
      </section>
      <p className="prn">{PR_NOTE}</p>
      <Crumb>特装版・限定版</Crumb>
    </div>
  );
}
