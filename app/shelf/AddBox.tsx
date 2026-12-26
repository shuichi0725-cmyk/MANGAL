"use client";

import Link from "next/link";
import { useDeferredValue, useEffect, useMemo, useRef, useState } from "react";
import { Cv } from "@/components/nx/parts";
import { onAltLoaded, prewarmAlt, prewarmSearch, searchWithTiers } from "@/lib/clientSearch";
import { type ShelfItem, SHELVES } from "@/lib/myShelf";
import { normalizeForSearch } from "@/lib/romaji";
import type { MangaListItem } from "@/lib/schema";
import { type Soon, jstIso, releasedOf, soonOf } from "@/lib/shelfSoon";
import { useBigWindow } from "@/lib/useBigWindow";
import { useDismiss } from "@/lib/useDismiss";
import { PutBook, type PutTo } from "./parts";

const SHOW = 8;
const MINE = 4;
const nameOf = (s: ShelfItem) => SHELVES.find((x) => x.id === s.shelf)!.label;

/**
 * 題名で、足す・さがす(2026-12-27)。 旧 = 棚に足すには、漫画の頁を1作ずつ開いて「しまう」を押すしか無かった。
 * 打つと候補が出る。 棚に在る本 = 何巻まで持っているかがその場で分かり、押すとその本が開く(本屋で「何巻まで持ってた?」)。
 * 無い本 = その場で棚に入る。 探し方と並びは、サイトの検索と同じ(一致の強い順 → 人気順)。 棚に在る本は、4作までを先頭に出す。
 */
export default function AddBox({ index, items, soon, onPut, onOpen, big }: { index: MangaListItem[] | null; items: ShelfItem[]; soon: Map<string, Soon[]> | null; onPut: PutTo; onOpen: (s: ShelfItem) => void; big?: boolean }) {
  const [q, setQ] = useState("");
  const [open, setOpen] = useState<string | null>(null); // 「足す」を開いている作品
  const [alt, setAlt] = useState(0); // 別名の表が届いたら探し直す
  const win = useRef<HTMLFormElement>(null);
  const inp = useRef<HTMLInputElement>(null);
  useBigWindow(win);
  useEffect(() => onAltLoaded(() => setAlt((n) => n + 1)), []);
  const word = useDeferredValue(q.trim());
  const hits = useMemo(() => {
    if (!word || !index) return [];
    const have = new Set(items.map((x) => x.slug));
    const t = searchWithTiers(word, index);
    const all = index.filter((m) => t.has(m.slug)).sort((a, b) => t.get(a.slug)! - t.get(b.slug)! || (b.popularity ?? 0) - (a.popularity ?? 0));
    // ★題名か読みに入っている時だけ先頭へ(検索は外国語の題まで見る = そのままだと「ワン」で SPY×FAMILY が上に来る)
    const w = normalizeForSearch(word);
    const near = (m: MangaListItem) => t.get(m.slug)! < 2 || [m.title, m.title_kana ?? ""].some((x) => normalizeForSearch(x).includes(w));
    const mine = new Set(all.filter((m) => have.has(m.slug) && near(m)).slice(0, MINE));
    return [...mine, ...all.filter((m) => !mine.has(m))];
    // eslint-disable-next-line react-hooks/exhaustive-deps -- alt = 別名の表が届いた印 / 棚に足した時に候補の順を動かさない
  }, [word, index, alt]);
  const shut = () => {
    setQ("");
    setOpen(null);
  };
  useDismiss(win, !!q, shut);
  const today = jstIso();
  return (
    <form
      ref={win}
      className={`sh-q${big ? " big" : ""}`}
      role="search"
      onSubmit={(e) => {
        e.preventDefault();
        inp.current?.blur(); // スマホ: 下から出た文字盤を閉じて候補を見せる
      }}
    >
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <circle cx="10.5" cy="10.5" r="6.5" />
        <path d="M15.5 15.5 21 21" />
      </svg>
      <input
        ref={inp}
        className="d3-plain"
        type="search"
        enterKeyHint="search"
        autoComplete="off"
        value={q}
        placeholder={big ? "持っている漫画の題名" : "題名で、足す・さがす"}
        aria-label="題名で、本棚に足す・さがす"
        onChange={(e) => {
          setQ(e.target.value);
          setOpen(null);
        }}
        onFocus={() => {
          prewarmAlt();
          if (index) prewarmSearch(index);
        }}
      />
      {q && (
        <button type="button" className="x" aria-label="消す" onClick={() => { shut(); inp.current?.focus(); }}>
          ×
        </button>
      )}
      {word && (
        <div className="sh-h2">
          {!index ? (
            <p className="no">作品の一覧を読み込んでいます…</p>
          ) : !hits.length ? (
            <p className="no">「{word}」は見つかりませんでした</p>
          ) : (
            <ul>
              {hits.slice(0, SHOW).map((m) => {
                const mine = items.filter((x) => x.slug === m.slug);
                const up = soonOf(m, soon, today);
                return (
                  <li key={m.slug} className={open === m.slug ? "on" : undefined}>
                    <button
                      type="button"
                      aria-expanded={mine.length ? undefined : open === m.slug}
                      onClick={() => {
                        if (!mine.length) return setOpen((o) => (o === m.slug ? null : m.slug));
                        shut();
                        onOpen(mine[0]);
                      }}
                    >
                      <Cv c={m.cover} t={m.title} />
                      <span>
                        <b>{m.title}</b>
                        {mine.length ? (
                          <em>{mine.map((x) => `${x.edition && mine.length > 1 ? `${x.edition} ` : ""}${nameOf(x)}${x.shelf === "own" ? `・${x.owned ?? 0}巻まで` : ""}`).join(" / ")}</em>
                        ) : (
                          <small>{[m.authors[0]?.name, `${releasedOf(m.max_edition_volumes, up)}巻`].filter(Boolean).join("・")}</small>
                        )}
                      </span>
                      <i>{mine.length ? "ひらく" : "足す"}</i>
                    </button>
                    {open === m.slug && !mine.length && (
                      <PutBook
                        b={{ slug: m.slug, title: m.title, cover: m.cover, author: m.authors[0]?.name ?? "", total: m.max_edition_volumes, soon: up }}
                        onPut={(...a) => {
                          onPut(...a);
                          setOpen(null);
                          inp.current?.select(); // 続けて次の題名を打てる
                        }}
                      />
                    )}
                  </li>
                );
              })}
            </ul>
          )}
          {hits.length > SHOW && (
            <Link href={`/browse?q=${encodeURIComponent(word)}`} prefetch={false} className="all">
              検索で {hits.length.toLocaleString()}作を見る
            </Link>
          )}
        </div>
      )}
    </form>
  );
}
