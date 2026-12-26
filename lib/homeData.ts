import fs from "node:fs";
import path from "node:path";
import { rng } from "@/app/compass/compass";
import { visibleSectionCount } from "./aiLeagueSchedule";
import { searchWithTiers, setAltIndex } from "./clientSearch";
import { adjacentSeasons, currentSeasonKey, seasonLabel, type AnimeSeasonsView } from "./animeSeason";
import { authorsPages } from "./authors";
import { jstTodayStr, loadAizoubanStock, loadColorEditions, loadSansedaiStock, loadTokushuDay, loadTokusoubanStock } from "./cornerData";
import { fit, okTitle } from "./fit";
import { dayNo, isoOf, seasonOn, shuffled, type Birthday, type Book, type FeatureDay, type HeroBook, type NewBook, type NewDay, type SeasonRow, type Voice } from "./homeDays";
import { heroDays, realCover, type CoverNg } from "./homeHero";
import { hubDefs } from "./hubs";
import { loadAiReviews, loadAltIndex, loadMangaListIndex, loadMasters } from "./loadData";
import { groupPicks } from "./monthPicks";
import { PERSONA_JOB, personaName, picksForDay } from "./sansedai";
import type { MangaListItem } from "./schema";
import { itemsInRange, listShinkanMonths } from "./shinkanData";
import type { ShinkanItem } from "./shinkanDates";
import { byStory, storySearch } from "./storySearch";
import type { ZenshuuView } from "./zenshuu";

/** ホームに入れる物を、作る日から14日ぶん用意する(server 専用)。 画面 = components/home/*。
 *  ★表紙が大きく出る所と、並びの先頭は fit(お色気・重い本を出さない)だけ。 どれを出すかは くじ(人気では選ばない)。 */
export const HOME_DAYS = 14;
/** 話の言葉(件数は検索の結果と同じ数え方) */
const WORDS = ["後宮", "タイムリープ", "料理", "将棋", "タヌキ"];

const readData = <T,>(name: string): T => JSON.parse(fs.readFileSync(path.join(process.cwd(), "data", name), "utf8")) as T;
/** 季の字(秋) */
const seasonName = (key: string): string => seasonLabel(key).slice(-1);

export type HomeData = {
  /** 作った日と、その日の番号(0日目) */
  base: string;
  b: number;
  hero: HeroBook[][];
  news: NewDay[];
  anime: SeasonRow[];
  feature: (FeatureDay | null)[];
  voices: Voice[][];
  birthday: (Birthday | null)[];
  /** 週末 = [週の番号, 本と巻数] */
  weekend: { w: number; b: [...Book, number][] }[];
  /** AI書評 = 節の番号の小さい順 */
  league: { n: number; t: string; c: string; ai: number }[];
  words: { q: string; n: number; b: Book[] }[];
  shelves: { t: string; n: string; h: string; c: string[] }[];
  doors: { t: string; n: string; h: string }[];
  any: string[];
  total: number;
  since: number;
};

/** 出さない表紙の一覧(無ければ空) */
export function coverNg(): CoverNg {
  try {
    return readData<CoverNg>("home-cover-ng.json");
  } catch {
    return {};
  }
}

