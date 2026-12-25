import { describe, expect, it } from "vitest";
import { fullCover, isEbookCover, isOpaque, slimCover } from "./coverSlim";

describe("fullCover", () => {
  it("restores the rakuten prefix/suffix from the slim form", () => {
    expect(fullCover("book/cabinet/5757/57572345.gif")).toBe(
      "https://thumbnail.image.rakuten.co.jp/@0_mall/book/cabinet/5757/57572345.gif?_ex=300x300",
    );
  });
  it("keeps a full URL as-is", () => {
    expect(fullCover("https://example.com/a.jpg")).toBe("https://example.com/a.jpg");
  });
  it("is null-safe", () => {
    expect(fullCover(null)).toBeNull();
    expect(fullCover(undefined)).toBeNull();
    expect(fullCover("")).toBeNull();
  });
});

describe("isEbookCover", () => {
  it("detects a Kobo ebook cover in slim form", () => {
    expect(isEbookCover("rakutenkobo-ebooks/cabinet/4011/2000006804011.jpg")).toBe(true);
  });
  it("detects a Kobo ebook cover in full URL form", () => {
    expect(
      isEbookCover(
        "https://thumbnail.image.rakuten.co.jp/@0_mall/rakutenkobo-ebooks/cabinet/4009/2000006804009.jpg?_ex=200x200",
      ),
    ).toBe(true);
  });
  it("does not flag a paper (rakuten books) cover", () => {
    expect(isEbookCover("book/cabinet/5757/57572345.gif")).toBe(false);
    expect(
      isEbookCover("https://thumbnail.image.rakuten.co.jp/@0_mall/book/cabinet/1234/9784088634418.jpg"),
    ).toBe(false);
  });
  it("is null-safe", () => {
    expect(isEbookCover(null)).toBe(false);
    expect(isEbookCover(undefined)).toBe(false);
    expect(isEbookCover("")).toBe(false);
  });
});

describe("isOpaque", () => {
  it("JPEG だけ。 分からない物は透けるとみなす(= 白地に置く)", () => {
    expect(isOpaque("https://thumbnail.image.rakuten.co.jp/@0_mall/book/cabinet/1/9784088634418.jpg?_ex=300x300")).toBe(true);
    expect(isOpaque("https://thumbnail.image.rakuten.co.jp/@0_mall/book/cabinet/1/57572345.gif?_ex=300x300")).toBe(false);
    for (const x of ["https://x/y.png", "https://x/y", "", null, undefined]) expect(isOpaque(x)).toBe(false);
  });
});

describe("slimCover", () => {
  it("fullCover で元に戻る・形が違う物はそのまま", () => {
    const u = "https://thumbnail.image.rakuten.co.jp/@0_mall/book/cabinet/1234/9784088634418.jpg?_ex=300x300";
    expect(slimCover(u)).toBe("book/cabinet/1234/9784088634418.jpg");
    expect(fullCover(slimCover(u))).toBe(u);
    for (const x of ["https://cover.openbd.jp/9784088634418.jpg", u.replace("300x300", "200x200")]) expect(fullCover(slimCover(x))).toBe(x);
    expect(slimCover(null)).toBeNull();
  });
});
