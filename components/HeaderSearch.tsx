"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { emptyFilterState, filtersFromSearchParams, filtersToSearchParams } from "@/lib/filters";

/** 上の帯の検索窓(2026-12-26)。 PCは全頁で唯一の窓・スマホは、大きい窓が在る頁(ホーム・検索・一覧表)では、その窓が上へ隠れている間だけ。
 *  ★ここは全頁で動く = 作品の索引に触らない(先読みは、ホーム = lib/warmSearch.ts・PCの左の柱 = FilterRail が受け持つ)。 */
export function HeaderForm({ value = "", hint = "題名・作者・話の中身", onSubmit, warm }: { value?: string; hint?: string; onSubmit?: (q: string) => void; warm?: () => void }) {
  const [v, setV] = useState(value);
  const ime = useRef(false);
  const input = useRef<HTMLInputElement>(null);
  useEffect(() => setV(value), [value]);
  return (
    <form
      className="sc-f"
      role="search"
      action="/browse"
      onSubmit={(e) => {
        if (!onSubmit) return; // JS の前 = 素のフォームとして送る
        e.preventDefault();
        if (ime.current) return; // 変換の確定の Enter では送らない
        if (!v.trim() && !value) return input.current?.focus(); // 空のまま虫めがねを押した = 打つ所へ
        input.current?.blur();
        onSubmit(v.trim());
      }}
    >
      <button type="submit" aria-label="探す">
        <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6" /><path d="M15 15l6 6" /></svg>
      </button>
      <input
        ref={input}
        type="search"
        name="q"
        className="d3-plain"
        enterKeyHint="search"
        autoComplete="off"
        placeholder=" "
        aria-label={`${hint}で漫画を探す`}
        value={v}
        onChange={(e) => setV(e.target.value)}
        onFocus={warm}
        onCompositionStart={() => { ime.current = true; }}
        onCompositionEnd={() => { setTimeout(() => { ime.current = false; }, 0); }}
      />
      {/* 窓の中の薄い字。 スマホは狭いので短い方 */}
      <span aria-hidden="true"><i>さがす</i><b>{hint}</b></span>
    </form>
  );
}

export default function HeaderSearch() {
  const path = usePathname();
  const router = useRouter();
  const sp = useSearchParams();
  // 検索と一覧表に居る時 = 今の絞り込みを残したまま、言葉だけ替える。 ほかの頁 = 検索へ
  const here = path === "/browse" || path === "/list";
  return (
    <HeaderForm
      value={here ? (sp.get("q") ?? "") : ""}
      hint={path === "/list" ? "題名・作者" : undefined} // 一覧表は、話の中身までは探さない
      warm={() => router.prefetch("/browse")}
      onSubmit={(q) => {
        if (!here) return router.push(q ? `/browse?q=${encodeURIComponent(q)}` : "/browse");
        const qs = filtersToSearchParams({ ...emptyFilterState(), ...filtersFromSearchParams(sp), query: q }).toString();
        router.replace(qs ? `${path}?${qs}` : path, { scroll: false });
        window.scrollTo({ top: 0, behavior: "instant" }); // 下の方で言葉を替えた時も、結果の先頭から見せる
      }}
    />
  );
}
