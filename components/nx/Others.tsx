import Link from "next/link";
import "./nx.css";

const LISTS: [string, string][] = [["magazine", "雑誌"], ["publisher", "出版社"], ["year", "年"], ["genre", "ジャンル"], ["authors", "作者"], ["titles", "題名の五十音"], ["list", "一覧表"]];
/** ほかの一覧の頁へ + パンくず */
export default function Others({ at }: { at: string }) {
  return (
    <>
      <section className="se">
        <h2>ほかの探し方</h2>
        <div className="ch w">{LISTS.filter(([k]) => k !== at).map(([k, t]) => <Link key={k} href={`/${k}`}>{t}</Link>)}</div>
      </section>
      <nav className="bc" aria-label="パンくず"><Link href="/">ホーム</Link> › {LISTS.find(([k]) => k === at)?.[1]}</nav>
    </>
  );
}
