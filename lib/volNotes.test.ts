import { describe, expect, it } from "vitest";
import type { ShelfItem } from "./myShelf";
import type { Volume } from "./schema";
import { isUpcoming, parseNotes, putNote, startMark, volCount } from "./volNotes";

const N = [1, 2, 3, 4, 5, 6];
const own = (owned: number, updatedAt = 100, edition?: string): ShelfItem => ({
  slug: "a", title: "", cover: null, shelf: "own", owned, addedAt: 1, updatedAt, ...(edition ? { edition } : {}),
});
const vols = (...ns: number[]) => ns.map((number) => ({ number }) as Volume);

describe("volNotes", () => {
  it("壊れた保存は空として読む", () => {
    expect(parseNotes("{")).toEqual({});
    expect(parseNotes("[1]")).toEqual({});
    expect(parseNotes('{"a":{"r":"x"},"b":null,"c":{"r":2,"o":[1]}}')).toEqual({ c: { r: 2, t: 0 } });
  });
  it("空にした作品は消し、多すぎたら古い方から捨てる", () => {
    expect(putNote({ a: { r: 1, t: 1 } }, "a", null)).toEqual({});
    let b = {};
    for (let i = 0; i < 405; i++) b = putNote(b, `s${i}`, 1, undefined, i + 1);
    expect(Object.keys(b)).toHaveLength(400);
    expect(b).not.toHaveProperty("s0");
    expect(b).toHaveProperty("s404");
  });
  it("最初は本棚の「もってる」から始まる", () => {
    const E = [{ label: "通常版", numbers: N }, { label: "文庫版", numbers: [1, 2] }];
    expect(startMark(undefined, [], "a", E)).toBeNull();
    expect(startMark(undefined, [own(3)], "a", E)).toEqual({ b: 0, r: 3, own: true });
    expect(startMark(undefined, [own(3, 100, "文庫版"), own(4, 50, "通常版")], "a", E)).toEqual({ b: 1, r: 2, own: true });
    expect(startMark(undefined, [own(3, 100, "今は無い版")], "a", E)).toBeNull();
  });
  it("頁で付けた印が本棚より優先・この版に無い巻なら本棚へ戻る", () => {
    const E = [{ label: "通常版", numbers: N }, { label: "文庫版", numbers: [1, 2] }];
    expect(startMark({ r: 5, t: 50 }, [own(3)], "a", E)).toEqual({ b: 0, r: 5 });
    expect(startMark({ r: 2, t: 50, e: "文庫版" }, [own(3)], "a", E)).toEqual({ b: 1, r: 2 });
    expect(startMark({ r: 9, t: 200 }, [own(3)], "a", E)).toEqual({ b: 0, r: 3, own: true });
    expect(parseNotes(JSON.stringify(putNote({}, "a", 2, "文庫版", 7)))).toEqual({ a: { r: 2, t: 7, e: "文庫版" } });
  });
  it("発売前は日まで分かる時だけ", () => {
    expect(isUpcoming("2027-01-15", "2026-12-24")).toBe(true);
    expect(isUpcoming("2026-12-24", "2026-12-24")).toBe(false);
    expect(isUpcoming("2027", "2026-12-24")).toBe(false);
    expect(isUpcoming("2027-01-15", null)).toBe(false);
  });
  it("巻数 = いちばん大きい整数の番号(番外の .5 は数えない)", () => {
    expect(volCount(vols(1, 2, 2.5))).toBe(2);
    expect(volCount(vols(1))).toBe(1);
  });
});
