import { describe, expect, it } from "vitest";
import { groupPicks, isTextCover, volsLabel, type MonthPick } from "./monthPicks";

const p = (slug: string, number: number | null, cover: string | null): MonthPick => ({ slug, title: slug, authors: "", number, cover });

describe("今月の新刊の札", () => {
  it("巻の表示", () => {
    expect(volsLabel([3])).toBe("3巻");
    expect(volsLabel([13, 12])).toBe("12・13巻");
    expect(volsLabel([1, 2, 3, 4, 5, 6, 7, 8, 9])).toBe("1〜9巻");
    expect(volsLabel([1, 2, 3, 5, 5])).toBe("1〜3・5巻");
    expect(volsLabel([])).toBeUndefined();
  });
  it("仮書影の判定", () => {
    expect(isTextCover("https://x/9784.gif?_ex=300x300")).toBe(true);
    expect(isTextCover(null)).toBe(true);
    expect(isTextCover("https://x/9784_1_2.jpg?_ex=300x300")).toBe(false);
  });
  it("同じ作品は1枚・仮書影は後ろ・ほかは入力順のまま", () => {
    const r = groupPicks([p("a", 2, "a2.gif"), p("b", 7, "b.jpg"), p("c", 13, "c13.jpg"), p("a", 1, "a1.gif"), p("c", 12, "c12.gif"), p("d", null, "d.jpg")]);
    expect(r.map((x) => [x.slug, x.number, x.vols, x.cover])).toEqual([
      ["b", 7, "7巻", "b.jpg"],
      ["c", 12, "12・13巻", "c13.jpg"], // 書影は本物のある巻を使う
      ["d", null, undefined, "d.jpg"],
      ["a", 1, "1・2巻", "a1.gif"],
    ]);
  });
});
