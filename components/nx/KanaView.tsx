"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useLayoutEffect, useMemo, useRef, useState, type ReactNode } from "react";
import type { AuthorRow } from "@/lib/authors";
import { headText, KANA_GYO, type Head } from "@/lib/kanaIndex";
import type { Lite } from "@/lib/lite";
import { Line } from "./HubRows";
import { Cv } from "./parts";
import "./hub.css";

/**
 * 題名索引・著者一覧の1頁(2026-12-25 見直し案)。 行 → 1文字目 → 2文字目 → (多い所は)3文字目 を押すと、下の一覧がその音だけになる。
 * ★札はどれも「/titles/ka-3#くろ」へのリンク = 今までの頁のまま、共有も「戻る」も効く。 選んだ音は # に入れ、読んだ頁の中で絞る。
 *   札を押しても頁の位置は動かさない(scroll={false})= 札の段がその場に残り、下の一覧だけが替わる。
 * ★HTML には、その頁の全部の行へのリンクが入っている(検索エンジン用)。
 */
type Props = {
  kind: "titles" | "authors";
  at: string;
  page: number;
  pages: number;
  /** 行ごとの、頁が在るか */
  live: string[];
  /** この行の、頭の2文字の表(英数他は1文字) */
  table: Head[];
  /** この頁に在る、数の多い2文字の、3文字目の表 */
  deep: Record<string, Head[]>;
  keys: string[];
  /** 前の頁の終わりと、次の頁の始まりの字(同じ音が続いているかを見る) */
  edge: [string, string];
  titles?: Lite[];
  authors?: AuthorRow[];
  /** 見出し */
  children: ReactNode;
  /** 頁の終わり(パンくず) */
  foot: ReactNode;
};

let jump = false; // 「つづき」から来た時は、一覧の頭へ動かす
const hashOf = () => { try { return decodeURIComponent(location.hash.slice(1)); } catch { return ""; } };
const kata = (s: string) => (s === "数字" ? "0" : s === "そのほか" ? "~" : s.replace(/[ぁ-ゖ]/g, (c) => String.fromCharCode(c.charCodeAt(0) + 0x60)));

