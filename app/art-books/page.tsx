import Link from "next/link";
import { Crumb } from "@/components/nx/CornerParts";
import { Cv } from "@/components/nx/parts";
import { slim, withLeads } from "@/lib/corner";
import { loadArtBooks } from "@/lib/loadData";
import type { ArtBook } from "@/lib/schema";

/** 画集の一覧(2026-12-25 見直し案 17A で作り直し) = 7冊に1冊を大きく見せる壁。 絵を押すと画集の頁へ。
 *  絞り込み(作画家・出版年)は検索の画集モード(/browse?artBooks=true)。 */
export function generateMetadata() {
  const n = loadArtBooks().length;
  return {
    title: `漫画家の画集・イラスト集 一覧（${n}冊）`, // 旧 = 「画集」だけ(2026-12-26)
    description:
      `漫画家の画集・原画集・イラスト集を${n}冊、表紙つきで並べた一覧。『ベルサイユのばら』『黒執事』『蟲師』『百鬼夜行抄』など。` +
      "作者・出版社・出版年と購入リンクは、画集ごとのページに載せています。",
    alternates: { canonical: "/art-books" },
  };
}

/** 大きく見せてよい画集 = 表紙を1冊ずつ目で見て選んだ物だけ(肌の多い絵・小さくて粗い絵は大きくしない) */
const LEADS = new Set([
  "artbook-37321", // DUEL ART(遊☆戯☆王)
  "artbook-38798", // 彩(大和和紀)
  "artbook-75108", // カードキャプターさくら
  "artbook-53479", // 百鬼夜行抄
  "artbook-35396", // 黒執事
  "artbook-105584", // TIGER&BUNNY(榊原瑞紀)
  "artbook-23968", // シドニアの騎士
  "artbook-131676", // 高橋ツトム画集 K
  "artbook-79855", // ツバサ
  "artbook-131029", // DRAGON BALL超画集
  "artbook-37736", // ぬらりひょんの孫
  "artbook-37784", // ベルサイユのばら
  "artbook-38730", // 蟲師
  "artbook-44259", // 山岸凉子画集 光
]);

const coverOf = (a: ArtBook) => a.volumes.find((v) => v.cover_url)?.cover_url;
const line = (a: ArtBook) => [a.artist, a.year && `${a.year}年`].filter(Boolean).join("・");

export default function ArtBooksIndexPage() {
  // 50音順(= 名前昇順。 サイト共通の名前ソート軸)
  const all = [...loadArtBooks()].sort((a, b) => a.title_kana.localeCompare(b.title_kana, "ja"));
  const seen = all.filter(coverOf);
  const rest = all.filter((a) => !coverOf(a));
  return (
    <div className="nx">
      <header className="ph">
        <h1>漫画家の画集</h1>
        <p className="le">{all.length ? `${all.length}冊あります。絵を押すと、画集のページへ進みます。` : "画集データを準備中です。"}</p>
        <p className="tx"><Link href="/browse?artBooks=true">作画家・出版年で絞り込む</Link></p>
      </header>
      <section className="se t">
        <div className="c-wall">
          {withLeads(seen, 7, (a) => LEADS.has(a.slug)).map(([a, big]) => (
            <Link key={a.slug} href={`/art-books/${a.slug}`} className={big ? "c-lg" : undefined}>
              <Cv c={slim(coverOf(a))} t={a.title} s={a.slug} big={big} />
              <span><b>{a.title}</b><small>{line(a)}</small></span>
            </Link>
          ))}
        </div>
      </section>
      {rest.length > 0 && (
        <section className="se">
          <h2>表紙の画像がまだ無い画集<small>{rest.length}冊</small></h2>
          <div className="c-txs">
            {rest.map((a) => <Link key={a.slug} href={`/art-books/${a.slug}`}>{a.title}<small>{line(a)}</small></Link>)}
          </div>
        </section>
      )}
      <Crumb>画集</Crumb>
    </div>
  );
}
