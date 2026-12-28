import { describe, expect, it } from "vitest";
import { displayBlocks } from "./editionBlocks";
import type { Edition } from "./schema";

/** n冊の版。 covers = 書影の在る冊数(既定=全部) */
const ed = (label: string, type: string, from: string, n: number, covers = n): Edition =>
  ({
    type,
    label,
    volumes: Array.from({ length: n }, (_, i) => ({
      number: i + 1,
      release_date: i ? null : from,
      isbn13: null,
      cover_url: i < covers ? `https://example.com/${label}${i + 1}.jpg` : null,
    })),
  }) as unknown as Edition;
const names = (e: Edition[]) => displayBlocks(e).map((b) => b.label);

describe("作品頁の版の並べ方", () => {
  it("書影のそろった版の中では、1巻の古い順", () => {
    expect(names([ed("新装版", "shinsoban", "2010-01", 10), ed("通常版", "standard", "1990-01", 10)])).toEqual(["通常版", "新装版"]);
  });

  it("書影の無い古い版は後ろへ", () => {
    expect(names([ed("通常版", "standard", "1980-01", 20, 0), ed("文庫版", "bunkobon", "2000-01", 12)])).toEqual(["文庫版", "通常版"]);
  });

  it("途中で終わった古い版は、同じ種類のそろった版より前に出さない", () => {
    expect(names([ed("通常版", "standard", "2002-02", 7), ed("元の版", "standard", "1998-05", 2)])).toEqual(["通常版", "元の版"]);
    // 途中で終わった版が2つ在っても、そろった版が先頭
    expect(names([ed("元の版", "standard", "1990-01", 2), ed("2番目の版", "standard", "1995-01", 4), ed("通常版", "standard", "2002-02", 10)])).toEqual(["通常版", "元の版", "2番目の版"]);
  });

  it("冊数がほぼ同じなら、古い版が先頭のまま", () => {
    expect(names([ed("通常版", "standard", "1998-05", 9), ed("出し直し", "standard", "2002-02", 10)])).toEqual(["通常版", "出し直し"]);
  });

  it("種類のちがう版は冊数で比べない(1冊の厚さがちがう)", () => {
    expect(names([ed("愛蔵版", "aizoban", "1990-01", 4), ed("文庫版", "bunkobon", "2002-02", 8)])).toEqual(["愛蔵版", "文庫版"]);
  });

  it("そろった版の書影が半分以上なら先頭、ほとんど無ければ書影のある短い版が先頭のまま", () => {
    const short = ed("元の版", "standard", "1998-05", 2);
    expect(names([short, ed("通常版", "standard", "2002-02", 8, 5)])).toEqual(["通常版", "元の版"]);
    expect(names([short, ed("通常版", "standard", "2002-02", 8, 1)])).toEqual(["元の版", "通常版"]);
    expect(names([short, ed("通常版", "standard", "2002-02", 8, 0)])).toEqual(["元の版", "通常版"]);
  });

  it("版が1つ・無い頁でも動く", () => {
    expect(names([ed("通常版", "standard", "1998-05", 3)])).toEqual(["通常版"]);
    expect(names([])).toEqual([]);
  });
});
