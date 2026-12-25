import KanaTable from "@/components/nx/KanaTable";
import Others from "@/components/nx/Others";
import { titlesIndex } from "@/lib/titlesIndex";

/** 題名索引の入口(2026-08-31 SEO → 2026-12-25 見直し案で五十音の表に)。 全作品への静的クロール導線ハブ。
 *  /authors(著者一覧)と対の存在。 頁割り = lib/titlesIndex.ts(行と頁の数は data/titles-pages.json)。 */

export const metadata = {
  title: "題名索引(50音順)",
  description:
    "掲載中の全漫画作品を題名の50音順で一覧。あ行〜わ行・英数字の各ページから作品詳細(全巻一覧・発売日・ISBN)へ。",
  alternates: { canonical: "https://mangal-db.com/titles" },
};

export default function TitlesIndexPage() {
  const x = titlesIndex();
  const n = x.gyo.reduce((s, g) => s + g.count, 0);
  return (
    <div className="nx">
      <header className="ph">
        <h1>題名索引</h1>
        <p className="le">{n ? `${n.toLocaleString()}作。題名の頭の音から探せます。` : "データ準備中です。"}</p>
      </header>
      {n > 0 && <section className="se t"><KanaTable kind="titles" x={x} unit="作" /></section>}
      <Others at="titles" />
    </div>
  );
}
