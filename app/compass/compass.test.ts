import { describe, expect, it } from "vitest";
import type { MangaListItem } from "../../lib/schema";
import {
  authorLead,
  buildGraph,
  doorsOf,
  hasTags,
  HIDDEN_FULL,
  HIDDEN_W,
  komaCatchSize,
  komaNarration,
  komaTitleSize,
  komaVolumes,
  lottery,
  lotteryTop,
  NEAR_MIN,
  NO_TAGS,
  proxCounts,
  proxNear,
  regenreDoor,
  regenreLabel,
  RESUME_MAX_AGE_MS,
  resumeVerdict,
  RING_MAX,
  AUTHORS_MAX,
  rng,
  roundRanges,
  tagChips,
  wrapRound,
  type Door,
  type Graph,
  type Item,
} from "./compass";
import { pickTone, toneOrder, toneQ, TONES } from "./tones";
import { goOn, stepTo, trailUrl } from "./trip";
import { softTitle } from "./words";

function book(slug: string, o: Partial<MangaListItem> = {}): MangaListItem {
  return {
    slug,
    title: slug,
    title_kana: slug,
    cover: `https://example.test/${slug}.jpg`,
    catch: `${slug} のキャッチ`,
    year_started: 2000,
    year_ended: null,
    status: "ongoing",
    authors: [{ name: `作者-${slug}` }],
    original_authors: [],
    genres: [],
    themes: [],
    demographic: "shounen",
    publisher: "p",
    publishers: ["p"],
    total_volumes: 1,
    max_edition_volumes: 1,
    popularity: 100,
    ...o,
  } as MangaListItem;
}

const T = ["陰謀", "政治", "学園", "魔法", "料理"];
/** 束の本を [slug, 近さ] で(近い順) */
const inside = (g: Graph, d: Door | null | undefined) =>
  [...(d?.items ?? [])].sort((a, b) => b.score - a.score).map((x) => g.items[x.i].slug);
const doorOf = (g: Graph, c: MangaListItem, key: string, visited?: Set<string>) => {
  const { ring, more } = doorsOf(g, c, visited);
  return [...ring, ...more].find((d) => d.key === key) ?? null;
};
const score = (g: Graph, d: Door | null, slug: string) => d?.items.find((x) => g.items[x.i].slug === slug)?.score;

describe("逆引き表", () => {
  it("書影とキャッチの両方がある作品だけを対象にし、全作品は all で引ける", () => {
    const g = buildGraph([book("a"), book("no-cover", { cover: null }), book("no-catch", { catch: undefined })]);
    expect(g.items.map((m) => m.slug)).toEqual(["a"]);
    expect(g.all.has("no-cover")).toBe(true);
    expect(g.byAuthor.get("作者-no-cover")).toBeUndefined();
  });
});

