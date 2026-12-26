/** 上の帯(SiteHeader)と ≡メニュー(nx/MenuPanel)で同じ絵を使う。 ★ここに無い名前は、絵だけ黙って消える */
const NAV_SVG: Record<string, { d: string; circle?: [number, number, number] }> = {
  新刊: { d: "M21 8l-9-5-9 5v8l9 5 9-5zM3 8l9 5 9-5M12 13v8" },
  アニメ化: { d: "M3 5h18v14H3zM7 5v14M17 5v14M3 9h4M3 15h4M17 9h4M17 15h4" },
  羅針盤: { d: "M15.5 8.5l-2 5-5 2 2-5z", circle: [12, 12, 8.5] },
  本棚: { d: "M4 4h4v16H4zM9 7h4v13H9zM14.2 6.3l3.8-1 3.3 12.6-3.8 1zM3 20h18" },
};

export function NavSvg({ label, className = "h-[17px] w-[17px]" }: { label: string; className?: string }) {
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