export default function KanaView({ kind, at, page, pages, live, table, deep, keys, edge, titles, authors, children, foot }: Props) {
  const [p, setP] = useState("");
  const top = useRef<HTMLElement>(null);
  const router = useRouter();
  const unit = kind === "titles" ? "作" : "人";
  const what = kind === "titles" ? "漫画" : "著者";
  const letters = useMemo(() => {
    const m = new Map<string, [number, number]>();
    for (const [h, n, pg] of table) {
      const e = m.get(h[0]);
      if (e) e[0] += n;
      else m.set(h[0], [n, pg]);
    }
    return m;
  }, [table]);
  /** その音の表の行 = [字, 数, 最初の頁] */
  const find = (h: string): Head | undefined => {
    const one = letters.get(h);
    return h.length > 2 ? deep[h.slice(0, 2)]?.find((x) => x[0] === h) : at !== "other" && h.length === 1 ? one && [h, one[0], one[1]] : table.find((x) => x[0] === h);
  };

  useLayoutEffect(() => {
    const read = () => setP(kata(hashOf()));
    read();
    addEventListener("popstate", read);
    return () => removeEventListener("popstate", read);
  }, []);
  // 絞り終わって、札の段の高さが決まってから動かす
  useLayoutEffect(() => {
    if (jump && p) { jump = false; top.current?.scrollIntoView(); }
  }, [p]);
  // 古いリンク(月ごとに頁がずれる)= 表に在って、この頁に無い音なら、在る頁へ送る
  const here = !p || keys.some((k) => k.startsWith(p));
  useEffect(() => {
    if (here) return;
    const h = find(p) ?? find(p.slice(0, 2));
    if (h && h[2] !== page) router.replace(`/${kind}/${at}-${h[2]}#${headText(h[0])}`, { scroll: false });
    else setP("");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [here]);

  const link = (h: string, pg: number, text: ReactNode, on: boolean) => (
    <Link
      key={h}
      href={`/${kind}/${at}-${pg}#${headText(h)}`}
      scroll={false}
      aria-current={on ? "true" : undefined}
      onClick={(e) => {
        if (pg !== page || e.metaKey || e.ctrlKey || e.shiftKey) return;
        e.preventDefault();
        history.pushState(null, "", `#${headText(h)}`);
        setP(h);
      }}
    >
      {text}
    </Link>
  );

  const first = (p || keys[0] || "").charAt(0);
  const two = p.slice(0, 2);
  const third = deep[two];
  const show = here ? keys.flatMap((k, i) => (k.startsWith(p) ? [i] : [])) : [];
  const total = p ? (find(p)?.[1] ?? show.length) : 0;
  const groups: { h: string; list: number[] }[] = [];
  for (const i of show) {
    const h = at === "other" ? keys[i] : keys[i].slice(0, 2);
    const g = groups.at(-1);
    if (g?.h === h) g.list.push(i);
    else groups.push({ h, list: [i] });
  }
  const more = !!p && edge[1].startsWith(p) && keys.at(-1)!.startsWith(p);
  const before = !!p && edge[0].startsWith(p) && keys[0].startsWith(p);
  const part = (d: number, text: ReactNode) => <Link href={`/${kind}/${at}-${page + d}#${headText(p)}`} scroll={false} className="more" onClick={() => { jump = true; }}>{text}</Link>;

  return (
    <div className="nx">
      <header className="ph">
        {children}
        <nav className="kn" aria-label="行">
          {KANA_GYO.map((g) => live.includes(g.key) && (
            <Link key={g.key} href={`/${kind}/${g.key}-1`} scroll={false} aria-current={g.key === at ? "true" : undefined} aria-label={g.label} className={g.has ? undefined : "az"}>{g.has ? headText(g.has[0]) : "英数"}</Link>
          ))}
        </nav>
        {at !== "other" && <nav className="kn k5" aria-label="1文字目">{[...letters].map(([h, [, pg]]) => link(h, pg, headText(h), h === first))}</nav>}
        <nav className="kt" aria-label={at === "other" ? "頭の字" : "2文字目まで"}>
          {table.filter(([h]) => at === "other" || h[0] === first).map(([h, n, pg]) => link(h, pg, <>{headText(h)}<small>{n.toLocaleString()}</small></>, h === (at === "other" ? p : two)))}
        </nav>
        {third && <nav className="ch k3" aria-label="3文字目まで">{link(two, find(two)?.[2] ?? page, "ぜんぶ", p === two)}{third.map(([h, n, pg]) => link(h, pg, <>{headText(h)}<small>{n.toLocaleString()}</small></>, h === p))}</nav>}
      </header>
      <section className="se t kl" ref={top}>
        {p ? (
          <h2>「{headText(p)}」で始まる{what} <small>{total.toLocaleString()}{unit}</small></h2>
        ) : (
          <h2>{KANA_GYO.find((g) => g.key === at)?.label}の{what} <small>{pages > 1 ? `${pages}ページのうち${page}ページめ` : `${keys.length.toLocaleString()}${unit}`}</small></h2>
        )}
        {before && part(-1, "前のページに、同じ音の続きがあります")}
        {groups.map(({ h, list }) => (
          <div key={h || "-"}>
            {!(p && h === two) && <h3 className="dc">{headText(h)} <small>{((h.length > 1 || at === "other" ? find(h)?.[1] : 0) || list.length).toLocaleString()}{unit}</small></h3>}
            {titles ? <div className="ls tls2">{list.map((i) => <Line key={titles[i].s} w={titles[i]} />)}</div> : authors && <People list={list.map((i) => authors[i])} />}
          </div>
        ))}
        {more && part(1, `「${headText(p)}」のつづきを見る`)}
      </section>
      {pages > 1 && !(p && more) && (
        <nav className="ch w pg" aria-label="一覧のページ">
          {page > 1 && <Link href={`/${kind}/${at}-${page - 1}`} rel="prev">← 前</Link>}
          {Array.from({ length: pages }, (_, i) => <Link key={i} href={`/${kind}/${at}-${i + 1}`} aria-current={i + 1 === page ? "page" : undefined}>{i + 1}</Link>)}
          {page < pages && <Link href={`/${kind}/${at}-${page + 1}`} rel="next">次 →</Link>}
        </nav>
      )}
      {foot}
    </div>
  );
}

/** 著者 = 作品の多い人は表紙つきの行(作品の多い順)、ほかは名前だけ(五十音の順) */
function People({ list }: { list: AuthorRow[] }) {
  const big = list.filter((a) => a.f).sort((a, b) => b.c - a.c);
  const rest = list.filter((a) => !a.f);
  return (
    <>
      {big.length > 0 && (
        <div className="ls">
          {big.map((a) => (
            <Link key={a.k} href={`/author/${a.k}`} className="mr">
              <b>{a.n}</b>
              <span className="fan">{a.f!.map((c, i) => <Cv key={c} c={c} t={a.n} cls={i > 2 ? "np" : ""} fan />)}</span>
              <small>{a.y}<br />{[`${a.c}作`, a.a && `${a.a}年〜`].filter(Boolean).join("・")}</small>
            </Link>
          ))}
        </div>
      )}
      {rest.length > 0 && <div className="nms">{rest.map((a) => <Link key={a.k} href={`/author/${a.k}`}>{a.n}<small>{a.c}</small></Link>)}</div>}
    </>
  );
}
