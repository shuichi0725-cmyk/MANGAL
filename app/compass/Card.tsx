"use client";

import { useState, type ReactNode } from "react";
import { amazonNameSearchUrls } from "@/lib/amazon";
import type { MangaListItem } from "@/lib/schema";
import { useMyShelf } from "@/lib/useMyShelf";
import { CompassShelveButton, CompassShelvePanel } from "./CompassShelve";
import { bookLine, softCatch } from "./words";

const AMZ_TAG = process.env.NEXT_PUBLIC_AMAZON_ASSOCIATE_TAG || "";
/** 楽天の書影を大きく取り直す(原本が大きい物は大きく出る) */
const bigger = (url: string) => (url.includes("thumbnail.image.rakuten.co.jp") ? `${url.replace(/\?_ex=\d+x\d+$/, "")}?_ex=600x600` : url);

/** ★作品頁へ。 テスト環境には作品頁が一部しか無いので、本番の頁へ(slug は同じ) */
export const detailHref = (slug: string): string =>
  `${typeof window !== "undefined" && window.location.hostname !== "mangal-db.com" ? "https://mangal-db.com" : ""}/manga/${encodeURIComponent(slug)}`;

/** 本の説明: 題名・作者・真ん中の本との共通点・紹介文。 loaded = 紹介文が届いている */
export function BookCard({ m, common, loaded, onSay }: { m: MangaListItem; common?: string[]; loaded: boolean; onSay: (msg: string) => void }) {
  const shelf = useMyShelf();
  const [shelve, setShelve] = useState(false);
  const [big, setBig] = useState(false);
  return (
    <>
      {/* 表紙は PC の欄だけ(スマホは舞台の本が大きい) */}
      {m.cover && (
        <button type="button" className="pc" onClick={() => setBig(true)} aria-label="書影を大きく見る">
          {/* eslint-disable-next-line @next/next/no-img-element -- 外部CDN直リンク */}
          <img src={m.cover} alt="" className="bg-white" draggable={false} />
        </button>
      )}
      <CompassShelveButton shelf={shelf} slug={m.slug} open={shelve} onToggle={() => setShelve(!shelve)} />
      <h2>{m.title}</h2>
      <p className="mt">{bookLine(m)}</p>
      {shelve && (
        <CompassShelvePanel
          shelf={shelf}
          item={m}
          onDone={(msg) => {
            setShelve(false);
            onSay(msg);
          }}
        />
      )}
      {!!common?.length && <p className="rl">共通: {common.join("・")}</p>}
      <p className="ct">{m.catch ? softCatch(m.catch) : loaded ? "(紹介文はまだありません)" : ""}</p>
      {big && m.cover && (
        <button type="button" className="cp-big" onClick={() => setBig(false)} aria-label="閉じる">
          {/* eslint-disable-next-line @next/next/no-img-element -- 外部CDN直リンク */}
          <img src={bigger(m.cover)} alt={m.title} className="bg-white" />
        </button>
      )}
    </>
  );
}

/** 詳細・Kindle・Amazon。 ★お店は名前で探す(索引は ISBN を持たない = 在庫なしの頁を出さない) */
export function Shop({ m, onLeave }: { m: MangaListItem; onLeave: () => void }) {
  const buy = amazonNameSearchUrls(m.title, m.authors?.[0]?.name, AMZ_TAG);
  const shop = (href: string, cls: string, name: string): ReactNode => (
    <a className={`buy3d ${cls}`} href={href} target="_blank" rel="noopener noreferrer sponsored" aria-label={`『${m.title}』を${name}で探す`}>
      {name}
    </a>
  );
  return (
    <span className="sp">
      <a className="bt" href={detailHref(m.slug)} onClick={onLeave}>
        詳細
      </a>
      <small>[PR]</small>
      {shop(buy.kindle, "is-k", "Kindle")}
      {shop(buy.paper, "is-a", "Amazon")}
    </span>
  );
}
