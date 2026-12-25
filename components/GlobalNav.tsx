"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { seasonReached } from "@/lib/animeSeason";

/**
 * 全ページ共通のアイコンナビ(★2026-09-07 layout へ一本化)。
 *
 * ★経緯: それまで **47箇所**(app配下46頁 + HubListPage)が各自 `<DesignNav />` を呼んでいた。
 *   PC左レールをサイト全体に出すには「ナビ帯(全幅)の内側にレールと本文を並べる」必要があり、
 *   ナビが各頁の中にあるとレールを layout に置けない(ナビまでレールの右へ押し出される)。
 *   → ナビを layout に上げ、各頁からは削除した。
 *
 * ★見た目はホームだけ D3(アシッドライムの太い下線 + paper地)、他は通常(細線 + surface地)。
 *   旧 `lib/homeDesign.tsx#DesignNav`(通常)と `app/home-design-12/page.tsx#D3Nav`(ホーム)を
 *   統合したもの。アイコンの絵柄は元から同一だったので1つの表に集約した。
 *   ★lib/homeDesign.tsx は loadData(fs)を引き込むのでクライアント側から import できない
 *     = ここは自己完結にしてある(パス表をコピーしているのはそのため)。
 *
 * ★器は SiteHeader と同じ mx-auto max-w-6xl px-4(2026-09-07 ユーザ指摘「PCでアイコンが
 *   離れすぎ」= この行だけ max-width が無く1920px幅でロゴ/≡と372pxずれていた)。
 */
const NAV_SVG: Record<string, { d: string; circle?: [number, number, number] }> = {
  ホーム: { d: "M3 11L12 3l9 8M6 10v11h12V10" },
  検索: { d: "M15 15l6 6", circle: [10.5, 10.5, 6] },
  // 新刊=今月の新刊一覧(/shinkan)。≡メニューの「今月の新刊一覧」タイル(box)と同じ絵柄
  // ★2026-09-14 ユーザ指示: ラベルを「新作」→「新刊」に変更(行き先・絵柄は不変)。
  //   このキーは RIGHT_FIXED のラベルで引かれる= ラベルを変えるならここも必ず同時に変える
  //   (NAV_SVG に無いラベルは NavSvg が null を返し、**アイコンだけ黙って消える**)。
  新刊: { d: "M21 8l-9-5-9 5v8l9 5 9-5zM3 8l9 5 9-5M12 13v8" },
  // ★アニメ化(2026-09-08): ホームのカテゴリタイル「アニメ化」と**同じフィルム絵柄**を使う
  //   (同じ概念に別の絵を当てると、同じ行き先だと分からなくなる)。矩形は subpath で表現。
  アニメ化: { d: "M3 5h18v14H3zM7 5v14M17 5v14M3 9h4M3 15h4M17 9h4M17 15h4" },
  使い方: { d: "M12 5c-2-1.6-5-1.6-8-.6V19c3-1 6-1 8 .6 2-1.6 5-1.6 8-.6V4.4c-3-1-6-1-8 .6zM12 5v14" },
  // 羅針盤 /compass(2026-10-03 本番化) / 本棚 /shelf(2026-09-30「書庫」→「本棚」に統一・2026-10-31 本番にも出す)
  羅針盤: { d: "M15.5 8.5l-2 5-5 2 2-5z", circle: [12, 12, 8.5] },
  本棚: { d: "M4 4h4v16H4zM9 7h4v13H9zM14.2 6.3l3.8-1 3.3 12.6-3.8 1zM3 20h18" },
};

/** ≡メニュー(components/nx/MenuPanel.tsx)も同じ絵を使う */
export function NavSvg({ label, className = "h-[18px] w-[18px]" }: { label: string; className?: string }) {
  const s = NAV_SVG[label];
  if (!s) return null;
  return (
    // ★羅針盤だけ赤+針が揺れる(2026-11-02 ユーザ裁定・app/globals.css の .compass-needle)
    <svg viewBox="0 0 24 24" aria-hidden="true" className={className} style={{ stroke: label === "羅針盤" ? "var(--color-compass)" : "var(--color-accent)", fill: "none", strokeWidth: 1.9 }}>
      {s.circle && <circle cx={s.circle[0]} cy={s.circle[1]} r={s.circle[2]} />}
      <path d={s.d} className={label === "羅針盤" ? "compass-needle" : undefined} />
    </svg>
  );
}

// ★2026-09-02 ユーザ裁定: 「一覧」を外し、検索を先頭に・その右に「新刊」(=今月の新刊一覧)。
//   ★2026-09-14 ユーザ指示でラベルを「新作」→「新刊」へ改称(行き先 /shinkan は不変)。
//   /list は ≡メニュー「一覧表(全作品)」とフッターから引き続き到達可。
// ★2026-09-08 ユーザ裁定: 「AI書評」→「アニメ化」に差し替え、「過去ログ」は撤去。
//   外した2つは孤立しない = AI書評家リーグ: ホーム本体 + ≡メニュー + フッター /
//   今日の一冊 過去ログ: フッター + ホームのコーナー(FeaturedDaily / SansedaiDaily)から到達可。
//   ★空いた枠には本来「サービス(サブスク)」を出したいが、導線の形を決めてから(宿題)。
const RIGHT_FIXED: Array<[string, string]> = [
  ["検索", "/browse"],
  ["新刊", "/shinkan"],
];
const RIGHT_TAIL: Array<[string, string]> = [["使い方", "/guide"]];
/** ★いま居る面(2026-11-04): どの頁でもアイコンが同じ見た目で、現在地が分からなかった。
 *  ラベル → その面のパス(配下も含む)。 アニメ化は季ごとの頁(/anime/<季>)、使い方は /about と /guide。 */
