import { beforeEach, describe, expect, it } from "vitest";
import { __setAltIndexForTest } from "./clientSearch";
import type { MangaListItem } from "./schema";
import { byStory, hitThemes, markStory, peekStory, storySearch, wordForms } from "./storySearch";

const m = (slug: string, o: Partial<MangaListItem>): MangaListItem =>
  ({ slug, title: slug, title_kana: "", authors: [], original_authors: [], genres: [], themes: [], max_edition_volumes: 1, ...o }) as unknown as MangaListItem;
const G = [{ key: "baseball", name: "野球" }];
const items = () => [
  m("go", { title: "ヒカルの碁", catch: "碁盤に宿る平安の天才棋士の霊が、少年を囲碁の道へ導く。", themes: ["幽霊", "囲碁"], max_edition_volumes: 23 }),
  m("ghost", { title: "霊の話", catch: "ある夜、霊が見えるようになった。", max_edition_volumes: 2 }),
  m("mermaid", { title: "人魚シリーズ", authors: [{ name: "高橋留美子", kana: "タカハシルミコ" }], catch: "人魚の肉を食べた者は不老不死になる。", max_edition_volumes: 3 }),
  m("rookies", { title: "ROOKIES", genres: ["baseball"], catch: "不良だらけの部に、熱い教師が来た。", max_edition_volumes: 24 }),
  m("none", { title: "紹介文なし", themes: ["教師"] }),
];

describe("話の中身で探す", () => {
  beforeEach(() => __setAltIndexForTest({}));
  const hit = (q: string) => [...storySearch(q, items(), G)];

  it("全部の言葉が紹介文か要素にある作品だけ", () => {
    expect(hit("碁盤 霊")).toEqual([["go", 3]]); // 碁盤(紹介文)+霊(紹介文と、要素「幽霊」)
    expect(hit("霊")).toEqual([["go", 2], ["ghost", 1]]);
    expect(hit("碁盤 人魚")).toEqual([]);
  });
  it("要素だけに当たった作品も入る", () => {
    expect(hit("教師")).toEqual([["rookies", 1], ["none", 1]]);
    expect(hit("囲碁")).toEqual([["go", 2]]);
  });
  it("2つ目からの言葉は、作者やジャンルに当たるだけでもよい。 ただし話に当たる言葉が1つは要る", () => {
    expect(hit("高橋留美子 不老不死")).toEqual([["mermaid", 1]]);
    expect(hit("野球 教師")).toEqual([["rookies", 1]]);
    expect(hit("野球")).toEqual([]);
    expect(hit("高橋留美子 人魚")).toEqual([["mermaid", 1]]);
  });
  it("ひらがな・カタカナの違いを越える", () => {
    expect(wordForms("ひかる")).toEqual(["ひかる", "ヒカル"]);
    const list = [m("a", { catch: "ネコと暮らす" })];
    expect([...storySearch("ねこ", list)]).toEqual([["a", 1]]);
  });
  it("1文字の かな・英数字 では探さない", () => {
    expect(hit("の")).toEqual([]);
    expect(hit("a")).toEqual([]);
    expect(hit("碁").length).toBe(1);
  });
  it("同じ一覧・同じ言葉なら、数え直さずに前の結果を返す", () => {
    const list = items();
    expect(peekStory("碁盤", list)).toBeNull();
    const out = storySearch("碁盤", list);
    expect(storySearch("碁盤", list)).toBe(out);
    expect(peekStory("碁盤", list)).toBe(out);
    expect(peekStory("碁盤", items())).toBeNull();
  });
  it("並び = 当たった言葉の数 → 巻数", () => {
    const list = items();
    expect(byStory(new Map([["go", 1], ["ghost", 2], ["rookies", 1]]), [list[0], list[1], list[3]]).map((x) => x.slug)).toEqual(["ghost", "rookies", "go"]);
  });
  it("当たった言葉を分ける(記号が入っても壊れない)", () => {
    expect(markStory("人魚の肉", "人魚")).toEqual([{ t: "人魚", on: true }, { t: "の肉", on: false }]);
    expect(markStory("ネコがいる", "ねこ")).toEqual([{ t: "ネコ", on: true }, { t: "がいる", on: false }]);
    expect(markStory("何か(謎)", "(謎)")).toEqual([{ t: "何か", on: false }, { t: "(謎)", on: true }]);
    expect(markStory("そのまま", "の")).toEqual([{ t: "そのまま", on: false }]);
  });
  it("紹介文に無い言葉だけ、当たった要素の名前を出す", () => {
    expect(hitThemes(items()[4], "教師")).toEqual(["教師"]);
    expect(hitThemes(items()[0], "霊 碁")).toEqual([]);
  });
});
