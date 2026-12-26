import type { HeroBook } from "@/lib/homeDays";

/** b = 0日目の番号 / d = 日ごとの8冊(k は、その日に見る札の字) */
export type HeroData = { b: number; d: HeroBook[][] };

/**
 * 一番上の本 = 今日の8冊から、開くたびに1冊(2026-12-26 ユーザ承認)。 小さい表紙を押すと、その本に替わる(見ている間は自動で替えない)。
 *  - 作品の頁から戻った時は、さっきの本のまま。 新しく開いた時・読み込み直した時は、別の本。
 * ★2通りに使う関数:
 *   ①頁を開いた時 = Hero.tsx が文字にして HTML に埋め、最初の描画の前に走らせる(既定の本が一瞬見えてから替わる、を無くす)
 *   ②サイトの中から移って来た時 = HeroLive.tsx が呼ぶ(後から入れた HTML の中の script は走らないため)
 * ★だから、この関数の外の物(import した関数・定数)を使わない。 古い端末でも読める書き方にする(?. と ?? を使わない)。
 */
export function mountHero(): void {
  const box = document.getElementById("ho8");
  const raw = document.getElementById("ho8d");
  if (!box || !raw || box.getAttribute("data-on")) return;
  box.setAttribute("data-on", "1");

  const D: HeroData = JSON.parse(raw.textContent || "");
  const day = Math.floor((Date.now() + 324e5) / 864e5); // 日本時間の今日の番号
  const off = day - D.b;
  const set = D.d[((off % D.d.length) + D.d.length) % D.d.length];
  const old = off < 0 || off >= D.d.length; // 作った日から離れすぎた時は、「きょう発売」などと書けない

  // ===== どの本から始めるか =====
  let last = -1;
  try {
    const x = (localStorage.getItem("ho8") || "").split("/");
    if (+x[0] === day && +x[1] < set.length) last = +x[1];
  } catch (e) {}
  let at = Math.floor(Math.random() * (last < 0 ? set.length : set.length - 1));
  if (last >= 0 && at >= last) at = (at + 1) % set.length; // 前に出した本は続けて出さない
  let seed = Math.random();
  const nav = performance.getEntriesByType ? (performance.getEntriesByType("navigation")[0] as PerformanceNavigationTiming) : null;
  const again = document.readyState === "loading" && nav && nav.type === "reload";
  const kept = history.state && history.state.hm8;
  if (kept && !again && kept.d === day && set[kept.i]) {
    at = kept.i;
    seed = kept.s;
  }

  // ===== 描く =====
  const $ = (q: string) => box.querySelector(q) as HTMLElement;
  const url = (c: string, w: number) => (c.indexOf("http") === 0 ? c : "https://thumbnail.image.rakuten.co.jp/@0_mall/" + c + "?_ex=" + w + "x" + w);
  const row = $(".s div");
  const marks = set.map((m, i) => {
    const b = document.createElement("button");
    b.type = "button";
    b.title = m.t;
    b.setAttribute("aria-label", "『" + m.t + "』を大きく出す");
    const im = document.createElement("img");
    im.alt = "";
    im.className = "bg-white";
    im.src = url(m.c, 160);
    b.appendChild(im);
    b.onclick = () => pick(i);
    b.onpointerenter = () => {
      new Image().src = url(m.c, 600);
    };
    return b;
  });
  row.textContent = "";
  marks.forEach((b) => row.appendChild(b));

  const keep = () => {
    try {
      history.replaceState(Object.assign({}, history.state, { hm8: { d: day, i: at, s: seed } }), "");
      localStorage.setItem("ho8", day + "/" + at);
    } catch (e) {}
  };
  const show = (big: HTMLImageElement) => {
    const m = set[at];
    marks.forEach((b, i) => b.setAttribute("aria-pressed", String(i === at)));
    const im = $(".c img");
    big.alt = m.t + " 表紙";
    if (big !== im && im.parentNode) im.parentNode.replaceChild(big, im);
    $(".am i").style.backgroundImage = 'url("' + url(m.c, 160) + '")';
    $(".tag").textContent = m.k && old ? m.k.replace(/^.+発売$/, "新刊") : m.k;
    const g = $(".g");
    g.style.setProperty("--n", String(m.l.length));
    g.style.setProperty("--e", String(m.e));
    const w = $(".w");
    w.textContent = "";
    m.l.forEach((x, k) => {
      const s = document.createElement("span");
      s.style.setProperty("--k", String(k));
      // 半角の2文字(数字か !?)だけ、1文字の幅に横に並べる(lib/tategaki.ts との約束)
      x.split(/(\d\d|[!?]{2})/).forEach((p, j) => {
        if (p) s.appendChild(j % 2 ? document.createElement("b") : document.createTextNode(p));
        if (p && j % 2 && s.lastChild) s.lastChild.textContent = p;
      });
      w.appendChild(s);
    });
    const t = $(".t");
    t.textContent = m.t;
    t.setAttribute("data-l", m.t.length > 16 ? "4" : m.t.length > 12 ? "3" : m.t.length > 9 ? "2" : "1");
    $(".y").textContent = m.a + "　" + m.v;
    const to = "/manga/" + encodeURIComponent(m.s) + (m.n ? "#v" + m.n : "");
    box.querySelectorAll("a").forEach((a) => {
      a.setAttribute("href", to);
      a.setAttribute("aria-label", "『" + m.t + "』" + (a.className === "c" ? "のページ" : "はどんな漫画？"));
    });
    keep();
    box.dispatchEvent(new Event("ho8"));
  };
  const pick = (i: number) => {
    if (i === at) return;
    at = i;
    marks.forEach((b, k) => b.setAttribute("aria-pressed", String(k === i))); // 枠は、押した時にすぐ動かす
    // 表紙が届いてから、絵と字を一緒に替える(待つのは長くて0.7秒)
    const im = new Image();
    im.className = "bg-white in";
    let done = false;
    const go = () => {
      if (done || at !== i) return;
      done = true;
      box.classList.add("sw");
      show(im);
    };
    im.onload = im.onerror = go;
    im.src = url(set[i].c, 600);
    setTimeout(go, 700);
  };
  const first = $(".c img") as HTMLImageElement;
  first.src = url(set[at].c, 600);
  show(first);
}

/** この開き方の くじの種(戻った時に、下の並びも同じになるように使う) */
export function visitSeed(): number {
  const k = typeof history === "undefined" ? null : (history.state as { hm8?: { s?: number } } | null)?.hm8;
  return k?.s ?? Math.random();
}
