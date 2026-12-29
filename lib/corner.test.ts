import { describe, expect, it } from "vitest";
import fs from "node:fs";
import YAML from "yaml";
import { barStep, byName, editionLine, extraOf, gapponFill, type GapponItem, gapponRow, kanaGroups, labelText, leadOf, slim, withLeads } from "./corner";

describe("書影の可変部", () => {
  it("200x200 で入っている物も、ほかの頁と同じ短い形になる", () => {
    const p = "book/cabinet/4894/9784757554894_1_6.jpg";
    const u = `https://thumbnail.image.rakuten.co.jp/@0_mall/${p}`;
    expect(slim(`${u}?_ex=200x200`)).toBe(slim(`${u}?_ex=300x300`));
    expect(slim(`${u}?_ex=200x200`)).toBe(p);
    expect(slim(null)).toBeUndefined();
    expect(slim("")).toBeUndefined();
  });
});

describe("名前の順", () => {
  const L = [{ t: "NARUTO", k: "ナルト" }, { t: "がんばれ", k: "ガンバレ" }, { t: "蛙", k: "カエル" }, { t: "X", k: "" }, { t: "ゃんちゃ", k: "ャンチャ" }];
  it("頭の1文字ごとに分け、濁点・小さい字は清音に寄せる。 かなで始まらない物は先頭", () => {
    expect(kanaGroups(L).map(([h, l]) => [h, l.map((x) => x.t)])).toEqual([["ローマ字", ["X"]], ["か", ["蛙", "がんばれ"]], ["な", ["NARUTO"]], ["や", ["ゃんちゃ"]]]);
  });
  it("元の並びは変えない", () => {
    const before = L.map((x) => x.t);
    kanaGroups(L);
    expect(L.map((x) => x.t)).toEqual(before);
    expect(byName(L[2], L[1])).toBeLessThan(0);
  });
});

describe("合本", () => {
  it("1冊に何巻ずつか・何巻のうち何巻までか", () => {
    expect(gapponFill({ m: 2, n: 10, b: [5, 10] })).toBe("1冊に5巻");
    expect(gapponFill({ m: 7, n: 33, b: [5, 10, 15, 20, 25, 30, 33] })).toBe("1冊に3〜5巻");
    expect(gapponFill({ m: 4, n: 22, b: [6, 11, 17, 22], u: 29, x: 1 } as GapponItem)).toBe("29巻のうち22巻まで・1冊に5〜6巻");
    expect(gapponFill({ m: 2, n: 9, b: [4, 8], z: 1 })).toBe("1冊に4〜5巻"); // 0巻から
    expect(gapponFill({ m: 1, n: 3, b: [3] })).toBe("");
    expect(gapponFill({ m: 8 })).toBe("");
  });
  it("一覧のデータ: 必ず冊数が減り、各冊の終わりの巻が前へ進む", () => {
    const L = JSON.parse(fs.readFileSync("public/data/gappon-editions.json", "utf8")) as GapponItem[];
    expect(L.length).toBeGreaterThan(500);
    expect(new Set(L.map((x) => x.s + x.l + (x.y ?? ""))).size).toBe(L.length);
    for (const x of L) {
      expect([x.s, x.t, x.a, x.p, x.l, x.c, x.q].every(Boolean), x.s).toBe(true);
      if (x.n) expect(x.n, x.s).toBeGreaterThan(x.m);
      if (x.b) expect([x.b.length === x.m, x.b.every((v, i) => v > (x.b![i - 1] ?? 0))], x.s).toEqual([true, true]);
      if (x.u) expect(x.u, x.s).toBeGreaterThan(x.n!);
      expect(x.y || x.o, x.s).toBeTruthy(); // 行き先が無い物は無い
      expect(Object.keys(gapponRow(x)).some((k) => k === "k" || k === "e"), x.s).toBe(false);
    }
  });
});

describe("愛蔵版の帯", () => {
  it("45冊までは1冊ずつ、それより多い時は10冊ずつ", () => {
    expect([1, 45, 46, 128].map(barStep)).toEqual([1, 1, 10, 10]);
  });
  it("版の名・年・レーベル(かっこの前まで。 版の名と同じなら書かない)", () => {
    expect(editionLine("wideban", "1999", "ワイド版(SPコミックス)")).toBe("ワイド版・1999年〜");
    expect(editionLine("wideban", "1992", "少年サンデーコミックス<ワイド版>")).toBe("ワイド版・1992年〜・少年サンデーコミックス");
    expect(editionLine("deluxe", "2024", "講談社コミックスデラックス. 月刊少年マガジン")).toBe("デラックス版・2024年〜・講談社コミックスデラックス");
    expect(editionLine("kanzenban", "2018", "カラー完全版(2018)")).toBe("完全版・2018年〜・カラー完全版");
    expect(editionLine("shinsoban", "2026", "")).toBe("新装版・2026年〜");
    expect(editionLine("other", undefined, "限定版BOX")).toBe("特別な版・限定版BOX");
  });
});

