import fs from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { ZEN_SPINES } from "./rareShelf";

describe("いつもの本屋に無い棚", () => {
  it("背表紙は、全集の全部に1冊ずつ在る(全集を足したら lib/rareShelf.ts にも足す)", () => {
    const view = JSON.parse(fs.readFileSync(path.join(process.cwd(), "data", "zenshuu-view.json"), "utf8")) as { collections: { key: string }[] };
    expect(ZEN_SPINES.map((x) => x[0]).sort()).toEqual(view.collections.map((c) => c.key).sort());
  });
  it("背の字は8字まで(それより長いと、背からはみ出す)", () => {
    for (const [, name] of ZEN_SPINES) expect([...name].length, name).toBeLessThanOrEqual(8);
  });
});
