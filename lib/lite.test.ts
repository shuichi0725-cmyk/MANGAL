import { describe, expect, it } from "vitest";
import { isAhead, lastYear, liteOf, meta, vols, years } from "./lite";
import type { MangaListItem } from "./schema";

const row = (o: Partial<MangaListItem>): MangaListItem =>
  ({ slug: "a", title: "題", authors: [{ name: "甲", kana: "コウ" }], original_authors: [], genres: [], themes: [], status: "completed", year_started: 1990, year_ended: null, cover: null, max_edition_volumes: 3, ...o }) as unknown as MangaListItem;

describe("頁に埋め込む1作ぶん", () => {
  it("空の欄は持たない", () => {
    expect(liteOf(row({ year_started: 0, max_edition_volumes: 0 }))).toEqual({ s: "a", t: "題" });
  });
  it("終わりの年は、始まりと違う時だけ持つ", () => {
    expect(liteOf(row({ year_ended: 1990 })).e).toBeUndefined();
    expect(liteOf(row({ year_ended: 1995 })).e).toBe(1995);
  });
  it("年と巻数の言い方", () => {
    const one = liteOf(row({ max_edition_volumes: 1 }));
    expect([years(one), vols(one)]).toEqual(["1990年", "1冊"]);
    const go = liteOf(row({ status: "ongoing", max_edition_volumes: 21 } as Partial<MangaListItem>), { mag: "少年誌" });
    expect(meta(go)).toBe("1990年〜・既刊21巻・少年誌");
    expect(meta(go, false)).toBe("1990年〜・既刊21巻");
    expect(lastYear(go, 2026)).toBe(2026);
    const end = liteOf(row({ year_ended: 1995 }));
    expect(meta(end)).toBe("1990〜1995年・全3巻");
    expect(lastYear(end, 2026)).toBe(1995);
  });
  it("予約の巻まで数に入っている時は「既刊」と言わない", () => {
    const say = (o: object) => vols(liteOf(row({ status: "ongoing", ...o } as Partial<MangaListItem>)));
    expect(say({ max_edition_volumes: 95, latest_date: "2999-01-04" })).toBe("95巻");
    expect(say({ max_edition_volumes: 1, latest_date: "2999-01" })).toBe("1巻");
    expect(say({ max_edition_volumes: 95, latest_date: "2020-01-04" })).toBe("既刊95巻");
    expect(say({ max_edition_volumes: 1 })).toBe("既刊1巻");
    // 完結は「全N巻」のまま(最後の巻がこれからでも、全部で N巻なのは変わらない)
    expect(liteOf(row({ latest_date: "2999-01-04" })).u).toBeUndefined();
    expect(vols(liteOf(row({ latest_date: "2999-01-04" })))).toBe("全3巻");
  });
  it("月までしか分からない本は、その月が終わるまで「出た」と言い切らない", () => {
    expect([isAhead("2026-12-25", "2026-12-25"), isAhead("2026-12-26", "2026-12-25")]).toEqual([false, true]);
    expect([isAhead("2026-11", "2026-12-25"), isAhead("2026-12", "2026-12-25"), isAhead("2027-01", "2026-12-25")]).toEqual([false, true, true]);
    expect([isAhead(null), isAhead(undefined), isAhead("")]).toEqual([false, false, false]);
  });
  it("作者は2人まで・同じ名前は1度・「(unknown)」は出さない", () => {
    const by = (a: string[], o: string[] = []) => liteOf(row({ authors: a.map((name) => ({ name })), original_authors: o.map((name) => ({ name })) } as unknown as Partial<MangaListItem>), { by: true }).a;
    expect(by(["甲"], ["甲"])).toBe("甲");
    expect(by(["乙", "丙"], ["甲"])).toBe("甲・乙ほか");
    expect(by(["(unknown)"])).toBeUndefined();
  });
});
