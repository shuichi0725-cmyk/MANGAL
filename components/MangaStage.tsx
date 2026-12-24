"use client";

import { useEffect, useMemo, useState, type ReactNode } from "react";
import CoverLightbox from "./CoverLightbox";
import type { Volume } from "@/lib/schema";
import { loadShelf } from "@/lib/myShelf";
import { amazonByName, amazonFor, kindleDpLink, koboLink, openStoreApp, paperSearchLinks, trialLink, type TrialInfo } from "@/lib/storeLinks";
import { bigCover } from "@/lib/volCovers";
import { isUpcoming, NOTES_KEY, parseNotes, putNote, startNote, STORE_KEY, volCount } from "@/lib/volNotes";
// ★見た目は専用CSSへ(Tailwind の新しいクラスを書くと全頁の共通CSSが変わる)。
import "./manga-stage.css";

/**
 * 作品頁の上の舞台 = 見本「1+17」(2026-12-24 ユーザ選択)。
 * 題名 → 三つの入口(はじめて読む/続きを読む/集める)→ 表紙+帯 → 中身。
 * 入口を替えると表紙と帯の巻が変わる(1巻 / 次に読む巻 / 抜けている巻)。 帯そのものが店のボタン。
 * ★1巻だけの作品には入口を出さない(2026-12-24 ユーザ裁定: 押しても表紙も帯も変わらず違いが分からない)。
 *   中身は あらすじ → 作者のほかの本 → 関連作品 と縦に並べる。
 *
 * ★Amazonアソシエイト規約の線引き(2026-12-24 に確認): 押した見返り・ポップアップや重ねた広告の中・
 *   Amazon行きと分からないリンク・レビューや星は不可。 だから帯には必ず店名を書き、表紙そのものは拡大だけ。
 * ★値段は出さない(静的表示の禁止)。 「値段を確かめる」は店で見てもらう言い方。
 * ★サーバ描画は必ず「はじめて読む・Kindle」= 端末の記録は水和後に読む。
 */
type Store = "k" | "a";
const NAME: Record<Store, string> = { k: "Kindle", a: "Amazon" };
const REL = "nofollow sponsored noopener";

function store(): Storage | null {
  try {
    return window.localStorage;
  } catch {
    return null;
  }
}
function read(key: string): string | null {
  try {
    return store()?.getItem(key) ?? null;
  } catch {
    return null;
  }
}
function write(key: string, value: string) {
  try {
    store()?.setItem(key, value);
  } catch {
    /* 保存できない端末でも、その場の操作は動く */
  }
}
/** 最後に押した店を次に開いた時から大きく出す(押した瞬間には入れ替えない = 指の下でボタンが変わらない)。 */
const remember = (s: Store) => write(STORE_KEY, s);

/** 第n巻を持つ版(下の一覧にたたんである)を開く */
function openEditionWith(n: string) {
  const d = document.querySelector(`#ms-editions [aria-label="第${n}巻"]`)?.closest("details");
  if (d) d.open = true;
}

const TINT = ["#7b4a35", "#35586b", "#5c5030"];
/** 書影。 無い・読めない時は題名を縦に置いた表紙 */
function Cover({ v, title, big, alt }: { v: Volume; title: string; big?: boolean; alt: string }) {
  const [bad, setBad] = useState<string | null>(null);
  const src = big ? bigCover(v.cover_url ?? null) : v.cover_url;
  if (src && bad !== src)
    return (
      // eslint-disable-next-line @next/next/no-img-element -- 外部CDN直リンク(images.unoptimized)
      <img src={src} alt={alt} className="ms-cv bg-white" draggable={false} decoding="async" onError={() => setBad(src)} {...(big ? { fetchPriority: "high" as const } : { loading: "lazy" as const })} />
    );
  const len = Math.max(5, Math.min(11, [...title].length));
  return (
    <span className="ms-tc" role="img" aria-label={alt} style={{ "--k": TINT[Math.floor(v.number) % 3], "--l": len } as React.CSSProperties}>
      <span>{title}</span>
      <i>{v.volume_label ?? v.number}</i>
    </span>
  );
}