describe("束の中身", () => {
  it("作者・雑誌・年・要素・ジャンルの束ができ、真ん中の本は入らない", () => {
    const c = book("c", { authors: [{ name: "A" }], magazine: "jump", year_started: 1999, themes: T.slice(0, 2), genres: ["action"] });
    const g = buildGraph([
      c,
      book("same-author", { authors: [{ name: "A" }] }),
      book("same-mag", { magazine: "jump", themes: ["陰謀"] }),
      book("same-year", { year_started: 1999, themes: ["政治"] }),
      book("same-genre", { genres: ["action"] }),
    ]);
    const { ring, more } = doorsOf(g, c);
    expect(more).toEqual([]);
    expect(ring.map((d) => d.key)).toEqual(["author:A", "mag:jump", "genre:action", "sim", "elem:陰謀", "elem:政治", "year:1999"]);
    expect(ring.every((d) => !d.items.some((x) => g.items[x.i].slug === "c"))).toBe(true);
    expect(inside(g, doorOf(g, c, "author:A"))).toEqual(["same-author"]);
    expect(inside(g, doorOf(g, c, "elem:陰謀"))).toEqual(["same-mag"]);
  });

  it("★雑誌・年は「共通の要素が1つ以上」の本だけ = 全部ではない印(cut)が付く", () => {
    const c = book("c", { magazine: "jump", year_started: 1999, themes: ["陰謀"] });
    const g = buildGraph([c, book("near", { magazine: "jump", year_started: 1999, themes: ["陰謀"] }), book("far", { magazine: "jump", year_started: 1999 })]);
    const mag = doorOf(g, c, "mag:jump");
    expect(inside(g, mag)).toEqual(["near"]);
    expect(mag?.cut).toBe(true);
    const all = buildGraph([c, book("near", { magazine: "jump", year_started: 1999, themes: ["陰謀"] })]);
    expect(doorOf(all, c, "mag:jump")?.cut).toBe(false);
  });

  it("★原作者も作者の束に入る(2026-11-14)= 相手の本では作画・原作のどちらに名前が在ってもつながり、真ん中の本で原作者なら lead=原作", () => {
    const c = book("c", { authors: [{ name: "作画A" }], original_authors: [{ name: "原作B" }] });
    const g = buildGraph([c, book("b1", { authors: [{ name: "別" }], original_authors: [{ name: "原作B" }] }), book("b2", { authors: [{ name: "原作B" }] })]);
    const d = doorOf(g, c, "author:原作B");
    expect(inside(g, d).sort()).toEqual(["b1", "b2"]);
    expect(d?.lead).toBe("原作");
    expect(authorLead(c, "作画A")).toBe("作者");
  });

  it("旅で通った本は束に入らない・空になった束は出さない", () => {
    const c = book("c", { authors: [{ name: "A" }] });
    const g = buildGraph([c, book("x", { authors: [{ name: "A" }] })]);
    expect(doorOf(g, c, "author:A")).not.toBeNull();
    expect(doorOf(g, c, "author:A", new Set(["c", "x"]))).toBeNull();
  });

  it("★要素・ジャンルの本が多い時は、真ん中の本のほかの要素・ジャンルに多く当てはまる順に段を下げ、NEAR_MIN 冊に届いた段で止める", () => {
    expect(NEAR_MIN).toBe(24);
    const c = book("c", { themes: ["魔法", "片思い", "修行"], genres: ["action", "fantasy"] });
    const near = Array.from({ length: 10 }, (_, i) => book(`n${i}`, { themes: ["魔法", "片思い", "修行"], genres: ["action", "fantasy"] }));
    const mid = Array.from({ length: 20 }, (_, i) => book(`m${i}`, { themes: ["魔法", "片思い"], genres: ["action"] }));
    const far = Array.from({ length: 40 }, (_, i) => book(`f${i}`, { themes: ["魔法"], genres: [] }));
    const g = buildGraph([c, ...near, ...mid, ...far]);
    const d = doorOf(g, c, "elem:魔法");
    // 段4(10冊)では届かない → 段2(20冊)まで下げて30冊で止める。 遠い本(段0)は入らない
    expect(d?.items.length).toBe(30);
    expect(d?.cut).toBe(true);
    expect(inside(g, d).some((s) => s.startsWith("f"))).toBe(false);
    // 24冊以下なら全部
    const small = buildGraph([c, ...near, ...far.slice(0, 5)]);
    const e = doorOf(small, c, "elem:魔法");
    expect(e?.items.length).toBe(15);
    expect(e?.cut).toBe(false);
  });

  it("★ジャンルが近い: 重なり75%以上 → 24冊に届かなければ60% → 50%", () => {
    const c = book("c", { genres: ["action", "fantasy", "horror", "drama"] });
    const g = buildGraph([
      c,
      book("all", { genres: ["action", "fantasy", "horror", "drama"] }),
      book("three", { genres: ["action", "fantasy", "horror"] }),
      book("half", { genres: ["action", "fantasy"] }),
      book("one", { genres: ["action"] }),
    ]);
    expect(inside(g, doorOf(g, c, "sim"))).toEqual(["all", "three", "half"]);
    const many = Array.from({ length: 24 }, (_, i) => book(`a${i}`, { genres: ["action", "fantasy", "horror", "drama"] }));
    const g2 = buildGraph([c, ...many, book("half", { genres: ["action", "fantasy"] })]);
    expect(doorOf(g2, c, "sim")?.items.length).toBe(24);
  });

  it("★要素が近い: 真ん中の要素が5つ未満なら出さない・要素2つ以下の本は候補にしない(少し一致するだけで重なり率が高くなる癖)", () => {
    const T5 = ["悲劇", "復讐", "旅", "剣劇", "神話"];
    const c = book("c", { themes: T5 });
    const g = buildGraph([c, book("big", { themes: T5.slice(0, 4) }), book("mid", { themes: ["悲劇", "復讐", "旅", "料理"] }), book("tiny", { themes: ["悲劇", "復讐"] })]);
    expect(inside(g, doorOf(g, c, "simel"))).toEqual(["big", "mid"]);
    const c4 = book("c4", { themes: T5.slice(0, 4) });
    expect(doorOf(buildGraph([c4, book("a", { themes: T5.slice(0, 4) })]), c4, "simel")).toBeNull();
  });
});

