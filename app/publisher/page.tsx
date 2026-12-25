import { HubTable, type Hub } from "@/components/nx/HubRows";
import Others from "@/components/nx/Others";
import { hubDefs, hubItems } from "@/lib/hubs";
import { fanOf, miniBars } from "@/lib/shelf";

/** 出版社の一覧(2026-09-04 → 2026-12-25 見直し案 13A で作り直し)。 雑誌の一覧と同じ形。 */

const SITE = "https://mangal-db.com";

export const metadata = {
  title: "出版社別 漫画一覧（出版社から探す）",
  description:
    "講談社・小学館・集英社・KADOKAWA・秋田書店など、出版社ごとの漫画作品一覧。各社が刊行した作品を人気順に掲載。",
  alternates: { canonical: `${SITE}/publisher` },
};

export default function PublisherIndexPage() {
  const now = new Date().getFullYear();
  const mags = hubDefs("magazine");
  const rows = hubDefs("publisher").map((d): Hub => {
    const items = hubItems("publisher", d.key);
    const n = mags.filter((m) => m.publisher === d.key).length;
    return { k: d.key, n: d.name, p: n ? `${n}誌` : undefined, c: d.count, f: fanOf(items, 6), h: miniBars(items, now) };
  });
  const total = rows.reduce((s, r) => s + r.c, 0);
  return (
    <div className="nx">
      <header className="ph">
        <h1>出版社別 漫画一覧</h1>
        <p className="le">出版社を選ぶと、年ごとの本棚と、出している雑誌が見られます。</p>
        <p className="note">50作以上ある{rows.length}社・{total.toLocaleString()}作。小さい棒は、1960年から今までの作品の数です。</p>
      </header>
      <section className="se t">
        <HubTable kind="publisher" rows={rows} />
      </section>
      <Others at="publisher" />
    </div>
  );
}
