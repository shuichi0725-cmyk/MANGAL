"use client";

import Link from "next/link";
import { useEffect, useId, useRef, useState } from "react";
import { FixForm, PutForm, type ShelveEdition } from "@/components/ShelfParts";
import { SHELVES, type ShelfId, type ShelfItem, itemKey, moveItem, ownedNote, putItem, removeItem, setOwned, volRange } from "@/lib/myShelf";
import { jstIso, releasedOf, soonDay } from "@/lib/shelfSoon";
import { useDismiss } from "@/lib/useDismiss";
import { useMyShelf } from "@/lib/useMyShelf";
import { loadEditionCovers } from "@/lib/volCovers";

type Props = {
  slug: string;
  editions: ShelveEdition[];
  /** 最大単一版の巻数(= 一覧索引の max_edition_volumes と同じ数え方) */
  maxTotal: number;
};

const shelfName = (id: ShelfId) => SHELVES.find((s) => s.id === id)!.label;

/**
 * 作品頁の「しまう」ボタン(マイ本棚)。依頼書 = docs/cloud-briefs/my-shelf.md。
 * ★2026-12-27 作り直し(実験環境): 棚を選ぶ → 巻数 → しまう の3つ → 「何巻まで?」と棚を1回押すだけ。
 *   既定の巻数 = 出ている巻まで(旧 = 予約の巻まで持っている事になり、発売されても知らせなかった)。
 *   しまった後に開くと、何巻まで持っているか・続きが出ているか・つぎの発売日が分かり、その場で直せる。
 * ★同じ作品の別の版を別々にしまえる(2026-10-31 ユーザ裁定 A+1)。 版が2つ以上ある作品は、しまってある版が1行ずつ並ぶ。
 * ★索引(useMangaIndex)は読まない = 作品頁は全7万頁。 材料は頁が既に持っている版だけ。
 *   一覧の小さな表紙だけは、開いた時に巻の書影データ(lib/volCovers の1本)を読む。
 * ★題名・表紙は受け取らない(2026-09-29 ユーザ裁定「折衷案」): client 部品の props は全項目が
 *   HTML 内の埋め込みと .txt の2か所に書かれる = 7万頁×約0.5KB。控えの題名・表紙は本棚の頁が
 *   索引から埋める(app/shelf/MyShelf.tsx の「索引から埋めておく」効果)。
 *   残る弱点 = しまってから本棚を一度も開かないうちに作品が掲載から外れると、控えが slug だけになる。
 */
