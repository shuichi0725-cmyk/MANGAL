import Link from "next/link";
import CompassLink from "@/components/CompassLink";
import { Decades, Lines, Line } from "@/components/nx/HubRows";
import ShelfStage from "@/components/nx/ShelfStage";
import YearStage from "@/components/nx/YearStage";
import {
  demographicName,
  HUB_LABEL,
  HUB_PAGE_SIZE,
  hubDefs,
  hubHeading,
  hubHref,
  hubHrefIfExists,
  hubItems,
  hubRows,
  publisherName,
  type HubDef,
} from "@/lib/hubs";
import { liteOf, type Lite } from "@/lib/lite";
import { shelfOf } from "@/lib/shelf";
import { yearBars, yearData } from "@/lib/yearPage";

const SITE = "https://mangal-db.com";
/** 同じ出版社の雑誌を並べる数(それより多ければ出版社の頁へ) */
const MAGS = 14;

/**
 * 雑誌・出版社・年の頁(2026-09-04 新設 → 2026-12-25 見直し案 13A で作り直し)。
 * 1頁目 = 年を動かす棚(components/nx/ShelfStage.tsx・YearStage.tsx)+全作品の一覧 / 2頁目から = 一覧の続きだけ。
 * ★題・説明・canonical・パンくずの JSON-LD・頁割り(300作ずつ)は変えない = lib/hubs.ts が正本。 全作品への文字リンクは必ず HTML に入れる。
 */
export default function HubListPage({ def, page }: { def: HubDef; page: number }) {
  const now = new Date().getFullYear();
  const kind = def.kind;
  const lite = (m: Parameters<typeof liteOf>[0]) => liteOf(m, { by: true, text: false });
  const breadcrumbLd = {
    "@context": "https://schema.org",
    "@type": "BreadcrumbList",
    itemListElement: [
      { "@type": "ListItem", position: 1, name: "ホーム", item: `${SITE}/` },
      { "@type": "ListItem", position: 2, name: HUB_LABEL[kind], item: `${SITE}/${kind}` },
      { "@type": "ListItem", position: 3, name: def.name, item: `${SITE}${hubHref(kind, def.key)}` },
    ],
  };
  const pub = kind === "magazine" ? publisherName(def.publisher) : null;
  const pubHref = kind === "magazine" ? hubHrefIfExists("publisher", def.publisher) : null;

  // 頁送り = 全部の頁の番号(深い頁へ1回で届く)
  const pager = def.pages > 1 && (
    <nav className="ch w pg" aria-label="一覧のページ">
      <span>{HUB_PAGE_SIZE}作ずつ</span>
      {Array.from({ length: def.pages }, (_, i) => i + 1).map((p) => (
        <Link key={p} href={hubHref(kind, def.key, p)} aria-current={p === page ? "page" : undefined}>{p}</Link>
      ))}
    </nav>
  );
  const crumbs = (
    <nav className="bc" aria-label="パンくず">
      <Link href="/">ホーム</Link> › <Link href={`/${kind}`}>{HUB_LABEL[kind]}</Link> › {page > 1 ? <Link href={hubHref(kind, def.key)}>{def.name}</Link> : def.name}
    </nav>
  );
  const ld = <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(breadcrumbLd) }} />;

  if (page > 1) {
    const rows = hubRows(kind, def.key, page);
    const from = (page - 1) * HUB_PAGE_SIZE + 1;
    return (
      <div className="nx">
        {ld}
        <header className="ph">
          <h1 className="m">{hubHeading(def)}</h1>
          <p className="yo">全{def.count.toLocaleString()}作のうち {from.toLocaleString()}〜{(from + rows.length - 1).toLocaleString()}作目・{kind === "magazine" ? "始まった年の順" : "人気の順"}</p>
        </header>
        <section className="se t">
          {pager}
          <div className="ls tls2">{rows.map((m) => <Line key={m.slug} w={lite(m)} />)}</div>
          {pager}
        </section>
        {crumbs}
      </div>
    );
  }

  if (kind === "year")
    return (
      <div className="nx">
        {ld}
        <YearStage y={Number(def.key)} now={now} bars={yearBars()} data={yearData(def.key, now)} count={def.count} />
        <All def={def} works={hubRows(kind, def.key, 1).map(lite)} pager={pager} />
        <From items={hubItems(kind, def.key)} title={`${def.key}年の漫画から、次の一冊へ`} />
        {crumbs}
      </div>
    );

  const items = hubItems(kind, def.key);
  const whole = kind === "magazine";
  const shelf = shelfOf(items, now, whole);
  const long = items.reduce((a, b) => ((b.max_edition_volumes || 0) > (a.max_edition_volumes || 0) ? b : a));
  const mags = kind === "publisher" ? hubDefs("magazine").filter((d) => d.publisher === def.key) : hubDefs("magazine").filter((d) => d.publisher === def.publisher && d.key !== def.key);
  const demo = demographicName(def.demographic);
  const head = (
    <header className="ph">
      {whole ? <h1 className={def.name.length > 13 ? "m" : undefined}>{def.name} <small>連載作品一覧</small></h1> : <h1 className={def.name.length > 13 ? "m" : undefined}>{hubHeading(def)}</h1>}
      {(pub || demo) && (
        <p className="yo">
          {pubHref ? <Link href={pubHref}>{pub}</Link> : pub}
          {demo && `${pub ? "・" : ""}${demo}向け`}
        </p>
      )}
      <div className="sp">
        <span><b>{def.count.toLocaleString()}作</b><small>漫画</small></span>
        {shelf && <span><b>{shelf.works[0].y}年</b><small>最初の単行本</small></span>}
        {whole ? <span><b>{long.max_edition_volumes || 1}巻</b><small>いちばん長い漫画</small></span> : <span><b>{def.completed.toLocaleString()}作</b><small>完結</small></span>}
        {!whole && mags.length > 0 && <span><b>{mags.length}誌</b><small>雑誌</small></span>}
      </div>
    </header>
  );
  // 棚にするほど作品が無い所は、一覧だけ
  const stage = shelf && shelf.bars.length > 3 && def.count > 7;
  const fold = whole && !!stage && def.count > 24;
  return (
    <div className="nx">
      {ld}
      {stage ? (
        <ShelfStage shelf={shelf} now={now} whole={whole} find={whole ? undefined : `/browse?publisher=${encodeURIComponent(def.key)}&launch=`}>{head}</ShelfStage>
      ) : (
        head
      )}
      {!whole && mags.length > 0 && <Mags title={`${def.name}の雑誌`} mags={mags} />}
      {fold ? (
        <section className="se">
          <h2>全部の漫画 <small>{def.count.toLocaleString()}作・始まった年の順</small></h2>
          <Decades works={shelf!.works} rest={items.slice(shelf!.works.length).map(lite)} upto={HUB_PAGE_SIZE} />
          {pager}
        </section>
      ) : (
        <All def={def} works={hubRows(kind, def.key, 1).map(lite)} pager={pager} />
      )}
      <From items={items} title={`${def.name}の漫画から、次の一冊へ`} />
      {whole && mags.length > 0 && (
        <Mags title={pub ? `${pub}のほかの雑誌` : "ほかの雑誌"} mags={pubHref ? mags.slice(0, MAGS) : mags} more={pubHref && mags.length > MAGS ? { href: pubHref, n: mags.length } : null} />
      )}
      {crumbs}
    </div>
  );
}

