import ColorWall, { type ColorRow } from "@/components/nx/ColorWall";
import { Crumb } from "@/components/nx/CornerParts";
import { byName, slim } from "@/lib/corner";
import { loadColorEditions } from "@/lib/cornerData";
import { loadListBundle } from "@/lib/loadData";

/** 電子カラー版で読める漫画の一覧(2026-07-30 柱化 → 2026-12-25 見直し案 17A で作り直し)。
 *  データ=public/data/color-editions.json(_color-editions-build.py 生成)を build 時に読んで全件をHTMLに焼く。
 *  題名・フリガナ・分野・完結かどうかは一覧索引から(索引に無い作品は、カラー版の題名のまま)。 */
export const metadata = {
  alternates: { canonical: "/color-manga" },
  title: "カラー版で読める漫画",
  description: "白黒の連載を、全ページ色つきにした電子書籍の「カラー版」で読める漫画の一覧です。少年・少女・青年などの分野と完結作品でしぼり込め、巻数と、Kindleストアへのリンクがあります。",
};

export default function ColorMangaPage() {
  const data = loadColorEditions();
  const by = new Map(loadListBundle().manga.filter((m) => data[m.slug]).map((m) => [m.slug, m]));
  const rows = Object.entries(data).map(([s, e]): ColorRow => {
    const m = by.get(s);
    const t = m?.title ?? e.t ?? s;
    return {
      s, t, v: e.v, q: e.t ?? t,
      ...(m?.title_kana && { k: m.title_kana }),
      ...(e.c && { c: slim(e.c) }),
      ...(m?.demographic && { d: m.demographic }),
      ...(m?.status === "completed" && { e: 1 as const }),
    };
  }).sort((a, b) => b.v - a.v || byName(a, b));
  const names = rows.map((_, i) => i).sort((a, b) => byName(rows[a], rows[b]));
  return (
    <div className="nx">
      <header className="ph">
        <h1>カラー版で読める漫画</h1>
        <p className="le">白黒の連載が、色つきの電子版に。{rows.length}作あります。</p>
      </header>
      <section className="se t">
        {/* よみは並べ終わったので渡さない */}
        <ColorWall rows={rows.map(({ k: _k, ...r }) => r)} names={names} />
        <p className="note c-end">電子書籍だけで配信されているフルカラー版です。紙とは別の、贅沢な読み心地です。</p>
      </section>
      <p className="prn">[PR] 各作品のリンクにはアフィリエイト広告を含みます(Kindleストアへ移動します)</p>
      <Crumb>カラー版で読める漫画</Crumb>
    </div>
  );
}
