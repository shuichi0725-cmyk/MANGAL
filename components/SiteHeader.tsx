"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import Go from "@/components/Go";
import HeaderSearch, { HeaderForm } from "@/components/HeaderSearch";
import { NavSvg } from "@/components/NavSvg";
import SiteMenu from "@/components/SiteMenu";
import { seasonReached } from "@/lib/animeSeason";
import "./site-header.css";

/** [名前, 行き先, いま居ると見なす場所, 見た目の印]。 k = スマホでも出す(絵と名前) / r = 赤(羅針盤だけ) */
type Item = [label: string, href: string, at: string[], cls?: string];

/** 頁の中に大きい検索窓が在る所 = スマホの上の帯は、はじめは うたい文句。 大きい窓が帯の下へ隠れたら小さい窓に入れ替わる(lib/useBigWindow.ts) */
const BIG = new Set(["/", "/browse", "/list", "/shelf"]);

/**
 * 全頁共通の上の帯(2026-12-26 見直し案の採用 = ヘッダーA)。 2段(ロゴの段+アイコン8つの段)を1段にした。
 *  - スマホ(1023pxまで)= ロゴ・検索窓・羅針盤・本棚・≡。 新刊とアニメ化は、ホームの一番上・フッターの棚・≡ に在る。
 *  - PC(1024pxから)= 行き先を文字で並べ、右に検索窓(左の柱の窓は無くした = 窓は1つだけ)。
 *  - 上に固定(layout の #site-chrome)。 ≡ は右端(2026-08-12)。 「新刊」の呼び名(2026-09-14)・羅針盤は赤(2026-11-02)。
 * ★全体を <header> と <nav> に入れておく: IndexNow の本文ハッシュ(scripts/_indexnow.py)は、この中を「全頁共通の枠」として比べない。
 * ★毎週変わる数を、ここに書かない = 全頁のHTMLが毎週変わって、全部上げ直しになる。
 */
export default function SiteHeader({ animeNow, animeNext }: { animeNow: string; animeNext?: string }) {
  const path = usePathname() ?? "";
  // 「アニメ化」の行き先 = 今の季。 作った時の季を既定にし、見た日が次の季に達していれば差し替える(★animeNext は在る季しか来ない)
  const [season, setSeason] = useState(animeNow);
  useEffect(() => {
    if (animeNext && seasonReached(animeNext)) setSeason(animeNext);
  }, [animeNext]);
  const items: Item[] = [
    ["新刊", "/shinkan", ["/shinkan"]],
    ["アニメ化", `/anime/${season}`, ["/anime"]],
    ["羅針盤", "/compass", ["/compass"], "k r"],
    ["ジャンル", "/genre", ["/genre"]],
    ["雑誌", "/magazine", ["/magazine"]],
    ["本棚", "/shelf", ["/shelf"], "k"],
    ["使い方", "/guide", ["/guide", "/about"]],
  ];
  const big = BIG.has(path);
  return (
    <header className={big ? "sc big" : "sc"}>
      <div className="sc-in">
        <Link href="/" className="sc-lg" aria-current={path === "/" ? "page" : undefined}>
          MANGAL<i>.</i>
        </Link>
        {/* 何のサイトか。 PC = 全部の頁でロゴの下に小さく(日本の人の多くは、検索から作品や作者の頁に直接着く・2026-12-26)/ スマホ = 大きい窓が在る頁だけ */}
        <span className="sc-tg"><span>日本の漫画データベース</span></span>
        <nav aria-label="メイン" className="sc-nv">
          {items.map(([label, href, at, cls]) => (
            <Go key={label} href={href} className={cls} aria-current={at.some((a) => path === a || path.startsWith(`${a}/`)) ? "page" : undefined}>
              {cls && <NavSvg label={label} className={undefined} />}
              <span>{label}</span>
            </Go>
          ))}
        </nav>
        {/* ★useSearchParams は Suspense の中(静的書き出しでは、待つ間の姿がHTMLになる = JSの前でも探せる素のフォーム) */}
        <Suspense fallback={<HeaderForm />}>
          <HeaderSearch />
        </Suspense>
        <SiteMenu />
      </div>
    </header>
  );
}
