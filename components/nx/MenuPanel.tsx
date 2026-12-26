"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { NavSvg } from "@/components/NavSvg";
import { seasonLabel } from "@/lib/animeSeason";
import type { MenuData } from "@/lib/menuData";
import { loadMenu, nextOut, seasonNow } from "@/lib/menuFetch";
import MenuRead from "./MenuRead";
import RareShelf from "./RareShelf";
import "./menu.css";

/** テスト環境か(本番ビルドでは定数 false)。 羅針盤だけ、ページを丸ごと読み直すリンクで入る = 理由は components/SiteHeader.tsx */
const PREVIEW = process.env.NEXT_PUBLIC_PREVIEW_FEATURES === "1";
const INFO: [string, string][] = [["使い方", "/guide"], ["一覧表", "/list"], ["お問い合わせ", "/contact"], ["利用規約", "/terms"], ["プライバシー", "/privacy"]];

export default function MenuPanel({ close }: { close: (leave?: boolean) => void }) {
  const [d, setD] = useState<MenuData | null>(null);
  const [q, setQ] = useState("");
  const box = useRef<HTMLDivElement>(null);
  const router = useRouter();

  useEffect(() => {
    loadMenu().then(setD).catch(() => {}); // 数と表紙が出ないだけ。 行き先は全部押せる
  }, []);

  // 開いている間は、後ろのページを動かさない・読み上げない・Tab で入らない
  useEffect(() => {
    const el = box.current!;
    const rest = [...document.body.children].filter((x): x is HTMLElement => x instanceof HTMLElement && x !== el && !x.inert);
    const root = document.documentElement;
    const was = root.style.overflow;
    for (const x of rest) x.inert = true;
    root.style.overflow = "hidden";
    el.focus({ preventScroll: true });
    const key = (e: KeyboardEvent) => e.key === "Escape" && close();
    addEventListener("keydown", key);
    return () => {
      for (const x of rest) x.inert = false;
      root.style.overflow = was;
      removeEventListener("keydown", key);
    };
  }, [close]);

  const season = d ? seasonNow(d.a) : undefined;
  const out = d ? nextOut(d.d) : null;
  const leave = () => close(true);
  const main: [name: string, href: string, sub: string][] = [
    ["羅針盤", "/compass", "次の一冊へ"],
    ["新刊", "/shinkan", out ? `${out.day} ${out.n}冊` : "発売日の順"],
    ["本棚", "/shelf", "続きが出た本"],
    ["アニメ化", season ? `/anime/${season}` : "/anime", season ? `${seasonLabel(season).slice(-1)}アニメ ${d!.a[season]}作` : "季節ごと"],
  ];
  const n = d?.n;
  const lists: [name: string, href: string, sub: string][] = [
    ["著者", "/authors", n ? `${n.authors.toLocaleString()}人` : "五十音"],
    ["雑誌", "/magazine", n ? `${n.magazines}誌` : "連載した所"],
    ["年", "/year", "1995年など"],
    ["ジャンル", "/genre", n ? `${n.genres}種類` : "話の種類"],
    ["出版社", "/publisher", n ? `${n.publishers}社` : "単行本"],
    ["題名", "/titles", "五十音"],
  ];
  return (
    <div className="mnu" role="dialog" aria-modal="true" aria-label="メニュー" tabIndex={-1} ref={box}>
      <div className="mn-in">
        <div className="mn-h">
          <Link href="/" replace onClick={leave} aria-label="ホームへ">MANGAL<i>.</i></Link>
          <button type="button" onClick={() => close()} aria-label="閉じる">×</button>
        </div>
        <div className="mn-2">
          <div className="mn-a">
            <form
              className="mn-s"
              role="search"
              onSubmit={(e) => {
                e.preventDefault();
                leave();
                router.replace(q.trim() ? `/browse?q=${encodeURIComponent(q.trim())}` : "/browse");
              }}
            >
              <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 10.5a6 6 0 1 0 12 0a6 6 0 1 0-12 0M15 15l6 6" /></svg>
              <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="題名・作者・話の中身" aria-label="題名・作者・話の中身で探す" enterKeyHint="search" autoComplete="off" />
              <button>探す</button>
            </form>
            <div className="mn-4">
              {main.map(([t, href, s]) => {
                const body = (
                  <>
                    <NavSvg label={t} className={undefined} />
                    <b>{t}</b>
                    <small>{s}</small>
                  </>
                );
                return PREVIEW && t === "羅針盤" ? (
                  <a key={t} href={href} onClick={(e) => { if (e.metaKey || e.ctrlKey) return; e.preventDefault(); leave(); location.replace(href); }}>{body}</a>
                ) : (
                  <Link key={t} href={href} replace onClick={leave}>{body}</Link>
                );
              })}
            </div>
            <h2>一覧から探す</h2>
            <div className="mn-6">{lists.map(([t, href, s]) => <Link key={t} href={href} replace onClick={leave}><b>{t}</b><small>{s}</small></Link>)}</div>
          </div>
          <div className="mn-b">
            <h2>読みもの</h2>
            <MenuRead d={d} leave={leave} />
          </div>
          <div className="mn-k">
            <h2>いつもの本屋に無い棚</h2>
            <RareShelf s={d?.k} leave={leave} />
          </div>
          <div>
            <h2>読む道具</h2>
            <div className="mn-t">
              <Link href="/devices" replace onClick={leave}>おすすめの読書端末</Link>
              <Link href="/service" replace onClick={leave}>Amazonのサービス</Link>
            </div>
          </div>
        </div>
        <div className="mn-t mn-i">{INFO.map(([t, href]) => <Link key={href} href={href} replace onClick={leave}>{t}</Link>)}</div>
        <p>[PR] 本サイトの店舗リンクにはアフィリエイト広告を含みます。</p>
      </div>
    </div>
  );
}