/** 全部の漫画 = はじめの24作だけ見せて、300作まではこの頁で開ける。 その先は次の頁 */
function All({ def, works, pager }: { def: HubDef; works: Lite[]; pager: React.ReactNode }) {
  return (
    <section className="se">
      <h2>全部の漫画 <small>{def.count.toLocaleString()}作・{def.kind === "magazine" ? "始まった年の順" : "人気の順"}</small></h2>
      <Lines works={works} label={def.count > works.length ? `${works.length}作までここで見る` : undefined} />
      {pager}
    </section>
  );
}

function Mags({ title, mags, more }: { title: string; mags: HubDef[]; more?: { href: string; n: number } | null }) {
  return (
    <section className="se">
      <h2>{title}{more && <Link href={more.href}>ぜんぶ見る({more.n}誌)</Link>}</h2>
      <div className="ch w">
        {mags.map((d) => <Link key={d.key} href={hubHref("magazine", d.key)}>{d.name}<small>{d.count.toLocaleString()}作</small></Link>)}
      </div>
    </section>
  );
}

/** 羅針盤の入口 = いちばん長く続いた作品から始める */
function From({ items, title }: { items: Parameters<typeof liteOf>[0][]; title: string }) {
  const m = items.filter((x) => x.cover && x.genres.length).reduce<Parameters<typeof liteOf>[0] | null>((a, b) => (a && (a.max_edition_volumes || 0) >= (b.max_edition_volumes || 0) ? a : b), null);
  return m && <CompassLink slug={m.slug} title={title} note={`『${m.title}』から、似た漫画を羅針盤でたどれます`} />;
}
