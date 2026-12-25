import Link from "next/link";
import { notFound } from "next/navigation";
import AuthorStage, { type Pick } from "@/components/nx/AuthorStage";
import { Amb, Buy3, Cv, Row } from "@/components/nx/parts";
import CompassLink from "@/components/CompassLink";
import { allAuthorKeys, allWorks, authorLinks, getAuthor, type AuthorLink, type AuthorWork } from "@/lib/authors";
import { liteOf, meta, PR_NOTE } from "@/lib/lite";
import { loadMangaListIndex } from "@/lib/loadData";
import { nearWorks } from "@/lib/nearWorks";
import { timeline } from "@/lib/timeline";

/** 著者静的ページ(2026-08-10 preview試作 → 2026-12-25 見直し案 11A で作り直し)。
 *  「著者名 作品一覧」検索の受け皿+内部リンクハブ(/browse?author= クエリの静的置換)。
 *  2作以上 = 作品を年の軸に並べた年表(components/nx/AuthorStage.tsx)/ 1作だけ = その1作を主役にして、近い漫画へつなぐ。
 *  ★題・説明・canonical・JSON-LD は旧と同じ。 全作品へのリンクは、はじめから HTML に入れておく。 */

const SITE = "https://mangal-db.com";

/** 会社・団体名義の判定(アンソロジー編纂元=一迅社等)。JSON-LDをPersonでなくOrganizationにする。
 *  ペンネーム(矢立肇等)は判定外=Personのまま。 */
const ORG_RE = /(社|書店|書房|出版|文庫|編集部|プロダクション|製作委員会|プロジェクト|スタジオ|委員会|協会|新聞|放送|通信)$|^(株式会社|有限会社)/;

export const dynamicParams = false;

export async function generateStaticParams() {
  // ★差分反映の部分ビルド(MANGAL_ONLY_MANGA_FILE)は漫画頁しか同期しない=著者2万頁は作らない(ビルド時間)。
  if (process.env.MANGAL_ONLY_MANGA_FILE) return [{ key: "_empty" }];
  const keys = allAuthorKeys().map((key) => ({ key }));
  // ★空ガード(2026-08-15): output: export は params 0件のルートを「generateStaticParams が無い」
  //   と見なしてビルドを落とす。著者keyは authors[].romaji がある頁からしか作れないので、
  //   preview サブセットが日次ドラフトだけ(=romaji未付与)になると 0件になり preview ビルドが死ぬ
  //   (2026-08-14 実害: preview を今回分102頁に入れ替えた途端に Deploy Preview が failure)。
  //   manga/[slug] と同じく placeholder を返す(頁側は getAuthor→notFound で404にフォールバック)。
  return keys.length > 0 ? keys : [{ key: "_empty" }];
}

export async function generateMetadata({ params }: { params: Promise<{ key: string }> }) {
  const { key } = await params;
  const a = getAuthor(key);
  if (!a) return {};
  const n = allWorks(a).length;
  const rep = [...a.works, ...a.originals].slice(0, 3).map((w) => w.t).join("、");
  const title = `${a.name}の漫画作品一覧(${n}作品)`;
  return {
    title,
    description: `${a.name}${a.kana ? `(${a.kana})` : ""}の漫画作品${n}作を発表年順に掲載。${rep}など。各作品の全巻一覧・発売日・ISBN情報つき。`,
    alternates: { canonical: `${SITE}/author/${key}` },
  };
}

/** 「どれから読むか」の札 */
function picksOf(ws: AuthorWork[]): { picks: Pick[]; start: number } {
  const v = (i: number) => ws[i].v ?? 0;
  const all = ws.map((_, i) => i);
  const dated = all.filter((i) => ws[i].y);
  const long = all.reduce((a, b) => (v(b) > v(a) ? b : a));
  const anime = all.filter((i) => ws[i].n);
  const one = all.filter((i) => ws[i].v === 1 && ws[i].p);
  const last = dated.length ? dated.reduce((a, b) => (ws[b].y! >= ws[a].y! ? b : a)) : -1;
  const picks: Pick[] = [];
  if (dated.length) picks.push({ k: "first", label: "最初の作品", big: `${ws[dated[0]].y}年`, w: [dated[0]] });
  if (v(long) > 1) picks.push({ k: "long", label: "最長の作品", big: `${v(long)}巻`, w: [long] });
  if (last >= 0 && ws[last].y !== ws[dated[0]].y) picks.push({ k: "new", label: "最新の作品", big: `${ws[last].y}年`, w: [last] });
  if (anime.length) picks.push({ k: "anime", label: "アニメ化", big: `${anime.length}作`, w: anime });
  if (one.length) picks.push({ k: "one", label: "1冊だけ", big: `${one.length}作`, w: one });
  return { picks, start: v(long) > 1 ? long : Math.max(0, last) };
}

/** 作者の札(代表の1作の表紙つき) */
function People({ list }: { list: AuthorLink[] }) {
  return (
    <div className="rl">
      {list.map((p) => (
        <Link key={p.key} href={`/author/${p.key}`} className="rc">
          <Cv c={p.w?.c} t={p.w?.t ?? p.name} s={p.w?.s} />
          <b>{p.name}</b>
          <small>{p.n}作{p.w ? `・${p.w.t.slice(0, 14)}` : ""}</small>
        </Link>
      ))}
    </div>
  );
}

