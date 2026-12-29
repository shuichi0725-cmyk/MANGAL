import { characterFor } from "./aiCharacters";
import { authorsPages } from "./authors";
import { jstTodayStr } from "./cornerData";
import { coverNg, homeData } from "./homeData";
import { mod } from "./homeDays";
import { realCover } from "./homeHero";
import { hubDefs } from "./hubs";
import { loadAiReviews, loadMangaListIndex, loadMasters } from "./loadData";
import { rankAxes } from "./ranking";
import type { ShelfPics } from "./rareShelf";
import { jstYm, loadShinkanMonth, sortedDays } from "./shinkanData";

/** 全頁に在る物(≡メニューとフッター)が、使う時に読む小さなファイル(/data/nx/menu.v2.json)の中身。 画面 = components/nx/MenuPanel.tsx・components/SiteFooter.tsx */
export type MenuData = {
  /** 数 = 作品と冊数・著者・雑誌・ジャンル・出版社・コーナーの点数。 since = 一番古い年のページ */
  n: Record<"works" | "vols" | "authors" | "magazines" | "genres" | "publishers" | "since" | "aizou" | "tokusou" | "color" | "art", number> & { /** 2026-12-29 から(その前の控えには無い) */ gappon?: number };
  /** 作った日(2026年12月26日) */
  u: string;
  /** 新刊の冊数(日付 → 冊数・作った日から来月の終わりまで) */
  d: Record<string, number>;
  /** 季ごとの、アニメになった漫画の数(今の季と次の季) */
  a: Record<string, number>;
  /** 0日目の番号。 日替わりの物は14日ぶん持ち、見ている人の日付で選ぶ(本番は週に1度しか作り直さない)。 中身はホームと同じ物 */
  b: number;
  /** 日替わり特集 = [題, 面の色, 濃い方の色, 表紙3枚] */
  f: ([title: string, a: string, x: string, covers: string[]] | null)[];
  /** 今日の一冊 = [名前, 何の人か, 表紙, ひとこと](3人のうち1人・日替わり) */
  p: ([who: string, job: string, cover: string, says: string] | null)[];
  /** AI書評 = 節の番号の小さい順。 [節, 課題図書, 表紙, 読んだAIの[顔, 色]] */
  l: [n: number, title: string, cover: string, ai: [face: string, color: string][]][];
  /** なんでもランキング = 巻数がいちばん多い連載の上位3つ [巻数, 表紙] */
  r: [vols: number, cover: string][];
  /** アニメの原作 = 季 → 表紙4枚。 y = 一番古い季の年 */
  s: Record<string, string[]>;
  y: number;
  /** いつもの本屋に無い棚 */
  k: ShelfPics;
};

/** お色気の作品と、仮の絵・肌の多い絵は使わない(どのページからも開く場所なので)= 絵の選び方はホームと同じ(lib/homeData.ts) */
export function menuData(): MenuData {
  const h = homeData();
  const list = loadMangaListIndex();
  const d: Record<string, number> = {};
  for (const ym of [jstYm(0), jstYm(1)]) {
    const m = loadShinkanMonth(ym);
    if (m) for (const k of sortedDays(m)) if (`${ym}-${k.padStart(2, "0")}` >= jstTodayStr()) d[`${ym}-${k.padStart(2, "0")}`] = m.days[k].length;
  }
  const reviews = new Map(loadAiReviews().map((x) => [x.setsu, x.reviews]));
  const ng = coverNg();
  return {
    n: {
      works: h.total,
      vols: h.vols,
      authors: authorsPages().gyo.reduce((s, g) => s + g.count, 0),
      magazines: hubDefs("magazine").length,
      genres: loadMasters().genres.length,
      publishers: hubDefs("publisher").length,
      since: Math.min(...hubDefs("year").map((x) => Number(x.key)).filter((y) => y > 0)),
      aizou: h.shelf.aizou[1],
      gappon: h.shelf.gappon[1],
      tokusou: h.shelf.tokusou[1],
      color: h.shelf.color[1],
      art: h.shelf.art[1],
    },
    u: jstTodayStr().replace(/^(\d+)-0?(\d+)-0?(\d+)$/, "$1年$2月$3日"),
    d,
    a: Object.fromEntries(h.anime.map((x) => [x.k, x.n])),
    b: h.b,
    f: h.feature.map((x) => (x ? [x.t, x.a, x.x, x.b.slice(0, 3).map((b) => b[2])] : null)),
    p: h.voices.map((v, i) => {
      const x = v[mod(h.b + i, v.length || 1)];
      return x ? [x.w, x.j, x.c, x.m] : null;
    }),
    l: h.league.map((x) => [x.n, x.t, x.c, (reviews.get(x.n) ?? []).map((r) => [characterFor(r.vendor).face, characterFor(r.vendor).color])]),
    // ★表彰台は本物の順位 = 出せない絵の本も飛ばさない(絵だけ空ける)
    r: rankAxes(list, Number(h.base.slice(0, 4)))[0].rows.slice(0, 3).map((x) => {
      const c = realCover(x.w.c);
      return [x.n ?? 0, c && ng[c] !== "k" && ng[c] !== "m" ? c : ""];
    }),
    s: Object.fromEntries(h.anime.map((x) => [x.k, x.b.slice(0, 4).map((b) => b[2])])),
    y: h.since,
    k: h.shelf,
  };
}
