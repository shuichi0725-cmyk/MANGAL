import KanaTable from "@/components/nx/KanaTable";
import Others from "@/components/nx/Others";
import { authorsPages } from "@/lib/authors";

/** 著者一覧の入口(2026-08-10 新設 → 2026-09-23 分割 → 2026-12-25 見直し案で五十音の表に)。
 *  名前は /authors/<行>-<n>(1頁300人ほど)へ。頁割り = lib/kanaIndex.ts。 */

const total = () => authorsPages().gyo.reduce((s, g) => s + g.count, 0);

export function generateMetadata() {
  const n = total();
  return {
    title: "著者一覧(50音順)",
    description:
      `掲載中の漫画家・原作者${n ? ` ${n.toLocaleString()}名` : ""}を50音順で一覧。` +
      "あ行〜わ行・英数字の各ページから、著者ごとの全作品(全巻一覧・発売日)へ。",
    alternates: { canonical: "https://mangal-db.com/authors" },
  };
}

export default function AuthorsIndexPage() {
  const n = total();
  return (
    <div className="nx">
      <header className="ph">
        <h1>著者一覧</h1>
        <p className="le">{n ? `${n.toLocaleString()}人。名前の頭の音から探せます。` : "データ準備中です。"}</p>
      </header>
      {n > 0 && <section className="se t"><KanaTable kind="authors" x={authorsPages()} unit="人" /></section>}
      <Others at="authors" />
    </div>
  );
}