export default async function AuthorPage({ params }: { params: Promise<{ key: string }> }) {
  const { key } = await params;
  const a = getAuthor(key);
  if (!a) notFound();
  const isOrg = ORG_RE.test(a.name);
  const jsonLd = {
    "@context": "https://schema.org",
    "@type": isOrg ? "Organization" : "Person",
    name: a.name,
    url: `${SITE}/author/${key}`,
    ...(isOrg ? {} : { jobTitle: "漫画家" }),
  };
  const breadcrumbLd = {
    "@context": "https://schema.org",
    "@type": "BreadcrumbList",
    itemListElement: [
      { "@type": "ListItem", position: 1, name: "ホーム", item: `${SITE}/` },
      { "@type": "ListItem", position: 2, name: "著者一覧", item: `${SITE}/authors` },
      { "@type": "ListItem", position: 3, name: a.name, item: `${SITE}/author/${key}` },
    ],
  };
  const ws = allWorks(a);
  const n = ws.length;
  const { co, near } = authorLinks(a);
  const one = ws.length === 1 ? ws[0] : null;
  const row = one ? loadMangaListIndex().find((m) => m.slug === one.s) : undefined;
  const close = row ? nearWorks(row, 5) : [];
  const { picks, start } = picksOf(ws);
  const mags = [...ws.reduce((m, w) => (w.m ? m.set(w.m, (m.get(w.m) ?? 0) + 1) : m), new Map<string, number>())].sort((x, y) => y[1] - x[1]).slice(0, 6).map(([m]) => m);
  const must = picks.filter((p) => p.k === "first" || p.k === "long" || p.k === "new").map((p) => p.w[0]);
  const kana = a.kana ?? "";
  const originalOnly = a.works.length === 0;
  return (
    <div className={one ? "nx au1" : "nx au"}>
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }} />
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(breadcrumbLd) }} />
      {one ? (
        <div className="top">
          <Amb c={one.c} />
          <header className="ph">
            <h1 className={a.name.length > 11 ? "m" : undefined}>{a.name}</h1>
            <p className="yo">{kana}{originalOnly && <i>原作を担当</i>}</p>
          </header>
          <div className={one.t.length > 26 ? "on1 lg1" : "on1"}>
            <Cv c={one.c} t={one.t} s={one.s} big />
            <div>
              <h2 className={one.t.length > 14 ? "m" : undefined}><Link href={`/manga/${one.s}`}>{one.t}</Link></h2>
              <p className="yo">{meta(one)}</p>
              <Buy3 w={one} author={a.name} />
            </div>
            {one.p && <p>{one.p}</p>}
          </div>
        </div>
      ) : (
        <AuthorStage
          name={a.name}
          sub={[kana, originalOnly ? `原作を担当した漫画 ${n}作` : `漫画 ${n}作`].filter(Boolean).join("　")}
          works={ws}
          tl={timeline(ws, must, new Date().getFullYear())}
          mags={mags}
          picks={picks}
          start={start}
          note={!originalOnly && a.originals.length ? `うち原作 ${a.originals.length}作` : undefined}
        />
      )}
      {one && close.length > 0 && (
        <section className="se">
          <h2>「{one.t}」に近い漫画</h2>
          <p className="note">同じジャンルと要素が、多く重なる順です。</p>
          <div className="ls">
            {close.map(({ m, why }) => {
              const w = liteOf(m, { by: true });
              return <Row key={w.s} w={w} sub={[w.a, meta(w, false)].filter(Boolean).join("・")} why={`${why.join("・")} が同じ`} />;
            })}
          </div>
        </section>
      )}
      {one ? (
        <CompassLink slug={one.s} title={`「${one.t}」から、次の一冊へ`} note="共通点を針が指します。押すと広がります" />
      ) : (
        ws[start] && <CompassLink slug={ws[start].s} title={`${a.name}の漫画から、次の一冊へ`} note="同じ要素・同じ頃・同じ雑誌を、たどっていけます" />
      )}
      {co.length > 0 && (
        <section className="se">
          <h2>いっしょに作った人</h2>
          <div className="tx" style={{ "--t": "#f2c14e" } as React.CSSProperties}>
            {co.map((p) => <Link key={p.key} href={`/author/${p.key}`}>{p.name}{p.n > 1 ? ` ${p.n}作` : ""}</Link>)}
          </div>
        </section>
      )}
      {near.length > 0 && (
        <section className="se">
          <h2>{one?.m ? `${one.m}の作者` : "同じ頃、同じ雑誌にいた作者"}</h2>
          <People list={near} />
        </section>
      )}
      <p className="prn">{PR_NOTE}</p>
      <nav className="bc" aria-label="パンくず">
        <Link href="/">ホーム</Link> › <Link href="/authors">著者一覧</Link> › {a.name}
      </nav>
    </div>
  );
}
