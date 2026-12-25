import { describe, expect, it } from "vitest";
import { rankAxes } from "./ranking";
import type { MangaListItem } from "./schema";

const m = (slug: string, o: Partial<MangaListItem>): MangaListItem => ({
  slug, title: slug, title_kana: slug, cover: null, year_started: 2000, year_ended: null, status: "ongoing",
  authors: [{ name: "作画" }], original_authors: [{ name: "原作" }], genres: [], demographic: null, publisher: "", publishers: [],
  total_volumes: 1, max_edition_volumes: 1, ...o,
}) as MangaListItem;
const names = (a: { rows: { w: { s: string } }[] } | undefined) => a?.rows.map((r) => r.w.s);
const find = (L: MangaListItem[], t: string) => rankAxes(L, 2026).find((x) => x.t.includes(t));

describe("ランキングの軸", () => {
  const L = [
    m("live-long", { max_edition_volumes: 200, year_started: 1973, first_volume_date: "1973-06-21" }),
    m("rest", { max_edition_volumes: 111, status: "hiatus", year_started: 1976, first_volume_date: "1976-04" }),
    m("done-long", { max_edition_volumes: 201, status: "completed", year_started: 1976, year_ended: 2016 }),
    m("this-year", { max_edition_volumes: 48, status: "completed", year_ended: 2026, latest_date: "2026-03" }),
    m("short-new", { max_edition_volumes: 3, status: "completed", year_ended: 2026, latest_date: "2026-12", popularity: 1 }),
    m("short-old", { max_edition_volumes: 2, status: "completed", year_ended: 2025, latest_date: "2025-05-01", popularity: 99999, genres: ["bl"] }),
    m("reprint", { max_edition_volumes: 2, status: "completed", year_ended: 1989, latest_date: "2026-12-20" }),
  ];
  it("現役には休載も入る", () => {
    expect(names(find(L, "連載中"))).toEqual(["live-long", "rest"]);
    expect(names(find(L, "最古"))).toEqual(["live-long", "rest"]);
    expect(find(L, "最古")?.rows[0].v).toEqual(["", "53", "年目"]);
  });
  it("完結は終わった作品だけ・今年の大作は10巻以上", () => {
    expect(names(find(L, "巻数最長(完結)"))?.slice(0, 2)).toEqual(["done-long", "this-year"]);
    expect(names(find(L, "今年(2026年)"))).toEqual(["this-year"]);
  });
  it("短い完結作だけは人気の順。 登録の無い作品は入れない", () => {
    expect(names(find(L, "3巻以内"))).toEqual(["short-old", "short-new"]);
    expect(find(L, "3巻以内")?.rows.map((r) => r.sm)).toEqual([1, undefined]);
  });
  it("1巻の日付は、分かっている所まで出す", () => {
    expect(find(L, "1巻が出た")?.rows.map((r) => [r.v.join(""), r.d])).toEqual([["1973年", "1巻は1973年6月21日"], ["1976年", "1巻は1976年4月"]]);
  });
  it("当てはまる作品が無い軸は出さない・店で探す言葉は1人目(原作)", () => {
    expect(rankAxes([L[0]], 2026).map((x) => x.t)).toEqual(["巻数最長(連載中)", "最古の現役連載", "1巻が出たのはいつ? 現役最長キャリア"]);
    expect(rankAxes([L[0]], 2026)[0].rows[0].by).toBe("原作");
  });
});
