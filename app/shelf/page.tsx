import type { Metadata } from "next";
import { loadRailMasters } from "@/lib/loadData";
import { preloadListIndex } from "@/lib/preloadIndex";
import { shelfStarters } from "@/lib/shelfStarters";
import MyShelf from "./MyShelf";
// ★見た目の追加は専用CSSへ(Tailwind の新しいクラスは頁にならないファイルからも拾われ、本番の共通CSSを変える)
import "@/components/nx/nx.css";
import "./my-shelf.css";

// ★2026-10-31 本番にも出す(旧 = page.preview.tsx でプレビュー用データのビルドの時だけ頁にしていた)。
//   依頼書 = docs/cloud-briefs/my-shelf.md。非索引(中身は端末ごと=検索結果に出す本文が無い)・sitemap にも入れない。
export const metadata: Metadata = {
  // 検索には出ない頁 = 棚のURLを人に送った時(LINE などの札)と、タブの字。 受け取った人に向けて書く
  title: "漫画の本棚",
  description: "すすめられた漫画を、表紙とあらすじで見られます。自分の棚を作ると、何巻まで持っているかを覚えて、続きの巻と発売日を知らせます。登録はいりません。",
  robots: { index: false, follow: false },
};

/** マイ本棚(/shelf): 中身は端末(ブラウザ)保存+棚のURL。表紙・題名・巻数・状態は一覧索引(useMangaIndex)、これから出る巻は新刊の月ごとの表から引く。 */
export default function ShelfPage() {
  preloadListIndex(); // 索引そのものが本文の面 = /list・/browse と同じく HTML の段階で通信を始める
  const genres = loadRailMasters().genres.map((g) => ({ key: g.key, name: g.name }));
  return <MyShelf genres={genres} picks={shelfStarters()} />;
}
