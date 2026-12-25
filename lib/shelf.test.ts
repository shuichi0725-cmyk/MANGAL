import { describe, expect, it } from "vitest";
import type { MangaListItem } from "./schema";
import { fanOf, miniBars, shelfOf } from "./shelf";

const m = (slug: string, y: number, e: number | null, o: Partial<MangaListItem> = {}): MangaListItem =>
  ({ slug, title: slug, title_kana: "", authors: [], original_authors: [], genres: [], themes: [], year_started: y, year_ended: e, status: "completed", max_edition_volumes: 1, cover: `https://x/${slug}.jpg`, ...o }) as unknown as MangaListItem;

describe("あのころの本棚", () => {
  const items = [
    m("long", 1990, 1993, { max_edition_volumes: 10 }),
    m("one", 1992, null),
    m("now", 2020, null, { status: "ongoing", max_edition_volumes: 5 }),
    m("later", 2027, null),
  ];
  it("始まった年から最後の年まで、連載中は今年まで数える", () => {
    const s = shelfOf(items, 2026, true)!;
    const at = (y: number) => s.bars.find((b) => b[0] === y)!.slice(1);
    expect(s.bars[0][0]).toBe(1990);
    expect(s.bars.at(-1)![0]).toBe(2026);
    expect(at(1992)).toEqual([2, 1]);
    expect(at(1993)).toEqual([1, 0]);
    expect(at(2000)).toEqual([0, 0]);
    expect(at(2026)).toEqual([1, 0]);
    expect(s.works.map((w) => w.s)).toEqual(["long", "one", "now"]);
  });
  it("終わった雑誌は、最後の巻の年で止まる。 1960年より前から在る物は1960年から", () => {
    const s = shelfOf([m("a", 1955, 1962), m("b", 1961, null)], 2026, true)!;
    expect([s.bars[0], s.bars.at(-1)]).toEqual([[1960, 1, 0], [1962, 1, 0]]);
  });
  it("多すぎる所は年ごとに巻数の多い物だけ持つ。 数は全部で数える", () => {
    const many = Array.from({ length: 60 }, (_, i) => m(`w${i}`, 2000, null, { max_edition_volumes: i + 1 }));
    const s = shelfOf(many, 2026, false)!;
    expect(s.bars[0]).toEqual([2000, 60, 60]);
    expect(s.works.length).toBe(21);
    expect(s.works[0].s).toBe("w59");
  });
  it("年の分かる作品が無ければ、棚は出さない", () => {
    expect(shelfOf([m("x", 0, null)], 2026, true)).toBeNull();
    expect(shelfOf([m("x", 2027, null)], 2026, true)).toBeNull();
  });
  it("5年ごとの小さい棒", () => {
    const h = miniBars(items, 2026);
    expect(h.length).toBe(14);
    expect([h[6], h[12], h[13]]).toEqual([2, 1, 1]); // 2027年の予約は、最後の棒(2025〜29年)に入る
  });
  it("行の表紙 = 巻数の多い順・お色気は外す", () => {
    expect(fanOf([...items, m("e", 1999, null, { genres: ["ecchi"], max_edition_volumes: 99 })], 2)).toEqual(["https://x/long.jpg", "https://x/now.jpg"]);
  });
});