export default function MangaStage({
  slug,
  title,
  author,
  status,
  edition,
  otherEditions,
  volumes,
  trial,
  catchCopy,
  synopsis,
  tags,
  countText,
  head,
  related,
  children,
}: {
  slug: string;
  title: string;
  author: string | null;
  status: "ongoing" | "completed" | "hiatus";
  /** 舞台に出している版の名前(= 本棚の版ラベル) */
  edition: string;
  otherEditions: string[];
  volumes: Volume[];
  trial: TrialInfo | null;
  catchCopy?: string | null;
  synopsis?: string | null;
  tags: string[];
  countText: string;
  /** 題名・著者・しまう(サーバで組む) */
  head: ReactNode;
  /** 関連作品(1つだけ描く: ふだんは下・読み終わった人と1巻だけの作品では中身の中) */
  related: ReactNode;
  children: ReactNode;
}) {
  const vols = useMemo(() => volumes.filter((v) => v.number != null).sort((a, b) => a.number - b.number), [volumes]);
  const nums = useMemo(() => vols.map((v) => v.number), [vols]);
  const n = vols.length;
  const one = n === 1;

  const [tab, setTab] = useState(0);
  const [readNo, setReadNo] = useState<number | null>(null);
  const [own, setOwn] = useState<Set<number>>(() => new Set());
  const [main, setMain] = useState<Store>("k");
  const [today, setToday] = useState<string | null>(null);

  useEffect(() => {
    const d = new Date();
    setToday(`${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`);
    if (read(STORE_KEY) === "a") setMain("a");
    const note = parseNotes(read(NOTES_KEY))[slug];
    const s = startNote(note, loadShelf(store()), slug, edition, nums);
    setReadNo(s.r);
    setOwn(new Set(s.o));
    // ★/manga/slug#v<N>(新刊コーナー等から) = その巻を舞台に。 記録は書き換えない
    const hit = /^#v(\d+)$/.exec(window.location.hash);
    const i = hit ? nums.indexOf(Number(hit[1])) : -1;
    if (i > 0) {
      setReadNo(nums[i - 1]);
      setTab(1);
    } else if (hit && i < 0) openEditionWith(hit[1]); // この版に無い巻(全集・別の版へのリンク)= 下の一覧で見せる
    else if (i < 0 && note?.r !== undefined && s.r !== null && !one) setTab(1); // 前に「読んだ巻」を押した人
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [slug]);

  if (n === 0) return <>{head}{children}{related}</>;

  const save = (r: number | null, o: Set<number>) =>
    write(NOTES_KEY, JSON.stringify(putNote(parseNotes(read(NOTES_KEY)), slug, { ...(r !== null ? { r } : {}), ...(o.size ? { o: [...o].sort((a, b) => a - b) } : {}) })));
  const pressRead = (x: number) => {
    const r = readNo === x ? null : x;
    setReadNo(r);
    save(r, own);
  };
  const setOwned = (o: Set<number>) => {
    setOwn(o);
    save(readNo, o);
  };
  const pressOwn = (x: number) => {
    const o = new Set(own);
    if (!o.delete(x)) o.add(x);
    setOwned(o);
  };

  const first = vols.find((v) => v.number === 1) ?? vols[0];
  const last = vols[n - 1];
  const ri = readNo === null ? -1 : nums.indexOf(readNo);
  const next = ri >= 0 ? vols[ri + 1] : undefined;
  const out = vols.filter((v) => !isUpcoming(v.release_date, today));
  const miss = own.size ? out.filter((v) => !own.has(v.number)) : [];
  const done = ri >= 0 && !next;
  const cur = one || tab === 0 ? first : tab === 1 ? (next ?? last) : own.size ? (miss[0] ?? last) : first;
  const pre =
    one || tab === 0 ? "" : tab === 1 ? (next ? "次に読む巻の" : ri < 0 ? (status === "completed" ? "最終巻の" : "いちばん新しい巻の") : "") : miss.length ? "抜けている巻の" : "";

  const vname = (v: Volume) => v.volume_label ?? `${v.number}巻`;
  const alt = (v: Volume) => `${title} ${v.volume_label ?? `第${v.number}巻`} 表紙`;
  const date = (v: Volume) => (v.release_date ? `${v.release_date.replaceAll("-", ".")} ${isUpcoming(v.release_date, today) ? "発売予定" : "発売"}` : "");

  const links = (v: Volume) => {
    const q = one ? title : `${title} ${v.number}`;
    const byName = amazonByName([q, author].filter(Boolean).join(" "));
    const amz = amazonFor(v.isbn13 ? String(v.isbn13) : "", v.cover_url, [q, author].filter(Boolean).join(" "), v.paper_listed);
    return {
      k: v.kindle_asin ? kindleDpLink(v.kindle_asin) : byName.kindle,
      a: amz.paper,
      dp: amz.dp,
      kobo: koboLink(v.kobo_url, q),
      ...paperSearchLinks(title, v),
      trial: trialLink(trial, v.number),
    };
  };
  /** その巻で大きく出す店。 Kindle版が見つかっていない巻は Amazon(電子だけの巻は Kindle) */
  const mainOf = (v: Volume): Store => (v.ebook_only ? "k" : v.kindle_asin ? main : "a");
  const tap = (s: Store, href: string) => (e: React.MouseEvent<HTMLAnchorElement>) => {
    remember(s);
    if (s === "a") openStoreApp(e, href, "amazon");
  };
  const big = (v: Volume, cls: string) => {
    const l = links(v);
    const s = mainOf(v);
    const direct = s === "k" ? !!v.kindle_asin : l.dp;
    // ★発売前の巻に「在庫」「中古」と書かない(2026-12-24 ハラカラ = 2027年5月発売の本に「中古の在庫も探せます」と出ていた)
    const sub = isUpcoming(v.release_date, today)
      ? `${pre && v === cur ? pre : ""}予約できるか確かめる`
      : pre && v === cur
      ? `${pre}${direct ? "値段を見る" : "在庫を探す"}`
      : s === "k" ? "値段と中身を確かめる" : l.dp ? "値段と在庫を確かめる" : "中古の在庫も探せます";
    return (
      <a href={l[s]} onClick={tap(s, l[s])} target="_blank" rel={REL} className={`${cls} ms-is-${s}`}>
        <b>
          {one ? "" : `${vname(v)}を`}
          {NAME[s]}で{direct ? "見る" : "探す"}
        </b>
        <small>{sub}</small>
      </a>
    );
  };
  const rest = (v: Volume) => {
    const l = links(v);
    const s: Store = mainOf(v) === "k" ? "a" : "k";
    return (
      <div className="ms-buy2">
        {!v.ebook_only && (
          <a href={l[s]} onClick={tap(s, l[s])} target="_blank" rel={REL} className={`ms-g2 ms-is-${s}`}>
            {s === "a" ? `紙の本をAmazonで${l.dp ? "見る" : "探す"}` : v.kindle_asin ? "電子版をKindleで見る" : "Kindle版があるか探す"}
          </a>
        )}
        <div className="ms-ot">
          {!v.ebook_only && (
            <>
              <a href={l.rakuten} onClick={(e) => openStoreApp(e, l.rakuten, "rakuten")} target="_blank" rel={REL}>楽天ブックス</a>
              <a href={l.yahoo} target="_blank" rel={REL}>Yahoo!</a>
            </>
          )}
          <a href={l.kobo} target="_blank" rel={REL}>楽天Kobo</a>
          {l.trial && <a href={l.trial} target="_blank" rel={REL}>試し読み（BookLive）</a>}
        </div>
        <p className="ms-pr">[PR] 店舗リンクには広告を含みます</p>
      </div>
    );
  };
  // 買う巻が決まっていない人の入口(作品の全巻・作者のほかの本)
  const s0: Store = vols.some((v) => v.kindle_asin) ? main : "a";
  const wide = (q: string, text: string) => {
    const href = amazonByName(q)[s0 === "k" ? "kindle" : "paper"];
    return (
      <a href={href} onClick={tap(s0, href)} target="_blank" rel={REL} className="ms-lk">
        <em className={`ms-is-${s0}`}>{NAME[s0]}</em>
        <span>{text}</span>
      </a>
    );
  };
  const all = !one && wide([title, author].filter(Boolean).join(" "), `${status === "completed" ? "全" : "既刊"}${volCount(vols)}巻を一覧で見る`);
  const byAuthor = author && wide(author, `${author}のほかの本を見る`);

  const tabs = [["はじめて読む", `${vname(first)}から`], ["続きを読む", "次の巻へ"], ["集める", "抜けた巻を探す"]];
  const showRelated = one || (tab === 1 && done);
  const topOwn = own.size ? Math.max(...own) : 0;
  const gap = out.filter((v) => v.number <= topOwn && !own.has(v.number));

  const readGrid = (
    <div className={`ms-gr${n > 40 ? " ms-many" : ""}`} role="group" aria-label="最後に読んだ巻">
      {vols.map((v, i) => (
        <button key={i} type="button" onClick={() => pressRead(v.number)} aria-pressed={i === ri} aria-label={`${vname(v)}まで読んだ`} className={i === ri ? "on" : i < ri ? "rd" : ""}>
          {v.volume_label ?? v.number}
        </button>
      ))}
    </div>
  );

  return (
    <>
      <div className="ms">
        <div className="ms-bg" aria-hidden="true" style={cur.cover_url ? { backgroundImage: `url("${cur.cover_url}")` } : { background: "#5a3f2e" }} />
        <div className="ms-lay">
          <div className="ms-top">{head}</div>
          {!one && (
            <div className="ms-tabs" role="tablist" aria-label="この漫画の読み方">
              {tabs.map(([t, sub], i) => (
                <button key={t} type="button" role="tab" id={`ms-t${i}`} aria-selected={tab === i} aria-controls="ms-panel" onClick={() => setTab(i)} className={`ms-c${i}`}>
                  {t}
                  <small>{sub}</small>
                </button>
              ))}
            </div>
          )}
          <div className="ms-stg">
            <div className="ms-bk">
              <CoverLightbox src={cur.cover_url} label={vname(cur)} alt={alt(cur)} className="ms-zoom">
                <Cover v={cur} title={title} alt={alt(cur)} big />
              </CoverLightbox>
              {big(cur, "ms-obi")}
            </div>
            {rest(cur)}
          </div>
          <div className={`ms-inf ${one ? "ms-one" : `ms-c${tab}`}`} {...(one ? {} : { role: "tabpanel", id: "ms-panel", "aria-labelledby": `ms-t${tab}` })}>
            {tab === 0 && (
              <>
                {catchCopy && <p className="ms-catch">{catchCopy}</p>}
                <p className="ms-fact">
                  {one && status === "completed" ? "1冊で読み終わる" : countText}
                  {tags.length > 0 && <><br />{tags.join("・")}</>}
                </p>
                {synopsis && (
                  <section>
                    <h2>あらすじ</h2>
                    <p>{synopsis}</p>
                  </section>
                )}
                {all}
                {(one || (!synopsis && !catchCopy)) && byAuthor}
              </>
            )}
            {tab === 1 && (
              <>
                {done ? (
                  <p className="ms-h">{status === "completed" ? "これで完結です" : "最新巻まで読んでいます"}</p>
                ) : (
                  <p className="ms-h">最後に読んだ巻を押す</p>
                )}
                {readGrid}
                {next && (
                  <>
                    <p>
                      <b className="ms-h">次は{vname(next)}</b>
                      <span className="ms-sub">{date(next)}</span>
                      <span className="ms-sub">残り{n - 1 - ri}巻{status === "completed" ? "で完結" : ""}</span>
                    </p>
                    <div className="ms-sp">{big(next, "ms-g1")}</div>
                    {next.description && (
                      <details>
                        <summary>{vname(next)}のあらすじを開く</summary>
                        <p>{next.description}</p>
                      </details>
                    )}
                  </>
                )}
                {done && byAuthor}
              </>
            )}
            {tab === 2 && (
              <>
                <p className="ms-h">
                  {!own.size ? "持っている巻を押すと、抜けている巻が分かります" : miss.length ? <>{out.length}巻のうち {out.length - miss.length}巻。あと <strong>{miss.length}</strong> 冊</> : "全巻そろいました"}
                </p>
                {miss.length > 0 && <div className="ms-sp">{big(miss[0], "ms-g1")}</div>}
                {gap.length > 1 && (
                  <button type="button" className="ms-fill" onClick={() => setOwned(new Set([...own, ...gap.map((v) => v.number)]))}>
                    1〜{topOwn}巻をまとめて「もっている」にする
                  </button>
                )}
                <div className={`ms-ow${n > 40 ? " ms-many" : n < 5 ? " ms-few" : ""}`}>
                  {vols.map((v, i) => {
                    const has = own.has(v.number);
                    return (
                      <button key={i} type="button" onClick={() => pressOwn(v.number)} aria-pressed={has} aria-label={`${vname(v)}をもっている`} className={own.size && !has ? "no" : ""}>
                        <Cover v={v} title={title} alt="" />
                        <b>{v.volume_label ?? v.number}</b>
                      </button>
                    );
                  })}
                </div>
                {(miss.length > 3 || !own.size) && all}
                {own.size > 0 && !miss.length && byAuthor}
              </>
            )}
            {otherEditions.length > 0 && tab !== 1 && (
              <p className="ms-ed">
                表紙は「{edition}」。ほかの版：<a href="#ms-editions">{otherEditions.join("・")}</a>
              </p>
            )}
            {showRelated && related}
          </div>
        </div>
        <div className="ms-low">
          {children}
          {!showRelated && related}
        </div>
      </div>
    </>
  );
}