describe("束の輪の並び", () => {
  const T6 = ["悲劇", "復讐", "旅", "剣劇", "神話", "哲学"];
  const c = book("c", { themes: T6, genres: ["action", "horror", "drama"], magazine: "m", year_started: 1990, authors: [{ name: "作者A" }] });
  const list = [
    ...T6.map((_, i) => book(`t${i}`, { themes: T6.slice(0, i + 1), genres: ["action"], magazine: "m", year_started: 1990, authors: [{ name: "作者A" }] })),
    book("h1", { themes: ["悲劇"], genres: ["horror", "action", "drama"] }),
    book("d1", { themes: [], genres: ["drama", "action"] }),
  ];
  const { ring, more } = doorsOf(buildGraph([c, ...list]), c);

  it("固定(作者・雑誌・ジャンルが近い・要素が近い・年)は必ず輪に出し、残りの枠に要素(多い順)とジャンル(少ない順)。 入らない分は「ほか」", () => {
    expect(ring.length + 1).toBeLessThanOrEqual(RING_MAX);
    expect(ring.map((d) => d.kind)).toEqual(["author", "mag", "genre", "genre", "sim", "simel", "elem", "elem", "year"]);
    // 冊数: 悲劇=7・復讐=5 … / horror=1・drama=2・action=8
    expect(ring.filter((d) => d.kind === "elem").map((d) => d.value)).toEqual(["悲劇", "復讐"]);
    expect(ring.filter((d) => d.kind === "genre").map((d) => d.value)).toEqual(["horror", "drama"]);
    expect(ring.length + more.length).toBe(5 + 6 + 3);
  });

  it("★「ほか」は輪の真下(半分の位置)= 掲載誌が無い本はジャンルを1つ増やして要素を1つ減らす", () => {
    const front = (r: Door[]) => r.filter((d) => ["author", "mag", "genre", "sim"].includes(d.kind)).length;
    expect(front(ring)).toBe(Math.floor((ring.length + 1) / 2));
    const nm = { ...c, slug: "nm", magazine: undefined } as unknown as MangaListItem;
    const r2 = doorsOf(buildGraph([nm, ...list]), nm);
    expect(r2.more.length).toBeGreaterThan(0);
    expect(front(r2.ring)).toBe(Math.floor((r2.ring.length + 1) / 2));
  });

  it("束が10本に収まる本は「ほか」を作らない", () => {
    const small = book("s", { themes: ["悲劇"], genres: ["action"], magazine: "m", year_started: 1990, authors: [{ name: "作者A" }] });
    expect(doorsOf(buildGraph([small, ...list]), small).more).toEqual([]);
  });

  it("★大勢で描いた本: 作者の束は5つまで。 残りの作者は「ほか」の先頭へ(輪は10本に収まる)", () => {
    const who = Array.from({ length: 12 }, (_, i) => ({ name: `人${i}` }));
    const many = book("many", { authors: who, themes: T6, genres: ["action", "horror"], magazine: "m", year_started: 1990 } as never);
    const r = doorsOf(buildGraph([many, ...who.map((a, i) => book(`w${i}`, { authors: [a] })), ...list]), many);
    const names = (xs: Door[]) => xs.filter((d) => d.kind === "author").map((d) => d.value);
    expect(names(r.ring)).toEqual(who.slice(0, AUTHORS_MAX).map((a) => a.name));
    expect(names(r.more)).toEqual(who.slice(AUTHORS_MAX).map((a) => a.name));
    expect(r.ring.length + 1).toBeLessThanOrEqual(RING_MAX);
    expect(r.ring.map((d) => d.kind)).toEqual(expect.arrayContaining(["mag", "sim", "simel", "year"]));
    // 作者だけがあふれた本でも同じ
    const plain = { ...many, slug: "plain", themes: [], genres: [] } as unknown as MangaListItem;
    const r2 = doorsOf(buildGraph([plain, ...who.map((a, i) => book(`w${i}`, { authors: [a] }))]), plain);
    expect([names(r2.ring).length, names(r2.more).length]).toEqual([AUTHORS_MAX, 12 - AUTHORS_MAX]);
  });

  it("要素もジャンルも作者も無い本でも落ちない", () => {
    const bare = book("bare", { authors: [], year_started: undefined, magazine: undefined } as never);
    expect(doorsOf(buildGraph([bare, ...list]), bare)).toEqual({ ring: [], more: [] });
  });
});

