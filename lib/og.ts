import type { Metadata } from "next";

/** 共有した時(LINE・X)の絵の既定 = 横長の1枚。
 *  ★Next は、頁に openGraph を書くと layout の物を**丸ごと**置き換える(images も消える)。 新刊・ジャンル・雑誌・出版社・年の9つの頁が
 *    これで「絵なし」になっていた(2026-12-26)。 頁で openGraph を書く時は、先に `...OG` を入れる(lib/og.test.ts が見張る) */
export const OG = {
  type: "website",
  siteName: "MANGAL",
  images: [{ url: "https://mangal-db.com/og-default.png", width: 1200, height: 630, alt: "MANGAL — 日本の漫画データベース" }],
} satisfies Metadata["openGraph"];
