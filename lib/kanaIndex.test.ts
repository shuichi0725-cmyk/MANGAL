import { describe, expect, it } from "vitest";
import { gyoOf, headText, kanaIndex, latin, parsePart, plain } from "./kanaIndex";

const R = (y: string) => ({ g: gyoOf(y), y, r: y });

describe("よみを並べる字にする", () => {
  it("濁点・小さい字・ひらがな・のばす音・記号を区別しない", () => {
    expect(plain("がッこう・ヴぃーナス")).toBe("カツコウウイナス");
    expect(plain("ABC 123")).toBe("");
    expect(headText("タカ")).toBe("たか");
  });
  it("行を決める(ヴ = あ行・かなで始まらない物は英数他)", () => {
    expect(["ヴィクター", "ガメラ", "ぱぴぷ", "ヱデン", "X", "", "漢字"].map(gyoOf)).toEqual(["a", "ka", "ha", "wa", "other", "other", "other"]);
    expect(["Ｓ", "s", "100万回", "【"].map(latin)).toEqual(["S", "S", "0", "~"]);
  });
});

describe("kanaIndex", () => {
  it("「か」と「が」を離さずに並べ、頭の2文字の表に最初の頁を書く", () => {
    const x = kanaIndex(["ガイ", "カイ", "カア", "キミ", "カイコ"].map(R), 2, { deep: 99 });
    expect(x.parts["ka-1"].rows).toEqual(["カア", "カイ"]);
    expect(x.parts["ka-2"].rows).toEqual(["ガイ", "カイコ"]);
    expect(x.table.ka).toEqual([["カア", 1, 1], ["カイ", 3, 1], ["キミ", 1, 3]]);
    expect(x.gyo.find((g) => g.key === "ka")).toMatchObject({ count: 5, pages: 3 });
    expect(x.parts["sa-1"]).toBeUndefined();
  });
  it("数の多い2文字だけ、3文字目の表を持つ", () => {
    const x = kanaIndex(["タカ", "タカギ", "タカハシ", "タカハタ", "タニ"].map(R), 10, { deep: 3 });
    expect(x.deep).toEqual({ タカ: [["タカキ", 1, 1], ["タカハ", 2, 1]] });
    expect(x.parts["ta-1"].keys).toEqual(["タカ", "タカキ", "タカハ", "タカハ", "タニ"]);
  });
  it("whole = 同じ2文字を頁で分けない。 頁の数は、割り算した数より減らない", () => {
    const names = [...Array<string>(12).fill("タカハシ"), ...Array<string>(5).fill("タニ"), ...Array<string>(4).fill("チバ"), ...Array<string>(3).fill("ツダ"), "テヅカ"];
    const x = kanaIndex(names.map(R), 10, { whole: true, deep: 99 });
    const pages = Object.entries(x.parts).filter(([k]) => k.startsWith("ta-"));
    expect(pages.length).toBeGreaterThanOrEqual(Math.ceil(names.length / 10));
    for (const [h, n, p] of x.table.ta) expect(x.parts[`ta-${p}`].keys.filter((k) => k.startsWith(h)).length).toBe(n);
  });
  it("全部がどこか1頁にだけ載る", () => {
    const list = Array.from({ length: 1234 }, (_, i) => ({ g: i % 3 ? "sa" : "wa", y: i % 3 ? "サトウ" : "ワタナベ", r: i }));
    for (const whole of [true, false]) {
      const x = kanaIndex(list, 300, { whole, deep: 99 });
      const all = Object.values(x.parts).flatMap((p) => p.rows);
      expect(all.length).toBe(1234);
      expect(new Set(all).size).toBe(1234);
    }
  });
  it("英数他 = A〜Z → 数字 → そのほか", () => {
    const x = kanaIndex(["7人", "BECK", "「", "AKIRA", "Bッチ"].map(R), 10, { deep: 1 });
    expect(x.table.other).toEqual([["A", 1, 1], ["B", 2, 1], ["0", 1, 1], ["~", 1, 1]]);
    expect(x.deep).toEqual({});
  });
});

describe("parsePart", () => {
  it("行と頁番号に分ける", () => {
    expect(parsePart("ka-3")).toEqual({ key: "ka", page: 3 });
    expect(["ka", "ka-0", "ka-x", "-1", "_empty"].map(parsePart)).toEqual([null, null, null, null, null]);
  });
});
