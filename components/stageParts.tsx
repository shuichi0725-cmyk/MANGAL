"use client";

import { useState } from "react";
import { isOpaque } from "@/lib/coverSlim";
import type { Volume } from "@/lib/schema";
import { coverOf, textEm, volName } from "@/lib/stageView";
import { amazonByName, amazonFor, kindleDpLink, koboLink, openStoreApp, ownQuery, paperSearchLinks, trialLink, type Place, type TrialInfo } from "@/lib/storeLinks";
import { bigCover } from "@/lib/volCovers";
import { isUpcoming, STORE_KEY } from "@/lib/volNotes";

/**
 * 作品頁の舞台と棚で共用する部品 = 書影と店のボタン(2026-12-25)。
 *
 * ★Amazonアソシエイト規約の線引き(2026-12-24 に確認): 押した見返り・ポップアップや重ねた広告の中・
 *   Amazon行きと分からないリンク・レビューや星は不可。 だからボタンには必ず店名を書き、表紙そのものは拡大だけ。
 * ★値段は出さない(静的表示の禁止)。 「値段を確かめる」は店で見てもらう言い方。
 * ★発売前の巻に「在庫」「中古」と書かない(2026-12-24 ハラカラ = 2027年5月発売の本に「中古の在庫も探せます」と出ていた)。
 */
export type Store = "k" | "a";
const NAME: Record<Store, string> = { k: "Kindle", a: "Amazon" };
const REL = "nofollow sponsored noopener";

export function local(): Storage | null {
  try {
    return window.localStorage;
  } catch {
    return null;
  }
}
export function read(key: string): string | null {
  try {
    return local()?.getItem(key) ?? null;
  } catch {
    return null;
  }
}
export function write(key: string, value: string) {
  try {
    local()?.setItem(key, value);
  } catch {
    /* 保存できない端末でも、その場の操作は動く */
  }
}

const TINT = ["#7a2f2a", "#1f5068", "#5c5222", "#43397a", "#2c5a3e"];
/** 書影の無い本の布の色。 作品ごとに決まる */
export const tint = (slug: string) => TINT[[...slug].reduce((a, c) => (a * 31 + c.charCodeAt(0)) >>> 0, 7) % TINT.length];

/** 書影。 無い・読めない時は、題名の入った布張りの本を描く(灰色の空き箱にしない)。
 *  ★サーバ描画の画像は、部品が動き出す前に失敗していることがある(onError が来ない)= 付いた時にも確かめる(ref)。 */
export function Cover({ v, title, big, alt, no }: { v: Volume; title: string; big?: boolean; alt: string; no?: string }) {
  const [bad, setBad] = useState<string | null>(null);
  const src = big ? bigCover(coverOf(v)) : coverOf(v);
  if (src && bad !== src)
    return (
      // eslint-disable-next-line @next/next/no-img-element -- 外部CDN直リンク(images.unoptimized)
      <img ref={(el) => { if (el?.complete && !el.naturalWidth) setBad(src); }} src={src} alt={alt} className={isOpaque(src) ? undefined : "bg-white"} draggable={false} decoding="async" onError={() => setBad(src)} {...(big ? { fetchPriority: "high" as const } : { loading: "lazy" as const })} />
    );
  const t = [...title];
  return (
    <span className="ms-tc" role={alt ? "img" : undefined} aria-label={alt || undefined} aria-hidden={alt ? undefined : true} style={{ "--l": Math.max(5, Math.min(13, t.length)) } as React.CSSProperties}>
      {no && <em>{no}</em>}
      <span>{t.length > 24 ? `${t.slice(0, 23).join("")}…` : title}</span>
    </span>
  );
}

/** 店のボタンの材料(1つの作品・1つの版で共通)。 */
export type Shop = {
  title: string;
  author: string | null;
  /** その版が1冊だけ(= 巻の番号を言わない) */
  one: boolean;
  /** 巻ごとに作者がちがう版(その巻の題と作者で探す) */
  own?: boolean;
  trial: TrialInfo | null;
  /** 最後に押した店。 帯に大きく出す */
  main: Store;
  today: string | null;
};

function links(v: Volume, s: Shop, at: Place) {
  const q = s.one ? s.title : `${s.title} ${v.number}`;
  const own = s.own ? ownQuery(v.title_display) : null;
  const byName = own ?? [q, s.author].filter(Boolean).join(" ");
  const amz = amazonFor(v.isbn13 ? String(v.isbn13) : "", coverOf(v), byName, v.paper_listed, at);
  return {
    k: v.kindle_asin ? kindleDpLink(v.kindle_asin, at) : amazonByName(byName, at).kindle,
    a: amz.paper,
    dp: amz.dp,
    kobo: koboLink(v.kobo_url, own ?? q),
    ...paperSearchLinks(s.title, v),
    trial: trialLink(s.trial, v.number),
  };
}
/** その巻で大きく出す店。 Kindle版が見つかっていない巻は Amazon(電子だけの巻は Kindle) */
const mainOf = (v: Volume, s: Shop): Store => (v.ebook_only ? "k" : v.kindle_asin ? s.main : "a");
/** 押した店を覚え、次に開いた時から大きく出す(押した瞬間には入れ替えない = 指の下でボタンが変わらない)。 */
const tap = (s: Store, href: string) => (e: React.MouseEvent<HTMLAnchorElement>) => {
  write(STORE_KEY, s);
  if (s === "a") openStoreApp(e, href, "amazon");
};

