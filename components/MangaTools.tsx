"use client";

import { type ComponentProps, useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import ShareMenu from "./ShareMenu";
import ShelveButton from "./ShelveButton";

type Place = "bar" | "book" | null;

/**
 * 作品頁の「しまう・共有」(2026-12-30 ユーザ採用 = 案A)。
 * 題名の右に置き、そこが上の帯の下へ隠れたら、手の届く所にもう1組出す(旧 = 読み終えた頃にはボタンが無かった)。
 *  - スマホ(1023pxまで = 帯がスマホの形の間)= 上の帯の中身が「題名・さがす・しまう・共有・メニュー」に入れ替わる。 題名を押すと一番上へ。
 *  - PC = 帯はそのまま。 画面についてくる左の本と店の下(MangaStage の .ms-dk)に出す。
 * ★帯の部品(SiteHeader)には何も足さない = ほかの頁のHTMLは変わらない。 見た目は manga-stage.css の「帯の入れ替え」。
 * ★2組の「しまう」の中身は useMyShelf が揃える。
 */
export default function MangaTools({ title, url, ...shelve }: { title: string; url: string } & ComponentProps<typeof ShelveButton>) {
  const box = useRef<HTMLDivElement>(null);
  const [place, setPlace] = useState<Place>(null);
  useEffect(() => {
    const el = box.current;
    const bar = document.getElementById("site-chrome");
    if (!el || !bar) return;
    const wide = matchMedia("(min-width: 1024px)");
    let up = false;
    const set = () => setPlace(up ? (wide.matches ? "book" : "bar") : null);
    const io = new IntersectionObserver((seen) => {
      const e = seen[seen.length - 1];
      up = !e.isIntersecting && e.boundingClientRect.top < bar.offsetHeight;
      set();
    }, { rootMargin: `-${bar.offsetHeight}px 0px 0px` });
    io.observe(el);
    wide.addEventListener("change", set);
    return () => {
      io.disconnect();
      wide.removeEventListener("change", set);
    };
  }, []);

  const pair = (
    <>
      <ShelveButton {...shelve} />
      <ShareMenu title={title} url={url} />
    </>
  );
  const to = place && document.querySelector(place === "bar" ? "#site-chrome .sc-in" : ".ms-dk");
  return (
    <div ref={box} className="ms-tl">
      {pair}
      {to &&
        createPortal(
          place === "bar" ? (
            <>
              <button type="button" className="sc-t" aria-label={`${title} — 一番上へ戻る`} onClick={() => window.scrollTo({ top: 0, behavior: "smooth" })}>
                <span>{title}</span>
              </button>
              <div className="sc-dk">{pair}</div>
            </>
          ) : (
            pair
          ),
          to,
        )}
    </div>
  );
}
