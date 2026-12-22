import { describe, expect, it } from "vitest";
import { releaseSentence, seoAllAuthors, seoOriginals, seoTitleAuthors } from "./mangaSeo";

const p = (...ns: string[]) => ns.map((name) => ({ name })) as never;

describe("mangaSeo", () => {
  it("原作者がいる作品は 原作・作画 の順", () => {
    const m = { authors: p("吉田史朗"), original_authors: p("麻生羽呂") };
    expect(seoTitleAuthors(m)).toBe("麻生羽呂・吉田史朗");
    expect(seoAllAuthors(m)).toEqual(["麻生羽呂", "吉田史朗"]);
  });
  it("原作者が複数でも作画が題に残る", () => {
    expect(seoTitleAuthors({ authors: p("C"), original_authors: p("A", "B") })).toBe("A・Cほか");
  });
  it("原作者がいない作品は従来どおり(2名まで)", () => {
    expect(seoTitleAuthors({ authors: p("A"), original_authors: [] })).toBe("A");
    expect(seoTitleAuthors({ authors: p("A", "B"), original_authors: [] })).toBe("A・B");
    expect(seoTitleAuthors({ authors: p("A", "B", "C"), original_authors: [] })).toBe("A・Bほか");
    expect(seoTitleAuthors({ authors: [], original_authors: [] })).toBe("");
  });
  it("同じ人が両方に居る時は1回だけ・役割語は名前にしない", () => {
    const m = { authors: p("A"), original_authors: p("A", "企画") };
    expect(seoOriginals(m)).toEqual([]);
    expect(seoTitleAuthors(m)).toBe("A");
  });
  it("発売の文は日付の前後で変わらず、日が無ければ出さない", () => {
    expect(releaseSentence(false, 20, "2099-01-05")).toBe("最新刊20巻は2099年1月5日発売。");
    expect(releaseSentence(true, 12, "2026-12-17")).toBe("最終巻12巻は2026年12月17日発売。");
    expect(releaseSentence(false, 3, "2026-12")).toBe("");
  });
});
