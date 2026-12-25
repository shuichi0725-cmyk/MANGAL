import Link from "next/link";
import { Suspense } from "react";
import ListClient from "@/components/ListClient";
import ListTable from "@/components/nx/ListTable";
import Others from "@/components/nx/Others";
import { byPopularity, hubDefs, hubHref, magazineName } from "@/lib/hubs";
import { listRow } from "@/lib/listRow";
import { loadListBundle, loadMasters, loadArtBooks, loadIndexSummary } from "@/lib/loadData";
import type { ListBundle } from "@/lib/schema";
import { preloadListIndex } from "@/lib/preloadIndex";

const SITE = "https://mangal-db.com";

/** ★SEO(2026-09-04): /list は既定title「MANGAL — 日本の漫画データベース」+ 静的HTMLに作品リンク0本
 *  (可視401字)のまま sitemap とフッターに載っていた。 頁別 title/description を焼き、JS前でも
 *  意味のある本文(件数・使い方・索引への導線)を出す。 ★サフィックスは layout template が付ける。 */
export function generateMetadata() {
  const n = loadIndexSummary().total.toLocaleString();
  const title = `漫画 全作品一覧表（${n}作品）`;
  const description =
    `MANGAL掲載の漫画${n}作品を一覧表で。題名・著者・出版年・巻数・完結/連載中で並べ替え、検索・絞り込みができます。` +
    "題名索引・著者・雑誌・出版社・年別・ジャンル別の索引からも探せます。";
  return { title, description, alternates: { canonical: `${SITE}/list` } };
}

/** 一覧表(案6の正式な行き先): 全作品のスプレッドシート型ビュー。
 *  列タップでソート・検索・状態絞り込み。
 *
 *  ★読み込み設計(2026-06-13 ユーザ裁定「初期100件くらいが丁度よい」):
 *    本番(69k)では全行埋込み禁止(~7MBになる)。トップ3層化と同じパターンで、
 *    ①初期=かな順100件のみ埋込(~30KB) ②「さらに表示」=静的チャンクJSON(500件
 *    単位)を逐次fetch ③ソート切替=ソート別に事前生成したチャンク列へ切替
 *    ④検索=共用の軽量検索索引(gzip+IndexedDBキャッシュ)。 全て静的ファイルで成立。
 *    プレビュー(100件)は全量=初期量なので現実装のままでよい。 チャンク生成は
 *    本番ビルド(R2移行)時に実装。 */
/** 索引が届く前から見える行の数 */
const FIRST = 40;

export default function ListPage() {
  preloadListIndex(); // ★一覧索引の通信を HTML の段階で始める(2026-09-23)
  const masters = loadMasters();
  const data: ListBundle = { manga: [], artBooks: loadArtBooks(), ...masters };
  const total = loadIndexSummary().total;
  const first = [...loadListBundle().manga].sort(byPopularity).slice(0, FIRST).map((m) => listRow(m, magazineName(m.magazine)));
  return (
    <div className="nx">
      <header className="ph">
        <h1>一覧表 <small>{total.toLocaleString()}作</small></h1>
        <p className="le">見出しを押すと、並び替わります。題名・よみ・著者と、ジャンルなどの条件で絞れます。</p>
      </header>
      <section className="se t lt">
        {/* ★ListClient は useSearchParams を使うため Suspense 境界が要る(静的書き出しではここまでCSR)。
            fallback は null にしない(2026-08-01 /browse の教訓: 本文が丸ごと消える)= 初めの40作の表を出しておく */}
        <Suspense
          fallback={
            <>
              <div className="tq" aria-hidden="true"><span /></div>
              <div className="rs"><p><b>{total.toLocaleString()}</b>作</p></div>
              <ListTable rows={first} sort="popularity" />
            </>
          }
        >
          <ListClient data={data} first={first} total={total} />
        </Suspense>
      </section>
      {/* ★索引から探す(常設・サーバ描画) = 静的な内部リンク網 */}
      <section className="se">
        <h2>ジャンルから</h2>
        <div className="ch w">{masters.genres.map((g) => <Link key={g.key} href={`/genre/${g.key}`}>{g.name}</Link>)}</div>
      </section>
      <section className="se">
        <h2>作品の多い雑誌から</h2>
        <div className="ch w">{hubDefs("magazine").slice(0, 8).map((d) => <Link key={d.key} href={hubHref("magazine", d.key)}>{d.name}<small>{d.count.toLocaleString()}</small></Link>)}</div>
      </section>
      <section className="se">
        <h2>新しい本・アニメ化から</h2>
        <div className="ch w"><Link href="/shinkan">今月の新刊</Link><Link href="/anime">アニメ化作品</Link></div>
      </section>
      <Others at="list" />
    </div>
  );
}
