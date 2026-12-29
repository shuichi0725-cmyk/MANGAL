"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import Go from "@/components/Go";
import { seasonLabel } from "@/lib/animeSeason";
import type { MenuData } from "@/lib/menuData";
import { loadMenu, nextOut, seasonNow } from "@/lib/menuFetch";
import "./site-footer.css";

/** 背表紙 = [名前, 行き先, 地の色, 字の色, 高さ, 背の上の小書き(「/」で改行)]。 小書きは、数が届くと num() の字に替わる */
type Spine = [name: string, href: string, bg: string, ink: string, h: number, note?: string];
const FIND: Spine[] = [
  ["アニメ化", "/anime", "#1c5d75", "#fff", 142],
  ["著者", "/authors", "#f1ece0", "#1a1a1a", 150],
  ["雑誌", "/magazine", "#23487c", "#fff", 140],
  ["年", "/year", "#8f1f2b", "#fff", 156],
  ["ジャンル", "/genre", "#d9f843", "#141600", 146],
  ["出版社", "/publisher", "#3b3b3b", "#fff", 136],
  ["題名", "/titles", "#1f6a58", "#fff", 152, "五十音"],
  ["一覧表", "/list", "#d48a1c", "#191100", 142],
  ["検索", "/browse", "#0b0b0b", "#d9f843", 156, "話の/中身"],
];
const WALK: Spine[] = [
  ["新刊", "/shinkan", "#d9f843", "#141600", 150],
  ["日替わり特集", "/tokushu", "#a8561a", "#fff", 156, "毎日"],
  ["愛蔵版", "/aizouban", "#4a2d1a", "#f4dba0", 148],
  ["合本", "/gappon", "#8f1f2b", "#fff", 144],
  ["特装版", "/tokusouban", "#6b2f63", "#fff", 140],
  ["カラー版", "/color-manga", "#e6e1d3", "#b5202b", 152],
  ["画集", "/art-books", "#1c5d75", "#fff", 136],
  ["ランキング", "/rankings", "#b8b2a4", "#151515", 146],
  ["ＡＩ書評", "/column-ai-league", "#262b52", "#fff", 154],
  ["今日の一冊", "/sansedai-archive", "#f1ece0", "#1a1a1a", 144, "過去/の分"],
];
/** PCだけ(スマホは上の帯に在る) */
const TOOL: Spine[] = [
  ["羅針盤", "/compass", "#c9282f", "#fff", 156],
  ["本棚", "/shelf", "#3b3b3b", "#fff", 146],
];
const INFO: [string, string][] = [
  ["使い方", "/guide"],
  ["MANGALについて", "/about"],
  ["おすすめの読書端末(PR)", "/devices"],
  ["Amazonのサービス(PR)", "/service"],
  ["お問い合わせ", "/contact"],
  ["利用規約", "/terms"],
  ["プライバシー", "/privacy"],
];

function num({ n, d, a }: MenuData): Record<string, string> {
  const out = nextOut(d);
  const s = seasonNow(a);
  const c = (x: number) => x.toLocaleString();
  return {
    ...(out && { 新刊: `${out.day}/${out.n}冊` }),
    ...(s && { アニメ化: `${seasonLabel(s).slice(-1)}/${a[s]}作` }),
    著者: `${c(n.authors)}/人`,
    雑誌: `${n.magazines}/誌`,
    年: `${n.since}/年から`,
    ジャンル: `${n.genres}/種類`,
    出版社: `${n.publishers}/社`,
    一覧表: `${c(n.works)}/作`,
    愛蔵版: `${c(n.aizou)}/点`,
    ...(n.gappon && { 合本: `${c(n.gappon)}/作` }),
    特装版: `${c(n.tokusou)}/点`,
    カラー版: `${c(n.color)}/点`,
    画集: `${c(n.art)}/点`,
  };
}

/**
 * 全頁共通のフッター(2026-12-26 見直し案の採用 = フッターA「つぎは、どの棚へ。」)。 文字の並びだった行き先を、背表紙の棚にした。
 * ★数(著者の人数・収録の数・更新日)は毎週変わる = HTMLに焼かず、見える所まで来た時に読む(焼くと、毎週9万頁が全部上げ直しになる)。
 * ★ここのリンクは、JS無しの配信HTMLで行き先が分かる場所でもある(2026-09-24)= 減らす時は、ほかの入口がHTMLに在るかを見る。
 */
export default function SiteFooter() {
  const [d, setD] = useState<MenuData | null>(null);
  const box = useRef<HTMLElement>(null);
  useEffect(() => {
    const io = new IntersectionObserver(
      ([e]) => {
        if (!e.isIntersecting) return;
        io.disconnect();
        loadMenu().then(setD).catch(() => {}); // 数が出ないだけ。 行き先は全部押せる
      },
      { rootMargin: "600px" },
    );
    io.observe(box.current as HTMLElement);
    return () => io.disconnect();
  }, []);
  const small = d ? num(d) : {};
  const row = (list: Spine[], cls?: string) =>
    list.map(([name, href, bg, ink, h, note = ""]) => (
      <li key={name} className={cls} style={{ "--b": bg, "--f": ink, "--h": h } as React.CSSProperties}>
        <Go href={href}>
          <small>{(small[name] ?? note).split("/").map((t, i) => <span key={i}>{t}</span>)}</small>
          <b>{name}</b>
        </Go>
      </li>
    ));
  return (
    <footer className="sf" ref={box}>
      <div className="sf-in">
        <p className="sf-h">つぎは、どの棚へ。</p>
        <nav aria-label="棚" className="sf-s">
          <p>さがす</p>
          <ul>{row(TOOL, "pc")}{row(FIND)}</ul>
          <p>めぐる</p>
          <ul>{row(WALK)}</ul>
        </nav>
        <div className="sf-b">
          <div>
            <p className="sf-n">
              <Link href="/">MANGAL<i>.</i></Link>日本の漫画データベース
            </p>
            <p className="sf-c">{d && `収録 ${d.n.works.toLocaleString()}作・${d.n.vols.toLocaleString()}冊　更新 ${d.u}`}</p>
            <nav aria-label="このサイトについて" className="sf-l">
              {INFO.map(([t, href]) => <Link key={href} href={href}>{t}</Link>)}
            </nav>
          </div>
          <p className="sf-p">
            出典: メディア芸術データベース(文化庁) / 国立国会図書館サーチ / 楽天ブックス / AniList / Wikidata。 書影は楽天ブックスの商品情報を利用しています。
            <br />
            [PR] 店舗リンクにはアフィリエイト広告を含みます。
            <br />
            {/* ★Amazonアソシエイト運営規約が求める定型文(2026-11-04)= 一字も変えない */}
            Amazonのアソシエイトとして、MANGALは適格販売により収入を得ています。
            <br />© 2026 MANGAL
          </p>
        </div>
      </div>
    </footer>
  );
}