describe("隠し要素(近さにだけ使う・画面には出さない)", () => {
  // 鍵の番号(語は載っていない)。 見えている要素にも番号が振ってある: 陰謀=1 政治=2 学園=3 / 隠し=10,11,12,13
  const N: Record<string, number> = { 陰謀: 1, 政治: 2, 学園: 3 };
  const keys = (themes: string[], hid: number[] = []) => [...themes.map((t) => N[t]), ...hid];

  it("隠し要素のファイルが無ければ鍵は持たない(= 見えている要素だけの計算)", () => {
    const g = buildGraph([book("c", { themes: ["陰謀"] }), book("a", { themes: ["陰謀"] })]);
    expect(g.prox).toBeNull();
    expect(proxCounts(g, "c").size).toBe(0);
    expect(proxNear(g, "c")(1, 2)).toBe(2);
  });

  it("近さ = 見えている共通の要素 + 隠れている共通分×0.5(古いファイルで負になる時は足さない)", () => {
    expect(HIDDEN_W).toBe(0.5);
    const list = [book("c", { themes: ["陰謀", "政治"] }), book("a", { themes: ["陰謀", "政治"] }), book("stale", { themes: ["陰謀", "政治"] })];
    const g = buildGraph(list, { c: keys(["陰謀", "政治"], [10, 11, 12]), a: keys(["陰謀", "政治"], [10, 11, 12]), stale: [1] });
    const near = proxNear(g, "c");
    expect(near(1, 2)).toBe(3.5); // a: 鍵の共通5 − 見えている2 = 隠れ3 → 2 + 1.5
    expect(near(2, 2)).toBe(2); // stale: 鍵の共通が見えている数より少ない(ファイルが古い)→ 足さない
  });

  it("★鍵の多い本は割り引く: 相手の鍵が8個を超えた分だけ、隠れている共通分を薄める(見えている共通の要素は割り引かない)", () => {
    expect(HIDDEN_FULL).toBe(8);
    const c = book("c", { themes: ["陰謀"] });
    const many = Array.from({ length: 11 }, (_, k) => 100 + k); // hub だけが持つ鍵 11個(全部で16個)
    const g = buildGraph([c, book("small", { themes: ["陰謀"] }), book("hub", { themes: ["陰謀"] })], {
      c: keys(["陰謀"], [10, 11, 12, 13]),
      small: keys(["陰謀"], [10, 11, 12, 13]),
      hub: [...keys(["陰謀"], [10, 11, 12, 13]), ...many],
    });
    const near = proxNear(g, "c");
    expect(near(1, 1)).toBe(3); // small: 1 + 0.5×4(鍵5個 ≤ 8 → 割り引かない)
    expect(near(2, 1)).toBe(2); // hub: 1 + 0.5×4×(8/16)(鍵16個 → 半分に薄める)
    // 真ん中の鍵が多くても同じ(割引は相手の鍵の数だけで決まる)
    const big = Array.from({ length: 15 }, (_, k) => 200 + k);
    const g2 = buildGraph([c, book("peer", { themes: ["陰謀"] })], { c: [...keys(["陰謀"]), ...big], peer: [...keys(["陰謀"]), ...big] });
    expect(proxNear(g2, "c")(1, 1)).toBe(4.75); // 1 + 0.5×15×(8/16)
  });

  it("★同じ雑誌の束: 共通の要素が同じ数なら、隠し要素が重なる本の近さが上。 見えない共通だけの本は隠れ2つ分で入る", () => {
    const c = book("c", { magazine: "jump", themes: ["陰謀", "政治"] });
    const list = [c, book("plain", { magazine: "jump", themes: ["陰謀", "政治"] }), book("deep", { magazine: "jump", themes: ["陰謀", "政治"] }), book("unseen", { magazine: "jump" })];
    const g = buildGraph(list, { c: keys(["陰謀", "政治"], [10, 11]), plain: keys(["陰謀", "政治"]), deep: keys(["陰謀", "政治"], [10, 11]), unseen: [10, 11] });
    const mag = doorOf(g, c, "mag:jump");
    expect(["deep", "plain", "unseen"].map((s) => score(g, mag, s))).toEqual([3, 2, 1]);
    expect(doorOf(buildGraph(list), c, "mag:jump")?.items.length).toBe(2);
  });

  it("★Aでは見えている語が Bでは隠れている時も、同じ鍵として数える", () => {
    const c = book("c", { magazine: "jump", themes: ["陰謀", "政治"] });
    // b は「政治」を隠し要素として持つ(番号2)。 見えている共通は 陰謀 の1つ
    const g = buildGraph([c, book("b", { magazine: "jump", themes: ["陰謀"] })], { c: keys(["陰謀", "政治"]), b: [...keys(["陰謀"]), 2] });
    expect(score(g, doorOf(g, c, "mag:jump"), "b")).toBe(1.5);
  });

  it("★要素が近い: 見えている要素が5つ未満でも、鍵が5つ以上あれば出る(見えている要素が5つ以上の本は鍵を使わない)", () => {
    const c = book("c", { themes: ["陰謀"] });
    const list = [c, book("near", { themes: ["陰謀"] }), book("far", { themes: ["陰謀"] })];
    expect(doorOf(buildGraph(list), c, "simel")).toBeNull();
    const g = buildGraph(list, { c: keys(["陰謀"], [10, 11, 12, 13]), near: keys(["陰謀"], [10, 11, 12]), far: keys(["陰謀"], [20, 21, 22]) });
    expect(inside(g, doorOf(g, c, "simel"))).toEqual(["near"]); // near = 4/5 = 80% / far = 1/8 = 12.5% → 出ない
    const T5 = ["悲劇", "復讐", "旅", "剣劇", "神話"];
    const c5 = book("c5", { themes: T5 });
    const list5 = [c5, book("big", { themes: T5.slice(0, 4) }), book("mid", { themes: ["悲劇", "復讐", "旅", "料理"] })];
    const h5 = { c5: [1, 2, 3, 4, 5, 30, 31, 32, 33, 34, 35], big: [1, 2, 3, 4, 40, 41, 42, 43], mid: [1, 2, 3, 9] };
    const g5 = buildGraph(list5, h5);
    expect(inside(g5, doorOf(g5, c5, "simel"))).toEqual(["big", "mid"]);
  });

  it("鍵は自分の持ち物だけ読む(slug が constructor でも壊れない)・重複した番号は1つに数える", () => {
    const g = buildGraph([book("constructor", { themes: ["陰謀"] }), book("a", { themes: ["陰謀"] })], { a: [1, 1, 10] });
    expect(g.prox?.of.get("constructor")).toBeUndefined();
    expect(g.prox?.of.get("a")).toEqual([1, 10]);
  });
});