function mainCopy(v: Volume, s: Shop, at: Place) {
  const l = links(v, s, at);
  const k = mainOf(v, s);
  const direct = k === "k" ? !!v.kindle_asin : l.dp;
  return {
    k,
    href: l[k],
    lead: s.one ? "" : `${volName(v)}を`,
    text: `${NAME[k]}で${direct ? "見る" : "探す"}`,
    sub: isUpcoming(v.release_date, s.today) ? "予約できるか確かめる" : k === "k" ? "値段と中身を確かめる" : l.dp ? "値段と在庫を確かめる" : "中古の在庫も探せます",
  };
}

/** 本に巻いた帯 = 店のボタン */
export function Obi({ v, shop }: { v: Volume; shop: Shop }) {
  const m = mainCopy(v, shop, "obi");
  return (
    <a href={m.href} onClick={tap(m.k, m.href)} target="_blank" rel={REL} className={`ms-obi is-${m.k}`} style={{ "--e": (textEm(m.lead + m.text) + 0.4).toFixed(1) } as React.CSSProperties}>
      <b>{m.lead}{m.text}</b>
      <small>{m.sub}</small>
    </a>
  );
}

/** 帯以外の店。 panel = 棚で開いた巻の中(帯が見えないので、大きい店のボタンから出す)。 */
export function Buy({ v, shop, panel }: { v: Volume; shop: Shop; panel?: boolean }) {
  const at = panel ? "panel" : "sub";
  const l = links(v, shop, at);
  const m = mainCopy(v, shop, at);
  const o: Store = m.k === "k" ? "a" : "k";
  const soon = isUpcoming(v.release_date, shop.today);
  const other = v.ebook_only
    ? null
    : o === "a"
      ? { big: "紙の本", sub: soon ? "予約できるか確かめる" : `Amazonで${l.dp ? "見る" : "探す"}` }
      : { big: "Kindle", sub: v.kindle_asin ? "電子版を見る" : "電子版があるか探す" };
  return (
    <>
      <div className="ms-ac">
        {panel && (
          <a href={m.href} onClick={tap(m.k, m.href)} target="_blank" rel={REL} className={`ms-b is-${m.k}`}>
            {m.text}
            <small>{m.sub}</small>
          </a>
        )}
        {l.trial && (
          <a href={l.trial} target="_blank" rel={REL} className="ms-b is-t">
            試し読み
            <small>無料・BookLive</small>
          </a>
        )}
        {!panel && other && (
          <a href={l[o]} onClick={tap(o, l[o])} target="_blank" rel={REL} className={`ms-b is-${o}`}>
            {other.big}
            <small>{other.sub}</small>
          </a>
        )}
      </div>
      <div className="ms-sh">
        {panel && other && (
          <a href={l[o]} onClick={tap(o, l[o])} target="_blank" rel={REL}>{o === "a" ? "紙の本(Amazon)" : "Kindle"}</a>
        )}
        {!v.ebook_only && (
          <>
            <a href={l.rakuten} onClick={(e) => openStoreApp(e, l.rakuten, "rakuten")} target="_blank" rel={REL}>楽天ブックス</a>
            <a href={l.yahoo} target="_blank" rel={REL}>Yahoo!</a>
          </>
        )}
        <a href={l.kobo} target="_blank" rel={REL}>楽天Kobo</a>
        <small>{panel ? "[PR]" : "[PR] 店舗リンクには広告を含みます"}</small>
      </div>
    </>
  );
}

/** 買う巻が決まっていない人の入口(作品の全巻・作者のほかの本)。 */
export function WideLink({ q, store, children }: { q: string; store: Store; children: React.ReactNode }) {
  const href = amazonByName(q, "wide")[store === "k" ? "kindle" : "paper"];
  return (
    <a href={href} onClick={tap(store, href)} target="_blank" rel={REL} className="ms-lk">
      <em className={`is-${store}`}>{NAME[store]}</em>
      <span>{children}</span>
    </a>
  );
}

/** この巻の特装版・限定版(表紙も番号も通常版と別の本)。 */
export function Variants({ v, title }: { v: Volume; title: string }) {
  if (!v.variants?.length) return null;
  return (
    <div className="ms-vr">
      <h4>この巻の特装版・限定版</h4>
      <ul>
        {v.variants.map((x, i) => {
          const isbn = x.isbn13 ? String(x.isbn13) : "";
          const c = coverOf(x);
          const amz = amazonFor(isbn, c, [title, v.number, x.label].join(" ")).paper;
          const p = paperSearchLinks(title, { isbn13: x.isbn13, number: v.number });
          return (
            <li key={i}>
              {/* eslint-disable-next-line @next/next/no-img-element -- 外部CDN直リンク */}
              {c ? <img src={c} alt={`${title} ${x.label} 表紙`} className={isOpaque(c) ? undefined : "bg-white"} loading="lazy" decoding="async" /> : <i aria-hidden="true" />}
              <div>
                <b>{x.label}</b>
                <span className="ms-sh">
                  <a href={amz} onClick={(e) => openStoreApp(e, amz, "amazon")} target="_blank" rel={REL}>Amazon</a>
                  <a href={p.rakuten} onClick={(e) => openStoreApp(e, p.rakuten, "rakuten")} target="_blank" rel={REL}>楽天ブックス</a>
                  <a href={p.yahoo} target="_blank" rel={REL}>Yahoo!</a>
                </span>
              </div>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
