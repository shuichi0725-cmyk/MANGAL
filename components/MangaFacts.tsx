import Link from "next/link";
import { Fragment } from "react";
// ★見た目は専用CSSへ(Tailwind の新しいクラスを書くと全頁の共通CSSが変わる)。
import "./manga-facts.css";

export type FactLink = { name: string; href: string };

/**
 * 作品頁の「作品の情報」= 見出しと文字を細い線で区切った升(2026-12-25 見直し案の採用)。
 * リンクの下線が羅針盤の糸の色 = 押した先も羅針盤の糸と同じ(作者の作品・同じ雑誌・同じ年)。
 * ★SEO の約束: 文字・リンク先・リンクの本数は旧と同じ。 ジャンルと要素のリンクは、あらすじの下の札(components/MangaStage.tsx の tags)。
 *   見た目は CSS だけ(サーバ描画・JS なし)。
 */
export default function MangaFacts({
  year,
  authors,
  originals,
  credits,
  publisher,
  magazine,
  demographic,
}: {
  year: FactLink;
  authors: FactLink[];
  originals: FactLink[];
  /** その他(監修・編集など)= 文字だけ(リンク無しは従来どおり) */
  credits: { role: string; names: string[] }[];
  publisher: FactLink;
  magazine: FactLink | null;
  demographic: FactLink | null;
}) {
  const rows: [string, { name: string; href?: string }[], string?][] = [
    ["著者", authors, "mf-c-au"],
    ["原作", originals, "mf-c-au"],
    ...credits.map((c) => [c.role, c.names.map((name) => ({ name }))] as [string, { name: string }[]]),
    ["連載誌", magazine ? [magazine] : [], "mf-c-mg"],
    ["出版社", [publisher]],
    ["刊行", [year], "mf-c-yr"],
    ["分野", demographic ? [demographic] : []],
  ];
  const cells = rows.filter(([, v]) => v.length > 0);
  // 人が多い升(短編集など)は横いっぱい。 2列の余りが1つなら、最後の升も横いっぱい
  const long = (v: unknown[]) => v.length > 5;
  const odd = cells.filter(([, v]) => !long(v)).length % 2;
  return (
    <dl className="mf" style={{ "--n": cells.length > 5 ? 3 : cells.length } as React.CSSProperties}>
      {cells.map(([cap, items, cls], k) => (
        <div key={cap} className={[cls, long(items) ? "mf-w" : odd && k === cells.length - 1 ? "mf-w1" : ""].filter(Boolean).join(" ") || undefined}>
          <dt>{cap}</dt>
          <dd>
            {items.map((x, i) => (
              <Fragment key={i}>{x.href ? <Link href={x.href}>{x.name}</Link> : <span>{x.name}</span>}</Fragment>
            ))}
          </dd>
        </div>
      ))}
    </dl>
  );
}
