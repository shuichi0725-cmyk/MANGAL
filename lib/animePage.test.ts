import { describe, expect, it } from "vitest";
import { animeYears, seasonAt, yearSum } from "./animePage";
import type { AnimeSeasonEntry, AnimeSeasonsView } from "./animeSeason";

const e = (slug: string, source: string | null = "MANGA"): AnimeSeasonEntry => ({ slug, title: slug, source, pop: 0 });
const V: AnimeSeasonsView = {
  order: ["1963-winter", "1965-spring", "1965-fall", "1966-winter"],
  seasons: { "1963-winter": [e("a")], "1965-spring": [e("b"), e("c")], "1965-fall": [e("d")], "1966-winter": [e("f")] },
};

describe("アニメの頁", () => {
  it("年の棒は、作品の無い年も抜かない", () => {
    expect(animeYears(V)).toEqual([[1963, 1, 0, 0, 0], [1964, 0, 0, 0, 0], [1965, 0, 2, 0, 1], [1966, 1, 0, 0, 0]]);
    expect(animeYears(V).map(yearSum)).toEqual([1, 0, 3, 1]);
  });
  it("年を動かした行き先は、必ず頁の在る季節", () => {
    const Y = animeYears(V);
    expect(seasonAt(Y, 1965, 3)).toBe("1965-fall");
    expect(seasonAt(Y, 1965, 2)).toBe("1965-fall"); // 夏が無い年 = 終わりの方
    expect(seasonAt(Y, 1964, 3)).toBe("1963-winter"); // 作品の無い年 = 近い年へ
    for (let y = 1963; y <= 1966; y++) for (let s = 0; s < 4; s++) expect(V.order).toContain(seasonAt(Y, y, s));
  });
});
