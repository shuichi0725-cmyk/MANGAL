"use client";

import Link from "next/link";
import { type RefObject, useDeferredValue, useEffect, useMemo, useState } from "react";
import { onAltLoaded } from "@/lib/clientSearch";
import { liteOf, vols } from "@/lib/lite";
import type { MangaListItem } from "@/lib/schema";
import { suggest } from "@/lib/suggest";
import { useDismiss } from "@/lib/useDismiss";
import { isFullIndexLoaded, onIndexFailed, useMangaIndex } from "@/lib/useMangaIndex";
import { warmSearch } from "@/lib/warmSearch";
import { Cv } from "./parts";
import "./type-ahead.css";

/**
 * 大きい検索窓(ホーム・検索)の下に出す候補(2026-12-30 ユーザ採用)。 押すと、結果の頁を通らずに作品の頁へ。
 * 「探す」や Enter は今までどおり = 話の中身まで探した結果の頁。
 * ★全作品の一覧(約3.4MB)は、ここでは要求しない = 打った時に初めて読む(warmSearch)。 届くまでと、届かなかった時も、窓は今までどおり使える。
 */
export default function TypeAhead({ word, box, onAll, onClose }: {
  /** 打っている言葉。 空 = 出さない */
  word: string;
  /** 窓と候補を包む要素(外を押したら閉じる) */
  box: RefObject<HTMLElement | null>;
  onAll: () => void;
  onClose: () => void;
}) {
  const index = useMangaIndex({ enabled: false });
  const [alt, setAlt] = useState(0); // 別名の表が届いたら探し直す
  const [bad, setBad] = useState(false);
  useEffect(() => onAltLoaded(() => setAlt((n) => n + 1)), []);
  useEffect(() => onIndexFailed(() => setBad(true)), []);
  const on = !!word.trim();
  useEffect(() => {
    if (!on) return;
    setBad(false);
    warmSearch();
  }, [on]);
  useDismiss(box, on, onClose);

  const late = useDeferredValue(word);
  const full = index && isFullIndexLoaded() ? index : null;
  // eslint-disable-next-line react-hooks/exhaustive-deps -- alt = 別名の表が届いた印
  const hits = useMemo(() => (late.trim() && full ? suggest(late, full) : []), [late, full, alt]);

  // 文字盤が出ている間も、候補が文字盤の下に隠れない高さにする
  const [room, setRoom] = useState<number>();
  useEffect(() => {
    if (!on) return;
    const v = window.visualViewport;
    const fit = () => {
      const r = box.current?.getBoundingClientRect();
      if (r) setRoom(Math.max(150, Math.round((v ? v.offsetTop + v.height : innerHeight) - r.bottom - 12)));
    };
    fit();
    v?.addEventListener("resize", fit);
    window.addEventListener("scroll", fit, { passive: true });
    return () => {
      v?.removeEventListener("resize", fit);
      window.removeEventListener("scroll", fit);
    };
  }, [on, box]);

  if (!on || (bad && !full)) return null;
  return (
    <div className="sgs" style={{ maxHeight: room }}>
      {!full && <p role="status">候補を準備しています…</p>}
      {hits.length > 0 && (
        <ul aria-label="候補">
          {hits.map((m) => (
            <li key={m.slug}>
              {/* ★先読みしない = 1文字ごとに8頁ぶんの通信が出てしまう */}
              <Link href={`/manga/${m.slug}`} prefetch={false} onClick={onClose}>
                <Cv c={m.cover} t={m.title} />
                <span>
                  <b>{m.title}</b>
                  <small>{line(m)}</small>
                </span>
              </Link>
            </li>
          ))}
        </ul>
      )}
      <button type="button" className="all" onClick={onAll}>
        「{word.trim()}」を話の中身からも探す
      </button>
    </div>
  );
}

/** 作者と巻数。 数え方と言い方は、ほかの頁の札と同じ(lib/lite.ts) */
const line = (m: MangaListItem) => {
  const w = liteOf(m, { by: true, text: false });
  return [w.a, vols(w)].filter(Boolean).join("　");
};
