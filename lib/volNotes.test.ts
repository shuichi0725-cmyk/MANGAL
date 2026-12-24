import { describe, expect, it } from "vitest";
import type { ShelfItem } from "./myShelf";
import type { Edition, Volume } from "./schema";
import { isUpcoming, parseNotes, putNote, stageVolumes, startNote, volCountText } from "./volNotes";

const N = [1, 2, 3, 4, 5, 6];
const own = (owned: number, updatedAt = 100, edition?: string): ShelfItem => ({
  slug: "a", title: "", cover: null, shelf: "own", owned, addedAt: 1, updatedAt, ...(edition ? { edition } : {}),
});
const vols = (cover: boolean, ...ns: number[]) => ns.map((number) => ({ number, isbn13: "9784000000000", cover_url: cover ? "https://x/y.jpg" : null }) as Volume);

describe("volNotes", () => {
  it("壊れた保存は空として読む", () => {
    expect(parseNotes("{")).toEqual({});
    expect(parseNotes("[1]")).toEqual({});
    expect(parseNotes('{"a":{"r":"x"},"b":null,"c":{"r":2,"o":[1]}}')).toEqual({ c: { r: 2, t: 0 } });
  });
  it("空にした作品は消し、多すぎたら古い方から捨てる", () => {
    expect(putNote({ a: { r: 1, t: 1 } }, "a", null)).toEqual({});
    let b = {};
    for (let i = 0; i < 405; i++) b = putNote(b, `s${i}`, 1, i + 1);
    expect(Object.keys(b)).toHaveLength(400);
    expect(b).not.toHaveProperty("s0");
    expect(b).toHaveProperty("s404");
  });
  it("最初は本棚の「もってる」から始まる", () => {
    expect(startNote(undefined, [], "a", "通常版", N)).toBeNull();
    expect(startNote(undefined, [own(3)], "a", "通常版", N)).toBe(3);
    expect(startNote(undefined, [own(3, 100, "文庫版")], "a", "通常版", N)).toBeNull();
  });
  it("頁で押した巻が本棚より優先・この版に無い巻なら本棚へ戻る", () => {
    expect(startNote({ r: 5, t: 50 }, [own(3)], "a", "通常版", N)).toBe(5);
    expect(startNote({ r: 9, t: 200 }, [own(3)], "a", "通常版", N)).toBe(3);
  });
  it("発売前は日まで分かる時だけ", () => {
    expect(isUpcoming("2027-01-15", "2026-12-24")).toBe(true);
    expect(isUpcoming("2026-12-24", "2026-12-24")).toBe(false);
    expect(isUpcoming("2027", "2026-12-24")).toBe(false);
    expect(isUpcoming("2027-01-15", null)).toBe(false);
  });
  it("書影の無い初版より書影のある刷を舞台に", () => {
    const ed = { type: "standard", label: "通常版", volumes: vols(false, 1, 2), versions: [
      { label: "初版", volumes: vols(false, 1, 2) }, { label: "新装", volumes: vols(true, 1, 2) },
    ] } as Edition;
    expect(stageVolumes(ed)[0].cover_url).toBeTruthy();
  });
  it("巻数の言い方(番外の .5 は数えない)", () => {
    expect(volCountText(vols(true, 1, 2, 2.5), "completed")).toBe("全2巻で完結");
    expect(volCountText(vols(true, 1), "completed")).toBe("1巻完結");
    expect(volCountText(vols(true, 1, 2), "ongoing")).toBe("既刊2巻・連載中");
  });
});
