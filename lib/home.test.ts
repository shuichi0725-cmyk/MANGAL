import fs from "node:fs";
import path from "node:path";
import ts from "typescript";
import { describe, expect, it } from "vitest";
import { fit, okTitle } from "./fit";
import { dayHref, dayNo, dayTag, dayTitle, dice, isoOf, mod, openDay, seasonOn, shuffled, stripOf, tagOf, weekOf, type NewDay } from "./homeDays";
import { heroBook, heroDays, lot, realCover, type HeroSource } from "./homeHero";
import { WORDS, wordsOn } from "./homeWords";
import type { MangaListItem } from "./schema";
import type { ShinkanItem } from "./shinkanDates";
import { hookOf, tate } from "./tategaki";

describe("紹介文の一文を縦書きの列に分ける", () => {
  it("言葉の切れ目で分ける", () => {
    expect(tate("深夜だけ開く昔ながらの飯屋。")!.l).toEqual(["深夜だけ開く", "昔ながらの飯屋。"]);
    expect(tate("作りすぎてしまう料理好きの女と、たくさん食べたい隣人の女。")!.l).toEqual(["作りすぎてしまう", "料理好きの女と、たくさん", "食べたい隣人の女。"]);
  });
  it("半角のまま残すのは、2文字の数字と !? だけ(画面で横に並べて組む)", () => {
    const l = tate("15歳の夏、100人の仲間と旅に出た!?")!.l.join("");
    expect(l).toContain("15歳");
    expect(l).toContain("１００人");
    expect(l).toMatch(/!\?$/);
  });
  it("行の頭に「、」「。」や小さい字を置かない", () => {
    for (const s of ["命を落としたサラリーマンが、異世界の病弱な貴族の子に転生。", "歌もダンスも今ひとつ、素直になれない売れないアイドル。", "ちょっと変わった転校生がやってきて、クラスは大さわぎ。"])
      for (const x of tate(s)!.l.slice(1)) expect(x).not.toMatch(/^[、。ーぁぃぅぇぉっゃゅょ]/);
  });
  it("長さ e は、いちばん下まで伸びる列に合わせる", () => {
    const t = tate("深夜だけ開く昔ながらの飯屋。")!;
    expect(t.e).toBeGreaterThanOrEqual(8 + 1); // 2列目 = 8字 + 1字下げ
    expect(t.e).toBeLessThan(10);
  });
  it("使えない一文は null", () => {
    expect(hookOf("短い。")).toBeNull();
    expect(hookOf("終わりの印が無い一文は使わない")).toBeNull();
    expect(hookOf("主人公(17歳)が旅に出て仲間と出会う物語。")).toBeNull();
    expect(hookOf("「負けない。」と彼女は言った。")).toBeNull();
    expect(hookOf(null)).toBeNull();
    expect(hookOf("深夜だけ開く昔ながらの飯屋。常連が集う。")!.l.join("")).toBe("深夜だけ開く昔ながらの飯屋。");
  });
});

describe("ホームの日付", () => {
  const day = (d: string, n = 10): NewDay => ({ d, n, g: n, b: [] });
  const news = ["2026-12-22", "2026-12-23", "2026-12-24", "2026-12-25", "2026-12-28", "2027-01-04", "2027-01-05", "2027-01-06"].map((d) => day(d));
  it("日の帯 = 前の発売日4つ・今日・後ろ2つ(発売の無い今日も出す)", () => {
    expect(stripOf(news, "2026-12-26").map((x) => x.join(" "))).toEqual(["2026-12-22 10", "2026-12-23 10", "2026-12-24 10", "2026-12-25 10", "2026-12-26 0", "2026-12-28 10", "2027-01-04 10"]);
    expect(stripOf(news, "2026-12-28")).toHaveLength(7);
    expect(stripOf(news, "2026-12-01")).toHaveLength(7); // 端でも7つ
    expect(stripOf(news, "2027-03-01")).toHaveLength(7);
  });
  it("開いた時の日 = 今日。 発売の無い日は直前の発売日", () => {
    expect(openDay(news, "2026-12-25")).toBe("2026-12-25");
    expect(openDay(news, "2026-12-27")).toBe("2026-12-25");
    expect(openDay(news, "2026-12-01")).toBe("2026-12-22");
  });
  it("見出しと札", () => {
    expect(["2026-12-26", "2026-12-25", "2026-12-27", "2026-12-24", "2026-12-28"].map((d) => dayTitle(d, "2026-12-26"))).toEqual(["きょう出る漫画", "きのう出た漫画", "あした出る漫画", "12月24日に出た漫画", "12月28日に出る漫画"]);
    expect([dayTag("2026-12-26", "2026-12-26"), dayTag("2026-12-25", "2026-12-26"), dayTag("2027-01-04", "2026-12-26")]).toEqual(["今日", "金", "1月"]);
    expect([weekOf("2026-12-26"), weekOf("2027-01-01")]).toEqual(["土", "金"]);
  });
  it("一覧の行き先 = 前の月は月の頁", () => {
    expect(dayHref("2026-12-25", "2026-12-26")).toBe("/shinkan#2026-12-25");
    expect(dayHref("2027-01-04", "2026-12-26")).toBe("/shinkan#2027-01-04");
    expect(dayHref("2026-12-28", "2027-01-02")).toBe("/shinkan/2026-12#2026-12-28");
  });
  it("季は、始まった一番新しい物(年をまたいでも)", () => {
    const rows = [{ k: "2026-fall" }, { k: "2027-winter" }];
    expect(seasonOn(rows, "2026-12-31").k).toBe("2026-fall");
    expect(seasonOn(rows, "2027-01-01").k).toBe("2027-winter");
    expect(seasonOn(rows, "2026-08-01").k).toBe("2026-fall");
  });
  it("同じ種なら同じ並び・中身は減らない", () => {
    const l = Array.from({ length: 30 }, (_, i) => i);
    expect(shuffled(l, dice(0.42))).toEqual(shuffled(l, dice(0.42)));
    expect(shuffled(l, dice(0.42))).not.toEqual(shuffled(l, dice(0.43)));
    expect([...shuffled(l, dice(0.9))].sort((a, b) => a - b)).toEqual(l);
  });
  it("一番上の札の字は、見る日からの近さで変わる", () => {
    expect(["2026-12-25", "2026-12-26", "2026-12-27", "2026-12-28", "2026-12-30"].map((d) => tagOf(`n${d}`, "2026-12-26"))).toEqual(["きのう発売", "きょう発売", "あした発売", "あさって発売", "12月30日に発売"]);
    expect([tagOf("a秋", "2026-12-26"), tagOf("f", "2026-12-26")]).toEqual(["秋アニメの原作", "今日の特集"]);
  });
});