describe("特装版に付く物", () => {
  const at = (i: number, ...words: string[]) => words.forEach((w) => expect([w, extraOf(w)]).toEqual([w, i]));
  it("本や冊子", () => at(0, "小冊子付き特装版", "ボイスドラマ&小冊子付き特装版", "イラストＢＯＯＫ付限定版", "レシピ本付特装版", "サービスカットイラストギャラリー『ムフフ本』付き特装版", "公式同人誌付き特装版", "描き下ろしマンガ付き特装版", "一色扉絵集つき特装版", "(秘)スケッチ集付き特装版", "なんか小さくてためになる豆本付き特装版", "ポストカードブック付き限定版"));
  it("CD", () => at(1, "ドラマCD付き特装版", "ＣＤ付き限定版", "キャンバスアート&ドラマCD付き特装版"));
  it("アニメ・DVD", () => at(2, "DVD付き限定版", "ブルーレイ付き限定版", "オリジナルアニメBlu-ray付き特装版", "OAD付き特装版", "オリジナルアニメＢＤ付き限定版"));
  it("グッズ", () => at(3, "アクリルスタンドつき特装版", "同梱版", "描き下ろしイラストカレンダー付き特装版", "ステンレスブックマーク付き限定版", "[マスキングテープ付特装版]", "エコバッグ付き特装版", "描き下ろし缶バッジ2種セット (第1弾) 付き特装版"));
  it("付く物の記載が無い", () => at(4, "特装版", "限定版", "初回限定版", "[特装版]", "豪華版", "劇場アニメ化記念限定版", "【特装版】種村有菜エディション"));
  it("札には、全体を囲むかっこを外して出す", () => {
    expect(labelText("[特装版]")).toBe("特装版");
    expect(labelText("【特装版】種村有菜エディション")).toBe("【特装版】種村有菜エディション");
    expect(labelText("[ピルケース&巾着袋付特装版]")).toBe("ピルケース&巾着袋付特装版");
  });
});

describe("画集の壁", () => {
  const ok = (x: number) => x % 10 === 3;
  it("1組に1冊だけ大きく・組の先頭へ。 どの冊も1回だけ出る", () => {
    const L = Array.from({ length: 20 }, (_, i) => i + 1);
    const w = withLeads(L, 7, ok);
    expect(w.filter(([, big]) => big).map(([x]) => x)).toEqual([3, 13]);
    expect(w[0]).toEqual([3, true]);
    expect(w.map(([x]) => x).sort((a, b) => a - b)).toEqual(L);
  });
  it("大きくしてよい物が無い組・半分に満たない最後の組は、大きくしない", () => {
    expect(withLeads([1, 2, 4], 7, ok).some(([, big]) => big)).toBe(false);
    expect(withLeads([1, 2, 4, 5, 6, 7, 8, 13], 7, ok).some(([, big]) => big)).toBe(false);
  });
});

describe("書評の書き出し", () => {
  it("見出しの行を飛ばす。 短い1文目は飛ばさず、次の文までつなげる", () => {
    expect(leadOf("二ノ宮知子『のだめカンタービレ』作品紹介\n\n音楽は、才能だけでは奏でられない。\n次。")).toBe("音楽は、才能だけでは奏でられない。次。");
    expect(leadOf("この漫画の主人公は、鳥の落書きです。\n冗談ではありません。")).toBe("この漫画の主人公は、鳥の落書きです。冗談ではありません。");
    expect(leadOf("序文：もっとも深い「問い」\nもしあなたが問われたら、何と答えるでしょうか。")).toBe("もしあなたが問われたら、何と答えるでしょうか。");
    expect(leadOf("見出しだけ")).toBe("見出しだけ");
  });
  it("本物の書評: どれも3行ぶんほど在り、本文の中の言葉そのまま", () => {
    const { sections } = YAML.parse(fs.readFileSync("data/seeds/ai-reviews.yml", "utf8")) as { sections: { reviews: { text: string }[] }[] };
    const all = sections.flatMap((x) => x.reviews.map((r) => r.text));
    expect(all.length).toBeGreaterThan(90);
    for (const t of all) {
      const l = leadOf(t);
      expect(l.length).toBeGreaterThanOrEqual(80);
      expect(t.split("\n").map((p) => p.trim()).join("")).toContain(l);
    }
  });
});
