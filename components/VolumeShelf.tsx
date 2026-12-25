"use client";

import Link from "next/link";
import { Fragment, useEffect, useState } from "react";
import { isEbookCover } from "@/lib/coverSlim";
import type { Volume } from "@/lib/schema";
import { coverOf, dots, outCount, shelfCols, shelfCut, span, volName, type StageEdition, type Status } from "@/lib/stageView";
import { isUpcoming, volCount, type Mark } from "@/lib/volNotes";
import { Buy, Cover, Variants, type Shop } from "./stageParts";

/**
 * 作品頁の棚 = 全巻の表紙と発売年月(2026-12-25 見直し案の採用)。 だれが開いても最初から並んでいる。
 * 表紙を押す → その段のすぐ下に、発売日・紹介・店が出る(PCは左の本と店も、その巻に替わる)。
 * ★版が2つ以上ある作品は、版の札(表紙・名前・巻数)が最初から全部見える
 *   (全体を1行にたたんだ時「別の版が消えた」と見えた = 2026-12-24 ユーザ報告・うる星やつら)。
 * ★棚板は、最後の本の札から右端まで伸ばす(::after)= 空の升をHTMLに書かない。
 * ★長い作品は、スマホとPCで1段の冊数が違うので、両方の見せ始めをサーバで描き、見せない方をCSSで隠す。
 */
export function useWide(): boolean {
  const [wide, setWide] = useState(false);
  useEffect(() => {
    const q = window.matchMedia("(min-width: 760px)");
    const on = () => setWide(q.matches);
    on();
    q.addEventListener("change", on);
    return () => q.removeEventListener("change", on);
  }, []);
  return wide;
}

export const when = (v: Volume, today: string | null) =>
  v.release_date ? `${dots(v.release_date)} ${isUpcoming(v.release_date, today) ? "発売予定" : "発売"}` : "";
const ym = (v: Volume) => dots(v.release_date?.slice(0, 7));

export default function VolumeShelf({
  title,
  status,
  editions,
  b,
  open,
  mark,
  shop,
  onEdition,
  onPick,
  onRead,
  children,
}: {
  title: string;
  status: Status;
  editions: StageEdition[];
  /** 見ている版 */
  b: number;
  /** 開いている巻(vols の何番目か) */
  open: number | null;
  mark: Mark | null;
  shop: Shop;
  onEdition: (b: number) => void;
  onPick: (i: number, el: HTMLElement) => void;
  onRead: (i: number) => void;
  /** 棚の下の入口(全巻を一覧で見る) */
  children: React.ReactNode;
}) {
  const wide = useWide();
  const [all, setAll] = useState(false);
  const { vols } = editions[b];
  const n = vols.length;
  const [cm, cp] = shelfCols(n);
  const cut = [shelfCut(n, cm), shelfCut(n, cp)].map((x) => (all ? null : x));
  const shown = (k: number, i: number) => !cut[k] || i < cut[k][0] || i >= n - cut[k][1];
  const many = n > 40;
  const r = mark?.b === b ? mark.r : null;
  const done = r !== null && r >= vols[n - 1].number;
  const full = status === "completed" || b > 0;

  const tile = (i: number) => {
    const v = vols[i];
    const hide = `${shown(0, i) ? "" : " ms-m0"}${shown(1, i) ? "" : " ms-p0"}`;
    return (
      <button type="button" onClick={(e) => onPick(i, e.currentTarget)} aria-expanded={open === i} aria-label={volName(v)} className={`ms-v${open === i ? " on" : ""}${r !== null && v.number <= r ? " rd" : ""}${hide}`}>
        <span className="ms-im"><Cover v={v} title={title} alt={`${title} ${volName(v)} 表紙`} /></span>
        <span className="ms-lb">
          {v.volume_label ?? v.number}
          {!many && <small>{ym(v)}</small>}
        </span>
      </button>
    );
  };
  const more = (k: number, i: number) =>
    cut[k] && i === cut[k][0] - 1 ? (
      <button type="button" onClick={() => setAll(true)} className={`ms-more ${k ? "ms-m0" : "ms-p0"}`}>
        {vols[i + 1].number}〜{vols[n - cut[k][1] - 1].number}巻も並べる
      </button>
    ) : null;
  const col = (i: number) => {
    const c = wide ? cp : cm;
    const k = cut[wide ? 1 : 0];
    return (k && i >= n - k[1] ? i - (n - k[1]) : i) % c;
  };
  const panel = (i: number) => {
    const v = vols[i];
    return (
      <div className="ms-pn" style={{ "--x": `${((col(i) + 0.5) / (wide ? cp : cm)) * 100}%` } as React.CSSProperties}>
        <h3>
          {volName(v)}
          <small>{when(v, shop.today)}</small>
        </h3>
        {v.title_display && <p className="ms-vt">{v.title_display}</p>}
        {r !== null && i > 0 && vols[i - 1].number === r && (
          <p className="ms-nx">次の巻です。残り{n - i}巻{status === "completed" ? "で完結" : ""}</p>
        )}
        {v.description && <Desc key={i} text={v.description} long={v.description.length > (wide ? 100 : 60)} />}
        {v.ebook_only ? (
          <p className="ms-no">この巻は電子書籍だけで発売されました(紙の単行本は出ていません)。</p>
        ) : (
          isEbookCover(v.cover_url) && <p className="ms-no">表紙の絵は電子書籍版のものです。紙の本とは装丁が違う場合があります。</p>
        )}
        <div className="ms-pb"><Buy v={v} shop={shop} panel /></div>
        <Variants v={v} title={title} />
        <button type="button" onClick={() => onRead(i)} aria-pressed={r === v.number && !mark?.own} className="ms-mk">
          {volName(v)}まで読んだ
        </button>
      </div>
    );
  };

  const mv = r === null ? null : vols.find((v) => v.number === r);
  return (
    <section className="ms-sf" id="shelf" aria-label="全巻の表紙と発売日">
      <div className="ms-top">
        <h2>
          {full ? "全" : "既刊"}
          <b>{full ? volCount(vols) : outCount(vols, shop.today)}</b>巻
        </h2>
        <small>{span(vols)}</small>
      </div>
      <p className="ms-hint">
        {mv ? (
          <>
            {mark?.own ? `本棚に「${volName(mv)}まで持っている」とあります。` : `${volName(mv)}まで読んだ印があります。`}
            {done && (status === "completed" ? "これで完結です。" : "いちばん新しい巻まで来ています。")}
          </>
        ) : (
          <>
            <span className="ms-p0">読みたい巻の表紙を押すと、発売日と買えるお店が出ます</span>
            <span className="ms-m0">読みたい巻の表紙を押すと、左の本とお店がその巻に替わります</span>
          </>
        )}
      </p>
      {editions.length > 1 && (
        <div className="ms-ed" role="group" aria-label="版をえらぶ">
          {editions.map((e, i) => {
            const c = coverOf(e.vols.find((v) => v.cover_url) ?? {});
            const y = e.vols.map((v) => v.release_date?.slice(0, 4)).filter(Boolean).sort()[0];
            return (
              <button key={i} type="button" aria-pressed={i === b} onClick={() => { setAll(false); onEdition(i); }}>
                <i style={c ? { backgroundImage: `url("${c}")` } : undefined} />
                <span>
                  {e.label}
                  <small>全{volCount(e.vols)}巻{y ? `・${y}年` : ""}</small>
                </span>
              </button>
            );
          })}
        </div>
      )}
      <div className={`ms-gr${many ? " ms-many" : ""}`} style={{ "--cm": cm, "--cp": cp } as React.CSSProperties}>
        {vols.map((_, i) =>
          shown(0, i) || shown(1, i) ? (
            <Fragment key={i}>
              {tile(i)}
              {open === i && panel(i)}
              {more(0, i)}
              {more(1, i)}
            </Fragment>
          ) : null,
        )}
      </div>
      {children}
      <ShopGuides />
    </section>
  );
}

