import Link from "next/link";
import { headText, KANA_GYO, type KanaIndex } from "@/lib/kanaIndex";
import "./hub.css";

/** 題名索引・著者一覧の入口 = 五十音の表(server)。 ます目 = 1文字目・数・多いほど明るい。 押すと、その音の頁へ */
export default function KanaTable({ kind, x, unit }: { kind: "titles" | "authors"; x: KanaIndex<unknown>; unit: string }) {
  const rows = KANA_GYO.filter((g) => g.has && x.table[g.key].length).map((g) => {
    const m = new Map<string, [number, number]>();
    for (const [h, n, pg] of x.table[g.key]) {
      const e = m.get(h[0]);
      if (e) e[0] += n;
      else m.set(h[0], [n, pg]);
    }
    return { g, m };
  });
  const max = Math.max(1, ...rows.flatMap((r) => [...r.m.values()].map((v) => v[0])));
  const other = x.gyo.find((g) => g.key === "other");
  return (
    <>
      <div className="k50">
        {rows.map(({ g, m }) => (
          <div key={g.key} role="group" aria-label={g.label}>
            {[...m].map(([h, [n, pg]]) => (
              <Link key={h} href={`/${kind}/${g.key}-${pg}#${headText(h)}`} style={{ "--p": Math.sqrt(n / max).toFixed(2), gridColumn: g.key === "ya" ? { ヤ: 1, ユ: 3, ヨ: 5 }[h] : undefined } as React.CSSProperties}>
                <b>{headText(h)}</b>
                <small>{n.toLocaleString()}</small>
              </Link>
            ))}
          </div>
        ))}
      </div>
      {!!other?.count && <Link href={`/${kind}/other-1`} className="more">A〜Z・数字など <small>{other.count.toLocaleString()}{unit}</small></Link>}
      <details className="dd pgs">
        <summary><b>ページの番号から開く</b><i /></summary>
        {x.gyo.filter((g) => g.pages).map((g) => (
          <nav key={g.key} className="ch w pg" aria-label={g.label}>
            <span>{g.label} {g.count.toLocaleString()}{unit}</span>
            {Array.from({ length: g.pages }, (_, i) => <Link key={i} href={`/${kind}/${g.key}-${i + 1}`}>{i + 1}</Link>)}
          </nav>
        ))}
      </details>
    </>
  );
}
