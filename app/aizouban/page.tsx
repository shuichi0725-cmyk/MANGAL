import Link from "next/link";
import BoundList, { type BoundRow } from "@/components/nx/BoundList";
import { Crumb } from "@/components/nx/CornerParts";
import { byName, kanaGroups, slim } from "@/lib/corner";
import { loadAizoubanStock } from "@/lib/cornerData";
import { PR_NOTE } from "@/lib/lite";

/** 愛蔵版・完全版の一覧(2026-09-06 新設 → 2026-12-25 見直し案 17A で作り直し → 2026-12-29 「合本」を /gappon に分けて改名)。
 *  データ=public/data/aizouban-stock.json(_gen-corner-auto.py が週次再生成)を build 時に読んで渡す。 */
export const metadata = {
  alternates: { canonical: "/aizouban" },
  title: "愛蔵版・完全版で読める漫画",
  description:
    "全巻が少ない冊数にまとまった愛蔵版・完全版・ワイド版・新装版の一覧。「全31巻→24巻」のように、通常版より冊数が減っている版だけを集めました。",
};

export default function AizoubanPage() {
  const stock = loadAizoubanStock().sort((a, b) => (b.sv - b.v) - (a.sv - a.v) || byName(a, b) || a.v - b.v);
  const rows = stock.map((x): BoundRow => ({
    s: x.s, t: x.t, e: x.e, v: x.v, sv: x.sv, c: slim(x.c),
    ...(x.a && { a: x.a }), ...(x.l && { l: x.l }), ...(x.i && { i: x.i }), ...(x.d && { d: x.d.slice(0, 4) }),
  }));
  const heads = kanaGroups(stock.map((x, i) => ({ t: x.t, k: x.k, i }))).map(([h, l]): [string, number[]] => [h, l.map((x) => x.i)]);
  return (
    <div className="nx">
      <header className="ph">
        <h1>愛蔵版・完全版</h1>
        <p className="le">同じ話を、少ない冊数で。帯の長さが冊数です。</p>
      </header>
      <section className="se t">
        <BoundList rows={rows} heads={heads} />
        <p className="note c-end">愛蔵版・完全版・ワイド版・新装版など、通常版より冊数が減っている版だけを集めました。長い作品ほどまとめ買いしやすく、棚にも置きやすい版です。帯の区切りは、45冊までは1冊ずつ、それより多い時は10冊ずつです。何冊かをまとめた電子書籍の「合本」は、<Link href="/gappon" className="c-to">合本で読める漫画</Link>にあります。</p>
      </section>
      <p className="prn">{PR_NOTE}</p>
      <Crumb>愛蔵版・完全版</Crumb>
    </div>
  );
}
