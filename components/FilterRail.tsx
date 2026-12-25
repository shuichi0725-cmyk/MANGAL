"use client";

import { Suspense, useEffect, useMemo, useState } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import FilterPanel from "@/components/FilterPanel";
import { useFilterPanelData } from "@/lib/useFilterPanelData";
import { prewarmAlt } from "@/lib/clientSearch";
import { onFullIndex } from "@/lib/useMangaIndex";
import { useRailMasters } from "@/lib/useRailMasters";
import {
  emptyFilterState,
  filtersFromSearchParams,
  filtersToSearchParams,
  type FilterState,
} from "@/lib/filters";
import type { ListBundle } from "@/lib/schema";

/**
 * PC左レール = **検索窓 + 絞り込みパネル**(★2026-09-07 ユーザ指示)。
 *
 * ★経緯: 最初「一覧へ飛ぶリンク集(HomeSidebar)」を左に出したが、ユーザの求めていたものは
 *   **その右にあった絞り込みパネルそのもの**だった(「左が一覧検索になってる。これは一切いらない。
 *   写真の一覧検索の右の検索を全ページに出して」)。リンク集は撤去し、これに置き換える。
 *
 * ★状態は URL(?q= &genre= …)が source of truth。`filtersToSearchParams` /
 *   `filtersFromSearchParams` は既存の対称エンコーダをそのまま使う。
 *   - /browse・/list に居る時 = 同じパスへ replace(その場で絞り込みが効く。両画面とも
 *     URL 変化で state を組み直す配線が既にある)
 *   - それ以外の頁(漫画詳細・ジャンル面・過去ログ…)= /browse へ push(絞り込み結果へ移動)
 *
 * ★lg(1024px)未満では出さない = モバイルは従来の抽斗UIのまま(見た目完全不変)。
 * ★`useSearchParams()` を使うので **Suspense 必須**(静的書き出しではフォールバックがHTMLに焼かれる)。
 *   フォールバックは素のGETフォーム = JS前でも検索に飛べる([[browse_ssr_shell_and_seo]] の教訓)。
 */
/** ★レールに props で渡すのは**軽い2つだけ**(genres 1,199B + demographics 166B)。
 *  publishers(41,973B) / magazines(6,626B) は `/data/masters.json` からクライアント取得する
 *  = 全ルートの RSC ペイロードに載せない([[useRailMasters]] に経緯)。 */
export type RailMasters = Pick<ListBundle, "genres" | "demographics">;

/** ★レールの器(2026-09-21 ユーザ指摘「左の検索の上下スクロールが独立していない。操作性が悪すぎる」)。
 *
 *  旧= `sticky top-4` だけ。これだと **レールが画面より高い時に下端へ永久に到達できない**:
 *  sticky は上端で止まったまま頁と一緒に動かないので、はみ出した下側(出版社・連載誌・著者・
 *  並び順・条件をリセット)が視界の外に固定される。節を開けば更に伸びるので、開いた中身自体が
 *  読めない = 絞り込みの下半分が事実上使えなかった。
 *  併せて、共通ヘッダーが `sticky top-0 z-20`(実高 ~56px)なので top-4(16px)では
 *  **検索窓の上部がヘッダーの下に潜り込んでいた**。
 *
 *  新= レール自身を**独立したスクロール器**にする:
 *   - `top-16` = ヘッダー(~56px)の下に着地させる
 *   - `max-h-[calc(100dvh-5rem)]` = 画面高からヘッダー+下余白を引いた高さで頭打ち
 *     (max- なので短い時は空箱にならない)
 *   - `overflow-y-auto` = レールだけが縦に転がる。本文の縦位置は動かない
 *   - `overscroll-contain` = レール端まで来ても頁側へスクロールが連鎖しない(独立)
 *   - `overflow-x-hidden` + `-mx-1 px-1` = 内側の `-mx-1`(適用中の絞り込み)と
 *     検索窓の 3px 影を切らずに収める
 *  ★lg 未満は親 aside が `hidden` なのでモバイルは完全不変。
 *  ★FilterPanel の「適用中の絞り込み」(`sticky top-0`)は、この器が
 *    スクロールコンテナになることで**レールの上端に貼り付く**= 従来のヘッダー裏貼りより正しい。 */
const RAIL_BOX =
  "sticky top-[calc(var(--chrome-h)+0.5rem)] max-h-[calc(100dvh-var(--chrome-h)-1.5rem)] overflow-y-auto overflow-x-hidden overscroll-contain rail-scroll -mx-1 px-1 pb-4 space-y-3";

