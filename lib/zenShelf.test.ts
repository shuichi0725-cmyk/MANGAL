import { describe, expect, it } from "vitest";
import view from "../data/zenshuu-view.json";
import { REST, tidy, zenDate, zenQuery, zenShelf } from "./zenShelf";
import type { ZenshuuCollection, ZenshuuView, ZenshuuWork } from "./zenshuu";

const make = (works: ZenshuuWork[], more: Partial<ZenshuuCollection> = {}): ZenshuuCollection => ({ key: "k", name: "山田太郎全集", publisher: "p", total: 1, years: "2000", axis: "num", linked: 0, complete: true, covers: [], works, ...more });

describe("全集の棚", () => {
  it("書誌の記号を、読める形にする", () => {
    expect(tidy("カムイ伝全集 : 決定版. 第1部 3(玉手騒動の巻)")).toBe("カムイ伝全集 決定版 第1部 3(玉手騒動の巻)");
    expect(tidy("四つの犯罪 ; 七つの墓場 1 (四つの犯罪・七つの墓場)")).toBe("四つの犯罪・七つの墓場");
    expect(tidy("I.L")).toBe("I.L");
    expect(["2013.9", "2009-10", "1977.6-", "2006年05", "1989", "", undefined].map(zenDate)).toEqual(["2013年9月", "2009年10月", "1977年6月", "2006年5月", "1989年", "", ""]);
  });
  it("番号の順に並べ、その作品の何巻目かを背の下に書く(1冊だけの作品には書かない)", () => {
    const { works, spines } = zenShelf(make([
      { name: "ブッダ", vols: [{ n: 3, t: "ブッダ 2", s: "buddha" }, { n: 1, t: "ブッダ 1", s: "buddha" }] },
      { name: "罪と罰", vols: [{ n: 2, t: "罪と罰", s: "tsumi" }] },
    ]));
    expect(spines.map((x) => [x.n, x.b, x.m, x.s, x.g])).toEqual([[1, "ブッダ", "1", "buddha#v1", 0], [2, "罪と罰", undefined, "tsumi", 1], [3, "ブッダ", "2", "buddha#v2", 0]]);
    expect(works).toEqual([{ t: "ブッダ", n: 2, at: 0 }, { t: "罪と罰", n: 1, at: 1 }]);
  });
  it("題の終わりの数字を落とした作品名は、元に戻す", () => {
    const { works, spines } = zenShelf(make([{ name: "ナンバー", vols: [{ n: 1, t: "ナンバー7 1", s: "a" }, { n: 2, t: "ナンバー7 2", s: "a" }] }, { name: "アバンチュール", vols: [{ n: 3, t: "アバンチュール21", s: "b" }] }]));
    expect(works.map((w) => w.t)).toEqual(["ナンバー7", "アバンチュール21"]);
    expect(spines.map((x) => [x.b, x.m, x.s])).toEqual([["ナンバー7", "1", "a#v1"], ["ナンバー7", "2", "a#v2"], ["アバンチュール21", undefined, "b"]]);
  });
  it("巻の数が抜けた題は、前後がきちんと並んでいる時だけ、並びの番号で埋める", () => {
    const bj = (t: string, n: number) => ({ n, t, s: "bj" });
    expect(zenShelf(make([{ name: "BJ", vols: [bj("BJ 1", 1), bj("BJ", 2), bj("BJ 3", 3)] }, { name: "x", vols: [{ n: 9, t: "x", s: "x" }, { n: 10, t: "y", s: "y" }] }])).spines.slice(0, 3).map((x) => [x.m, x.s])).toEqual([["1", "bj"], ["2", "bj"], ["3", "bj"]].map(([m, s]) => [m, `${s}#v${m}`]));
    expect(zenShelf(make([{ name: "BJ", vols: [bj("BJ 1", 1), bj("BJ", 2), bj("BJ 5", 3)] }])).spines.map((x) => x.m)).toEqual(["1", undefined, "5"]);
  });
  it("「その他」の束は、題に部の名があれば部で分ける。 店で探す言葉は全集の題", () => {
    const { works, spines } = zenShelf(make([{ name: "その他・巻題確認中", vols: [{ n: 1, t: "山田太郎全集 : 決定版. 第1部 1(夜の巻)", s: "y" }, { n: 2, t: "山田太郎全集 : 外伝 : 決定版. 1(朝の巻)" }, { n: 3, t: "山田太郎全集. 別巻2" }] }]));
    expect(works.map((w) => w.t)).toEqual(["第1部", "外伝", REST]);
    expect(spines.map((x) => x.b)).toEqual(["夜の巻", "朝の巻", "別巻"]);
    expect(zenQuery(spines[0], "第1部", "山田太郎全集")).toBe("山田太郎全集 決定版 第1部 1");
    expect(zenQuery({ g: 0, b: "", t: "ブッダ 1" }, "ブッダ", "手塚治虫漫画全集")).toBe("ブッダ 手塚治虫漫画全集");
  });
  it("巻の番号の無い全集は、作品ごと・巻の順", () => {
    expect(zenShelf(make([{ name: "Q太郎", vols: [{ t: "Q太郎. 2" }, { t: "Q太郎. 1" }] }, { name: "P", vols: [{ t: "P. 1" }] }], { axis: "works" })).spines.map((x) => [x.t, x.n, x.m])).toEqual([["Q太郎 1", 1, undefined], ["Q太郎 2", 2, undefined], ["P 1", 1, undefined]]);
  });
  it("本物のデータ: どの巻も1回だけ棚に並び、背に書く題がある", () => {
    for (const c of (view as unknown as ZenshuuView).collections) {
      const { works, spines } = zenShelf(c);
      expect(spines).toHaveLength((c.works ?? []).reduce((a, w) => a + w.vols.length, 0));
      expect(works.reduce((a, w) => a + w.n, 0)).toBe(spines.length);
      expect(spines.filter((x) => !x.b.trim() || !x.t).map((x) => x.t)).toEqual([]);
      works.forEach((w, g) => expect(spines[w.at].g).toBe(g));
    }
  });
});