describe("くじ と 回", () => {
  const items = (n: number): Item[] => Array.from({ length: n }, (_, i) => ({ i, score: i < 10 ? 5 : 2.67 }));

  it("★並び: 全冊を1回ずつ(抜け・重複なし)= 回を全部見れば必ず全冊に会う。 同じ種なら同じ並び", () => {
    const o = lottery(items(329), rng("seed-a"));
    expect(new Set(o.map((x) => x.i)).size).toBe(329);
    expect(lottery(items(329), rng("seed-a"))).toEqual(o);
    expect(lottery(items(329), rng("seed-b"))).not.toEqual(o);
  });

  it("★近い本ほど前に来やすい(人気は使わない)", () => {
    let first = 0;
    for (let t = 0; t < 200; t++) first += lottery(items(329), rng(`t${t}`)).slice(0, 24).filter((x) => x.score === 5).length;
    // 全体では 10/329 ≒ 3%。 くじの重み(6^3 対 3.67^3)で前に寄る = 2倍より多い
    expect(first / (200 * 24)).toBeGreaterThan(0.06);
  });

  it("束に見せる表紙(先頭だけ)= 広げた時の1回目の先頭と同じ本", () => {
    for (const n of [1, 5, 40, 500]) expect(lotteryTop(items(n), rng(`k${n}`), 8)).toEqual(lottery(items(n), rng(`k${n}`)).slice(0, 8));
  });

  it("均等割り: 329冊を24冊ずつ=14回(24冊×7+23冊×7)・25冊を8冊ずつ=7+6+6+6・0冊は0回", () => {
    const sizes = (n: number, max: number) => roundRanges(n, max).map(([a, b]) => b - a);
    expect(sizes(329, 24)).toEqual([...Array(7).fill(24), ...Array(7).fill(23)]);
    expect(sizes(25, 8)).toEqual([7, 6, 6, 6]);
    expect(sizes(8, 8)).toEqual([8]);
    expect(sizes(1, 8)).toEqual([1]);
    expect(roundRanges(0, 8)).toEqual([]);
    const r = roundRanges(18007, 9);
    expect(r[0][0]).toBe(0);
    expect(r[r.length - 1][1]).toBe(18007);
    for (let i = 1; i < r.length; i++) expect(r[i][0]).toBe(r[i - 1][1]);
    expect([wrapRound(3, 3), wrapRound(-1, 3), wrapRound(0, 0)]).toEqual([0, 2, 0]);
  });
});

