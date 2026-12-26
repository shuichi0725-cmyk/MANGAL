import fs from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";

const files = (fs.readdirSync("app", { recursive: true }) as string[]).filter((f) => /(page|layout)(\.\w+)?\.tsx$/.test(f)).map((f) => path.join("app", f));

describe("共有した時の絵", () => {
  it("頁で openGraph を書く時は、既定(OG)か images を入れる = 入れないと layout の絵が消える", () => {
    const use = files.filter((f) => /openGraph:/.test(fs.readFileSync(f, "utf8")));
    expect(use.length).toBeGreaterThan(9);
    expect(use.filter((f) => !/openGraph:\s*\{\s*(\.\.\.OG\b|[^]*?\bimages:)/.test(fs.readFileSync(f, "utf8")))).toEqual([]);
  });
});
