"use client";

import { useEffect } from "react";

/** /guide#filter のように答えを指して来た時に、その答えを開く(閉じたままだと、問いの行だけが見える) */
export default function GuideOpen() {
  useEffect(() => {
    const show = () => {
      const d = document.getElementById(decodeURIComponent(location.hash.slice(1)));
      if (!(d instanceof HTMLDetailsElement) || d.open) return;
      d.open = true;
      d.scrollIntoView({ block: "start", behavior: "instant" });
    };
    show();
    addEventListener("hashchange", show);
    return () => removeEventListener("hashchange", show);
  }, []);
  return null;
}
