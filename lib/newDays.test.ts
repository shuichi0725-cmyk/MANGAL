import { describe, expect, it } from "vitest";
import { asked, byDate, datesOf, labelName, monthSpan, onAmazon, openOn, packFields, packs, readFields } from "./newDays";
import type { ShinkanItem } from "./shinkanDates";

const RK = "https://thumbnail.image.rakuten.co.jp/@0_mall/book/cabinet/0001/";
const B = (slug: string, vol: number | null, cover: string | null = `${RK}${slug}${vol}.jpg?_ex=200x200`): ShinkanItem => [slug, vol, slug, cover, "9784000000000", "山田・佐藤", "社", "レーベル"];

describe("新刊の1日ずつの計算", () => {
  it("月の日付の並び(うるう年・年またぎ)", () => {
    expect(monthSpan("2026-12")).toEqual(["2026-12-01", "2026-12-31"]);
    expect(monthSpan("2028-02")[1]).toBe("2028-02-29");
    expect(datesOf("2026-12-30", "2027-01-02")).toEqual(["2026-12-30", "2026-12-31", "2027-01-01", "2027-01-02"]);
  });
  it("今日が発売の無い日なら直前の発売日、無ければ最初の発売日。過ぎた月は、はじめから", () => {
    const d: [string, number][] = [["2026-12-24", 0], ["2026-12-25", 3], ["2026-12-26", 0], ["2026-12-27", 0], ["2026-12-28", 5]];
    expect(openOn(d, "2026-12-25")).toBe("2026-12-25");
    expect(openOn(d, "2026-12-27")).toBe("2026-12-25");
    expect(openOn(d, "2026-12-24")).toBe("2026-12-25");
    expect(openOn(d, "2027-02-01")).toBe("2026-12-25"); // 過ぎた月は、はじめから
    expect(openOn([["2027-03-01", 0]], "2026-12-25")).toBe("2027-03-01");
  });
  it("書影は可変部だけにしても、Amazon の頁が在るかを見分けられる", () => {
    const [x] = byDate("2026-12", { days: { "5": [B("a", 1)] }, unknown: [] })["2026-12-05"];
    expect(x[3]).toBe("book/cabinet/0001/a1.jpg");
    expect(onAmazon(x)).toBe(true);
    expect(onAmazon(B("a", 1, null))).toBe(false);
    expect(asked(x)).toBe("a 1巻 山田");
  });
  it("3冊以上まとめて出る作品は1枚に、表紙の無い本は後ろに", () => {
    const p = packs([B("x", 4, `${RK}x.gif?_ex=300x300`), B("y", 3), B("y", 2), B("y", 4), B("z", 7), B("z", 8)]);
    expect(p.map((q) => [q.x[0], q.no, q.n])).toEqual([["y", "2〜4巻", 3], ["z", "7巻", 1], ["z", "8巻", 1], ["x", "4巻", 1]]);
  });
  it("分野は短い印から引ける", () => {
    const f = readFields(packFields(["a", "b", "c", "a"], (s) => ({ a: "shounen", b: "josei" })[s]));
    expect([f("a"), f("b"), f("c"), f("新しい作品")]).toEqual(["s", "l", undefined, undefined]);
  });
  it("レーベルの名前の後ろの番号と二重書きを取る", () => {
    expect(labelName("ノヴァコミックス　2")).toBe("ノヴァコミックス");
    expect(labelName("ハーレクインコミックス・キララ　ハーレクインコミックス・キララ　CMK1242")).toBe("ハーレクインコミックス・キララ　CMK1242");
    expect(labelName("サイコミ")).toBe("サイコミ");
  });
});
