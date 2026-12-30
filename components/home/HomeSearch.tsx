"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import TypeAhead from "@/components/nx/TypeAhead";
import { Lens } from "@/components/nx/SearchZero";
import { useBigWindow } from "@/lib/useBigWindow";
import { warmSearch, warmSearchIdle } from "@/lib/warmSearch";

/** ホームの大きい検索窓(スマホ)。 PCは上の帯の窓を使う = ここは見えない(CSS)が、検索の準備(先読み)はどちらでもする。 */
export default function HomeSearch() {
  const router = useRouter();
  const ime = useRef(false);
  const win = useRef<HTMLFormElement>(null);
  const [word, setWord] = useState(""); // 打っている間だけ(下の候補)。 窓の中身は form が持つ
  useBigWindow(win);
  useEffect(() => {
    warmSearchIdle();
    router.prefetch("/browse");
  }, [router]);
  return (
    <form
      ref={win}
      className="ho-q"
      role="search"
      action="/browse"
      onSubmit={(e) => {
        e.preventDefault();
        if (ime.current) return; // 変換の確定の Enter では送らない
        const q = String(new FormData(e.currentTarget).get("q") ?? "").trim();
        setWord("");
        router.push(q ? `/browse?q=${encodeURIComponent(q)}` : "/browse");
      }}
    >
      <Lens />
      <input
        type="search"
        name="q"
        className="d3-plain"
        enterKeyHint="search"
        autoComplete="off"
        placeholder="題名・作者・話の中身"
        aria-label="題名・作者・話の中身で漫画を探す"
        onFocus={warmSearch}
        onChange={(e) => setWord(e.target.value)}
        onCompositionStart={() => { ime.current = true; }}
        onCompositionEnd={() => { setTimeout(() => { ime.current = false; }, 0); }}
      />
      <button type="submit">探す</button>
      <TypeAhead word={word} box={win} onAll={() => { ime.current = false; win.current?.requestSubmit(); }} onClose={() => setWord("")} />
    </form>
  );
}
