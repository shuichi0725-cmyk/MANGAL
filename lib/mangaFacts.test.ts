import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { COLOR } from "../app/compass/compass";

describe("作品頁の基本情報欄", () => {
  it("リンクの下線の色 = 羅針盤の糸の色(components/manga-facts.css と COLOR が食い違わない)", () => {
    const css = readFileSync(new URL("../components/manga-facts.css", import.meta.url), "utf8");
    const pick = (name: string) => css.match(new RegExp(`--mf-${name}:\\s*(#[0-9a-fA-F]{6})`))?.[1]?.toLowerCase();
    expect(pick("au")).toBe(COLOR.author.toLowerCase());
    expect(pick("mg")).toBe(COLOR.mag.toLowerCase());
    expect(pick("yr")).toBe(COLOR.year.toLowerCase());
  });
});
