"use client";

import { useRef, useState } from "react";
import { useDismiss } from "@/lib/useDismiss";
import ShareButtons from "./ShareButtons";

/** 作品頁の題名の右の「共有」(2026-12-25)。 押すと下に ポスト・LINE・共有 が出る。
 *  ★深い位置に下げない(2026-09-15 ユーザ裁定)= 旧・情報欄の下から、題名の横へ上げた。 */
export default function ShareMenu({ title, url }: { title: string; url: string }) {
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  useDismiss(box, open, () => setOpen(false));
  return (
    <div ref={box}>
      <button type="button" className={`ms-tb${open ? " on" : ""}`} aria-expanded={open} onClick={() => setOpen((v) => !v)}>
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path d="M12 15V4M8 7.5L12 3.5l4 4M7 11H4.5v9.5h15V11H17" />
        </svg>
        共有
      </button>
      {open && (
        <div className="ms-pop">
          <ShareButtons title={title} url={url} className="ms-share" />
        </div>
      )}
    </div>
  );
}