export function homeData(base = jstTodayStr(), ng: CoverNg = coverNg()): HomeData {
  const list = loadMangaListIndex();
  const ix = new Map(list.map((m) => [m.slug, m]));
  const get = (s: string) => ix.get(s);
  const b0 = dayNo(base);
  const days = Array.from({ length: HOME_DAYS }, (_, i) => isoOf(b0 + i));
  const last = days[days.length - 1];
  const week = Math.floor(b0 / 7);
  /** 並べてよい表紙(仮の絵・肌の多い絵を除く。 小さい絵は、小さく出す所では使う) */
  const show = (m: MangaListItem | undefined, cover: string | null | undefined): string | null => {
    const c = m && fit(m) ? realCover(cover) : null;
    return c && (!ng[c] || ng[c] === "s") ? c : null;
  };
  const book = (m: MangaListItem | undefined): Book | null => {
    const c = m && show(m, m.cover);
    return m && c ? [m.slug, m.title, c] : null;
  };
  const books = (slugs: readonly string[], n = 99): Book[] => {
    const o: Book[] = [];
    for (const s of new Set(slugs)) {
      const b = o.length < n ? book(get(s)) : null;
      if (b) o.push(b);
    }
    return o;
  };

  // ===== 新刊 = 今日の前に4日ぶん・後ろに2日ぶんの発売日が要る =====
  const months = listShinkanMonths();
  const rows = months.length ? itemsInRange(isoOf(b0 - 20), isoOf(b0 + HOME_DAYS + 20)).filter((r) => r.items.length) : [];
  const out = new Map<string, ShinkanItem[]>(rows.map((r) => [r.date, r.items]));
  const from = rows.findIndex((r) => r.date >= base);
  const to = rows.filter((r) => r.date <= last).length;
  const news: NewDay[] = rows.slice(Math.max(0, (from < 0 ? rows.length : from) - 4), to + 2).map(({ date, items }) => {
    const known = items.filter((x) => ix.has(x[0]));
    const g = groupPicks(known.map((x) => ({ slug: x[0], title: x[2], authors: "", number: x[1], cover: x[3] })));
    // ★先に くじ、後から除く = 1冊除いても、ほかの本は入れ替わらない
    const b = shuffled(g, rng(`new ${date}`)).filter((x) => show(get(x.slug), x.cover)).slice(0, 8).map((x): NewBook => [x.slug, x.title, realCover(x.cover)!, x.vols ?? "", x.number]);
    return { d: date, n: known.length, g: g.length, b };
  });

  // ===== アニメ =====
  const V = readData<AnimeSeasonsView>("anime-seasons-view.json");
  const now = currentSeasonKey(V.order);
  const next = adjacentSeasons(V.order, now).next;
  const seasons = [now, next].filter((k): k is string => !!k);
  const seasonOf = (d: string) => seasonOn(seasons.map((k) => ({ k })), d).k;

  // ===== 特集 =====
  const tok = new Map(days.map((d) => [d, loadTokushuDay(d)]));

  const hero = heroDays(
    {
      get,
      anime: (d) => ({ name: seasonName(seasonOf(d)), slugs: [...new Set(V.seasons[seasonOf(d)].map((e) => e.slug))] }),
      out: (d) => out.get(d) ?? [],
      feature: (d) => (tok.get(d)?.items ?? []).map((x) => x[0]),
      rest: () => list.map((m) => m.slug),
      ng,
    },
    base,
    HOME_DAYS,
  );

  // ===== 今日の一冊(3人)・周年・週末・AI書評 =====
  const stock = loadSansedaiStock();
  const ann = JSON.parse(fs.readFileSync(path.join(process.cwd(), "public", "data", "anniversaries.json"), "utf8")) as Record<string, { s: string; y: number }[]>;
  const round = (n: number) => (n % 10 === 0 ? 0 : n % 5 === 0 ? 1 : 2);
  const short = list.filter((m) => m.status === "completed" && (m.max_edition_volumes ?? 0) >= 3 && (m.max_edition_volumes ?? 0) <= 5);
  const at = (iso: string) => Date.parse(`${iso}T03:00Z`);
  const reviews = loadAiReviews();
  const seen = reviews.filter((s) => s.setsu <= visibleSectionCount(at(base)));
  const soon = reviews.filter((s) => s.setsu > visibleSectionCount(at(base)) && s.setsu <= visibleSectionCount(at(last)));

  // ===== 棚と数 =====
  // ★版の題も見る: カラー版は、ページの題と違う題で売っている事がある
  const three = (l: { s: string; c?: string | null; t?: string | null }[], seed: string): string[] =>
    shuffled(l, rng(`${seed} ${week}`)).filter((x) => okTitle(x.t) && show(get(x.s), x.c)).slice(0, 3).map((x) => realCover(x.c)!);
  const aiz = loadAizoubanStock(), tks = loadTokusoubanStock(), col = Object.entries(loadColorEditions());
  const zen = readData<ZenshuuView>("zenshuu-view.json").collections;
  const genres = loadMasters().genres;
  setAltIndex(loadAltIndex());
  const years = hubDefs("year").map((d) => Number(d.key)).filter((y) => y > 0);

  return {
    base,
    b: b0,
    hero,
    news,
    anime: seasons.map((k) => ({ k, n: V.seasons[k].length, b: books(V.seasons[k].map((e) => e.slug)) })),
    feature: days.map((d) => {
      const t = tok.get(d);
      return t ? { t: t.t, n: t.n, a: t.c.a, x: t.c.d, b: books(t.items.map((x) => x[0]), 5) } : null;
    }),
    voices: days.map((_, i) =>
      picksForDay(stock, b0 + i).map((x) => ({ w: personaName(x.persona), j: PERSONA_JOB[personaName(x.persona)] ?? "", s: x.slug, t: x.title, c: realCover(x.cover) ?? "", m: x.comment })),
    ),
    birthday: days.map((d) => {
      const y = +d.slice(0, 4);
      const l = (ann[d.slice(5)] ?? []).filter((x) => y - x.y >= 5 && book(get(x.s))).sort((a, b) => round(y - a.y) - round(y - b.y) || a.y - b.y);
      const b = l.length ? book(get(l[0].s)) : null;
      return b ? { s: b[0], t: b[1], c: b[2], y: l[0].y } : null;
    }),
    weekend: [0, 1, 2].map((i) => ({ w: week + i, b: shuffled(short, rng(`weekend ${week + i}`)).filter((m) => book(m)).slice(0, 8).map((m) => [...book(m)!, m.max_edition_volumes!] as [...Book, number]) })),
    league: [...seen.sort((a, b) => b.setsu - a.setsu).slice(0, 1), ...soon.sort((a, b) => a.setsu - b.setsu)].map((s) => ({ n: s.setsu, t: s.title, c: realCover(get(s.slug)?.cover) ?? "", ai: s.reviews.length })),
    words: WORDS.map((q) => {
      // 件数 = 検索の頁の合計(題名・作者に当たる作品 + 話の中に在る作品)。 並べる表紙は、話に当たった物から
      const hit = storySearch(q, list, genres);
      const n = new Set([...searchWithTiers(q, list).keys(), ...hit.keys()]).size;
      return { q, n, b: books(byStory(hit, list.filter((m) => hit.has(m.slug))).map((m) => m.slug), 4) };
    }).filter((w) => w.n > 0),
    shelves: [
      { t: "愛蔵版・合本", n: `${aiz.length.toLocaleString()}点`, h: "/aizouban", c: three(aiz.map((x) => ({ s: x.s, c: x.c })), "aizou") },
      { t: "特装版・限定版", n: `${tks.length.toLocaleString()}点`, h: "/tokusouban", c: three(tks.map((x) => ({ s: x.s, c: x.c })), "tokusou") },
      { t: "カラー版", n: `${col.length.toLocaleString()}点`, h: "/color-manga", c: three(col.map(([s, e]) => ({ s, c: e.c, t: e.t })), "color") },
      { t: "作家の全集", n: `${zen.length}種`, h: `/zenshuu/${zen[0]?.key}`, c: zen.flatMap((z) => realCover(z.covers.find((c) => realCover(c))) ?? []).slice(0, 3) },
    ],
    doors: [
      { t: "著者", n: `${authorsPages().gyo.reduce((s, g) => s + g.count, 0).toLocaleString()}人`, h: "/authors" },
      { t: "雑誌", n: `${hubDefs("magazine").length}誌`, h: "/magazine" },
      { t: "年", n: `${Math.min(...years)}年から`, h: "/year" },
      { t: "ジャンル", n: `${genres.length}種類`, h: "/genre" },
      { t: "出版社", n: `${hubDefs("publisher").length}社`, h: "/publisher" },
      { t: "題名", n: "五十音", h: "/titles" },
    ],
    any: shuffled(list, rng(`any ${base}`)).filter((m) => m.catch && book(m)).slice(0, 60).map((m) => m.slug),
    total: list.length,
    since: Number(V.order[0].split("-")[0]),
  };
}