/** 読書端末・読み放題の案内(2026-11-24 ユーザ指示の入口)。 */
export function ShopGuides({ children }: { children?: React.ReactNode }) {
  return (
    <div className="ms-af">
      {children}
      <Link href="/devices">おすすめの読書端末</Link>
      <Link href="/service">読み放題のサービス</Link>
    </div>
  );
}

function Desc({ text, long }: { text: string; long: boolean }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <p className={`ms-tx${long && !open ? " cl" : ""}`}>{text}</p>
      {long && !open && <button type="button" className="ms-mr" onClick={() => setOpen(true)}>全文を読む</button>}
    </>
  );
}

/** 全巻の発売日・ISBN・紹介の表。 たたんであるが中身はHTMLに全部入っている(検索エンジンと、順に読みたい人のため)。 */
export function VolumeTable({ editions }: { editions: StageEdition[] }) {
  const n = editions.reduce((a, e) => a + e.vols.length, 0);
  const text = editions.some((e) => e.vols.some((v) => v.description));
  const cols = `発売日とISBN${text ? "と紹介" : ""}`;
  return (
    <details className="ms-dt">
      <summary>{n > 1 ? `全巻の${cols}を表で見る` : `${cols}を見る`}</summary>
      {editions.map((e, k) => (
        <Fragment key={k}>
          <h3>
            {e.label}
            {e.pub && <small>{e.pub}</small>}
          </h3>
          <table>
            <tbody>
              {e.vols.map((v, i) => (
                <Fragment key={i}>
                  <tr>
                    <th scope="row">{volName(v)}</th>
                    <td>{dots(v.release_date) || "—"}</td>
                    <td>{v.isbn13 ?? (v.ebook_only ? "電子書籍のみ" : "—")}</td>
                  </tr>
                  {(v.title_display || v.description) && (
                    <tr>
                      <td colSpan={3}>
                        {v.title_display && <b>{v.title_display} </b>}
                        {v.description}
                      </td>
                    </tr>
                  )}
                </Fragment>
              ))}
            </tbody>
          </table>
        </Fragment>
      ))}
    </details>
  );
}