describe("一番上の8冊", () => {
  const item = (slug: string, o: Partial<MangaListItem> = {}): MangaListItem =>
    ({ slug, title: slug, cover: `book/cabinet/1/${slug}.jpg`, first_volume_date: "2020-01-01", themes: ["旅"], genres: ["drama"], authors: [{ name: "作者" }], catch: "深夜だけ開く昔ながらの飯屋。", total_volumes: 3, max_edition_volumes: 3, status: "completed", ...o }) as unknown as MangaListItem;
  const all = new Map<string, MangaListItem>(Array.from({ length: 200 }, (_, i) => [`m${i}`, item(`m${i}`)]));
  const src: HeroSource = {
    get: (s) => all.get(s),
    anime: () => ({ name: "秋", slugs: Array.from({ length: 90 }, (_, i) => `m${i}`) }),
    out: (d) => Array.from({ length: 6 }, (_, i) => [`m${90 + ((dayNo(d) * 5 + i) % 60)}`, 2, "題", `book/cabinet/2/${d}-${i}.jpg`] as unknown as ShinkanItem),
    feature: (d) => Array.from({ length: 10 }, (_, i) => `m${150 + mod(dayNo(d) * 7 + i, 50)}`),
  };
  it("毎日8冊・14日のあいだ同じ本は出ない・同じデータなら同じ結果", () => {
    const r = heroDays(src, "2026-12-26", 14);
    expect(r.map((x) => x.length)).toEqual(Array(14).fill(8));
    const s = r.flat().map((b) => b.s);
    expect(new Set(s).size).toBe(s.length);
    expect(heroDays(src, "2026-12-26", 14)).toEqual(r);
  });
  it("アニメ・新刊・特集で足りない日は、ほかの本で8冊にする(作品の少ないテスト環境)", () => {
    const few: HeroSource = { ...src, anime: () => ({ name: "秋", slugs: ["m1"] }), out: () => [], feature: () => [], rest: () => [...all.keys()] };
    const r = heroDays(few, "2026-12-26", 14);
    expect(r.map((x) => x.length)).toEqual(Array(14).fill(8));
    expect(new Set(r.flat().map((b) => b.s)).size).toBe(112);
    expect(new Set(r.flat().map((b) => tagOf(b.k, "2026-12-26")))).toEqual(new Set(["秋アニメの原作", "今日の一冊"]));
  });
  it("くじの順は、元の並び順や、1冊の増減に左右されない(先に見て確かめた表紙が、そのまま出る)", () => {
    const l = Array.from({ length: 300 }, (_, i) => `m${i}`), a = lot(l, "x", (s) => s);
    expect(a).not.toEqual(l);
    expect(lot([...l].reverse(), "x", (s) => s)).toEqual(a);
    expect(lot(l.filter((s) => s !== "m7"), "x", (s) => s)).toEqual(a.filter((s) => s !== "m7"));
    expect(lot(l, "y", (s) => s)).not.toEqual(a);
    // かたよらない = 先頭10冊に、300冊のどれもがだいたい同じ回数だけ来る
    const n = new Map<string, number>();
    for (let i = 0; i < 1500; i++) for (const s of lot(l, `d${i}`, (x) => x).slice(0, 10)) n.set(s, (n.get(s) ?? 0) + 1);
    expect(Math.min(...l.map((s) => n.get(s) ?? 0))).toBeGreaterThan(20);
    expect(Math.max(...n.values())).toBeLessThan(90);
  });
  it("新刊は、その日の前後の発売日だけ", () => {
    heroDays(src, "2026-12-26", 14).forEach((l, i) => {
      for (const b of l) if (b.k[0] === "n") expect([-1, 0, 1, 2]).toContain(dayNo(b.k.slice(1)) - dayNo(isoOf(dayNo("2026-12-26") + i)));
    });
  });
  it("大きく出せない本は選ばない", () => {
    expect(heroBook(item("a"), "f")).not.toBeNull();
    for (const o of [{ genres: ["ecchi"] }, { themes: ["セフレ"] }, { themes: [] }, { title: "濡れた夜" }, { catch: "短い。" }, { cover: "book/cabinet/1/9784.gif" }, { first_volume_date: "1999-01-01" }] as Partial<MangaListItem>[])
      expect(heroBook(item("a", o), "f"), JSON.stringify(o)).toBeNull();
    expect(heroBook(item("a"), "f", undefined, { [realCover("book/cabinet/1/a.jpg")!]: "k" })).toBeNull();
  });
  it("題名でも見る(入口に出さない言葉)", () => {
    const f = (title: string) => fit({ title, cover: "x", genres: [], themes: [] });
    for (const t of ["えーぶいカントク", "異世界AV撮影隊", "あの娘はヤリマン", "ラブホの上野さん", "異世界ソープランド輝夜", "緊縛千一夜"]) expect(f(t), t).toBe(false);
    for (const t of ["私に勃ってくれて", "社内処女"]) expect(okTitle(t), t).toBe(false);
    for (const t of ["スレイプニル", "魔人ヌードル", "地縛少年花子くん", "ミクロイドS", "ラーメン赤猫"]) expect(f(t), t).toBe(true);
  });
});

