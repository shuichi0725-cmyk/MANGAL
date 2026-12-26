import { describe, expect, it } from "vitest";
import { cellLabel, ownedNote, type IndexFacts } from "./myShelf";
import { nextSoon, releasedOf, soonDay, soonIn, soonOf, type Soon } from "./shelfSoon";
import type { ShinkanItem, ShinkanMonth } from "./shinkanDates";

const book = (slug: string, n: number | null): ShinkanItem => [slug, n, slug, null, null, "", "", ""];
const month = (days: Record<string, ShinkanItem[]>, unknown: ShinkanItem[] = []): ShinkanMonth => ({ days, unknown });

describe("これから出る巻", () => {
  it("月の表から、明日より先の巻だけを拾う(今日の分は、もう出ている)", () => {
    const out = soonIn("2026-12", month({ "26": [book("a", 1)], "27": [book("b", 2)], "28": [book("c", 3), book("c", 3), book("d", null)] }), "2026-12-27");
    expect([...out]).toEqual([["c", [[3, "2026-12-28"]]]]);
  });
  it("日が決まっていない巻は、来月から先の分だけ", () => {
    expect([...soonIn("2026-12", month({}, [book("a", 2)]), "2026-12-27")]).toEqual([]);
    expect([...soonIn("2027-01", month({}, [book("a", 2)]), "2026-12-27")]).toEqual([["a", [[2, "2027-01"]]]]);
  });
  it("月をまたいで、早い順に並ぶ", () => {
    const out = soonIn("2027-01", month({ "4": [book("a", 27)] }), "2026-12-27");
    soonIn("2027-03", month({ "4": [book("a", 28)] }), "2026-12-27", out);
    expect(out.get("a")).toEqual([[27, "2027-01-04"], [28, "2027-03-04"]]);
  });
  it("表に無い作品は、最新の巻の月で見分ける", () => {
    const m = { slug: "a", max_edition_volumes: 9, latest_date: "2027-06" };
    expect(soonOf(m, new Map(), "2026-12-27")).toEqual([[9, "2027-06"]]);
    expect(soonOf({ ...m, latest_date: "2026-12" }, null, "2026-12-27")).toEqual([]);
    expect(soonOf(m, new Map([["a", [[8, "2027-01-04"], [9, "2027-06-04"]] as Soon[]]]), "2026-12-27")).toHaveLength(2);
    // 表が無い時(羅針盤でまだ読めていない間)は、日付で見る
    expect(soonOf({ ...m, latest_date: "2026-12-28" }, null, "2026-12-27")).toEqual([[9, "2026-12-28"]]);
    expect(soonOf({ ...m, latest_date: "2026-12-27" }, null, "2026-12-27")).toEqual([]);
  });
  it("出ている巻の数から、まだの巻を引く(ほかの版の若い巻は引かない)", () => {
    expect(releasedOf(42, [[42, "2027-01-15"]])).toBe(41);
    expect(releasedOf(12, [[11, "2027-01-15"], [12, "2027-03-15"]])).toBe(10);
    expect(releasedOf(38, [[3, "2027-01-15"]])).toBe(38); // 文庫版の3巻がこれから出る
    expect(releasedOf(39, [[3, "2027-01-15"], [39, "2027-01-20"]])).toBe(38);
    expect(releasedOf(2, [[1, "2027-01-15"], [2, "2027-01-15"]])).toBe(0); // 2冊同時に始まる新作
    expect(releasedOf(5, [])).toBe(5);
  });
  it("次に出る巻と、日付の書き方", () => {
    expect(nextSoon(10, [[12, "2027-03"], [11, "2027-01-04"]])).toEqual([11, "2027-01-04"]);
    expect(nextSoon(12, [[11, "2027-01-04"]])).toBeNull();
    expect([soonDay("2027-01-04"), soonDay("2027-03")]).toEqual(["1/4", "3月"]);
  });
});

describe("もってるの札 × これから出る巻", () => {
  const f = (max_edition_volumes: number, status: IndexFacts["status"] = "ongoing"): IndexFacts => ({ max_edition_volumes, status });
  it("まだ出ていない巻を「出ています」と言わない(ひらやすみ型 = 12/28発売の11巻)", () => {
    const n = ownedNote({ owned: 8 }, f(11), null, [[11, "2026-12-28"]]);
    expect(n).toMatchObject({ kind: "behind", next: [9, 10], total: 10, soon: [11, "2026-12-28"] });
    expect(n.text).toBe("8巻まで所持 → 9・10巻が出ています");
  });
  it("出た分を全部持っていて、次の発売日が決まっている = もうすぐ", () => {
    expect(ownedNote({ owned: 10 }, f(11), null, [[11, "2026-12-28"]])).toMatchObject({ kind: "soon", next: [], total: 10, text: "10巻まで所持・11巻は 12/28 発売" });
  });
  it("完結の印が先に付いても、最後の巻が出るまでは「全巻」と言わない", () => {
    expect(ownedNote({ owned: 9 }, f(10, "completed"), null, [[10, "2027-01-25"]]).kind).toBe("soon");
    expect(ownedNote({ owned: 8 }, f(10, "completed"), null, [[10, "2027-01-25"]])).toMatchObject({ kind: "behind", next: [9] });
    expect(ownedNote({ owned: 10 }, f(10, "completed")).kind).toBe("complete");
  });
  it("予約した巻まで「持っている」にした人には、その先だけを知らせる", () => {
    expect(ownedNote({ owned: 11 }, f(12), null, [[11, "2026-12-28"], [12, "2027-03-28"]])).toMatchObject({ kind: "soon", soon: [12, "2027-03-28"] });
    expect(ownedNote({ owned: 11 }, f(11), null, [[11, "2026-12-28"]]).kind).toBe("caught-up");
  });
});

describe("表紙の下の2行", () => {
  const own = (owned: number, max: number, status: IndexFacts["status"], soon: Soon[] = []) =>
    cellLabel({ shelf: "own", owned }, ownedNote({ owned }, { max_edition_volumes: max, status }, null, soon), status, null, soon);
  it("もってる", () => {
    expect(own(111, 116, "ongoing")).toEqual(["112〜116巻", "111巻まで"]);
    expect(own(26, 27, "ongoing", [[27, "2027-01-04"]])).toEqual(["1/4 発売", "27巻"]);
    expect(own(39, 39, "hiatus")).toEqual(["39巻まで", "休載中"]);
    expect(own(15, 15, "ongoing")).toEqual(["15巻まで", "最新まで"]);
    expect(own(23, 23, "completed")).toEqual(["全23巻", ""]);
    expect(own(0, 2, "ongoing")).toEqual(["1・2巻", "まだ0冊"]);
  });
  it("ほしい・おすすめ！", () => {
    const wish = (total: number | null, status: string, soon: Soon[] = []) => cellLabel({ shelf: "wish" }, null, status, total, soon);
    expect(wish(42, "completed")).toEqual(["全42巻", ""]);
    expect(wish(20, "ongoing")).toEqual(["20巻まで", "連載中"]);
    expect(wish(9, "completed", [[10, "2027-01-25"]])).toEqual(["9巻まで", "連載中"]);
    expect(wish(0, "ongoing", [[1, "2027-01-15"]])).toEqual(["1/15 発売", "1巻"]);
    expect(wish(null, "ongoing")).toEqual(["", ""]);
  });
});