const CARD = "border-2 border-[var(--color-accent)] bg-[#050505] px-2.5 py-2 shadow-[3px_3px_0_rgba(217,248,67,0.14)]";
const BTN = "mt-2 w-full border-2 border-[var(--color-accent)] bg-[#050505] py-1.5 text-[12px] font-black text-[var(--color-accent)] transition active:scale-[0.97]";

/** 検索窓(ターミナル調)。action があるので JS 前/非JS でも飛べる。 */
function SearchCard({
  action,
  value,
  onChange,
  onSubmit,
}: {
  action: string;
  value: string;
  onChange?: (v: string) => void;
  onSubmit?: (e: React.FormEvent) => void;
}) {
  return (
    <form action={action} method="get" onSubmit={onSubmit}>
      <div className={`flex items-center gap-1.5 ${CARD}`}>
        <span className="shrink-0 text-[11px] font-bold text-[var(--color-accent)]" aria-hidden="true">
          mangal&gt;
        </span>
        <input
          type="search"
          name="q"
          defaultValue={onChange ? undefined : value}
          value={onChange ? value : undefined}
          onChange={onChange ? (e) => onChange(e.target.value) : undefined}
          placeholder="題名・よみ・著者…"
          aria-label="作品を検索"
          className="d3-plain min-w-0 flex-1 text-[13px] font-bold text-[var(--color-ink)] outline-none"
        />
        <span aria-hidden="true" className="d3-blink h-[13px] w-1.5 shrink-0 bg-[var(--color-accent)]" />
      </div>
      <button type="submit" className={BTN}>
        検索
      </button>
    </form>
  );
}

/** lg(1024px)以上か。★`hidden lg:block` は CSS で隠すだけでマウントは走るので、
 *  「見えないのに索引6.06MBを落として haystack を3.7秒前計算する」を止めるにはこれが要る。
 *  2026-08-01 に同型を一度潰している(HomeClient が FilterPanel を2つ常時マウントし、
 *  CSSで隠れている側の568msを毎回捨てていた)。同じ型なので同じ道具(matchMedia)で塞ぐ。 */
function useIsLg(): boolean {
  const [isLg, setIsLg] = useState(false);
  useEffect(() => {
    const mq = window.matchMedia("(min-width: 1024px)");
    const on = () => setIsLg(mq.matches);
    on();
    mq.addEventListener("change", on);
    return () => mq.removeEventListener("change", on);
  }, []);
  return isLg;
}

// ★module級フラグ: 頁遷移で RailInner が作り直されても onFullIndex を二重登録しない
//   (ホーム HeroD3 の `_hooked` と同型)。
let _altHooked = false;

/** 到着ウォームを許してよい回線か。★ホームの `warmSearchIdle`(HeroD3)と同じ節度:
 *  データセーバー / 2G では先読みしない(触れた時だけ読む)。 */
function useArrivalWarmAllowed(): boolean {
  const [ok, setOk] = useState(false);
  useEffect(() => {
    type NetInfo = { saveData?: boolean; effectiveType?: string };
    const conn = (navigator as { connection?: NetInfo }).connection;
    if (conn?.saveData || /2g/.test(conn?.effectiveType ?? "")) return;
    setOk(true);
  }, []);
  return ok;
}

