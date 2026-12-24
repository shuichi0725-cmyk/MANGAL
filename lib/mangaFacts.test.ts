import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { KIND_COLOR } from "../app/compass/compass";

describe("作品頁の基本情報欄", () => {
  it("リンクの下線の色 = 羅針盤の糸の色(components/manga-facts.css と KIND_COLOR が食い違わない)", () => {
    const css = readFileSync(new URL("../components/manga-facts.css", import.meta.url), "utf8");
    const pick = (name: string) => css.match(new RegExp(`--mf-${name}:\\s*(#[0-9a-fA-F]{6})`))?.[1]?.toLowerCase();
    expect(pick("au")).toBe(KIND_COLOR.author.toLowerCase());
    expect(pick("mg")).toBe(KIND_COLOR.mag.toLowerCase());
    expect(pick("yr")).toBe(KIND_COLOR.year.toLowerCase());
    expect(pick("el")).toBe(KIND_COLOR.elem.toLowerCase());
    expect(pick("gn")).toBe(KIND_COLOR.genre.toLowerCase());
  });
});
