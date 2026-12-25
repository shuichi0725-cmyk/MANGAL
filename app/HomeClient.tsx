"use client";

import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import ArtBookCard from "@/components/ArtBookCard";
import CompassLink from "@/components/CompassLink";
import FilterPanel from "@/components/FilterPanel";
import { Book, Row, Seg, Share } from "@/components/nx/parts";
import { Conds, Suggest, Window } from "@/components/nx/SearchParts";
import SearchLab, { useLab } from "@/components/nx/SearchLab";
import SearchZero from "@/components/nx/SearchZero";
import { read, write } from "@/components/stageParts";
import Pager from "@/components/ui/Pager";
import type { Zero } from "@/lib/browseZero";
import {
  applyArtBookFilters,
  applyFilters,
  emptyFilterState,
  filterItems,
  filtersFromSearchParams,
  filtersToSearchParams,
  type FilterState,
} from "@/lib/filters";
import { liteOf, meta } from "@/lib/lite";
import { byStory, hitThemes, markStory } from "@/lib/storySearch";
import { isCatchLoaded, isFullIndexLoaded } from "@/lib/useMangaIndex";
import { useFilterPanelData } from "@/lib/useFilterPanelData";
import type { ArtBook, IndexSummary, ListBundle, MangaListItem } from "@/lib/schema";

type Props = {
  data: ListBundle;
  /** ビルド時に数えた総数(全件の索引が届くまで「全100件」と嘘をつかないため) */
  summary?: IndexSummary | null;
  /** まだ何も探していない時の中身 */
  zero: Zero;
};

const PAGE_SIZE = 100;
/** 題名・作者と、話の中身の両方に当たった時に、それぞれ先に見せる数 */
const HEAD = 20;
const VIEW_KEY = "mangal-search-view";
const NONE: MangaListItem[] = [];

/**
 * 検索(/browse・2026-12-25 見直し案 12A)。
 * 題名・作者に当たる作品を先に、話の中身(紹介文と要素)に当たる作品をその下に、分けて出す。
 *
 * ★URL(?q= と絞り込み・?page=)が正本 = リロード・共有・戻るで元に戻る。 ?in=title / ?in=story = その片方だけを全部見る。
 * ★何も探していない時は SearchZero(話の中身の例・長さ・一覧)。 並べて見るのは「全部の漫画を、人気の順に見る」から。
 * ★スマホの窓と条件の札 = components/nx/SearchParts.tsx。 PC(1024px から)は左の柱(components/FilterRail.tsx)が受け持つ。
 */
