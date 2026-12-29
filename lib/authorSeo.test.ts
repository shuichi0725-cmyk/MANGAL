import { describe, expect, it } from "vitest";
import { authorDescription, signature, type SeoWork } from "./authorSeo";

const w = (t: string, v: number, pop = 0, x: Partial<SeoWork> = {}): SeoWork => ({ s: t, t, v, pop, ...x });
const CHIBA = [
  w("ちかいの魔球", 9), w("ユキの太陽", 4, 30), w("あしたのジョー", 20, 9000, { m: "週刊少年マガジン" }), w("おれは鉄兵", 31, 40, { m: "週刊少年マガジン" }),
  w("のたり松太郎", 36, 20, { m: "ビッグコミック" }), w("あした天気になあれ", 58, 10), w("ひねもすのたり日記", 6, 50, { m: "ビッグコミック" }),
];

describe("作者の頁の説明文", () => {
  it("1つ目は人気、2つ目からは巻数の多い順", () => {
    expect(signature(CHIBA).map((x) => x.t)).toEqual(["あしたのジョー", "あした天気になあれ", "のたり松太郎", "おれは鉄兵"]);
  });
  it("代表作から始まり、掲載誌は2作以上の物だけ", () => {
    const d = authorDescription("ちばてつや", "チバテツヤ", CHIBA);
    expect(d.startsWith("『あしたのジョー』『あした天気になあれ』")).toBe(true);
    expect(d).toContain("主な掲載誌は週刊少年マガジン、ビッグコミック。");
  });
  it("人気の情報が無ければ巻数だけ・番外編と全集は代表作にしない", () => {
    const s = signature([w("名探偵コナン", 107), w("名探偵コナン特別編", 50), w("YAIBA", 24), w("青山剛昌短編集", 90)]);
    expect(s.map((x) => x.t)).toEqual(["名探偵コナン", "YAIBA"]);
  });
  it("寄せ集めの本しか無い人は、それを出す", () => {
    expect(signature([w("山田太郎短編集", 1), w("傑作選", 2)])).toHaveLength(2);
  });
  it("1作だけの人 = 紹介文が入り、「など」「発表年順」と書かない。 よみが名前と同じなら書かない", () => {
    const d = authorDescription("モモヤマハト", "モモヤマハト", [w("最果てに惑う", 1, 0, { p: "心を抉る人間ドラマ", pub: "ヒーローズ", y: 2023 })]);
    expect(d).toBe("モモヤマハトの漫画『最果てに惑う』。心を抉る人間ドラマ。ヒーローズ刊、2023年。全巻一覧・発売日・ISBNと、書店の購入リンクつき。");
  });
  it("全部の題名を出せる時は「など」を付けない・原作だけの人", () => {
    const d = authorDescription("原作 花子", "ゲンサクハナコ", [w("A作", 2, 0, { o: 1 }), w("B作", 1, 0, { o: 1 })]);
    expect(d.startsWith("原作 花子(ゲンサクハナコ)が原作の漫画2作品『A作』『B作』を発表年順に一覧。")).toBe(true);
  });
  it("題に作者の名前が入っていても、ふつうの作品なら代表作",() => {
    expect(signature([w("ねこぢるうどん", 3, 90), w("ぢるぢる日記", 1)])[0].t).toBe("ねこぢるうどん");
  });
  it("原作だけの作品は、自分で描いた作品が在れば1つ目にしない(2つ目からは入る)", () => {
    const s = signature([w("Pluto", 30, 99, { o: 1 }), w("ブラック・ジャック", 25, 50), w("火の鳥", 12, 10)]);
    expect(s.map((x) => x.t)).toEqual(["ブラック・ジャック", "Pluto", "火の鳥"]);
    expect(signature([w("古い", 1), w("長い", 9), w("原作", 20, 0, { o: 1 })]).map((x) => x.t)).toEqual(["長い", "原作", "古い"]);
  });
  it("ほとんど原作の人は、描いた扱いの作品が少し在っても、一番人気の原作から", () => {
    const s = signature([w("木偶", 1, 1), w("子連れ狼", 28, 90, { o: 1 }), w("弐十手物語", 110, 5, { o: 1 })]);
    expect(s[0].t).toBe("子連れ狼");
  });
  it("2〜3作なら、続編でも全部出す", () => {
    expect(authorDescription("あ", "ア", [w("空", 2), w("空 続", 1)])).toContain("2作品『空』『空 続』を");
  });
  it("160字を超えない(紹介文が長い時は後ろの決まり文句から落とす)", () => {
    expect(authorDescription("あ", "ア", [w("題", 1, 0, { p: "長".repeat(130), pub: "社" })]).length).toBeLessThanOrEqual(160);
  });
});
