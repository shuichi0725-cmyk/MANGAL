import { describe, expect, it } from "vitest";
import type { Volume } from "./schema";
import { breakParts, coverOf, dots, factLine, firstIndex, outCount, shelfCols, shelfCut, span, specs, stageVols, textEm } from "./stageView";

const V = (...ns: number[]) => ns.map((number) => ({ number, release_date: `20${10 + Math.floor(number)}-04-07` }) as Volume);
const RK = "https://thumbnail.image.rakuten.co.jp/@0_mall/book/cabinet/2558/9784065102558.jpg?_ex=300x300";

describe("stageView", () => {
  it("巻のデータは使う物だけ・番号順・書影は戻せる形に縮める", () => {
    const [a, b] = stageVols([
      { number: 2, cover_url: null, kindle_asin: null, variants: [] },
      { number: 1, cover_url: RK, isbn13: 9784065102558, asin: "X", description: "" },
    ] as unknown as Volume[]);
    expect(a).toEqual({ number: 1, isbn13: "9784065102558", cover_url: "book/cabinet/2558/9784065102558.jpg" });
    expect(coverOf(a)).toBe(RK);
    expect(b).toEqual({ number: 2 });
  });
  it("0巻のある作品も1巻から見せる", () => {
    expect(firstIndex(V(0, 1, 2))).toBe(1);
    expect(firstIndex(V(3, 4))).toBe(0);
  });
  it("棚の段と、長い作品の見せ始め", () => {
    expect(shelfCols(14)).toEqual([5, 6]);
    expect(shelfCols(116)).toEqual([7, 8]);
    expect(shelfCut(14, 5)).toBeNull();
    expect(shelfCut(116, 7)).toEqual([14, 7]);
    // 隠れるのは必ず1段より多い(1〜2冊だけ隠して押させない)
    for (let n = 1; n < 260; n++) for (const c of shelfCols(n)) {
      const cut = shelfCut(n, c);
      if (cut) expect(n - cut[0] - cut[1]).toBeGreaterThan(c);
    }
  });
  it("事実の並び", () => {
    const base = { yearStarted: 2017, yearEnded: 2020, editions: 1, anime: true, animeYear: 2019, today: "2026-12-25" };
    expect(specs({ ...base, vols: V(1, 2, 3), status: "completed" })).toEqual([["全3巻", "完結"], ["2017–2020", "刊行"], ["アニメ化", "2019年"]]);
    expect(specs({ ...base, anime: false, vols: V(1), status: "completed" })).toEqual([["全1巻", "1冊で読み終わる"], ["2011.4.7", "発売"]]);
    expect(specs({ ...base, anime: false, editions: 5, vols: V(1, 17), status: "ongoing" })).toEqual([["既刊1巻", "連載中"], ["2027.4.7", "17巻発売予定"], ["5種類", "版"]]);
    expect(specs({ ...base, anime: false, vols: V(17), status: "ongoing" })).toEqual([["17巻", "これから発売"], ["2027.4.7", "発売予定"]]);
    // サーバ描画(今日が分からない)では発売前と言わない
    expect(specs({ ...base, anime: false, today: null, vols: V(1, 17), status: "hiatus" })[1]).toEqual(["2027.4.7", "17巻(最新)"]);
  });
  it("既刊は発売前を数えない・期間は日付で並べる", () => {
    expect(outCount(V(1, 2, 17), "2026-12-25")).toBe(2);
    expect(outCount(V(1, 2, 17), null)).toBe(17);
    expect(outCount(V(17), "2026-12-25")).toBe(17);
    expect(span([{ number: 0, release_date: "2012-05-18" }, { number: 1, release_date: "2005-02-18" }, { number: 2 }] as Volume[])).toBe("2005.2 〜 2012.5");
    expect(span(V(3))).toBe("2013.4");
    expect(span([{ number: 1 }] as Volume[])).toBe("");
  });
  it("紹介文の無い作品の一文", () => {
    expect(factLine({ originals: ["原作者"], authors: ["作画者"], genres: ["恋愛", "日常", "学園"], publisher: "講談社", year: 2017 })).toBe("原作者原作、作画者による恋愛・日常漫画。講談社から2017年に刊行。");
    expect(factLine({ originals: [], authors: ["作者"], genres: [] })).toBe("作者による漫画。");
    expect(factLine({ originals: [], authors: ["甲", "乙", "丙", "丁"], genres: [] })).toBe("甲・乙・丙ほかによる漫画。");
  });
  it("日付と文字の幅", () => {
    expect(dots("2019-04-07")).toBe("2019.4.7");
    expect(dots("2019-10")).toBe("2019.10");
    expect(textEm("9巻をKindleで見る")).toBeCloseTo(0.6 + 2 + 3.6 + 3);
  });
});

describe("breakParts", () => {
  it("!? の後ろで分ける・文末と閉じ括弧の前では分けない・つなげると元に戻る", () => {
    const t = "宇宙人が毎日ついてくる!?気まぐれな「うそ!」と言う!";
    expect(breakParts(t)).toEqual(["宇宙人が毎日ついてくる!?", "気まぐれな「うそ!」と言う!"]);
    expect(breakParts(t).join("")).toBe(t);
    expect(breakParts("静かな話。")).toEqual(["静かな話。"]);
  });
});
