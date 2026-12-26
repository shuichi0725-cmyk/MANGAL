"use client";

import { useEffect, useState } from "react";
import { PutForm } from "@/components/ShelfParts";
import { amazonQuerySearchUrls } from "@/lib/amazon";
import type { OwnedNote, ShelfId, ShelfItem } from "@/lib/myShelf";
import type { MangaListItem } from "@/lib/schema";
import { type Soon, releasedOf } from "@/lib/shelfSoon";
import { type EditionFacts, loadEditionList } from "@/lib/volCovers";

/** 本棚の頁の中で使い回す小さな部品(2026-12-27 作り直し)。 */

/** 棚の1冊(作品×版)+ 索引から引いた事実 */
export type Card = {
  key: string;
  item: ShelfItem;
  m: MangaListItem | undefined;
  title: string;
  cover: string | null;
  author: string | undefined;
  lost: boolean;
  /** もってる の時だけ */
  note: OwnedNote | null;
  /** 出ている巻の数(分からない時は null) */
  total: number | null;
  soon: Soon[];
  /** 最後の取り込みで増えた本(「確認した」を押すまで) */
  isNew: boolean;
};

/** 画面の広さ: 0 = スマホ / 1 = 640px から / 2 = 1024px から(取り出した本の札が右に付く)。 本を並べるのは端末の中身を読んだ後なので、作った HTML とはずれない */
export function useWide(): 0 | 1 | 2 {
  const [w, setW] = useState<0 | 1 | 2>(0);
  useEffect(() => {
    const q = [640, 1024].map((n) => window.matchMedia(`(min-width: ${n}px)`));
    const f = () => setW(q[1].matches ? 2 : q[0].matches ? 1 : 0);
    f();
    q.forEach((x) => x.addEventListener("change", f));
    return () => q.forEach((x) => x.removeEventListener("change", f));
  }, []);
  return w;
}

const AMZ_TAG = process.env.NEXT_PUBLIC_AMAZON_ASSOCIATE_TAG ?? "";

/**
 * Kindle・Amazon(もってる = 続きの最初の巻 / ほかの棚 = 作品名)。
 * ★羅針盤・作品頁と同じ規則 = 名前で探す(「題名 N巻 著者」)。 ISBN の /dp/ は紙の頁が無い巻で犬の404になる
 *   (2026-10-15 ユーザ裁定「ブラウザで開くよりエラーを出さない方を優先」= lib/amazon の注記)。 価格は書かない。
 */
export function Buy({ title, author, n }: { title: string; author?: string | null; n?: number }) {
  const to = amazonQuerySearchUrls([title, n ? `${n}巻` : "", author ?? ""].filter(Boolean).join(" "), AMZ_TAG);
  const v = n ? ` ${n}巻` : "";
  return (
    <span className="ac">
      <a className="b k" href={to.kindle} target="_blank" rel="noopener nofollow sponsored" aria-label={`${title}${v} をKindleで探す`}>
        Kindle{v}
      </a>
      <a className="b p" href={to.paper} target="_blank" rel="noopener nofollow sponsored" aria-label={`${title}${v} をAmazon(紙)で探す`}>
        Amazon{v}
      </a>
    </span>
  );
}

/** これから棚に入れる本(題名で足す・空の棚の候補) */
export type NewBook = { slug: string; title: string; cover: string | null; author: string; /** 索引の巻数(発売前の巻も数えている) */ total: number; soon: Soon[] };
export type PutTo = (b: NewBook, shelf: ShelfId, owned: number, ed: { label: string; total: number } | null) => void;

/** 棚に入れる札。 版が2つ以上ある作品だけ、版も選べる(巻の書影データの1本を読む。 読めない時は版を付けずに入れる)。
 *  はじめに選んでおく版 = 巻のいちばん多い版(候補の行に出している巻数と同じ数になる) */
export function PutBook({ b, onPut }: { b: NewBook; onPut: PutTo }) {
  const [eds, setEds] = useState<EditionFacts[]>([]);
  useEffect(() => {
    let on = true;
    loadEditionList(b.slug).then((x) => on && setEds([...x].sort((p, q) => q.total - p.total)));
    return () => {
      on = false;
    };
  }, [b.slug]);
  return <PutForm eds={eds} total={b.total} soon={b.soon} onPut={(s, n, ed) => onPut(b, s, n, ed && { label: ed.label, total: releasedOf(ed.total, ed.soon ?? []) })} />;
}