export default function ShelveButton({ slug, editions, maxTotal }: Props) {
  const { items, ready, persisted, update } = useMyShelf();
  // しまってある版(この作品の分)。 新しく入れた順(巻数を直しても並びは動かない)
  const mine = ready ? items.filter((x) => x.slug === slug).sort((a, b) => b.addedAt - a.addedAt) : [];
  const multi = editions.length > 1;
  const panelId = useId();
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  useDismiss(box, open, () => setOpen(false));
  // 直している1冊の key / "add" = ほかの版を足す
  const [edit, setEdit] = useState<string | null>(null);
  // いま取り出した1冊(押し間違えた時に、巻数ごと元へ戻せる)
  const [gone, setGone] = useState<ShelfItem | null>(null);
  const [covers, setCovers] = useState<Map<string, string | null>>(new Map());
  useEffect(() => {
    if (!open) return;
    setEdit(null);
    setGone(null);
    // 一覧の小さな表紙 = その版の1巻(版が2つ以上の作品だけ・開いた時に1回)
    if (multi) loadEditionCovers(slug).then(setCovers);
  }, [open, multi, slug]);

  // 頁を作った日より後に発売された分は、開いた日の日付で「出ている」に数える
  const today = jstIso();
  const eds = editions.map((e) => ({ ...e, soon: e.soon?.filter(([, d]) => d > today) ?? [] }));
  const edOf = (x: ShelfItem) => eds.find((e) => e.label === x.edition) ?? (x.edition ? null : eds[0]);

  const put = (shelf: ShelfId, owned: number, ed: ShelveEdition | null, replaceKey?: string) => {
    update((s) =>
      putItem(replaceKey ? removeItem(s, replaceKey) : s, {
        slug,
        title: "", // 控えは本棚の頁が索引から埋める(putItem は既存の控えを消さない)
        cover: null,
        shelf,
        owned: shelf === "own" ? owned : undefined,
        edition: ed && multi ? { label: ed.label, total: releasedOf(ed.total, ed.soon ?? []) } : null,
      }),
    );
    setEdit(null);
    setGone(null);
  };
  // まだしまっていない版
  const rest = eds.filter((e) => !mine.some((x) => x.edition === e.label));

  const row = (x: ShelfItem) => {
    const k = itemKey(x);
    const e = edOf(x);
    const out = e ? releasedOf(e.total, e.soon) : (x.editionTotal ?? maxTotal);
    const note = x.shelf === "own" ? ownedNote(x, { max_edition_volumes: maxTotal, status: "ongoing" }, e?.total ?? out, e?.soon ?? []) : null;
    const next = note?.next ?? [];
    const cover = x.edition ? covers.get(x.edition) : null;
    return (
      <li key={k}>
        <div className={multi ? "shv-h i" : "shv-h"}>
          {/* eslint-disable-next-line @next/next/no-img-element -- 外部CDN直リンク(images.unoptimized) */}
          {multi && (cover ? <img src={cover} alt="" loading="lazy" decoding="async" className="bg-white" /> : <i />)}
          <div role="status">
            {multi && <small>{x.edition ?? "版は選んでいません"}</small>}
            <b>
              {shelfName(x.shelf)}
              {x.shelf === "own" && `・${x.owned ?? 0}巻まで`}
            </b>
            {next.length > 0 && <em>{volRange(next[0], next[next.length - 1])}が出ています</em>}
            {note?.soon && (
              <small>
                {note.soon[0]}巻は {soonDay(note.soon[1])} 発売
              </small>
            )}
          </div>
          {multi && (
            <button type="button" onClick={() => setEdit((v) => (v === k ? null : k))} aria-expanded={edit === k}>
              {edit === k ? "閉じる" : "直す"}
            </button>
          )}
        </div>
        {(!multi || edit === k) && (
          <FixForm
            item={x}
            max={out}
            // 版をまだ選んでいない1冊(本棚が版ごとになる前にしまった分・羅針盤から入れた分)は、版も選べる
            eds={multi && !x.edition ? rest : undefined}
            onEdition={(ed) => put(x.shelf, Math.min(x.owned ?? 0, releasedOf(ed.total, ed.soon ?? [])), ed, k)}
            onOwned={(n) => update((s) => setOwned(s, k, n))}
            onMove={(shelf) => update((s) => moveItem(s, k, shelf))}
            onRemove={() => {
              setGone(x);
              update((s) => removeItem(s, k));
            }}
          />
        )}
      </li>
    );
  };

  return (
    <div ref={box}>
      {/* ★形 = 題名の右の小さなマーク(2026-12-25 見直し案の採用)。 しまった後は棚の名前を黄緑で(巻数は開くと見える) */}
      <button type="button" aria-expanded={open} aria-controls={panelId} onClick={() => setOpen((v) => !v)} className={`ms-tb${mine.length || open ? " on" : ""}`}>
        {/* ヘッダーの「本棚」と同じアイコン(2026-09-30 ユーザ裁定) */}
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path d="M4 4h4v16H4zM9 7h4v13H9zM14.2 6.3l3.8-1 3.3 12.6-3.8 1zM3 20h18" />
        </svg>
        {/* ★サーバ描画・水和直後は必ず「しまう」(端末の中身は水和後に読む) */}
        {mine.length ? shelfName(mine[0].shelf) : "しまう"}
      </button>

      {open && (
        <div id={panelId} className="ms-pop shv">
          {gone && (
            <p className="shv-u" role="status">
              棚から取り出しました
              <button
                type="button"
                onClick={() => {
                  update((s) => [...removeItem(s, itemKey(gone)), gone]);
                  setGone(null);
                }}
              >
                元に戻す
              </button>
            </p>
          )}
          {mine.length > 0 && <ul>{mine.map(row)}</ul>}
          {!mine.length ? (
            <PutForm eds={multi ? eds : []} total={eds[0]?.total ?? maxTotal} soon={eds[0]?.soon ?? []} onPut={(s, n, ed) => put(s, n, ed)} />
          ) : (
            multi &&
            rest.length > 0 && (
              <>
                <button type="button" onClick={() => setEdit((v) => (v === "add" ? null : "add"))} className="shv-a" aria-expanded={edit === "add"}>
                  ほかの版も入れる
                </button>
                {edit === "add" && <PutForm eds={rest} total={0} soon={[]} onPut={(s, n, ed) => put(s, n, ed)} />}
              </>
            )
          )}
          <p className="shv-f">
            <span>{persisted ? (mine.length ? "この端末の本棚に入っています" : "続きが出たら、本棚で分かります") : "この端末(ブラウザ)では保存できず、頁を閉じると消えます"}</span>
            <Link href="/shelf" prefetch={false}>
              本棚を見る
            </Link>
          </p>
        </div>
      )}
    </div>
  );
}