export default function HomeClient({ data, summary, zero }: Props) {
  const searchParams = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  // ★最初の状態は URL から同期で組む(2026-08-31)= ホームから来た時に、絞り込む前の全件を一瞬描かない。
  const [state, setState] = useState(() => ({ ...emptyFilterState(), ...filtersFromSearchParams(searchParams) }));
  const [open, setOpen] = useState(false);
  // ★全部入りのフィルターは、左の柱が出ない幅だけで作る(件数の計算が重いので、見えない所のために払わない 2026-08-01)。
  const [wide, setWide] = useState(true);
  useEffect(() => {
    const mq = window.matchMedia("(min-width: 1024px)");
    const apply = () => setWide(mq.matches);
    apply();
    mq.addEventListener("change", apply);
    return () => mq.removeEventListener("change", apply);
  }, []);
  const [view, setView] = useState<"li" | "gr">("li");
  useEffect(() => {
    if (read(VIEW_KEY) === "gr") setView("gr");
  }, []);
  const top = useRef<HTMLDivElement>(null);

  // 絞り込みの署名。 ページ送りだけの変化では組み直さない。
  const filterKey = useMemo(() => {
    const p = new URLSearchParams(searchParams.toString());
    p.delete("page");
    p.delete("in");
    return p.toString();
  }, [searchParams]);
  const first = useRef(true);
  useEffect(() => {
    if (first.current) {
      first.current = false; // 最初は上の useState が同じ URL から組んだ直後
      return;
    }
    setState({ ...emptyFilterState(), ...filtersFromSearchParams(searchParams) });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [filterKey]);

  // 全部入りのフィルターを開いている間は、後ろを止める(Esc で閉じる)
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(false);
    };
    document.addEventListener("keydown", onKey);
    const prev = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", onKey);
      document.body.style.overflow = prev;
    };
  }, [open]);

  const { manga, indexLoading, hasQuery, needle, searchTiers, storyHits, failed, retry, matchedSlugs, searchPending, panelLoading, authorEntries } = useFilterPanelData({
    query: state.query,
    withCatch: true,
    authorsReady: open,
    story: data.genres,
  });
  const showArt = state.artBooks;
  const live = useMemo(() => ({ ...data, manga }), [data, manga]);
  const lab = useLab();

  // ===== 題名・作者に当たる作品(探す言葉が無い時は、絞り込みに合う全部) =====
  const titleSlugs = useMemo(() => (searchTiers ? new Set(searchTiers.keys()) : null), [searchTiers]);
  /** 近い題名しか見つからなかった(打ち間違いの救済) */
  const near = !!searchTiers?.size && Math.min(...searchTiers.values()) === 5;
  const listA = useMemo(() => {
    let out = applyFilters(manga, state, titleSlugs);
    // 並び順が標準のままなら、一致の強い順(完全一致→前方→部分→作者→ローマ字)
    if (searchTiers && state.sort === "default") out = [...out].sort((a, b) => (searchTiers.get(a.slug) ?? 9) - (searchTiers.get(b.slug) ?? 9));
    return lab.pass ? out.filter(lab.pass) : out;
  }, [manga, state, titleSlugs, searchTiers, lab.pass]);
  // ===== 話の中身に当たる作品 =====
  const listB = useMemo(() => {
    if (!storyHits?.size) return NONE;
    const only = new Set([...storyHits.keys()].filter((s) => !titleSlugs?.has(s)));
    const out = state.sort === "default" ? byStory(storyHits, filterItems(manga, state, only)) : applyFilters(manga, state, only);
    return lab.pass ? out.filter(lab.pass) : out;
  }, [storyHits, titleSlugs, manga, state, lab.pass]);
  const listArt = useMemo(() => (showArt ? applyArtBookFilters(data.artBooks, state) : []), [showArt, data.artBooks, state]);

  // ===== どちらを・何ページ目を見ているか =====
  const inn = searchParams.get("in");
  const both = hasQuery && listA.length > 0 && listB.length > 0;
  const only = both && (inn === "title" || inn === "story") ? inn : null;
  // ★話の中身を数え終わるまでは、題名の側を「先に20作+全部見る」の形で出しておく(届いてから 100作→20作 に縮んだり、見出しが割り込んだりすると、押そうとした所がずれる)
  const telling = hasQuery && !showArt && storyHits === null && !failed;
  const hold = telling && !inn && !searchParams.get("page");
  const paged: (MangaListItem | ArtBook)[] | null = showArt ? listArt : hold || (both && !only) ? null : only === "story" || (hasQuery && !listA.length) ? listB : listA;
  const pages = paged ? Math.max(1, Math.ceil(paged.length / PAGE_SIZE)) : 1;
  const page = Math.min(Math.max(1, Number(searchParams.get("page")) || 1), pages);
  const cut = <T,>(l: T[]) => (paged ? l.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE) : l.slice(0, HEAD));

  const idle = !showArt && !lab.pass && !hasQuery && filtersToSearchParams(state).toString() === "" && !searchParams.get("page");
  const waiting = !showArt && (indexLoading || (hasQuery ? (!listA.length && !listB.length && searchPending) || (telling && (!listA.length || near || inn === "story")) : !isFullIndexLoaded()));
  const total = showArt ? listArt.length : listA.length + listB.length;

  const go = (p: URLSearchParams, scroll = true) => {
    const qs = p.toString();
    router.replace(qs ? `${pathname}?${qs}` : pathname, { scroll: false });
    if (scroll) top.current?.scrollIntoView({ behavior: "instant", block: "start" });
  };
  const apply = (next: FilterState) => {
    setState(next);
    const p = filtersToSearchParams(next, new URLSearchParams(searchParams.toString()));
    p.delete("page");
    p.delete("in");
    go(p);
  };
  const goPage = (n: number) => {
    const p = new URLSearchParams(searchParams.toString());
    if (n <= 1) p.delete("page");
    else p.set("page", String(n));
    go(p);
  };
  const inHref = (v: "title" | "story" | null) => {
    const p = new URLSearchParams(searchParams.toString());
    p.delete("page");
    p.delete("in");
    if (v) p.set("in", v);
    return `${pathname}?${p.toString()}`;
  };

  const q = state.query.trim();
  const cards = (l: MangaListItem[], story: boolean) => {
    const rows = cut(l).map((m) => ({ m, w: liteOf(m, { by: true }) }));
    if (view === "gr") return <div className="gr">{rows.map(({ m, w }) => <Book key={m.slug} w={w} sub={w.a} />)}</div>;
    return (
      <div className={story ? "ls story" : "ls"}>
        {rows.map(({ m, w }) => {
          const tag = story ? hitThemes(m, q) : [];
          return (
            <Row
              key={m.slug}
              w={w}
              title={<>{m.title}{m.subtitle && <small>{m.subtitle}</small>}</>}
              sub={[w.a, meta(w, false)].filter(Boolean).join("・")}
              why={tag.length ? `要素「${tag.slice(0, 3).join("」「")}」` : undefined}
              text={story && w.p ? markStory(w.p, q).map((x, i) => (x.on ? <mark key={i}>{x.t}</mark> : x.t)) : !w.p && !isCatchLoaded() ? <i className="soon" /> : undefined}
            />
          );
        })}
      </div>
    );
  };
  const A = listA.length > 0 && only !== "story" && (
    <div key="a">
      {hasQuery && (
        <h2 className="dc">{near ? `題名が「${q}」に近い` : "題名・作者が合う"} {listA.length.toLocaleString()}作{only && <Link href={inHref(null)} replace className="bk1">話の中身も見る</Link>}</h2>
      )}
      {cards(listA, false)}
      {!paged && listA.length > HEAD && <Link href={inHref("title")} className="more">題名・作者が合う{listA.length.toLocaleString()}作を、全部見る</Link>}
    </div>
  );
  const B = listB.length > 0 && only !== "title" && (
    <div key="b">
      <h2 className="dc">話の中に「{q}」がある {listB.length.toLocaleString()}作{only && <Link href={inHref(null)} replace className="bk1">題名・作者も見る</Link>}</h2>
      {cards(listB, true)}
      {!paged && listB.length > HEAD && <Link href={inHref("story")} className="more">話の中にある{listB.length.toLocaleString()}作を、全部見る</Link>}
    </div>
  );
  const lead = listA[0] && !near ? listA[0] : (listB[0] ?? listA[0]);

  return (
    <div className="nx sx">
      <div ref={top} style={{ scrollMarginTop: "var(--chrome-h)" }} />
      <div className="qb">
        <Window value={state.query} onSubmit={(v) => apply({ ...state, query: v })} />
        {!showArt && <Conds data={data} manga={manga} state={state} slugs={matchedSlugs} set={apply} more={() => setOpen(true)} loading={panelLoading} />}
      </div>
      {idle ? (
        <SearchZero zero={zero} />
      ) : (
        <section className="se t res">
          {hasQuery && !showArt && !indexLoading && <Suggest q={q} hits={listA} manga={manga} data={data} />}
          {waiting ? (
            failed ? <Lost retry={retry}>作品のデータを読み込めませんでした。</Lost> : <p className="wait">{hasQuery ? `検索しています…${summary?.total ? `(全${summary.total.toLocaleString()}作を照合中)` : ""}` : "作品データを読み込み中…"}</p>
          ) : (
            <>
              <div className="rs">
                <h1>
                  {q && <span>「{q}」</span>}
                  {showArt ? "画集 " : ""}{total.toLocaleString()}{showArt ? "冊" : "作"}
                  {!hasQuery && !showArt && (state.sort === "default" || state.sort === "popularity") && <small>人気の順</small>}
                  {searchPending && <small>まだ探しています…</small>}
                </h1>
                <Share title={`${q ? `漫画検索「${q}」` : "漫画を探す"} ${total.toLocaleString()}作 - MANGAL`} />
                {!showArt && <Seg label="見せ方" list={[["li", "話つき"], ["gr", "表紙だけ"]]} on={view} set={(v) => { setView(v); write(VIEW_KEY, v); }} />}
              </div>
              {showArt ? (
                <ul className="arts">{(cut(listArt) as ArtBook[]).map((a) => <li key={a.slug}><ArtBookCard artBook={a} /></li>)}</ul>
              ) : (
                <>
                  {near ? [B, A] : [A, B]}
                  {telling && <p className="note more1">話の中身も探しています…</p>}
                  {failed && hasQuery && <Lost retry={retry}>{total ? "" : "題名・作者では見つかりませんでした。"}話の中身は、読み込めなかったので探せていません。</Lost>}
                </>
              )}
              {total === 0 && !failed && <p className="le">見つかりませんでした。言葉を短くするか、条件を1つはずしてみてください。</p>}
              <Pager page={page} totalPages={pages} onChange={goPage} />
              {/* 羅針盤の入口 = 言葉で探した時だけ、いちばん上に出た作品から(2026-12-25) */}
              {hasQuery && !showArt && !searchPending && lead && (
                <CompassLink slug={lead.slug} title={`「${lead.title}」に近い漫画を、羅針盤でたどる`} note="いちばん上に出た作品から始まります" />
              )}
            </>
          )}
        </section>
      )}
      {lab.on && <SearchLab lab={lab} manga={manga} list={listA} />}
      {!wide && <Sheet open={open} close={() => setOpen(false)} n={total}><FilterPanel data={live} state={state} setState={apply} authorEntries={authorEntries} matchedSlugs={matchedSlugs} loading={panelLoading} /></Sheet>}
    </div>
  );
}

