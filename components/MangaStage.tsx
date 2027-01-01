"use client";

import Link from "next/link";
import { Fragment, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { flushSync } from "react-dom";
import { ownNames, type TrialInfo } from "@/lib/storeLinks";
import { loadShelf } from "@/lib/myShelf";
import { breakParts, coverOf, firstIndex, outCount, specs, volName, type StageEdition, type Status } from "@/lib/stageView";
import { NOTES_KEY, parseNotes, putNote, startMark, STORE_KEY, volCount, type Mark } from "@/lib/volNotes";
import CoverLightbox from "./CoverLightbox";
import { Buy, Cover, local, Obi, read, tint, Variants, WideLink, write, type Shop, type Store } from "./stageParts";
import VolumeShelf, { ShopGuides, VolumeTable, when } from "./VolumeShelf";
// ★見た目は専用CSSへ(Tailwind の新しいクラスを書くと全頁の共通CSSが変わる)。
import "./manga-stage.css";

const breaks = (t: string) => breakParts(t).map((x, i) => <Fragment key={i}>{i > 0 && <wbr />}{x}</Fragment>);

/**
 * 作品頁(2026-12-25 見直し案の採用。 見本 = 「作品頁の見直し案」1A〜5A)。
 * 題名 → 本(横へ滑らせて巻を替える)と帯 → どんな話か → 店 → あらすじ → 全巻の棚 → 次に読むなら → 作品の情報。
 * PCは左が「選んだ1冊」(本と店・画面についてくる)、右が「作品のこと」。
 *
 * - 頁の色は舞台の巻の表紙からもらう。 明るさは下の灰色で決めて**色だけ**もらう(mix-blend-mode: color)
 *   = どんな表紙でも文字の読みやすさが揃う(表紙35枚で確認)。 網点で黒い頁へ溶かす。
 * - 「続きを読む」= 下の棚へ進む(旧 = 札で画面を切り替える)。 読んだ印・本棚の「もってる」がある人には、次の巻を舞台に出す。
 * - 1巻だけの作品には、巻を選ぶ物(札・棚)を出さない(2026-12-24 ユーザ裁定)。
 * ★サーバ描画は必ず「先頭の版・1巻・帯は Kindle」= 端末の記録は水和後に読む。
 */
export default function MangaStage({
  slug,
  title,
  author,
  status,
  yearStarted,
  yearEnded,
  anime,
  animeYear,
  editions,
  trial,
  head,
  lead,
  synopsis,
  tags,
  related,
  search,
  info,
  children,
}: {
  slug: string;
  title: string;
  author: string | null;
  status: Status;
  yearStarted?: number | null;
  yearEnded?: number | null;
  anime: boolean;
  animeYear?: number | null;
  editions: StageEdition[];
  trial: TrialInfo | null;
  /** 題名・著者・しまう・共有(サーバで組む) */
  head: ReactNode;
  /** 話の紹介(無い作品は、事実だけの一文) */
  lead: string;
  synopsis?: string | null;
  /** ジャンルと要素。 href 無し = 押せない */
  tags: { name: string; href: string | null }[];
  /** 関連作品と羅針盤への入口 */
  related: ReactNode;
  /** 同じジャンルの漫画を検索 */
  search: string | null;
  info: ReactNode;
  children?: ReactNode;
}) {
  const [b, setB] = useState(0);
  const [i, setI] = useState(() => (editions[0] ? firstIndex(editions[0].vols) : 0));
  /** 表紙を描く中心(滑らせている間に先に動く)。 前後2冊だけ描く */
  const [near, setNear] = useState(i);
  const [open, setOpen] = useState<number | null>(null);
  const [mark, setMark] = useState<Mark | null>(null);
  const [main, setMain] = useState<Store>("k");
  const [today, setToday] = useState<string | null>(null);
  const car = useRef<HTMLDivElement>(null);
  /** 指で滑らせて替わった時は、こちらから動かさない(勢いを止めない) */
  const swiped = useRef(false);
  const settle = useRef<ReturnType<typeof setTimeout>>(undefined);

  useEffect(() => {
    const d = new Date();
    setToday(`${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`);
    if (read(STORE_KEY) === "a") setMain("a");
    const nums = editions.map((e) => ({ label: e.label, numbers: e.vols.map((v) => v.number) }));
    const m = startMark(parseNotes(read(NOTES_KEY))[slug], loadShelf(local()), slug, nums);
    setMark(m);
    // ★/manga/slug#v<N>(新刊コーナー等から) = その巻を舞台に(先頭の版に無ければ、在る版で)
    const hit = /^#v(\d+)$/.exec(window.location.hash);
    const hb = hit ? nums.findIndex((e) => e.numbers.includes(Number(hit[1]))) : -1;
    const next = m ? nums[m.b].numbers.indexOf(m.r) + 1 : 0;
    if (hb >= 0) go(hb, nums[hb].numbers.indexOf(Number(hit![1])));
    else if (m && next > 0 && next < nums[m.b].numbers.length) go(m.b, next);
    return () => clearTimeout(settle.current);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [slug]);

  const ed = editions[b];
  const vols = useMemo(() => ed?.vols ?? [], [ed]);
  const n = vols.length;
  const cur = vols[Math.min(i, n - 1)];
  const cover = cur ? coverOf(cur) : null;

  /** 頁の色 = 2枚を重ねて入れ替える */
  const [amb, setAmb] = useState<{ u: [string | null, string | null]; on: 0 | 1 }>({ u: [cover, null], on: 0 });
  useEffect(() => {
    setAmb((a) => (a.u[a.on] === cover ? a : a.on ? { u: [cover, a.u[1]], on: 0 } : { u: [a.u[0], cover], on: 1 }));
  }, [cover]);

  // 舞台の巻が替わったら、その本を真ん中へ
  useEffect(() => {
    if (swiped.current) {
      swiped.current = false;
      return;
    }
    const el = car.current;
    const bk = el?.children[i] as HTMLElement | undefined;
    if (el && bk) el.scrollLeft = bk.offsetLeft - el.offsetLeft - (el.clientWidth - bk.offsetWidth) / 2;
  }, [b, i, today]);

  function go(nb: number, ni: number) {
    setB(nb);
    setI(ni);
    setNear(ni);
  }

  if (!ed || !cur) {
    // 巻の無い作品(今は0件)= 題名と紹介だけ
    return (
      <div className="ms">
        {head}
        <div className="ms-k1"><p className="ms-ca">{breaks(lead)}</p></div>
        <section className="ms-se">{related}</section>
        <section className="ms-se ms-in">{info}</section>
        {children}
      </div>
    );
  }

  const solo = editions.length === 1 && n === 1;
  const shop: Shop = { title, author, one: n === 1, own: ownNames(vols), trial: ed.trial ? trial : null, main, today };
  const r = mark?.b === b ? mark.r : null;
  const done = r !== null && r >= vols[n - 1].number;
  const isNext = r !== null && i > 0 && vols[i - 1]?.number === r;
  /** 買う巻が決まっていない人に出す店 */
  const wide: Store = vols.some((v) => v.kindle_asin) ? main : "a";
  const story = synopsis || (solo ? cur.description : null);

  const onScroll = () => {
    const el = car.current;
    if (!el) return;
    const mid = el.offsetLeft + el.scrollLeft + el.clientWidth / 2;
    let k = 0;
    let best = Infinity;
    for (let j = 0; j < el.children.length; j++) {
      const c = el.children[j] as HTMLElement;
      const d = Math.abs(c.offsetLeft + c.offsetWidth / 2 - mid);
      if (d < best) [best, k] = [d, j];
    }
    if (k !== near) setNear(k);
    clearTimeout(settle.current);
    settle.current = setTimeout(() => {
      if (k === i) return;
      swiped.current = true;
      setI(k);
    }, 90);
  };
  const toShelf = () => document.getElementById("shelf")?.scrollIntoView({ behavior: "smooth", block: "start" });
  /** 棚の表紙を押す。 前に開いていた巻の欄が閉じるぶん下がずれるので、押した表紙を指の下に留める */
  const pick = (k: number, el: HTMLElement) => {
    const y = el.getBoundingClientRect().top;
    flushSync(() => {
      setOpen(open === k ? null : k);
      setI(k);
      setNear(k);
    });
    window.scrollBy({ top: el.getBoundingClientRect().top - y, behavior: "instant" });
  };
  /** 「N巻まで読んだ」= 印を付けて、次の巻を開く。 もう一度押すと消す */
  const markRead = (k: number) => {
    const x = vols[k].number;
    const off = r === x && !mark?.own;
    setMark(off ? null : { b, r: x });
    write(NOTES_KEY, JSON.stringify(putNote(parseNotes(read(NOTES_KEY)), slug, off ? null : x, b ? ed.label : undefined)));
    if (off || !vols[k + 1]) return;
    setOpen(k + 1);
    setI(k + 1);
    setNear(k + 1);
  };
  const toEdition = (nb: number) => {
    const e = editions[nb].vols;
    const at = mark?.b === nb ? e.findIndex((v) => v.number > mark.r) : -1;
    setOpen(null);
    go(nb, at >= 0 ? at : firstIndex(e));
  };

  const layer = (k: 0 | 1) => (
    <i className={amb.on === k && amb.u[k] ? "on" : undefined} style={amb.u[k] ? { backgroundImage: `url("${amb.u[k]}")` } : undefined} />
  );
  return (
    <div className="ms" style={{ "--k": tint(slug) } as React.CSSProperties}>
      <div className={`ms-he${solo ? " ms-solo" : ""}`}>
        <div className="ms-amb" aria-hidden="true">
          {!cover && <b />}
          {layer(0)}
          {layer(1)}
          <u />
        </div>
        {head}
        <div className="ms-lf">
          <div className="ms-st">
            <div ref={car} className="ms-car" onScroll={onScroll}>
              {/* 近くの本だけ描く。 離れた巻は場所だけ(サーバ描画では場所も書かない) */}
              {(today ? vols : vols.slice(0, 3)).map((v, k) => (
                <div key={k} className={`ms-bk${k === i ? " on" : ""}`}>
                  {Math.abs(k - near) < 3 && (
                    <>
                      <CoverLightbox src={coverOf(v)} label={volName(v)} alt={`${title} ${volName(v)} 表紙`} className="ms-cv">
                        <Cover v={v} title={title} big alt={`${title} ${volName(v)} 表紙`} no={n > 1 ? String(v.volume_label ?? v.number) : undefined} />
                      </CoverLightbox>
                      <Obi v={v} shop={shop} />
                    </>
                  )}
                </div>
              ))}
            </div>
            {!solo && (
              <div className="ms-cap">
                <span>
                  <b>{volName(cur)}</b>
                  {when(cur, today)}
                  {isNext && <em>次の巻</em>}
                </span>
                <button type="button" onClick={toShelf} className="ms-go">続きを読む</button>
              </div>
            )}
          </div>
          <div className="ms-bu">
            <Buy v={cur} shop={shop} />
            {solo && <SoloExtra v={cur} title={title} />}
          </div>
          {/* PCで題名が隠れた時の「しまう・共有」の置き場(components/MangaTools.tsx が入れる) */}
          {today && <div className="ms-dk" />}
        </div>
        <div className="ms-k1">
          <p className="ms-ca">{breaks(lead)}</p>
          <div className="ms-sp">
            {specs({ vols, status, yearStarted, yearEnded, editions: editions.length, anime, animeYear, today }).map(([x, y]) => (
              <div key={x + y}>
                <b>{x}</b>
                <small>{y}</small>
              </div>
            ))}
            {!solo && <div className="ms-spg"><button type="button" onClick={toShelf} className="ms-go">続きを読む</button></div>}
          </div>
        </div>
        {story && (
          <div className="ms-k2">
            <h2>あらすじ</h2>
            <p>{story}</p>
          </div>
        )}
        {tags.length > 0 && (
          <ul className="ms-tg" aria-label="ジャンルと要素">
            {tags.map((t) => (
              <li key={t.name}>{t.href ? <Link href={t.href}>{t.name}</Link> : <span>{t.name}</span>}</li>
            ))}
          </ul>
        )}
        {!solo && (
          <VolumeShelf title={title} status={status} editions={editions} b={b} open={open} mark={mark} shop={shop} onEdition={toEdition} onPick={pick} onRead={markRead}>
            <WideLink q={[title, author].filter(Boolean).join(" ")} store={wide}>
              {status === "completed" || b ? `全${volCount(vols)}` : `既刊${outCount(vols, today)}`}巻を一覧で見る
            </WideLink>
          </VolumeShelf>
        )}
      </div>

      <section className="ms-se">
        <h2>次に読むなら</h2>
        {related}
        {(solo || done) && author && <WideLink q={author} store={wide}>{author}のほかの本を見る</WideLink>}
        {solo ? (
          <ShopGuides>{search && <Link href={search} rel="nofollow">同じジャンルの漫画を検索</Link>}</ShopGuides>
        ) : (
          search && <div className="ms-af"><Link href={search} rel="nofollow">同じジャンルの漫画を検索</Link></div>
        )}
      </section>

      <section className="ms-se ms-in">
        <h2>作品の情報</h2>
        {info}
        <VolumeTable editions={editions} />
      </section>
      {children}
    </div>
  );
}

/** 1巻だけの作品 = 棚が無いので、棚の巻の欄に出す物(個別の題・電子のみの注意・特装版)を店の下に置く。 */
function SoloExtra({ v, title }: { v: StageEdition["vols"][number]; title: string }) {
  return (
    <>
      {v.title_display && <p className="ms-vt">{v.title_display}</p>}
      {v.ebook_only && <p className="ms-no">この本は電子書籍だけで発売されました(紙の本は出ていません)。</p>}
      <Variants v={v} title={title} />
    </>
  );
}
