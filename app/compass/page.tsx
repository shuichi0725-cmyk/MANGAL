import type { Metadata } from "next";
import { preload } from "react-dom";
import { loadMasters } from "@/lib/loadData";
import MagicCompass from "./MagicCompass";
import "./door.css";
import "./compass.css";

// ★羅針盤(/compass)。 2026-10-03 ユーザ裁定で本番へ(旧 = テスト環境専用の実験頁 /lab/magic-shelf)。
//   ★本番:   索引 = 本番の公開索引(/manga-*.json)をそのまま読む。
//   ★テスト: 索引 = preview CI が置く本番の全件(/prod-idx/)。 テスト環境の索引は抜粋で、つながりがほぼ出ないため。
// 非索引(robots noindex・sitemap にも載らない): 描画は端末側で、配信HTMLに本文が無い(番人 _check-ssr-content.py は compass を除外)。
export const metadata: Metadata = {
  // 題と説明 = 検索には出ない頁なので、共有した時(LINE・X)とタブの字。 名前だけでは何の頁か分からないので、できる事を足した(2026-12-26)
  title: "羅針盤 — 好きな漫画から、似た漫画を探す",
  description: "好きな1冊から、作者・雑誌・年・ジャンル・要素のつながりをたどって、似た漫画へ進めます。",
  robots: { index: false, follow: false },
};

/** 羅針盤。 データは useMangaIndex()(全件索引)を端末で逆引きするだけ。 依頼書 docs/cloud-briefs/magic-shelf-compass.md */
export default function CompassPage() {
  // ★全件索引は大きいので HTML の段階で取り始める。 URL・取得モードは lib/useMangaIndex.ts の
  //   fetch と一致させる(fetch 既定 = mode cors / credentials same-origin ⇔ crossOrigin "anonymous")。
  //   ★基点(テスト=/prod-idx・本番="")は MagicCompass の setIndexBase と必ず揃える。
  if (process.env.NEXT_PUBLIC_PREVIEW_FEATURES === "1") {
    preload("/prod-idx/manga-list-head.json", { as: "fetch", crossOrigin: "anonymous" });
    preload("/prod-idx/manga-list-cols.v1.json", { as: "fetch", crossOrigin: "anonymous", fetchPriority: "low" });
    preload("/prod-idx/manga-catch.v1.json", { as: "fetch", crossOrigin: "anonymous", fetchPriority: "low" });
  } else {
    preload("/manga-list-head.json", { as: "fetch", crossOrigin: "anonymous" });
    preload("/manga-list-cols.v1.json", { as: "fetch", crossOrigin: "anonymous", fetchPriority: "low" });
    preload("/manga-catch.v1.json", { as: "fetch", crossOrigin: "anonymous", fetchPriority: "low" });
  }
  // ★隠し要素(近さにだけ使う・番号だけの小さいファイル)。 本番・テスト環境とも同じ場所(useHidden.ts の HIDDEN_URL と揃える)
  preload("/data/compass-hidden.v1.json", { as: "fetch", crossOrigin: "anonymous" });
  // 鍵 → 名前(雑誌・ジャンル・分野)
  const masters = loadMasters();
  const magazines = Object.fromEntries(masters.magazines.map((m) => [m.key, m.name]));
  const genres = Object.fromEntries(masters.genres.map((g) => [g.key, g.name]));
  const demographics = Object.fromEntries(masters.demographics.map((d) => [d.key, d.name]));
  return <MagicCompass magazines={magazines} genres={genres} demographics={demographics} />;
}
