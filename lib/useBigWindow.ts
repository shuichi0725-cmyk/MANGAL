import { useEffect, type RefObject } from "react";

/**
 * 頁の大きい検索窓(ホーム・検索・一覧表)が、上に固定した帯の下へ隠れたかどうかを、帯に伝える(2026-12-26 ユーザ採用)。
 * 隠れている間だけ、スマホの帯の「日本の漫画データベース」が、小さい検索窓に入れ替わる(components/site-header.css の [data-q="up"])。
 * ★SiteHeader の BIG に頁を足したら、その頁の窓でもこれを呼ぶ = 呼ばないと、下へ流した時に探す所が無くなる。
 */
export function useBigWindow(win: RefObject<HTMLElement | null>): void {
  useEffect(() => {
    const bar = document.getElementById("site-chrome");
    const el = win.current;
    if (!bar || !el) return;
    const io = new IntersectionObserver((seen) => { bar.dataset.q = seen[seen.length - 1].isIntersecting ? "" : "up"; }, { rootMargin: `-${bar.offsetHeight}px 0px 0px` });
    io.observe(el);
    return () => {
      io.disconnect();
      delete bar.dataset.q;
    };
  }, [win]);
}