describe("絞る", () => {
  const c = book("c", { themes: ["剣劇", "旅"], genres: ["action", "adventure"] });
  const g = buildGraph([
    c,
    book("a", { genres: ["action", "adventure"], themes: ["剣劇", "旅"] }),
    book("b", { genres: ["action"], themes: ["剣劇"] }),
    book("d", { genres: ["action"], themes: [] }),
  ]);
  const d = doorOf(g, c, "genre:action")!;

  it("札 = 押すと本の数が変わる物だけ・多い順・n は押した後の冊数・選んだ札は残る", () => {
    expect(d.items.length).toBe(3);
    // action は全部の本が持つ = 押しても変わらないので出さない
    expect(tagChips(g, d, c, NO_TAGS)).toEqual([
      { kind: "genre", value: "adventure", n: 1, on: false },
      { kind: "elem", value: "剣劇", n: 2, on: false },
      { kind: "elem", value: "旅", n: 1, on: false },
    ]);
    expect(tagChips(g, d, c, { themes: ["剣劇"], genres: [] })).toEqual([
      { kind: "genre", value: "adventure", n: 1, on: false },
      { kind: "elem", value: "剣劇", n: 2, on: true },
      { kind: "elem", value: "旅", n: 1, on: false },
    ]);
  });
  it("選んだ札を全部持つ本だけ", () => {
    const left = d.items.map((x) => g.items[x.i]).filter((m) => hasTags(m, { themes: ["剣劇"], genres: ["adventure"] }));
    expect(left.map((m) => m.slug)).toEqual(["a"]);
  });
});

describe("ジャンルを組み替える", () => {
  const c = book("c", { themes: ["剣劇"], genres: ["action", "adventure", "historical"] });
  const g = buildGraph([
    c,
    book("r3", { genres: ["romcom", "action", "adventure", "historical"], themes: ["剣劇"] }),
    book("r1", { genres: ["romcom", "action"] }),
    book("r0", { genres: ["romcom", "school"] }),
    book("x3", { genres: ["action", "adventure", "historical"] }),
  ]);

  it("名前は「〜抜き・〜入り」", () => {
    expect(regenreLabel({ drop: ["horror"], add: ["historical"] }, (k) => ({ horror: "ホラー", historical: "歴史" })[k] ?? k)).toBe("ホラー抜き・歴史入り");
  });
  it("★足したジャンルは必ず持つ・外したジャンルは持たない。 残したジャンルに多く当てはまる順に段を下げる(24冊に届くまで)", () => {
    expect(inside(g, regenreDoor(g, c, { drop: [], add: ["romcom"] }))).toEqual(["r3", "r1", "r0"]);
    expect(inside(g, regenreDoor(g, c, { drop: ["historical"], add: ["romcom"] }))).toEqual(["r1", "r0"]);
  });
  it("★外すだけの時は、残したジャンルに1つも当てはまらない本は出さない", () => {
    expect(inside(g, regenreDoor(g, c, { drop: ["historical"], add: [] }))).toEqual(["r1"]);
  });
  it("何も変えない・全部外す・旅で通った本しか無い時は null", () => {
    expect(regenreDoor(g, c, { drop: [], add: [] })).toBeNull();
    expect(regenreDoor(g, c, { drop: ["action", "adventure", "historical"], add: [] })).toBeNull();
    expect(regenreDoor(g, c, { drop: ["historical"], add: [] }, new Set(["r1"]))).toBeNull();
  });
});

describe("表紙の下の題名の折り返し", () => {
  const cut = (t: string) => softTitle(t).split("\u200b");
  it("漢字とカタカナの間・英字をつなぐ記号の後で折り返せる。 字は変えない", () => {
    expect(cut("HUNTER×HUNTER")).toEqual(["HUNTER×", "HUNTER"]);
    expect(cut("少女ファイト")).toEqual(["少女", "ファイト"]);
    expect(cut("LOVE★STAGE!!")).toEqual(["LOVE★", "STAGE!!"]);
    expect(cut("鋼の錬金術師")).toEqual(["鋼の錬金術師"]);
    expect(cut("妹☆が作る")).toEqual(["妹☆が作る"]);
    expect(cut("A×B").join("")).toBe("A×B");
  });
});

