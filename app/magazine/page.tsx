import { HubTable, type Hub } from "@/components/nx/HubRows";
import Others from "@/components/nx/Others";
import { hubDefs, hubItems, publisherName } from "@/lib/hubs";
import { fanOf, miniBars } from "@/lib/shelf";

/** 雑誌の一覧(2026-09-04 → 2026-12-25 見直し案 13A で作り直し)。 表紙の扇と、5年ごとの作品数の小さい棒つき。 */

const SITE = "https://mangal-db.com";

export const metadata = {
  title: "雑誌別 漫画一覧（連載誌から探す）",
  description:
    "週刊少年ジャンプ・週刊少年マガジン・りぼん・ビッグコミックなど、連載誌ごとの漫画作品一覧。各誌の連載作品を連載開始年順に掲載。",
  alternates: { canonical: `${SITE}/magazine` },
};

export default function MagazineIndexPage() {
  const now = new Date().getFullYear();
  const pubs = new Map<string, number>();
  const rows = hubDefs("magazine").map((d): Hub => {
    const items = hubItems("magazine", d.key);
    const p = publisherName(d.publisher) ?? undefined;
    if (p) pubs.set(p, (pubs.get(p) ?? 0) + d.count);
    return { k: d.key, n: d.name, p, c: d.count, f: fanOf(items, 6), h: miniBars(items, now) };
  });
  const total = rows.reduce((s, r) => s + r.c, 0);
  return (
    <div className="nx">
      <header className="ph">
        <h1>雑誌別 漫画一覧</h1>
        <p className="le">読んでいた雑誌を選ぶと、その年の本棚が見られます。</p>
        <p className="note">{rows.length}誌・{total.toLocaleString()}作。小さい棒は、1960年から今までの作品の数です。</p>
      </header>
      <section className="se t">
        <HubTable kind="magazine" rows={rows} pubs={[...pubs].sort((a, b) => b[1] - a[1]).slice(0, 8).map(([p]) => p)} />
      </section>
      <Others at="magazine" />
    </div>
  );
}
