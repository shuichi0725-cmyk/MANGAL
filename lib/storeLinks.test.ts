import { describe, expect, it } from "vitest";
import { amazonFor, ownNames, ownQuery, shareKindle } from "./storeLinks";

const kobo = "https://thumbnail.image.rakuten.co.jp/@0_mall/rakutenkobo-ebooks/cabinet/6461/2000000006461.jpg?_ex=300x300";

describe("amazonFor", () => {
  it("電子版の書影を借りている巻は名前で検索・紙の印が在れば商品ページへ直行", () => {
    expect(amazonFor("9784091207739", kobo, "うる星やつら 16").dp).toBe(false);
    const r = amazonFor("9784091207739", kobo, "うる星やつら 16", true);
    expect(r.dp).toBe(true);
    expect(r.paper).toContain("/dp/4091207731");
  });
});

describe("shareKindle", () => {
  const v = (number: number, kindle_asin?: string) => ({ number, kindle_asin });
  it("巻の並びが同じ刷は番号を分け合う(自分の番号が優先)", () => {
    const [a, b] = shareKindle([[v(1), v(2, "OLD2")], [v(1, "NEW1"), v(2, "NEW2")]]);
    expect(a.map((x) => x.kindle_asin)).toEqual(["NEW1", "OLD2"]);
    expect(b.map((x) => x.kindle_asin)).toEqual(["NEW1", "NEW2"]);
  });
  it("巻割りが違う刷には渡さない", () => {
    const [a] = shareKindle([[v(1), v(2), v(3)], [v(1, "X1"), v(2, "X2")]]);
    expect(a.every((x) => !x.kindle_asin)).toBe(true);
  });
});

describe("巻ごとに作者がちがう本", () => {
  const t = (...a: string[]) => a.map((title_display) => ({ title_display }));
  it("その巻の題と作者で探す", () => {
    expect(ownNames(t("失われたタリスマン(吉富昭仁)", "暗黒の魔道士(羽衣翔)", "愛と哀しみのバンパイア(MEIMU)〔新3〕"))).toBe(true);
    expect(ownQuery("愛と哀しみのバンパイア(MEIMU)〔新3〕")).toBe("愛と哀しみのバンパイア MEIMU");
  });
  it("上下や名前の無い巻がある版では効かない", () => {
    expect(ownNames(t("京都編(上)", "京都編(下)", "東京編(上)"))).toBe(false);
    expect(ownNames(t("第1巻(全集21)", "第2巻(全集22)", "第3巻(全集23)"))).toBe(false);
    expect(ownNames([...t("A(甲)", "B(乙)", "C(丙)"), {}])).toBe(false);
  });
});
