import Link from "next/link";
import { Crumb } from "@/components/nx/CornerParts";
import GapponList from "@/components/nx/GapponList";
import { gapponRow, kanaGroups } from "@/lib/corner";
import { loadGapponEditions } from "@/lib/cornerData";

/** 合本の一覧(2026-12-29 新設)。 愛蔵版のコーナーから、「合本」と明記された物だけを分けた。
 *  データ=public/data/gappon-editions.json(scripts/_gappon-build.py が作る。 並び = 減る冊数の多い順、巻数の分からない物は後ろ)を build 時に読んで全件をHTMLに焼く。 */
export const metadata = {
  alternates: { canonical: "/gappon" },
  title: "合本で読める漫画",
  description:
    "元の単行本を何冊かずつまとめた「合本版」「超合本版」「大合本」で読める漫画の一覧です。「110巻が28冊」のように、何巻が何冊になっているかを背表紙の絵で見せます。1冊で全巻読める作品や、少年・少女・青年などの分野でしぼり込めます。",
};

export default function GapponPage() {
  const data = loadGapponEditions();
  // よみは並べ終わったので渡さない
  const heads = kanaGroups(data.map((x, i) => ({ t: x.t, k: x.k, i }))).map(([h, l]): [string, number[]] => [h, l.map((x) => x.i)]);
  return (
    <div className="nx">
      <header className="ph">
        <h1>合本で読める漫画</h1>
        <p className="le">何冊ぶんかを1冊にまとめた「合本」が、{data.length}作あります。上の細い背が元の巻、下の太い背が合本です。</p>
      </header>
      <section className="se t">
        <GapponList rows={data.map(gapponRow)} heads={heads} />
        <p className="note c-end">題に「合本」と書いてある本だけを集めました。ほとんどが電子書籍で、紙の物には「紙の本」と書いてあります。何巻が入っているかは、各ストアの説明で確かめた物だけを書いています。判型や中身を変えて出し直した本は、<Link href="/aizouban" className="c-to">愛蔵版・完全版</Link>にあります。</p>
      </section>
      <p className="prn">[PR] 各作品のリンクにはアフィリエイト広告を含みます(Kindleストア・楽天Kobo・Amazonへ移動します)</p>
      <Crumb>合本で読める漫画</Crumb>
    </div>
  );
}
