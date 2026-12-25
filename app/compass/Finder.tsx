"use client";

import { useDeferredValue, useEffect, useMemo, useRef, useState } from "react";
import { prewarmSearch, searchWithTiers } from "@/lib/clientSearch";
import type { MangaListItem } from "@/lib/schema";
import { isEligible, type Graph } from "./compass";
import { bookLine } from "./words";

/** 題名から始める = 真ん中に置く本を探す。 何も入れない間は、くじの12冊 */
export default function Finder({
  index,
  graph,
  onStart,
  onClose,
}: {
  /** 全件の索引(まだなら null) */
  index: MangaListItem[] | null;
  graph: Graph | null;
  onStart: (slug: string) => void;
  onClose: () => void;
}) {
  const [text, setText] = useState("");
  const q = useDeferredValue(text.trim());
  const input = useRef<HTMLInputElement>(null);
  useEffect(() => input.current?.focus({ preventScroll: true }), []);
  useEffect(() => {
    if (index) prewarmSearch(index);
  }, [index]);
  const lucky = useMemo(() => {
    const xs = graph?.items ?? [];
    return xs.length ? [...new Set(Array.from({ length: 12 }, () => xs[Math.floor(Math.random() * xs.length)]))] : [];
  }, [graph]);
  const found = useMemo(() => {
    if (!q || !index) return null;
    const tier = searchWithTiers(q, index);
    // 題名に近い順。 同じ近さなら、書影と紹介文のある本を先に
    const rank = (m: MangaListItem) => (tier.get(m.slug) ?? 9) * 2 + (isEligible(m) ? 0 : 1);
    return index.filter((m) => tier.has(m.slug)).sort((a, b) => rank(a) - rank(b));
  }, [q, index]);

  const books = (found ?? lucky).slice(0, 30);
  return (
    <div className="fd" role="dialog" aria-label="題名から始める">
      <div className="fq">
        <input
          ref={input}
          type="search"
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="好きな漫画の題名・作者"
          aria-label="題名・作者で探す"
          autoComplete="off"
          enterKeyHint="search"
        />
        <button type="button" aria-label="閉じる" onClick={onClose}>
          ✕
        </button>
      </div>
      <p role="status">{!index ? "準備中…" : q !== text.trim() ? "探しています…" : !found ? "題名を入れるか、下のくじから選んでください" : found.length ? "ここから旅を始めます" : "見つかりませんでした"}</p>
      <ul>
        {books.map((m) => (
          <li key={m.slug}>
            <button type="button" onClick={() => onStart(m.slug)}>
              {/* eslint-disable-next-line @next/next/no-img-element -- 外部CDN直リンク */}
              {m.cover ? <img src={m.cover} alt="" className="bg-white" loading="lazy" /> : <i />}
              <span>
                <b>{m.title}</b>
                <small>{bookLine(m)}</small>
              </span>
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
