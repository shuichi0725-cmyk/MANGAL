"use client";

import { useEffect, useState } from "react";
import type { MangaListItem } from "@/lib/schema";
import { SHELVES, type ShelfId, type ShelfItem, itemKey, putItem, removeItem } from "@/lib/myShelf";
import { type Soon, jstIso, loadSoon, releasedOf, soonOf } from "@/lib/shelfSoon";
import type { useMyShelf } from "@/lib/useMyShelf";

/** 本棚の状態。 ★ボタンと棚の欄で1つを使う(別々に持つと、しまった後のボタンが変わらない = 同じ画面の中では知らせが来ない) */
type Shelf = ReturnType<typeof useMyShelf>;

/** 本棚のアイコン(ヘッダーの「本棚」と同じ絵柄 = components/NavSvg.tsx)。 */
export function ShelfIcon({ size = 14 }: { size?: number }) {
  return (
    <svg
      viewBox="0 0 24 24"
      aria-hidden="true"
      width={size}
      height={size}
      style={{ stroke: "currentColor", fill: "none", strokeWidth: 1.9, flex: "none" }}
    >
      <path d="M4 4h4v16H4zM9 7h4v13H9zM14.2 6.3l3.8-1 3.3 12.6-3.8 1zM3 20h18" />
    </svg>
  );
}

/**
 * 羅針盤の札の「しまう」(2026-09-30 ユーザ裁定: 言葉=案A「しまう」・アイコン=ヘッダーの本棚)。
 * 押すと札の中に棚が並び、選ぶと閉じる。
 * しまった後はボタンが「✓ 気になる」のように棚の名前へ変わり、もう一度押すと棚の変更と取り出し。
 * ★もってるは「既刊まで」で入れる(巻数は本棚で直せる)。 題名・書影の控えは羅針盤が持つ索引の値をそのまま使う。
 * ★羅針盤は版を知らない(索引に版が無い)= 入れるのは版ラベル無しの1冊。 作品頁で版ごとにしまってある時は
 *   その中の1冊(版ラベル無しがあればそれ)を出して変える・ボタンに「＋N版」(2026-10-31 本棚 A+1)。
 */
function mineOf(items: ShelfItem[], slug: string): { mine: ShelfItem | undefined; count: number } {
  const all = items.filter((x) => x.slug === slug);
  return { mine: all.find((x) => !x.edition) ?? all[0], count: all.length };
}

export function CompassShelveButton({ shelf: { items, ready }, open, onToggle, slug }: { shelf: Shelf; open: boolean; onToggle: () => void; slug: string }) {
  const { mine, count } = ready ? mineOf(items, slug) : { mine: undefined, count: 0 };
  const label = mine ? SHELVES.find((s) => s.id === mine.shelf)!.label : null;
  return (
    <button
      type="button"
      className={`cp-shelve${mine ? " is-in" : ""}`}
      aria-expanded={open}
      onClick={onToggle}
      aria-label={mine ? `本棚の「${label}」に入っています(変更・取り出し)` : "本棚にしまう"}
    >
      <ShelfIcon />
      {mine ? (
        <span>
          ✓ {label}
          {mine.shelf === "own" ? `・${mine.owned ?? 0}巻まで` : ""}
          {count > 1 ? ` ＋${count - 1}版` : ""}
        </span>
      ) : (
        <span>しまう</span>
      )}
    </button>
  );
}

export function CompassShelvePanel({ shelf: { items, ready, update }, item, onDone }: { shelf: Shelf; item: MangaListItem; onDone: (msg: string) => void }) {
  const { mine } = ready ? mineOf(items, item.slug) : { mine: undefined };
  const [confirm, setConfirm] = useState(false);
  // 予約の巻まで「持っている」事にしない(索引の巻数は、これから出る巻も数えている)
  const [soon, setSoon] = useState<Map<string, Soon[]> | null>(null);
  useEffect(() => {
    let on = true;
    loadSoon().then((x) => on && setSoon(x));
    return () => {
      on = false;
    };
  }, []);
  const put = (shelf: ShelfId) => {
    const total = releasedOf(item.max_edition_volumes || 0, soonOf(item, soon, jstIso()));
    update((s) =>
      putItem(s, {
        slug: item.slug,
        title: item.title,
        cover: item.cover ?? null,
        shelf,
        // もってるは既刊まで(既に「もってる」なら今の巻数を保つ)
        owned: shelf === "own" ? (mine?.shelf === "own" ? mine.owned : total) : undefined,
        // 作品頁で版ごとにしまった1冊を変える時はその版のまま
        edition: mine?.edition ? { label: mine.edition, total: mine.editionTotal ?? 0 } : null,
      }),
    );
    const name = SHELVES.find((s) => s.id === shelf)!.label;
    onDone(shelf === "own" && mine?.shelf !== "own" ? `「${name}」に既刊まで(${total}巻)で入れました・巻数は本棚で直せます` : `「${name}」にしまいました`);
  };
  const remove = () => {
    if (!confirm) {
      setConfirm(true);
      return;
    }
    if (mine) update((s) => removeItem(s, itemKey(mine)));
    onDone("本棚から取り出しました");
  };
  return (
    <div className="cp-shelve-panel" role="group" aria-label="どの棚にしまう?">
      {SHELVES.map((s) => (
        <button
          key={s.id}
          type="button"
          className={`cp-shelve-chip${mine?.shelf === s.id ? " on" : ""}`}
          aria-pressed={mine?.shelf === s.id}
          onClick={() => put(s.id)}
        >
          {s.label}
        </button>
      ))}
      {mine && (
        <button type="button" className={`cp-shelve-chip out${confirm ? " confirm" : ""}`} onClick={remove}>
          {confirm ? "本当に取り出す" : "取り出す"}
        </button>
      )}
    </div>
  );
}
