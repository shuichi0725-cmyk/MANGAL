import Link from "next/link";
import CompassLink from "@/components/CompassLink";
import type { GenreShelf } from "@/lib/genrePage";
import type { GenreSub, HubDef } from "@/lib/hubs";
import { genreItems, hubHref } from "@/lib/hubs";
import { liteOf, PR_NOTE } from "@/lib/lite";
import type { MangaListItem } from "@/lib/schema";
import { Amb, B2, Card } from "./parts";
import { Grid } from "./HubRows";
import "./hub.css";

/** ジャンルの頁と、その年代・完結済みの頁(server・2026-12-25 見直し案)。
 *  棚(要素ごと・長さごと)を先に、人気の順の一覧を下に置く。 一覧は120作まで(全部は検索と一覧表へ)。 */
const GRID = 120;

export default function GenreView({ gkey, name, h1, lead, subs, sub, shelves, items, query, mags, others, crumbs }: {
  gkey: string;
  name: string;
  h1: string;
  lead: React.ReactNode;
  subs: GenreSub[];
  /** いま見ている下位面("1990s" / "completed") */
  sub?: string;
  shelves: GenreShelf[];
  /** 人気の順 */
  items: MangaListItem[];
  /** 検索の条件(genre=…) */
  query: string;
  mags: { def: HubDef; count: number }[];
  others: { key: string; name: string }[];
  crumbs: React.ReactNode;
}) {
  const decades = subs.filter((s) => s.sub !== "completed");
  const done = subs.find((s) => s.sub === "completed");
  const max = Math.max(1, ...decades.map((s) => s.count));
  const from = items.filter((m) => m.cover && m.catch).reduce<MangaListItem | null>((a, b) => (a && (a.max_edition_volumes || 0) >= (b.max_edition_volumes || 0) ? a : b), null);
  const label = (s: string) => s.replace("年代", "");
  const total = genreItems(gkey).length;
  return (
    <div className="nx">
      <div className="top">
        <Amb c={shelves[0]?.w[1]?.c ?? shelves[0]?.w[0]?.c ?? items[0]?.cover} />
        <header className="ph">
          <h1 className={h1.length > 13 ? "m" : undefined}>{h1}</h1>
          <div className="le">{lead}</div>
          {decades.length > 1 && (
            <nav className="dw" aria-label="年代" style={{ "--k": decades.length } as React.CSSProperties}>
              {decades.map((s) => (
                <Link key={s.sub} href={`/genre/${gkey}/${s.sub}`} aria-current={s.sub === sub ? "page" : undefined} className={!sub && s.count === max ? "mx" : undefined}>
                  <b>{s.count.toLocaleString()}</b>
                  <i style={{ height: `${Math.max(2, (s.count / max) * 58)}px` }} />
                  <span>{label(s.label)}<u>年代</u></span>
                </Link>
              ))}
            </nav>
          )}
          <div className="ch w gs">
            {sub && <Link href={`/genre/${gkey}`}>すべて<small>{total.toLocaleString()}</small></Link>}
            {done && <Link href={`/genre/${gkey}/completed`} aria-current={sub === "completed" ? "page" : undefined}>完結だけ<small>{done.count.toLocaleString()}</small></Link>}
            <Link href={`/browse?${query}`}>条件をつけて探す</Link>
          </div>
        </header>
        {shelves.length > 1 && (
          <section className="se t">
            <h2 className="vh">棚へ飛ぶ</h2>
            <div className="ch">{shelves.map((s, i) => <a key={s.t} href={`#s${i}`}>{s.t}<small>{s.n.toLocaleString()}</small></a>)}</div>
          </section>
        )}
      </div>
      {shelves.map((s, i) => (
        <section key={s.t} className="se" id={`s${i}`}>
          <h2>{s.t} <small>{s.n.toLocaleString()}作</small><Link href={s.href}>ぜんぶ見る</Link></h2>
          <div className="rl">
            {s.w.map((w) => (
              <div key={w.s} className="wb">
                <Card w={w} text sub={[w.a, w.v === 1 ? "1冊" : `${w.g ? "既刊" : "全"}${w.v}巻`].filter(Boolean).join("・")} />
                <B2 w={w} />
              </div>
            ))}
          </div>
        </section>
      ))}
      <section className="se">
        <h2>人気の順 <small>{items.length > GRID ? `${items.length.toLocaleString()}作のうち${GRID}作` : `${items.length.toLocaleString()}作`}</small></h2>
        <Grid works={items.slice(0, GRID).map((m) => liteOf(m, { by: true, text: false }))} />
        {items.length > GRID && (
          <div className="ch w">
            <Link href={`/browse?${query}`}>検索で全部見る</Link>
            <Link href={`/list?${query}`}>一覧表で全部見る</Link>
          </div>
        )}
      </section>
      {from && <CompassLink slug={from.slug} title={`${h1.replace(/^「(.+)」の漫画$/, "$1")}から、次の一冊へ`} note={`『${from.title}』から、似た漫画を羅針盤でたどれます`} />}
      {mags.length > 0 && (
        <section className="se">
          <h2>{name.endsWith("漫画") ? name : `${name}漫画`}の主な連載誌</h2>
          <div className="ch w">{mags.map(({ def, count }) => <Link key={def.key} href={hubHref("magazine", def.key)}>{def.name}<small>{count.toLocaleString()}</small></Link>)}</div>
        </section>
      )}
      {others.length > 0 && (
        <section className="se">
          <h2>ほかのジャンル</h2>
          <div className="ch w">{others.map((g) => <Link key={g.key} href={`/genre/${g.key}${sub ? `/${sub}` : ""}`}>{g.name}</Link>)}</div>
        </section>
      )}
      {crumbs}
      <p className="prn">{PR_NOTE}</p>
    </div>
  );
}
