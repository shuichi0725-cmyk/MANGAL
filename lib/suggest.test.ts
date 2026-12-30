import fs from "node:fs";
import path from "node:path";
import { beforeAll, describe, expect, it } from "vitest";
import { __resetHayForTest, __resetSearchCacheForTest, searchWithTiers, setAltIndex } from "./clientSearch";
import { decodeListIndex } from "./listIndexDecode";
import type { MangaListItem } from "./schema";
import { suggest, typed } from "./suggest";

const read = (f: string) => JSON.parse(fs.readFileSync(path.join(__dirname, "..", ".preview-data", f), "utf8"));
let items: MangaListItem[];
beforeAll(() => {
  __resetHayForTest();
  __resetSearchCacheForTest();
  items = decodeListIndex(read("manga-list-index.json"));
  setAltIndex(read("manga-alt-index.json"));
});

describe("検索窓の候補", () => {
  it("題名をそのまま打つと、その本が先頭の強さで出る", () => {
    for (const m of items.slice(0, 40)) {
      const top = suggest(m.title, items);
      expect(top.some((x) => x.title === m.title), m.title).toBe(true);
    }
  });
  it("候補は8作まで・すべて検索の結果に在る本", () => {
    const t = searchWithTiers("の", items);
    const top = suggest("の", items);
    expect(top).toHaveLength(8);
    expect(top.every((m) => t.has(m.slug))).toBe(true);
  });
  it("外国語の題だけに当たった本は、題名に当たった本より後ろ", () => {
    const base = { ...items[0], subtitle: null, authors: [], original_authors: [], popularity: 9999 };
    const xs = [{ ...base, slug: "far", title: "あいう", title_kana: "アイウ" }, { ...base, slug: "near", title: "青いワンの旅", title_kana: "アオイワンノタビ", popularity: 1 }] as MangaListItem[];
    __resetHayForTest();
    __resetSearchCacheForTest();
    setAltIndex({ far: ["ワンワン"] });
    expect(suggest("ワン", xs).map((m) => m.slug)).toEqual(["near", "far"].filter((s) => searchWithTiers("ワン", xs).has(s)));
    expect(suggest("ワン", xs)[0].slug).toBe("near");
    __resetHayForTest();
    __resetSearchCacheForTest();
    setAltIndex(read("manga-alt-index.json"));
  });
  it("打ち間違いは候補では拾わない(重い)。 その後の検索は、今までどおり拾う", () => {
    const m = items.find((x) => /^[ァ-ヶー]{8,}$/.test(x.title))!;
    const bad = `${m.title.slice(0, 3)}ヌ${m.title.slice(4)}`;
    expect(suggest(bad, items)).toEqual([]);
    expect(searchWithTiers(bad, items).has(m.slug)).toBe(true);
  });
  it("変換の途中の英字だけを外す", () => {
    expect(["わんp", "わんぴーs", "ワンｐ", "one p", "X", "進撃no", " あ "].map(typed)).toEqual(["わん", "わんぴー", "ワン", "one p", "X", "進撃no", "あ"]);
    expect(suggest("  ", items)).toEqual([]);
  });
});