const ACTIVE_PATHS: Record<string, string[]> = {
  検索: ["/browse"],
  羅針盤: ["/compass"],
  新刊: ["/shinkan"],
  アニメ化: ["/anime"],
  本棚: ["/shelf"],
  使い方: ["/about", "/guide"],
};
function isCurrent(label: string, pathname: string): boolean {
  if (label === "ホーム") return pathname === "/";
  return (ACTIVE_PATHS[label] ?? []).some((p) => pathname === p || pathname.startsWith(`${p}/`));
}
/** テスト環境か(本番ビルドでは定数 false)。 */
const PREVIEW = process.env.NEXT_PUBLIC_PREVIEW_FEATURES === "1";
/** ★テスト環境では羅針盤へ頁を丸ごと読み直すリンク(<a>)で入る: テスト環境の羅針盤は索引の読み先を本番の全件(/prod-idx)に
 *   変えるが、索引の module キャッシュは全頁共有 = サイト内遷移で入るとテスト環境の抜粋を持ち込む。
 *   本番は読み先が同じなので普通の <Link>(下の `PREVIEW &&` で判定)。 */
const FULL_RELOAD = new Set(["/compass"]);

export default function GlobalNav({ animeNow, animeNext }: { animeNow: string; animeNext?: string }) {
  const pathname = usePathname();
  // ★「アニメ化」の行き先は**ホームの今季コーナーと同じ** `/anime/<季>`(2026-09-08 ユーザ指示)。
  //   サーバ側の既定 = ビルド時の季。水和後に**今日の日付**で見直し、次の季に達していれば
  //   そちらへ差し替える = 静的書き出しのまま季替わりに追随する
  //   (旧: ビルド時に焼くだけ=次のビルドまで前の季を指したまま)。
  //   ★animeNext は view に実在する季しか来ない=存在しない頁へは飛ばさない。
  const [season, setSeason] = useState(animeNow);
  useEffect(() => {
    if (animeNext && seasonReached(animeNext)) setSeason(animeNext);
  }, [animeNext]);
  // ★検索の右に羅針盤(2026-09-29 ユーザ指示・2026-10-03 本番化)。 使い方の左に本棚(2026-10-31 本番にも出す)
  const RIGHT: Array<[string, string]> = [
    RIGHT_FIXED[0],
    ["羅針盤", "/compass"],
    ...RIGHT_FIXED.slice(1),
    ["アニメ化", `/anime/${season}`],
    ["本棚", "/shelf"],
    ...RIGHT_TAIL,
  ];
  const isHome = pathname === "/";
  const cell = "spring-press relative flex flex-col items-center gap-0.5 active:scale-90";
  // ★いま居る面だけ文字をアクセント色+太字にし、下に短い線を引く(2026-11-04)。
  //   静的書き出しでも usePathname は頁ごとのパスで描画される = 配信HTMLの時点で現在地が付く。
  const here = (label: string) => isCurrent(label, pathname ?? "");
  const body = (label: string) => (
    <>
      <NavSvg label={label} />
      <span className={`text-[9px] ${here(label) ? "font-bold text-[var(--color-accent)]" : "text-ink/55"}`}>{label}</span>
      {here(label) && (
        <span aria-hidden="true" className="absolute -bottom-1.5 left-1/2 h-[2px] w-6 -translate-x-1/2 bg-[var(--color-accent)]" />
      )}
    </>
  );
  const frame = isHome
    ? "border-b-[3px] border-[var(--color-accent)] bg-[var(--color-paper)]"
    : "border-b border-[var(--color-line)] bg-[var(--color-surface)]";
  // ★<nav> で包む(2026-11-15): 意味づけ(主要ナビ)に加え、IndexNow の本文ハッシュ(scripts/_indexnow.py content_bytes)が
  //   <header><footer><aside><nav> を「全頁共通の枠」として比較から外す。 div のままだと、ここの文言や
  //   季が替わるたびの /anime/<季> リンクの変化で全9万頁が「本文変更」になり通知の列が詰まる。
  return (
    <nav aria-label="メイン" className={frame}>
      <div className="mx-auto flex w-full max-w-6xl items-center px-4 py-1.5">
        {/* 左固定 = ホーム(ロゴは共通ヘッダーに一本化済み) */}
        <Link href="/" aria-label="ホーム" aria-current={here("ホーム") ? "page" : undefined} className={cell}>
          {body("ホーム")}
        </Link>
        {/* 右寄せクラスタ(≡メニューは共通ヘッダー右端。この行は「使い方」が右端) */}
        <div className="ml-auto flex items-center gap-3.5">
          {RIGHT.map(([label, href]) =>
            PREVIEW && FULL_RELOAD.has(href) ? (
              <a key={label} href={href} aria-label={label} aria-current={here(label) ? "page" : undefined} className={cell}>
                {body(label)}
              </a>
            ) : (
              <Link key={label} href={href} aria-label={label} aria-current={here(label) ? "page" : undefined} className={cell}>
                {body(label)}
              </Link>
            ),
          )}
        </div>
      </div>
    </nav>
  );
}
