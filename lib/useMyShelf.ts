"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { STORAGE_KEY, type ShelfItem, loadShelf, saveShelf } from "./myShelf";

/** localStorage そのものへの参照も投げることがある(Safari のプライベート・Cookie 無効)= 触る所は全部包む。 */
function safeStorage(): Storage | null {
  try {
    return window.localStorage;
  } catch {
    return null;
  }
}

/** 同じ頁に「しまう」が2つ在る時(題名の横と上の帯)、片方で変えたらもう片方へ伝える。 storage イベントは別のタブにしか届かない */
const CHANGED = "mangal:shelf";

/**
 * マイ本棚の中身(端末保存)。★描画中には読まない = 水和後(useEffect)に読む。
 * サーバ描画と初回の水和は常に「空の棚・未読込」で一致させる(水和ずれ・空HTML型を踏まない)。
 * 別タブ(作品頁の「しまう」)で変わったら storage イベントで追従する。
 */
export function useMyShelf(): {
  items: ShelfItem[];
  /** 端末から読み終えたか(読む前に「空の棚」を出さないため) */
  ready: boolean;
  /** 直近の書き込みが端末に残ったか(false = この端末では保存できない) */
  persisted: boolean;
  update: (fn: (items: ShelfItem[]) => ShelfItem[]) => void;
} {
  const [items, setItems] = useState<ShelfItem[]>([]);
  const [ready, setReady] = useState(false);
  const [persisted, setPersisted] = useState(true);
  const ref = useRef<ShelfItem[]>([]);

  useEffect(() => {
    const read = () => {
      const s = loadShelf(safeStorage());
      ref.current = s;
      setItems(s);
    };
    read();
    setReady(true);
    const onStorage = (e: StorageEvent) => {
      if (e.key === null || e.key === STORAGE_KEY) read();
    };
    // ★端末から読み直さず、中身を受け取る = 保存できない端末でも揃う
    const onChanged = (e: Event) => {
      const [next, ok] = (e as CustomEvent<[ShelfItem[], boolean]>).detail;
      if (next === ref.current) return;
      ref.current = next;
      setItems(next);
      setPersisted(ok);
    };
    window.addEventListener("storage", onStorage);
    window.addEventListener(CHANGED, onChanged);
    return () => {
      window.removeEventListener("storage", onStorage);
      window.removeEventListener(CHANGED, onChanged);
    };
  }, []);

  const update = useCallback((fn: (items: ShelfItem[]) => ShelfItem[]) => {
    const next = fn(ref.current);
    if (next === ref.current) return;
    ref.current = next;
    setItems(next);
    const ok = saveShelf(safeStorage(), next);
    setPersisted(ok);
    window.dispatchEvent(new CustomEvent(CHANGED, { detail: [next, ok] }));
  }, []);

  return { items, ready, persisted, update };
}