function RailInner({ masters }: { masters: RailMasters }) {
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const router = useRouter();

  const key = searchParams.toString();
  const state = useMemo<FilterState>(
    () => ({ ...emptyFilterState(), ...filtersFromSearchParams(searchParams) }),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [key],
  );
  const [q, setQ] = useState(state.query);

  // ★行き先: 一覧表に居るならそのまま /list、それ以外は /browse(絞り込み結果の本拠地)
  const dest = pathname === "/list" ? "/list" : "/browse";
  const inPlace = pathname === "/browse" || pathname === "/list";

  // ★索引を要求してよい条件(2026-09-08 ユーザ指摘「全ページ検索になってキャッシュを何度も
  //   解凍していないか」→ 裁定「ホームと同じく到着で先読み」):
  //   ①lg未満 = レールは display:none。**何もしない**(見えないUIに費用を払わせない)。
  //      `hidden lg:block` はCSSだけなので、この matchMedia が無いとモバイルも
  //      6.06MB + haystack前計算(実機3,773ms)を払う。2026-08-01に潰した同型の再発。
  //   ②lg以上 = **到着で先読み**(ホーム HeroD3 の warmSearchIdle と同じ思想)。
  //      取得自体は fetchIndex が head→idleでfull、デコード8,000行刻み、
  //      haystack 500行刻み(clientSearch の FILL_CHUNK)なので初描画は汚さない。
  //   ③saveData / 2G だけは先読みを見送り、レールに触れた時に読む。
  //   ④/browse・/list・検索語ありは無条件(画面本体が索引を読む/利用者が検索している)。
  //   ※未取得の間もパネルは使える = チップは全部出て件数だけ伏せる(押せば /browse へ飛ぶ)。
  const isLg = useIsLg();
  const [touched, setTouched] = useState(false);
  const arrivalWarm = useArrivalWarmAllowed();
  const wantIndex = isLg && (inPlace || !!state.query || touched || arrivalWarm);
  // ★著者50音(実測166ms)は**触るまで作らない**(2026-09-08)。「著者(五十音)」の節は
  //   既定で畳まれており(Section は `{open && children}` = 閉じている間は描画もしない)、
  //   それなのに索引到着と同時に 69,241件×著者を畳んでソートしていた。
  //   /list は同じ理由で `authorsReady: filterUsed` にしてある(2026-08-01)。レールだけ
  //   渡し忘れていた= 見えない物のために払う、直前に潰したのと同じ型。
  //   ★/browse に居る時は、話の中身に当たった作品も数える(2026-12-25)= 真ん中の結果と件数がそろう。
  //     紹介文は頁の本体が読むので、ここで読み足す物は無い。
  const onBrowse = pathname === "/browse";
  const fp = useFilterPanelData({ query: state.query, enabled: wantIndex, authorsReady: touched, withCatch: onBrowse, story: onBrowse ? masters.genres : null });

  // ★出版社/連載誌マスタ(48.6KB)は静的JSONから1回だけ取る(2026-09-09)。
  //   レールが見えている時(isLg)だけ = モバイルは1バイトも払わない。
  //   未着の間は出版社/連載誌の節が空 = 両節とも既定で畳まれているので実害なし。
  const heavy = useRailMasters(isLg);

  // ★別名索引(manga-alt-index.json 1.35MB)も先読みする(2026-09-08 ユーザ裁定=B案)。
  //   旧: 「題名ヒット0」になって初めて取りに行くので、英題・通称で打った初回だけ
  //       実測1,636ms(Android)待たされていた。ホーム経由だけ HeroD3 が先読みして無症状。
  //   ★順序はホームと同じ「フル索引が揃ってから」= 初描画と帯域を奪い合わない。
  //   fetchAlt は冪等(_alt/_altInflight で二重取得を弾く)+ 正規化は8,000slug刻み。
  //   ※lg未満(レール休止)では走らない = モバイルは従来どおり遅延のまま。
  useEffect(() => {
    if (!wantIndex || _altHooked) return;
    _altHooked = true;
    onFullIndex(() => prewarmAlt());
  }, [wantIndex]);

  const go = (next: FilterState) => {
    const qs = filtersToSearchParams(next).toString();
    const url = qs ? `${dest}?${qs}` : dest;
    if (inPlace) router.replace(url, { scroll: false });
    else router.push(url);
  };

  return (
    <div
      className={RAIL_BOX}
      onFocusCapture={() => setTouched(true)}
      onPointerDownCapture={() => setTouched(true)}
    >
      <SearchCard
        action={dest}
        value={q}
        onChange={setQ}
        onSubmit={(e) => {
          e.preventDefault();
          go({ ...state, query: q.trim() });
        }}
      />
      <FilterPanel
        data={{ manga: fp.manga, artBooks: [], ...masters, ...heavy }}
        state={state}
        setState={go}
        authorEntries={fp.authorEntries}
        matchedSlugs={fp.matchedSlugs}
        loading={fp.panelLoading}
        showArtBooks={false}
        stickyTop="top-0"
      />
    </div>
  );
}

export default function FilterRail({ masters }: { masters: RailMasters }) {
  return (
    <aside className="hidden lg:block w-[260px] shrink-0">
      <Suspense
        fallback={
          <div className={RAIL_BOX}>
            <SearchCard action="/browse" value="" />
            <p className="text-[11px] text-ink/40">絞り込みを読み込み中…</p>
          </div>
        }
      >
        <RailInner masters={masters} />
      </Suspense>
    </aside>
  );
}
