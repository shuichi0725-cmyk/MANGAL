import type { Metadata } from "next";
import { loadRailMasters } from "@/lib/loadData";
import { preloadListIndex } from "@/lib/preloadIndex";
import MyShelf from "./MyShelf";
import ShelfIntro from "./ShelfIntro";
// ★見た目の追加は専用CSSへ(Tailwind の新しいクラスは頁にならないファイルからも拾われ、本番の共通CSSを変える)
import "./my-shelf.css";

// ★2026-10-31 本番にも出す(旧 = page.preview.tsx でプレビュー用データのビルドの時だけ頁にしていた)。
//   依頼書 = docs/cloud-briefs/my-shelf.md。非索引(中身は端末ごと=検索結果に出す本文が無い)・sitemap にも入れない。
export const metadata: Metadata = {
  // 検索には出ない頁 = 棚のURLを人に送った時と、タブの字(2026-12-26)
  title: "漫画の本棚 — もってる・おすすめ！・ほしい",
  description: "もっている漫画・人にすすめたい漫画・ほしい漫画を、3段の棚に並べて見せられます。",
  robots: { index: false, follow: false },
};

/** マイ本棚(/shelf): 中身は端末(ブラウザ)保存+棚のURL。書影・題名・巻数・状態は一覧索引(useMangaIndex)から引く。 */
export default function ShelfPage() {
  preloadListIndex(); // 索引そのものが本文の面 = /list・/browse と同じく HTML の段階で通信を始める
  const genres = loadRailMasters().genres.map((g) => ({ key: g.key, name: g.name }));
  return (
    // ★見た目 C3「黒い棚+真鍮」= docs/cloud-briefs/my-shelf-look-c3.md。サイトの明暗テーマに関係なく常にこの配色
    //   (色は my-shelf.css の .shelf-c3 が、この頁の中だけサイトの色トークンを差し替える)
    <div className="shelf-c3 mx-auto max-w-4xl px-3 pb-12 pt-5">
      <ShelfIntro />
      <MyShelf genres={genres} />
    </div>
  );
}
