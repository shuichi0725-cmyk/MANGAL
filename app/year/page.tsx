import Link from "next/link";
import Others from "@/components/nx/Others";
import { Cv } from "@/components/nx/parts";
import { YearPicker } from "@/components/nx/YearStage";
import { decadeOf, hubDefs, hubHref, hubItems, type HubDef } from "@/lib/hubs";
import { fanOf } from "@/lib/shelf";
import { yearBars } from "@/lib/yearPage";

/** 年の一覧(2026-09-04 → 2026-12-25 見直し案 13A で作り直し)。 棒を動かすか、年代の中から年を選ぶ。 */

const SITE = "https://mangal-db.com";

export const metadata = {
  title: "連載開始年別 漫画一覧（年代から探す）",
  description:
    "連載・刊行が始まった年ごとの漫画作品一覧。1960年代から最新年まで、年代・年を選んでその年に始まった作品を人気順に一覧できます。",
  alternates: { canonical: `${SITE}/year` },
};

export default function YearIndexPage() {
  const groups = new Map<number, HubDef[]>();
  for (const d of hubDefs("year")) {
    const dec = decadeOf(Number(d.key));
    const g = groups.get(dec);
    if (g) g.push(d);
    else groups.set(dec, [d]);
  }
  const bars = yearBars();
  return (
    <div className="nx">
      {bars.length > 0 && (
        <YearPicker bars={bars} now={new Date().getFullYear()}>
          <h1>連載開始年別 漫画一覧</h1>
          <p className="le">生まれた年、小学生だった年。選んだ年に始まった漫画が見られます。</p>
        </YearPicker>
      )}
      <section className="se">
        <div className="ls">
          {[...groups].sort((a, b) => b[0] - a[0]).map(([dec, list]) => {
            const items = list.flatMap((d) => hubItems("year", d.key));
            return (
              <div key={dec} className="yd">
                <h2>{dec}年代 <small>{items.length.toLocaleString()}作</small></h2>
                <span className="fan">{fanOf(items, 5).map((c) => <Cv key={c} c={c} t={`${dec}年代`} fan />)}</span>
                <div className="yy">{list.map((d) => <Link key={d.key} href={hubHref("year", d.key)}>{d.key}<small>{d.count.toLocaleString()}</small></Link>)}</div>
              </div>
            );
          })}
        </div>
      </section>
      <Others at="year" />
    </div>
  );
}
