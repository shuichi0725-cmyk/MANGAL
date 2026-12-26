"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { useSearchParams } from "next/navigation";
import FilterPanel from "@/components/FilterPanel";
import ListTable from "@/components/nx/ListTable";
import { Lens } from "@/components/nx/SearchZero";
import { Share } from "@/components/nx/parts";
import {
  applyFilters,
  emptyFilterState,
  filtersFromSearchParams,
  filtersToSearchParams,
  type FilterState,
} from "@/lib/filters";

function activeCount(s: FilterState): number {
  const e = emptyFilterState() as Record<string, unknown>;
  let n = 0;
  for (const k of Object.keys(e)) {
    // ★"sortKey" は FilterState に存在しない旧名(2026-09-06 是正)。実際のキーは "sort" で、
    //   この continue は一度も発火せず並び順が「絞り込み1件」に数えられていた。
    //   /list は ?sort= が付いただけで ⚙フィルター(1) が点灯し「✕リセット」まで出るのに、
    //   並び順は上部チップが本物=対応するUIも表示の変化も無い幽霊条件になっていた。
    if (k === "sort") continue;
    if (JSON.stringify((s as Record<string, unknown>)[k]) !== JSON.stringify(e[k])) n++;
  }
  return n;
}
import type { ListBundle } from "@/lib/schema";
import { listRow, type ListRow } from "@/lib/listRow";
import { HEAD_SORTS, isSortId, SORTS, sortRows, type SortId } from "@/lib/listSort";
import { useBigWindow } from "@/lib/useBigWindow";
import { isFullIndexLoaded } from "@/lib/useMangaIndex";
import { useFilterPanelData } from "@/lib/useFilterPanelData";

/** 一覧表クライアント: 絞り込み=既存の多窓フィルター(トップと同じ)、並び順=表の見出しか、選ぶ欄。
 *  「完結×ジャンル×作者×開始が古い順」のような自由なAND合成が成立する。
 *  ★見た目は 2026-12-25 見直し案 14A(小さい表紙つき・横に動かさなくても読める表)。 */

// ★並べ替えは lib/listSort.ts に切り出し済み(2026-08-01)。
//   理由: 実索引に対するスナップショット試験(lib/searchSnapshot.test.ts)が
//   「本番と同じ並べ替え」を通せるようにするため。ここにコピーを持たない。

/** @param first 人気の順の、初めの40作(サーバ描画と同じ物)= 索引が届くまで、これを出しておく
 *  @param total 全作品の数 */
