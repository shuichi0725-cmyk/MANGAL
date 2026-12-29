import type { Metadata } from "next";
import Home from "@/components/home/Home";
import { loadMangaListIndex } from "@/lib/loadData";

// ★canonicalはページ自身のURLを各routeで宣言(2026-07-19: layout継承の全頁"/"化でGoogleが/browse等を代替ページ扱い=deindexした事故の恒久修正)
// ★「漫画 探す/検索」系クエリ対応(2026-08-17 ユーザ要望): title/descに検索意図語を明示。
//   absolute指定=layoutの"%s | MANGAL"テンプレートを回避(ブランド名二重を防ぐ)
// ★題は変えない(2026-12-26): Bing のクリックの約8割がこの頁に着く(「日本漫画」で平均2位)= 一番効いている所を動かさない。
//   説明文は、書き出しと「○作品以上の日本の漫画」を残して、今できる事(話の中身から・新刊・アニメの原作)に直した。
//   作品の数は、焼く時に数えて千の位で切る(旧 = 手書きの「68,000作品以上」が古いまま残っていた)
// ★2026-12-30(ユーザ裁定 案A): 一番多い検索語「日本漫画」を先頭へ・題名を忘れた時の探し方と試し読みを足した。題は動かさない
export function generateMetadata(): Metadata {
  const n = (Math.floor(loadMangaListIndex().length / 1000) * 1000).toLocaleString();
  return {
    title: { absolute: "MANGAL — 日本の漫画データベース | 漫画を探す・全巻一覧" },
    description:
      `日本の漫画${n}作品以上を、題名・作者・ジャンル・話の中身から探せる漫画データベースMANGAL。` +
      "題名を忘れた漫画も、覚えている場面の言葉で探せます。全巻の一覧と発売日、これから出る新刊、アニメの原作漫画、試し読みへのリンクも。",
    alternates: { canonical: "/" },
  };
}

// ★WebSite構造化データ(2026-08-17): Googleの「サイト名」表示(検索結果でドメインでなくMANGALと出す)用。
//   Googleの要件=ホームページにのみ設置。作品頁のComicSeries/BreadcrumbListは実装済(2026-08-06)。
//   SearchAction(サイトリンク検索ボックス)は2024年にGoogleが廃止済みのため付けない。
const WEBSITE_LD = {
  "@context": "https://schema.org",
  "@type": "WebSite",
  name: "MANGAL",
  alternateName: "MANGAL 日本の漫画データベース",
  url: "https://mangal-db.com/",
};

/** ホーム(components/home/Home.tsx)。 旧フィルター付きグリッドは /browse へ。 */
export default function HomePage() {
  return (
    <>
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: JSON.stringify(WEBSITE_LD) }}
      />
      <Home />
    </>
  );
}