/** 電波が切れて、索引か紹介文が届かなかった時(「見つからない」と言い切らない) */
const Lost = ({ retry, children }: { retry: () => void; children: React.ReactNode }) => (
  <div className="lost">
    <p>{children}</p>
    <button type="button" className="b" onClick={retry}>もう一度読み込む</button>
  </div>
);

/** 左の柱が出ない幅の、全部入りのフィルター(全画面)。 ★画面の一番外(body)に出す = 頁の器の中だと、上の帯の下に隠れる。 */
function Sheet({ open, close, n, children }: { open: boolean; close: () => void; n: number; children: React.ReactNode }) {
  return createPortal(
    <div className={`lg:hidden fixed inset-0 z-50 transition-[opacity,visibility] duration-300 ${open ? "visible opacity-100" : "invisible opacity-0 pointer-events-none"}`} aria-hidden={!open}>
      <div
        role="dialog"
        aria-modal="true"
        aria-label="フィルター"
        className={`absolute inset-3 flex flex-col overflow-hidden rounded-[26px] border-4 border-white ring-1 ring-black/30 shadow-2xl backdrop-blur-sm origin-bottom transition-[transform,opacity] duration-300 ease-out ${open ? "scale-100 opacity-100" : "scale-90 opacity-0"}`}
        style={{ background: "color-mix(in srgb, var(--color-surface) 94%, transparent)" }}
      >
        <header className="flex items-center justify-between px-4 py-3 border-b border-[var(--color-line)] shrink-0">
          <h2 className="font-bold text-base">フィルター</h2>
          <a href="/guide#filter" className="ml-auto px-3 py-2 text-[13px] underline underline-offset-4">使い方</a>
          <button type="button" aria-label="閉じる" onClick={close} className="tactile-chip rounded-full w-9 h-9 flex items-center justify-center text-lg leading-none active:scale-90 transition">
            ✕
          </button>
        </header>
        {/* 閉じている間は中を作らない(件数の計算を払わない) */}
        <div className="flex-1 overflow-y-auto px-4 py-4 overscroll-contain">{open && children}</div>
        <div className="shrink-0 border-t border-[var(--color-line)] p-3">
          <button type="button" onClick={close} className="w-full rounded-card bg-[var(--color-accent)] text-[var(--color-on-accent)] font-semibold py-2.5 active:scale-[0.98] transition">
            結果を見る（{n.toLocaleString()}）
          </button>
        </div>
      </div>
    </div>,
    document.body,
  );
}