describe("読みたい話の言葉", () => {
  const from = dayNo("2026-12-27");
  const days = (n: number) => Array.from({ length: n }, (_, i) => wordsOn(from + i).map((g) => g[0]));
  it("1日に5つ・毎日ぜんぶ入れ替わり、組の言葉を出し終えるまで同じ言葉は出ない", () => {
    const min = Math.min(...WORDS.map((g) => g.length));
    expect(min).toBeGreaterThanOrEqual(28); // 作り直しは週に1度・14日ぶん焼く = その倍は続くこと
    const l = days(min);
    expect(l.every((d) => d.length === 5)).toBe(true);
    expect(new Set(l.flat()).size).toBe(min * 5);
  });
  it("どの言葉も、いつかは出る・同じ日なら、いつ作っても同じ言葉", () => {
    const seen = new Set(days(Math.max(...WORDS.map((g) => g.length))).flat());
    expect(WORDS.flat().filter((w) => !seen.has(w))).toEqual([]);
    expect(wordsOn(from)).toEqual(wordsOn(from));
    for (const [i, g] of wordsOn(from).entries()) expect([...g].sort()).toEqual([...WORDS[i]].sort()); // 続き = 代わりに出す言葉
  });
  it("重なりなし・6文字まで・ホームに出さない言葉が混ざっていない", () => {
    const all = WORDS.flat();
    expect(new Set(all).size).toBe(all.length);
    expect(all.filter((w) => !w || [...w].length > 6 || !fit({ title: w, cover: "x", genres: [], themes: [w] }))).toEqual([]);
  });
});

/** heroMount.ts の mountHero は、文字にして HTML に埋める = 関数の外の物を使うと、画面で落ちる(型の検査では分からない) */
describe("一番上の本の埋め込み", () => {
  it("外の物を使わない・古い端末で読めない書き方をしない", () => {
    const sf = ts.createSourceFile("m.ts", fs.readFileSync(path.join(process.cwd(), "components/home/heroMount.ts"), "utf8"), ts.ScriptTarget.Latest, true);
    const fn = sf.statements.find((s): s is ts.FunctionDeclaration => ts.isFunctionDeclaration(s) && s.name?.text === "mountHero")!;
    const own = new Set<string>(["mountHero"]), used = new Set<string>(), bad: string[] = [];
    const walk = (n: ts.Node) => {
      if (ts.isTypeNode(n)) return;
      if ((ts.isVariableDeclaration(n) || ts.isParameter(n)) && ts.isIdentifier(n.name)) own.add(n.name.text);
      if (n.kind === ts.SyntaxKind.QuestionDotToken || n.kind === ts.SyntaxKind.QuestionQuestionToken) bad.push(n.parent.getText());
      if (ts.isIdentifier(n) && !(ts.isPropertyAccessExpression(n.parent) && n.parent.name === n) && !(ts.isPropertyAssignment(n.parent) && n.parent.name === n)) used.add(n.text);
      ts.forEachChild(n, walk);
    };
    walk(fn.body!);
    const web = ["document", "localStorage", "history", "performance", "setTimeout", "encodeURIComponent", "Math", "Date", "JSON", "Object", "String", "Image", "Event"];
    expect([...used].filter((x) => !own.has(x) && !web.includes(x))).toEqual([]);
    expect(bad).toEqual([]);
  });
});