describe("網点の出方", () => {
  it("11の出方すべてで v が 0..1 に収まる", () => {
    expect(TONES).toHaveLength(11);
    for (const t of TONES) {
      const o = toneOrder(t.key, 60, 124, 30, 57, rng(t.key));
      let lo = Infinity;
      let hi = -Infinity;
      for (const v of o) {
        lo = Math.min(lo, v);
        hi = Math.max(hi, v);
      }
      expect(lo, t.name).toBeGreaterThanOrEqual(0);
      expect(hi, t.name).toBeLessThanOrEqual(1);
    }
  });

  it("式どおり: 内周からは中央が最初、外周からは中央が最後、左上からは左上が最初", () => {
    const W = 11;
    const H = 11;
    const inner = toneOrder("inner", W, H, 5, 5);
    const outer = toneOrder("outer", W, H, 5, 5);
    const diag = toneOrder("diagonal", W, H, 5, 5);
    const radar = toneOrder("radar", W, H, 5, 5);
    const at = (o: Float32Array, i: number, j: number) => o[j * W + i];
    expect(at(inner, 5, 5)).toBe(0);
    expect(at(inner, 0, 0)).toBeCloseTo(1);
    expect(at(outer, 5, 5)).toBe(1);
    expect(at(diag, 0, 0)).toBe(0);
    // 真上が0・右(東)が 1/4・真下が 1/2(時計回り)
    expect(at(radar, 5, 0)).toBeCloseTo(0);
    expect(at(radar, 10, 5)).toBeCloseTo(0.25);
    expect(at(radar, 5, 10)).toBeCloseTo(0.5);
  });

  it("点の進み q: 始まる前は0・終わりは1・なめらか", () => {
    expect(toneQ(0, 0)).toBe(0);
    expect(toneQ(1, 1)).toBe(1);
    expect(toneQ(0.32, 0)).toBe(1);
    expect(toneQ(0.5, 1)).toBe(0);
    expect(toneQ(0.16, 0)).toBeCloseTo(0.5);
  });

  it("同じ出方を2回続けない", () => {
    const r = rng("pick");
    let last = pickTone(null, r);
    for (let i = 0; i < 200; i++) {
      const k = pickTone(last, r);
      expect(k).not.toBe(last);
      last = k;
    }
    expect(pickTone("inner", () => 0.9999)).not.toBe("inner");
  });
});

describe("真ん中の本のコマ割りの判断", () => {
  it("題名は短いほど大きく(長題は小さく)・吹き出しはキャッチが長いほど小さく", () => {
    expect(komaTitleSize("AKIRA")).toBe(28);
    expect(komaTitleSize("ブラッククローバー")).toBe(23);
    expect(komaTitleSize("転生したらスライムだった件")).toBe(19);
    expect(komaTitleSize("「お前ごときが魔王に勝てると思うな」と勇者パーティを追放されたので、王都で気ままに暮らしたい")).toBe(13);
    expect(komaCatchSize("短いキャッチ")).toBe(12.5);
    expect(komaCatchSize("あ".repeat(90))).toBe(10.5);
  });

  it("巻数: 完結=全N巻・連載中=既刊N巻(いちばん長い版)・0巻は出さない", () => {
    expect(komaVolumes({ status: "completed", max_edition_volumes: 38, total_volumes: 40 })).toBe("全38巻");
    expect(komaVolumes({ status: "ongoing", max_edition_volumes: 12, total_volumes: 12 })).toBe("既刊12巻");
    expect(komaVolumes({ status: "ongoing", max_edition_volumes: 0, total_volumes: 0 })).toBeNull();
  });

  it("1巻がこれから出る本は、既刊と言わずに発売日を言う", () => {
    const m = { status: "ongoing" as const, max_edition_volumes: 1, total_volumes: 1 };
    expect(komaVolumes({ ...m, first_volume_date: "2027-01-08" }, "2026-12-25")).toBe("1月8日発売");
    expect(komaVolumes({ ...m, first_volume_date: "2027-02" }, "2026-12-25")).toBe("2月発売");
    expect(komaVolumes({ ...m, first_volume_date: "2026-12-25" }, "2026-12-25")).toBe("既刊1巻");
    expect(komaVolumes({ ...m, first_volume_date: null }, "2026-12-25")).toBe("既刊1巻");
  });

  it("予約の巻まで数えている時は「既刊」と言わない", () => {
    const m = { status: "ongoing" as const, max_edition_volumes: 95, total_volumes: 95, first_volume_date: "1980-01-15" };
    expect(komaVolumes({ ...m, latest_date: "2027-01-04" }, "2026-12-25")).toBe("95巻");
    expect(komaVolumes({ ...m, latest_date: "2026-12-04" }, "2026-12-25")).toBe("既刊95巻");
  });

  it("キャッチが無い本のナレーション = 書誌から言えることだけ(掲載誌が無ければ言わない)", () => {
    const mag = (k: string) => (k === "weekly-shonen-jump" ? "週刊少年ジャンプ" : k);
    expect(komaNarration({ year_started: 2015, magazine: "weekly-shonen-jump", status: "completed", max_edition_volumes: 38, total_volumes: 38 }, mag)).toBe(
      "2015年、「週刊少年ジャンプ」で連載開始。全38巻。",
    );
    expect(komaNarration({ year_started: 1999, magazine: null, status: "ongoing", max_edition_volumes: 0, total_volumes: 0 })).toBe("1999年に始まった作品。");
  });
});

