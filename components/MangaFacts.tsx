import Link from "next/link";
import { Fragment, type ReactNode } from "react";
// ★見た目は専用CSSへ(Tailwind の新しいクラスを書くと全頁の共通CSSが変わる)。
import "./manga-facts.css";

export type FactLink = { name: string; href: string };

/**
 * 作品頁の基本情報欄 = 見出しと文字を細い線で区切った並び(2026-12-24 ユーザ裁定。 上の舞台「1+17」と同じ見た目)。
 * 旧 = 見本その2「D3 コマ割り」(2026-10-07〜。 枠・網点・斜めの2コマ)。
 * リンクの下線が羅針盤の糸の色 = 押した先も羅針盤の糸と同じ(作者の作品・同じ雑誌・同じ年・ジャンル・要素)。
 * ★SEO の約束: 文字・リンク先・リンクの本数は旧と同じ(出版年/著者/原作/その他/連載誌/出版社/分野/ジャンル/要素)。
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
  genres,
  elems,
  tail,
}: {
  year: FactLink;
  authors: FactLink[];
  originals: FactLink[];
  /** その他(監修・編集など)= 文字だけ(リンク無しは従来どおり) */
  credits: { role: string; names: string[] }[];
  publisher: FactLink;
  magazine: FactLink | null;
  demographic: FactLink | null;
  /** href 無し = マスタ外のジャンル(押せない) */
  genres: { name: string; href: string | null }[];
  elems: FactLink[];
  /** 同ジャンル検索・羅針盤マーク(作品頁が組む) */
  tail: ReactNode;
}) {
  const row = (cap: string, items: { name: string; href: string | null }[], cls = "") =>
    items.length > 0 && (
      <div key={cap} className={`mf-r ${cls}`}>
        <dt>{cap}</dt>
        <dd>
          {items.map((x, i) => (
            <Fragment key={i}>{x.href ? <Link href={x.href}>{x.name}</Link> : <span>{x.name}</span>}</Fragment>
          ))}
        </dd>
      </div>
    );
  return (
    <div className="mf">
      <dl>
        {row("著者", authors, "mf-c-au")}
        {row("原作", originals, "mf-c-au")}
        {credits.map((c) => row(c.role, c.names.map((name) => ({ name, href: null }))))}
        {row("出版年", [year], "mf-c-yr")}
        {magazine && row("連載誌", [magazine], "mf-c-mg")}
        {row("出版社", [publisher])}
        {demographic && row("分野", [demographic])}
        {row("ジャンル", genres, "mf-c-gn mf-w")}
        {row("要素", elems, "mf-c-el mf-w")}
      </dl>
      {tail && <div className="mf-btns">{tail}</div>}
    </div>
  );
}
