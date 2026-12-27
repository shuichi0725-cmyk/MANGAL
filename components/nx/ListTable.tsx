"use client";

import Link from "next/link";
import type { ListRow } from "@/lib/listRow";
import type { SortId } from "@/lib/listSort";
import { Cv } from "./parts";
import "./hub.css";

/** 一覧表の表そのもの(2026-12-25 見直し案 14A)。 サーバ描画の初めの40作と、読み込んだ後の全作品で、同じ物を使う。 */

/** [クラス, 見出し, 1回目の並び, 2回目の並び] */
const COLS: [string, string, SortId, SortId][] = [
  ["c-t", "題名", "kana", "kana-desc"],
  ["c-a np", "著者", "author", "author-desc"],
  ["c-m np", "雑誌", "magazine", "magazine-desc"],
  ["c-y", "始まり", "year-asc", "year-desc"],
  ["c-v", "巻", "vols-desc", "vols-asc"],
  ["c-s", "連載", "on", "done"],
  ["c-d np", "最新刊", "latest-desc", "latest-asc"],
];
/** ★テスト環境だけ、題名の下にフォルダ名(slug)を出す = 出荷前の目視用。本番のビルドには出ない */
const PREVIEW = process.env.NEXT_PUBLIC_PREVIEW_FEATURES === "1";
const DOWN = /desc$|^done$/;

export default function ListTable({ rows, sort, onSort, onOpen }: { rows: ListRow[]; sort?: SortId; onSort?: (s: SortId) => void; onOpen?: () => void }) {
  return (
    <table className="tb">
      <thead>
        <tr>
          {COLS.map(([k, t, a, z]) => {
            const on = sort === a || sort === z;
            return (
              <th key={k} className={k} aria-sort={on ? (DOWN.test(sort!) ? "descending" : "ascending") : undefined}>
                <button type="button" onClick={() => onSort?.(sort === a ? z : a)}>{t}</button>
              </th>
            );
          })}
        </tr>
      </thead>
      <tbody>
        {rows.map((w) => (
          <tr key={w.s}>
            <td className="c-t">
              <Link href={`/manga/${w.s}`} onClick={onOpen}>
                <Cv c={w.c} t={w.t} s={w.s} />
                <span><b>{w.t}</b><small className="nd">{w.a}</small>{PREVIEW && <code>{w.s}</code>}</span>
              </Link>
            </td>
            <td className="c-a np">{w.a}</td>
            <td className="c-m np">{w.m}</td>
            <td className="c-y">{w.y}</td>
            <td className="c-v">{w.v}</td>
            <td className={w.g === 1 ? "c-s on" : "c-s"}>{w.g === 1 ? "連載" : w.g === 2 ? "休載" : "完結"}</td>
            <td className="c-d np">{w.d}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