export default function ListClient({ data, first, total }: { data: ListBundle; first: ListRow[]; total: number }) {
  // ★初期stateはURLから同期で組む(2026-09-01: HomeClient d8eff7ce6 の移植)。
  //   旧= emptyFilterState()で初期化→mount effectでURL反映。ホームのサイドバー検索が
  //   SPA遷移(/list?q=)で着地すると索引が手元に在るため「q未適用の全件を絞込+ソートして
  //   一瞬描画→effectでqを当てて作り直し」= 全件二重計算+人気順一覧のフラッシュを毎回踏んでいた
  //   (MPA時代は索引到着がeffectより後で見えなかった穴)。useSearchParams は静的書き出しで
  //   Suspense境界までCSRに落ちる(app/list/page.tsx)ので、旧window.location初期化にあった
  //   水和不一致の芽も同時に消える。
  //   ★q は FilterState.query に写さない: filtersFromSearchParams は q を query にも写す(browse用)が、
  //   ここで消さないと検索+絞り込みの二重適用になり「?q=で着地するとフィルター(1)が立って0件」
  //   (2026-07-29 ユーザ報告=サイドバー検索全滅の根因。書き込み側 applyState の params.delete("q") と対)。
  const searchParams = useSearchParams();
  const stateFromParams = (sp: { get(k: string): string | null; toString(): string }): FilterState => {
    const patch = filtersFromSearchParams(sp as unknown as URLSearchParams);
    delete (patch as { query?: string }).query;
    // ★artBooks も落とす(2026-09-05): 一覧表は画集を扱わない(列が巻/著者/最新刊日の漫画専用表で
    //   state.artBooks を一度も読まない)。落とさないと ?artBooks=true 着地で「フィルター(1)」だけが
    //   立ち、対応するチップも表示の変化も無い幽霊条件になる。
    delete (patch as { artBooks?: boolean }).artBooks;
    return { ...emptyFilterState(), ...patch };
  };
  const win = useRef<HTMLFormElement>(null);
  useBigWindow(win);
  const [state, setState] = useState<FilterState>(() => stateFromParams(searchParams));
  const [open, setOpen] = useState(false);
  const [q, setQ] = useState(() => searchParams.get("q") ?? "");             // 確定済み検索語(=絞込に効く)
  const [qInput, setQInput] = useState(() => searchParams.get("q") ?? "");   // 入力中の文字(★ボタン/Enterまで検索しない 2026-07-11 ユーザ仕様)
  // ★URL変化(ホーム→/list?q=a→ホーム→/list?q=b のSPA再着地・back/forward)だけ組み直す。
  //   初回はuseState初期化と同内容なのでskip(同内容のsetStateでも参照が替わり67k絞込を払い直すため)。
  //   自前の history.replaceState 書き戻しも searchParams に映る(Next14.1+)ので、値が同じなら触らない。
  const spKey = searchParams.toString();
  const spInitRef = useRef(true);
  useEffect(() => {
    if (spInitRef.current) {
      spInitRef.current = false;
      return;
    }
    const uq = searchParams.get("q") ?? "";
    if (uq !== q) {
      setQ(uq);
      setQInput(uq);
    }
    const next = stateFromParams(searchParams);
    if (JSON.stringify(next) !== JSON.stringify(state)) setState(next);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [spKey]);
  // ★フィルタ変更をURLへ書き戻し(q/n/sと同機構。replaceで履歴を汚さない)
  const applyState = (next: FilterState) => {
    setState(next);
    const url = new URL(window.location.href);
    const params = filtersToSearchParams(next, url.searchParams);
    params.delete("q"); // qは別state管理(下のeffectが書く)
    if (q) params.set("q", q);
    window.history.replaceState(null, "", url.toString());
  };
  // ★q変更をURLへ書き戻し(replace=履歴を汚さない)。詳細→OS戻るで検索語が消えない(2026-07-10 ユーザ相談)
  useEffect(() => {
    const url = new URL(window.location.href);
    if (q) url.searchParams.set("q", q);
    else url.searchParams.delete("q");
    window.history.replaceState(null, "", url.toString());
  }, [q]);
  // ★既定=人気順(2026-07-11 ユーザ仕様: 検索前のデフォルトは人気順)
  // ★表示件数(n)/並び順(s)もURLから復元(2026-07-14 ユーザ報告「さらに表示→詳細→戻るで先頭に戻る」。qと同じ手法)
  const [sort, setSort] = useState<SortId>(() => {
    const v = searchParams.get("s");
    return isSortId(v) ? v : "popularity";
  });
  const [sortTouched, setSortTouched] = useState<boolean>(() => searchParams.has("s"));
  // ★初期表示=100件(2026-06-13 ユーザ裁定「初期100件くらいが丁度よい」。実装が200のままだった
  //   のを2026-07-29 ユーザ指摘で是正)
  const [limit, setLimit] = useState<number>(() => {
    const n = parseInt(searchParams.get("n") || "", 10);
    return Number.isFinite(n) && n > 100 ? n : 100;
  });
  useEffect(() => {
    const url = new URL(window.location.href);
    if (limit > 100) url.searchParams.set("n", String(limit));
    else url.searchParams.delete("n");
    if (sortTouched) url.searchParams.set("s", sort);
    else url.searchParams.delete("s");
    window.history.replaceState(null, "", url.toString());
  }, [limit, sort, sortTouched]);

  useEffect(() => {
    if (!open) return;
    // ★Escで閉じる(2026-09-06): 全画面/抽斗のモーダルは書影ライトボックスと同じ作法に揃える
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

  // ★著者50音リストはフィルター抽斗を開くまで作らない(2026-08-01)。
  //   一覧の FilterPanel は open の時だけマウントされるのに、旧実装は索引到着と同時に
  //   走っていた(67k件×著者を Map に畳んで日本語ソート。実測166ms)。抽斗を一度も開かない
  //   閲覧者はこの費用を丸ごと払わされ、しかも初期表示直後という一番効く瞬間に固まっていた。
  //   一度開いたら以後は manga 依存で保持する(開閉のたびに作り直さない)。
  const [filterUsed, setFilterUsed] = useState(false);
  useEffect(() => {
    if (open) setFilterUsed(true);
  }, [open]);
  // ★索引ロード・検索・著者50音は /browse と共通の配線(2026-09-06 lib/useFilterPanelData.ts)。
  //   同じ FilterPanel を2画面が別々に手配線して3回ズレた反省で1本化した。
  //   ここは検索語が FilterState でなく独立state(q)なので query に q を渡す。
  const {
    manga,
    indexLoading,
    needle,
    searchTiers,
    matchedSlugs,
    panelLoading,
    authorEntries: authors,
  } = useFilterPanelData({ query: q, authorsReady: filterUsed });
  const liveData = useMemo(() => ({ ...data, manga }), [data, manga]);
  const nActive = activeCount(state);

  // ★スクロール位置の復元(詳細→戻る): 遷移時にsessionStorageへ保存(下のLink onClick)→
  //   索引ロード後に復元。head先行(100件)→full到着で高さが伸びるため、目標に届くまで再試行し
  //   届いた時点(or full到着後)でキーを消す。
  useEffect(() => {
    if (indexLoading) return;
    const sv = sessionStorage.getItem("mangal-list-scroll");
    if (sv == null) return;
    const y = Number(sv);
    requestAnimationFrame(() => {
      window.scrollTo(0, y);
      if (Math.abs(window.scrollY - y) < 2 || manga.length > 250) {
        sessionStorage.removeItem("mangal-list-scroll");
      }
    });
  }, [indexLoading, manga]);

  const mags = useMemo(() => new Map(data.magazines.map((x) => [x.key, x.name])), [data.magazines]);
  // (検索の配線=prewarm/フル索引要求/alt再計算/一致集合 は useFilterPanelData に集約。
  //  トップと同じ本体(clientSearch)を使う統一は 2026-07-21、matchedSlugs の外出しは 2026-09-05)
  // ★検索時の既定=人気順(2026-07-05 ユーザ要望: 検索したら人気順で出る)。手動選択があればそれを尊重
  const effSort: SortId = needle && !sortTouched ? "popularity" : sort;
  const rows = useMemo(() => {
    let r = applyFilters(manga, state);
    if (searchTiers) {
      const hit = searchTiers;
      r = r.filter((m) => hit.has(m.slug));
    }
    return sortRows(r, effSort, searchTiers, sortTouched, (k) => mags.get(k) ?? k);
  }, [manga, state, searchTiers, effSort, sortTouched, mags]);
  const shown = useMemo(() => rows.slice(0, limit).map((m) => listRow(m, m.magazine ? mags.get(m.magazine) : null)), [rows, limit, mags]);
  const pick = (s: SortId) => { setSort(s); setSortTouched(true); };
  /** 索引が届く前で、まだ何も絞っていない */
  const early = indexLoading && !q && nActive === 0 && effSort === "popularity";
  // フル索引が届くまでは、検索も条件の絞り込みも暫定(head100件の中だけ)= 件数を出さない(「ミステリー 19作」→数秒後に3,844作)
  const unsure = (!!q.trim() || nActive > 0) && !isFullIndexLoaded();
  const count = early || (rows.length === manga.length && !isFullIndexLoaded()) ? total : rows.length;

  return (
    <>
      {/* ★PC(1024px から)では左の柱(FilterRail)が検索と絞り込みを持つので、窓と条件は隠す(2026-09-07 ユーザ「検索は左に1つ」) */}
      <form
        ref={win}
        className="tq"
        role="search"
        onSubmit={(e) => {
          e.preventDefault();
          setQ(qInput.trim());
        }}
      >
        <span>
          <Lens />
          <input
            type="search"
            className="d3-plain"
            enterKeyHint="search"
            autoComplete="off"
            aria-label="題名・よみ・著者で絞る"
            placeholder="題名・著者で絞る"
            value={qInput}
            onChange={(e) => {
              setQInput(e.target.value);
              if (e.target.value === "" && q) setQ(""); // 全消しは即解除(押し直し不要)
            }}
          />
          <button type="submit">検索</button>
        </span>
        <button type="button" className={nActive ? "set" : undefined} onClick={() => setOpen(true)}>条件{nActive > 0 && ` ${nActive}`}</button>
      </form>
      <div className="rs">
        <p>{unsure ? "探しています…" : <><b>{count.toLocaleString()}</b>作</>}</p>
        <Share title={`漫画一覧${q.trim() ? `「${q.trim()}」` : ""}${unsure ? "" : ` ${count.toLocaleString()}件`} - MANGAL`} />
        {nActive > 0 && <button type="button" className="tx1" onClick={() => applyState(emptyFilterState())}>条件をはずす</button>}
        <label>
          <span className="vh">並び順</span>
          <select className="d3-plain" value={effSort} onChange={(e) => pick(e.target.value as SortId)}>
            {SORTS.map((s) => <option key={s.id} value={s.id}>{s.label}</option>)}
            {HEAD_SORTS[effSort] && <option value={effSort}>{HEAD_SORTS[effSort]}</option>}
          </select>
        </label>
      </div>
      {(indexLoading && !early) || (unsure && !rows.length) ? (
        <p className="wait">{q.trim() ? "全部の作品から探しています…" : "作品データを読み込み中…"}</p>
      ) : (
        <ListTable rows={early ? first : shown} sort={effSort} onSort={pick} onOpen={() => sessionStorage.setItem("mangal-list-scroll", String(window.scrollY))} />
      )}
      {!indexLoading && !unsure && rows.length === 0 && <p className="le">見つかりませんでした。言葉を短くするか、条件を1つはずしてみてください。</p>}
      {rows.length > limit && <button type="button" className="more" onClick={() => setLimit((l) => l + 300)}>つづきを見る（あと{(rows.length - limit).toLocaleString()}作）</button>}

      {/* ── 条件の引き出し(検索の頁と同じ FilterPanel)。 ★画面の一番外(body)に出す = 頁の器の中だと、上の帯の下に隠れる ── */}
      {open && createPortal(
        <div className="fixed inset-0 z-50">
          {/* ★透過オーバーレイ(ユーザ裁定): 背景の一覧がうっすら見える=どこに居るか分かる */}
          <div className="absolute inset-0 bg-black/15" onClick={() => setOpen(false)} />
          <div
            role="dialog"
            aria-modal="true"
            aria-label="フィルター"
            className="absolute inset-y-0 right-0 w-[86%] max-w-sm overflow-y-auto border-l border-[var(--color-line)] bg-[var(--color-surface)]/80 p-4 shadow-2xl backdrop-blur-md"
          >
            <div className="mb-3 flex items-center justify-between">
              <p className="text-sm font-bold">フィルター</p>
              <div className="flex gap-2">
                {/* ★applyState を通す(2026-09-05): 旧 setState は state だけ消して URL を残したため、
                    解除したはずの ?genre=... が残り、リロード・共有・戻るで条件が復活していた */}
                <button type="button" onClick={() => applyState(emptyFilterState())} className="spring-press rounded-full border border-[var(--color-line)] px-3 py-1 text-[11px] text-ink/65">
                  リセット
                </button>
                <button type="button" onClick={() => setOpen(false)} className="spring-press rounded-full bg-ink px-3 py-1 text-[11px] font-bold text-white">
                  閉じる
                </button>
              </div>
            </div>
            <FilterPanel
              data={liveData}
              state={state}
              setState={applyState}
              authorEntries={authors}
              matchedSlugs={matchedSlugs}
              loading={panelLoading}
              showSort={false}
              showArtBooks={false}
            />
          </div>
        </div>,
        document.body,
      )}
    </>
  );
}