describe("控え(「詳細」へ飛ぶ直前の旅)を使うかの判定(2026-11-17)", () => {
  const NOW = 1_800_000_000_000;
  const rec = (o: Record<string, unknown> = {}) => ({ id: "abc123", path: [{ slug: "berserk", kind: null }], t: NOW - 5_000, ...o });

  it("控えを書いた頁そのものへ戻ってきた(印が同じ)= 使う", () => {
    expect(resumeVerdict(rec(), "abc123", NOW)).toBe("use");
  });

  it("新しく開いた頁(印が無い・別の印)= 使わずに残す(?from= で開き直しても前の旅を出さない)", () => {
    // 作品頁の羅針盤マーク(/compass?from=別の作品)やヘッダーから開いた頁には印が無い
    expect(resumeVerdict(rec(), null, NOW)).toBe("keep");
    expect(resumeVerdict(rec(), undefined, NOW)).toBe("keep");
    // 別の頁で書いた控え(印が違う)
    expect(resumeVerdict(rec(), "zzz999", NOW)).toBe("keep");
  });

  it("期限切れは捨てる(印が同じでも)・期限ちょうど手前までは使う", () => {
    expect(resumeVerdict(rec({ t: NOW - RESUME_MAX_AGE_MS }), "abc123", NOW)).toBe("drop");
    expect(resumeVerdict(rec({ t: NOW - RESUME_MAX_AGE_MS - 1 }), null, NOW)).toBe("drop");
    expect(resumeVerdict(rec({ t: NOW - RESUME_MAX_AGE_MS + 1 }), "abc123", NOW)).toBe("use");
  });

  it("id の無い古い形の控えは捨てる(持ち主を確かめられない = 旧の誤りを繰り返さない)", () => {
    expect(resumeVerdict({ path: [{ slug: "berserk", kind: null }], t: NOW - 5_000 }, null, NOW)).toBe("drop");
    expect(resumeVerdict(rec({ id: "" }), "", NOW)).toBe("drop");
    expect(resumeVerdict(rec({ id: 123 }), "123", NOW)).toBe("drop");
  });

  it("壊れた控え(読めない・旅路が空・時刻が無い)は捨てる", () => {
    for (const bad of [null, undefined, "x", 5, [], {}, rec({ path: [] }), rec({ path: "berserk" }), rec({ t: "now" }), rec({ t: NaN })])
      expect(resumeVerdict(bad, "abc123", NOW), JSON.stringify(bad)).toBe("drop");
  });
});

describe("元の本へ戻った時に、見ていた束と回を開き直す", () => {
  const view = { open: "genre", re: null, tags: NO_TAGS, byYear: true, round: 11, pick: null };
  it("進む時は、いまの本にだけ覚えさせる", () => {
    const a = stepTo("a");
    const b = stepTo("b", "genre");
    const c = stepTo("c", "mag");
    const path = goOn(goOn([a], view, b), undefined, c);
    expect(path.map((p) => p.slug)).toEqual(["a", "b", "c"]);
    expect(path[0]).toEqual({ ...a, view });
    expect(path[1].view).toBeUndefined();
    expect(a.view).toBeUndefined();
  });
  it("送るリンクには入らない", () => {
    const [a, b] = [stepTo("a"), stepTo("b", "genre")];
    expect(trailUrl(goOn([a], view, b))).toBe(trailUrl([a, b]));
  });
});
