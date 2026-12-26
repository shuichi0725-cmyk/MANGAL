"use client";

import { usePathname } from "next/navigation";

/**
 * PC左レール付きの共通シェル(★2026-09-07 ユーザ要望「左の検索は全ページで表示」)。
 *
 * ★lg(1024px)未満では rail が `hidden lg:block` で消えるので、モバイルの見た目は完全に不変。
 * ★ホーム(`/`)だけは対象外 = 画面の端まで広がる面を持ち、左の柱も出さない(2026-12-26 見直し案の採用)。
 * ★本棚(`/shelf`)も対象外(2026-12-27)= 柱の「完結・巻数・ジャンル」が、自分の棚を絞る物に見えるため。 空いた幅は本と、取り出した本の札に使う。
 * ★器の幅は **SiteHeader と同じ 1152px(max-w-6xl)**(2026-09-07 ユーザ指摘
 *   「幅が長いのがある。右上のメニュー、使い方位で収めたい」)。1440 だと本文だけ
 *   ロゴ・≡・使い方 の外へはみ出し、縦のラインが揃わない。本文列 = 1152-32-260-24 ≒ 836px。
 *   これで **器を1つも持っていなかった /list・過去ログ**(全幅に伸びていた)も自動で収まる。
 */
export default function PageShell({
  rail,
  children,
}: {
  rail: React.ReactNode;
  children: React.ReactNode;
}) {
  const pathname = usePathname();
  if (pathname === "/" || pathname === "/shelf") return <>{children}</>;
  return (
    <div className="mx-auto flex w-full max-w-6xl gap-6 px-0 lg:px-4">
      {rail}
      <div className="min-w-0 flex-1">{children}</div>
    </div>
  );
}
