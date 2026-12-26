import { isoOf, tagOf, type HeroBook } from "@/lib/homeDays";
import { bigCover } from "@/lib/volCovers";
import { fullCover } from "@/lib/coverSlim";
import HeroLive from "./HeroLive";
import { mountHero, type HeroData } from "./heroMount";

const esc = (s: string) => s.replace(/[&<>"]/g, (c) => `&#${c.charCodeAt(0)};`);

/**
 * ホームの一番上 = 紹介文の一文を大きく縦に組んだ1冊(2026-12-26 見直し案の採用 = 案1)。
 * ★#ho8 の中は React に触らせない島: どの本になるかは見る人の日付とくじで決まる = 描いてから替えると、ちらつく。
 *   中の script(heroMount.ts)が最初の描画の前に本を選ぶ。 ここで書くのは、JS が無い時の既定の1冊。
 */
export default function Hero({ b, hero }: { b: number; hero: HeroBook[][] }) {
  const data: HeroData = { b, d: hero.map((l, i) => l.map((m) => ({ ...m, k: tagOf(m.k, isoOf(b + i)) }))) };
  const m = data.d[0][0];
  const url = `/manga/${m.s}${m.n ? `#v${m.n}` : ""}`;
  const html = `<div class="am" aria-hidden="true"><i></i><u></u></div>
<div class="g" style="--n:${m.l.length};--e:${m.e}"><a class="c" href="${url}"><img class="bg-white" alt="${esc(m.t)} 表紙" fetchpriority="high"><noscript><img class="bg-white" alt="${esc(m.t)} 表紙" src="${esc(bigCover(fullCover(m.c)) ?? "")}"></noscript><i class="tag">${esc(m.k)}</i></a>
<p class="w">${m.l.map((x, k) => `<span style="--k:${k}">${x.split(/(\d\d|[!?]{2})/).map((p, j) => (j % 2 ? `<b>${p}</b>` : esc(p))).join("")}</span>`).join("")}</p>
<div class="i" aria-live="polite"><div><h2 class="t">${esc(m.t)}</h2><p class="y">${esc(m.a)}　${esc(m.v)}</p></div><a class="go" href="${url}">どんな漫画？</a></div>
<div class="s"><p>今日の8冊</p><div></div></div></div>
<script type="application/json" id="ho8d">${JSON.stringify(data).replace(/</g, "\\u003c")}</script><script>(${mountHero.toString()})()</script>`;
  return (
    <>
      <div id="ho8" suppressHydrationWarning dangerouslySetInnerHTML={{ __html: html }} />
      <HeroLive />
    </>
  );
}
