import Link from "next/link";
import type { Zero } from "@/lib/browseZero";
import { Cv } from "./parts";
import "./search.css";

const LISTS = [["作者", "/authors"], ["雑誌", "/magazine"], ["年", "/year"], ["ジャンル", "/genre"], ["出版社", "/publisher"], ["題名の五十音", "/titles"], ["一覧表", "/list"]];

/** 検索の頁の、まだ何も探していない時(2026-12-25 見直し案 12A)。 ビルドの時の HTML にも、動き出した後にも同じ物を出す。
 *  全部ふつうのリンク = JS の前でも押せる。 */
export default function SearchZero({ zero }: { zero: Zero }) {
  return (
    <>
      <section className="se t sh1">
        <h1>日本の漫画から探す <small>{zero.total.toLocaleString()}作</small></h1>
        <p className="note"><a href="/guide#search">検索の使い方</a></p>
      </section>
      {zero.ex.length > 1 && (
        <section className="se">
          <h2>題名を忘れても、話の中身で探せます</h2>
          <div className="ex">
            {zero.ex.map(({ q, t, w }) => (
              <Link key={q} href={`/browse?q=${encodeURIComponent(q)}`} prefetch={false}>
                <Cv c={w.c} t={w.t} s={w.s} />
                <b>{t}</b>
                <small>「{q}」で探す</small>
              </Link>
            ))}
          </div>
        </section>
      )}
      <section className="se">
        <h2>長さで選ぶ</h2>
        <div className="tt">
          {zero.len.map((x) => (
            <Link key={x.k} href={`/browse?volume=${encodeURIComponent(x.k)}`} prefetch={false}>
              <span className="fan">{x.c.map((c) => <Cv key={c} c={c} t={x.t} />)}</span>
              <b>{x.t}<small>{x.n.toLocaleString()}作</small></b>
            </Link>
          ))}
        </div>
      </section>
      <section className="se">
        <h2>一覧から探す</h2>
        <div className="ch w">
          {LISTS.map(([t, h]) => <Link key={h} href={h}>{t}</Link>)}
        </div>
        <Link href="/browse?sort=popularity" className="more" prefetch={false}>全部の漫画を、人気の順に見る</Link>
      </section>
    </>
  );
}

/** 検索窓の虫めがね */
export const Lens = () => (
  <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5" /><path d="M15.5 15.5l5 5" /></svg>
);
