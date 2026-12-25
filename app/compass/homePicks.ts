import fs from "fs";
import path from "path";
import { slimCover } from "@/lib/coverSlim";
import { decodeListIndex } from "@/lib/listIndexDecode";
import { loadMangaListIndex, loadMasters } from "@/lib/loadData";
import type { MangaListItem } from "@/lib/schema";
import { buildGraph, COLOR, doorsOf, lotteryTop, rng, type DoorKind, type HiddenMap } from "./compass";
import { doorCap, doorName, howMany } from "./words";

// ★ホームの入口(HomeEntry.tsx)に出す本。 組み立ての時に羅針盤の頁と同じ計算で束を作り、画面へは要る分だけ渡す。

export type EntryDoor = { key: string; color: string; cap: string; name: string; count: string; covers: string[] };
/** cover(s) は slim 形(lib/coverSlim.ts) */
export type EntryBook = { slug: string; title: string; cover: string; doors: EntryDoor[] };

/** 上・右・下・左の順に置く。 無い物・本が足りない物は後ろの候補で埋める */
const WANT: DoorKind[] = ["mag", "elem", "sim", "author", "genre", "year"];
const json = (...p: string[]) => {
  const f = path.join(process.cwd(), "public", ...p);
  return fs.existsSync(f) ? JSON.parse(fs.readFileSync(f, "utf-8")) : null;
};

/** ★テスト環境 = 羅針盤の頁が読むのと同じ本番の全件索引(preview CI が先に置く)。 抜粋の索引では束がほとんど出来ない */
function fullList(): MangaListItem[] {
  const raw = json("prod-idx", "manga-list-cols.v1.json");
  if (!raw) return loadMangaListIndex();
  const words: Record<string, string> = json("prod-idx", "manga-catch-index.json") ?? {};
  return decodeListIndex(raw).map((m) => (words[m.slug] ? { ...m, catch: words[m.slug] } : m));
}

/** ★ホーム = 初めての人が最初に見る頁なので、お色気と、重い・性的な要素の本は入口に出さない(羅針盤の頁には出る) */
const HEAVY = /官能|エログロ|残酷|拷問|猟奇|人肉|虐待|自殺|監禁|奴隷|麻薬|セフレ|^SM$|ヌード|フェチ|処女|童貞|変態|下ネタ|サキュバス|遊女|パパ活|ショタ|性教育|性愛|セックス|ティーンズラブ|大人の恋愛|不倫|幼女|^DV$/;
const fit = (m: MangaListItem) => !!m.cover && !m.genres?.includes("ecchi") && !m.themes?.some((t) => HEAVY.test(t));

let cache: EntryBook[] | null = null;
/** 真ん中に置く本 n 冊と、その4つの束。 ★組み立てる日ごとのくじ(人気で選ばない) */
export function homePicks(n: number): EntryBook[] {
  if (cache) return cache;
  const g = buildGraph(fullList(), (json("data", "compass-hidden.v1.json") as { p?: HiddenMap } | null)?.p);
  const { magazines, genres } = loadMasters();
  const find = (xs: { key: string; name: string }[]) => (key: string) => xs.find((x) => x.key === key)?.name ?? key;
  const names = { mag: find(magazines), genre: find(genres) };
  const rand = rng(`home:${new Date().toISOString().slice(0, 10)}`);
  const out: EntryBook[] = [];
  for (let i = 0; i < 300 && out.length < n && g.items.length; i++) {
    const m = g.items[Math.floor(rand() * g.items.length)];
    if (!fit(m) || out.some((b) => b.slug === m.slug)) continue;
    const { ring } = doorsOf(g, m, new Set([m.slug]));
    const used = new Set([m.slug]);
    const doors: EntryDoor[] = [];
    for (const kind of WANT) {
      const d = ring.find((x) => x.kind === kind);
      if (!d || doors.length === 4) continue;
      const books = lotteryTop(d.items, rand, 12)
        .map((x) => g.items[x.i])
        .filter((b) => fit(b) && !used.has(b.slug))
        .slice(0, 3);
      if (books.length < 3) continue;
      books.forEach((b) => used.add(b.slug));
      doors.push({ key: d.key, color: COLOR[d.kind], cap: doorCap(d), name: doorName(d, names), count: howMany(d), covers: books.map((b) => slimCover(b.cover) as string) });
    }
    if (doors.length === 4) out.push({ slug: m.slug, title: m.title, cover: slimCover(m.cover) as string, doors });
  }
  return (cache = out);
}
