"use client";

import dynamic from "next/dynamic";
import { useCallback, useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";

const load = () => import("./nx/MenuPanel");
// 中身が届くまでの一瞬も、押した手ごたえが出るよう先に幕を下ろす
const MenuPanel = dynamic(load, { ssr: false, loading: () => <div className="fixed inset-0 z-50 bg-[var(--color-paper)]" /> });

/** ≡メニュー(2026-12-25 見直し案 16A で作り直し。 旧 = 右から出る2列のタイル)。
 *  ★ここは全ページに載る = ボタンだけを置く。 中身(components/nx/MenuPanel.tsx・表紙・数)は、開いた時に読む。
 *  ★画面いっぱいなので、スマホの「戻る」でも閉じる = 開く時に履歴を1つ足す(メニューの中のリンクは、その1つを置き換えて進む)。 */
export default function SiteMenu() {
  const [open, setOpen] = useState(false);
  const btn = useRef<HTMLButtonElement>(null);
  const back = useRef(false);
  const show = () => {
    history.pushState({ ...history.state, menu: 1 }, "");
    setOpen(true);
  };
  const close = useCallback((leave?: boolean) => {
    setOpen(false);
    back.current = !leave;
    if (!leave && history.state?.menu) history.back(); // ほかのページへ進む時は、足した履歴をリンクが置き換える
  }, []);
  useEffect(() => {
    if (!open) {
      if (back.current) btn.current?.focus({ preventScroll: true });
      back.current = false;
      return;
    }
    const pop = () => {
      back.current = true;
      setOpen(false);
    };
    addEventListener("popstate", pop);
    return () => removeEventListener("popstate", pop);
  }, [open]);
  return (
    <>
      <button
        ref={btn}
        type="button"
        aria-label="メニュー"
        aria-haspopup="dialog"
        onPointerDown={load}
        onClick={show}
        className="spring-press flex flex-col items-center gap-0.5 active:scale-90"
      >
        <svg viewBox="0 0 24 24" aria-hidden="true" className="h-[18px] w-[18px]" style={{ stroke: "currentColor", fill: "none", strokeWidth: 2 }}>
          <path d="M4 6h16M4 12h16M4 18h16" />
        </svg>
        <span className="text-[9px] text-ink/55">メニュー</span>
      </button>
      {/* ★portal必須(2026-08-12実踏): 設置先の共通ヘッダーが backdrop-blur 持ち = 直下に描くと
          fixed がヘッダーの箱に閉じ込められ、ヘッダーより下が出ない。 body 直下へ逃がす。 */}
      {open && createPortal(<MenuPanel close={close} />, document.body)}
    </>
  );
}
