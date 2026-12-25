import { describe, expect, it } from "vitest";
import { compareBy, HEAD_SORTS, isSortId, SORTS, type SortId } from "./listSort";
import type { MangaListItem } from "./schema";

const M = (slug: string, o: Partial<MangaListItem>) => ({ slug, title: slug, title_kana: slug, authors: [], original_authors: [], year_started: 2000, max_edition_volumes: 1, status: "completed", ...o }) as unknown as MangaListItem;
const list = [
  M("ア", { authors: [{ name: "山田", kana: "ヤマダ" }], magazine: "m2", max_edition_volumes: 9, latest_date: "2001-01-01" }),
  M("イ", { authors: [{ name: "青木", kana: "アオキ" }], max_edition_volumes: 0, status: "ongoing" }),
  M("ウ", { original_authors: [{ name: "加藤", kana: "カトウ" }], authors: [{ name: "青木", kana: "アオキ" }], magazine: "m1", max_edition_volumes: 3, latest_date: "2020-05-01", status: "hiatus" }),
  M("エ", { magazine: "m1", latest_date: "2010-01-01" }),
] as MangaListItem[];
const name = (k: string) => ({ m1: "りぼん", m2: "アフタヌーン" })[k] ?? k;
const by = (s: SortId) => [...list].sort(compareBy(s, name)).map((m) => m.slug).join("");

describe("一覧表の見出しの並べ替え", () => {
  it("文字の列は、空の行が逆順でも最後に来る", () => {
    expect(by("author")).toBe("イウアエ");
    expect(by("author-desc")).toBe("アウイエ");
    expect(by("magazine")).toBe("アウエイ");
    expect(by("magazine-desc")).toBe("ウエアイ");
    expect(by("latest-asc")).toBe("アエウイ");
    expect(by("kana-desc")).toBe("エウイア");
  });
  it("巻の少ない順は、巻数の分からない作品を最後にする", () => expect(by("vols-asc")).toBe("エウアイ"));
  it("連載中 → 休載 → 完結", () => {
    expect(by("on")).toBe("イウアエ");
    expect(by("done")).toBe("アエウイ");
  });
  it("アドレスの s= に書ける並びだけを通す", () => {
    expect([...SORTS.map((x) => x.id), ...Object.keys(HEAD_SORTS)].every(isSortId)).toBe(true);
    expect([null, "", "x", "toString"].some(isSortId)).toBe(false);
  });
});
