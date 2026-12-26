import fs from "node:fs";
import path from "node:path";
import { visibleSectionCount } from "./aiLeagueSchedule";
import { adjacentSeasons, currentSeasonKey, type AnimeSeasonsView } from "./animeSeason";
import { authorsPages } from "./authors";
import { jstTodayStr, loadAizoubanStock, loadColorEditions, loadSansedaiStock, loadTokusoubanStock, loadTokushuDay } from "./cornerData";
import { slimCover } from "./coverSlim";
import { hubDefs } from "./hubs";
import { loadAiReviews, loadArtBooks, loadMangaListIndex, loadMasters } from "./loadData";
import { isTextCover } from "./monthPicks";
import { jstDayIndex, picksForDay } from "./sansedai";
import type { MangaListItem } from "./schema";
import { jstYm, loadShinkanMonth, sortedDays } from "./shinkanData";
import type { ZenshuuView } from "./zenshuu";

/** 全頁に在る物(≡メニューとフッター)が、使う時に読む小さなファイル(/data/nx/menu.v1.json)の中身。 画面 = components/nx/MenuPanel.tsx・components/SiteFooter.tsx */
export type MenuData = {
  /** 数 = 作品と冊数・著者・雑誌・ジャンル・出版社・コーナーの点数。 since = 一番古い年のページ */
  n: Record<"works" | "vols" | "authors" | "magazines" | "genres" | "publishers" | "since" | "aizou" | "tokusou" | "color" | "art", number>;
  /** 作った日(2026年12月26日) */
  u: string;
  /** 新刊の冊数(日付 → 冊数・作った日から来月の終わりまで) */
  d: Record<string, number>;
  /** 季ごとの、アニメになった漫画の数(今の季と次の季) */
  a: Record<string, number>;
  /** コーナーの表紙3枚(可変部) */
  c: Record<string, string[]>;
};

const readData = <T,>(name: string): T => JSON.parse(fs.readFileSync(path.join(process.cwd(), "data", name), "utf8")) as T;

export function menuData(): MenuData {
  const list = loadMangaListIndex();
  const ix = new Map(list.map((m) => [m.slug, m]));
  const used = new Set<string>();
  const vols = (m?: MangaListItem) => m?.max_edition_volumes ?? 0;
  /** 長く続いた作品から3冊。 ★絵は飾り = どのコーナーも別の作品にする。 お色気の作品は使わない(どのページからも開く場所なので) */
  const three = (items: { s: string; c?: string | null }[], sort = true): string[] => {
    const seen = new Set<string>();
    const ok = items.filter((x) => {
      const m = ix.get(x.s);
      if (!m || seen.has(x.s) || used.has(x.s) || isTextCover(x.c ?? null) || (m.genres ?? []).includes("ecchi")) return false;
      seen.add(x.s);
      return true;
    });
    if (sort) ok.sort((a, b) => vols(ix.get(b.s)) - vols(ix.get(a.s)));
    const got = ok.slice(0, 3);
    for (const x of got) used.add(x.s);
    return got.map((x) => slimCover(x.c!.replace(/_ex=\d+x\d+$/, "_ex=300x300"))!);
  };
  const own = (slugs: string[], sort?: boolean) => three(slugs.map((s) => ({ s, c: ix.get(s)?.cover })), sort);

  const d: Record<string, number> = {};
  for (const ym of [jstYm(0), jstYm(1)]) {
    const m = loadShinkanMonth(ym);
    if (m) for (const k of sortedDays(m)) if (`${ym}-${k.padStart(2, "0")}` >= jstTodayStr()) d[`${ym}-${k.padStart(2, "0")}`] = m.days[k].length;
  }
  const anime = readData<AnimeSeasonsView>("anime-seasons-view.json");
  const now = currentSeasonKey(anime.order);
  const next = adjacentSeasons(anime.order, now).next;
  const zen = readData<ZenshuuView>("zenshuu-view.json").collections;
  const aizou = loadAizoubanStock(), tokusou = loadTokusoubanStock(), color = Object.entries(loadColorEditions()), art = loadArtBooks();
  // 画集は、描いた人のいちばん長い漫画で並べる
  const byArtist = new Map<string, MangaListItem>();
  for (const m of list) for (const { name } of m.authors ?? []) if (vols(m) > vols(byArtist.get(name))) byArtist.set(name, m);
  return {
    n: {
      works: list.length,
      vols: list.reduce((a, m) => a + (m.total_volumes ?? 0), 0),
      authors: authorsPages().gyo.reduce((s, g) => s + g.count, 0),
      magazines: hubDefs("magazine").length,
      genres: loadMasters().genres.length,
      publishers: hubDefs("publisher").length,
      since: Math.min(...hubDefs("year").map((x) => Number(x.key)).filter((y) => y > 0)),
      aizou: aizou.length,
      tokusou: tokusou.length,
      color: color.length,
      art: art.length,
    },
    u: jstTodayStr().replace(/^(\d+)-0?(\d+)-0?(\d+)$/, "$1年$2月$3日"),
    d,
    a: Object.fromEntries([now, next].flatMap((k) => (k ? [[k, new Set(anime.seasons[k].map((e) => e.slug)).size]] : []))),
    c: {
      tokushu: own((loadTokushuDay(jstTodayStr())?.items ?? []).map((x) => x[0])),
      today: own([0, 1, 2].flatMap((k) => picksForDay(loadSansedaiStock(), jstDayIndex(k)).map((x) => x.slug)), false),
      league: own(loadAiReviews().filter((s) => s.setsu <= visibleSectionCount(Date.now())).map((s) => s.slug), false),
      color: three(color.map(([s, e]) => ({ s, c: e.c }))),
      anime: own(anime.seasons[now].map((e) => e.slug)),
      aizou: three(aizou.map((x) => ({ s: x.s, c: x.c }))),
      tokusou: three(tokusou.map((x) => ({ s: x.s, c: x.c }))),
      rank: own(list.map((m) => m.slug)),
      zen: zen.flatMap((z) => z.covers.find((c) => c) ?? []).slice(0, 3).map((c) => slimCover(c)!),
      art: three(art.map((x) => ({ s: byArtist.get(x.artist)?.slug ?? "", c: x.volumes.find((v) => v.cover_url)?.cover_url }))),
    },
  };
}
