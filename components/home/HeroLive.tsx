"use client";

import { useRouter } from "next/navigation";
import { useLayoutEffect } from "react";
import { mountHero } from "./heroMount";

/** 一番上の本の島(Hero.tsx の #ho8)を、サイト内の移動につなぐ。
 *  サイトの中から来た時は、ここで mountHero を走らせる(開いた時は HTML の中の script が先に走っている = 2回は走らない)。 */
export default function HeroLive() {
  const router = useRouter();
  useLayoutEffect(() => {
    mountHero();
    const box = document.getElementById("ho8") as HTMLElement;
    const warm = () => router.prefetch(box.querySelector(".go")!.getAttribute("href")!.split("#")[0]);
    const click = (e: MouseEvent) => {
      const a = (e.target as Element).closest("a");
      if (!a || e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
      e.preventDefault();
      router.push(a.getAttribute("href")!);
    };
    warm();
    box.addEventListener("ho8", warm);
    box.addEventListener("click", click);
    return () => {
      box.removeEventListener("ho8", warm);
      box.removeEventListener("click", click);
    };
  }, [router]);
  return null;
}
