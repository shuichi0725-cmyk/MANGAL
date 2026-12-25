import { fullCover, slimCover } from "./coverSlim";
import { isUpcoming, volCount } from "./volNotes";
import type { Volume } from "./schema";

/** 作品頁の上の舞台と棚の、計算だけの部分(2026-12-25 見直し案の採用・components/MangaStage.tsx)。 */

export type Status = "ongoing" | "completed" | "hiatus";

/** 作品頁の部品に渡す1つの版。 vols は番号順(番号の無い巻は入れない)。 */
export type StageEdition = {
  /** 版の名前(= 本棚の版ラベル) */
  label: string;
  /** 出版社・レーベル(表の見出しに添える) */
  pub: string;
  /** この版の巻に試し読みを出してよいか */
  trial: boolean;
  vols: Volume[];
};

/**
 * 頁に埋め込む巻のデータを、使う物だけにする。 書影は可変部だけ(表示する時に coverOf で戻す)。
 * ★部品に渡した物は HTML の中と .txt の2か所に書かれる = 約27万巻 × 2。
 */
export function stageVols(vols: Volume[]): Volume[] {
  const slim = (v: Volume): Volume => {
    const o: Volume = { number: v.number };
    if (v.volume_label) o.volume_label = v.volume_label;
    if (v.title_display) o.title_display = v.title_display;
    if (v.kindle_asin) o.kindle_asin = String(v.kindle_asin);
    if (v.ebook_only) o.ebook_only = true;
    if (v.kobo_url) o.kobo_url = v.kobo_url;
    if (v.isbn13) o.isbn13 = String(v.isbn13);
    if (v.cover_url) o.cover_url = slimCover(v.cover_url);
    if (v.paper_listed) o.paper_listed = true;
    if (v.release_date) o.release_date = v.release_date;
    if (v.description) o.description = v.description;
    if (v.variants?.length)
      o.variants = v.variants.map((x) => ({
        label: x.label,
        ...(x.isbn13 ? { isbn13: String(x.isbn13) } : {}),
        ...(x.cover_url ? { cover_url: slimCover(x.cover_url) } : {}),
      }));
    return o;
  };
  return vols.filter((v) => v.number != null).sort((a, b) => a.number - b.number).map(slim);
}
export const coverOf = (v: { cover_url?: string | null }): string | null => fullCover(v.cover_url);

/** 開いた時に舞台に出す巻 = 1巻(0巻から始まる作品でも1巻。 1巻が無い版は先頭)。 */
export const firstIndex = (vols: Volume[]): number => Math.max(0, vols.findIndex((v) => v.number === 1));

/** 文字の幅(em)のめやす。 帯の文字を1行に収める大きさを決めるのに使う。 */
export const textEm = (s: string): number => [...s].reduce((a, c) => a + (c.charCodeAt(0) < 256 ? 0.6 : 1), 0);

/** 棚の1段の冊数 [スマホ, PC]。 最後の段が1冊だけ余りにくい数を選ぶ。 */
export function shelfCols(n: number): [number, number] {
  if (n > 40) return [7, 8];
  return [(n < 9 && n !== 5) || n === 11 || n === 12 ? 4 : 5, [5, 7, 8, 9, 10].includes(n) ? 5 : 6];
}

/** 長い作品で最初に見せる巻 = [はじめの冊数, 最新の冊数]。 間は1押しで並べる。 null = 全部見せる。 */
export function shelfCut(n: number, cols: number): [number, number] | null {
  const head = cols * (n > 40 ? 2 : 3);
  return n > head + cols * 2 ? [head, cols] : null;
}

/** "2019-04-17" → "2019.4.17" / "2019-04" → "2019.4" */
export const dots = (d?: string | null): string => (d ? String(d).replace(/-0?/g, ".") : "");
export const volName = (v: Volume): string => v.volume_label ?? `${v.number}巻`;

/** 「既刊N巻」の N = 発売前の巻は数えない(サーバ描画では今日が分からないので全部)。 全部これからなら全部。 */
export function outCount(vols: Volume[], today: string | null): number {
  const out = vols.filter((v) => !isUpcoming(v.release_date, today));
  return volCount(out.length ? out : vols);
}
/** 発売年月の幅。 0巻や番外編の発売日は番号順ではないので、日付で並べ直す。 */
export function span(vols: Volume[]): string {
  const d = vols.map((v) => v.release_date?.slice(0, 7)).filter((x): x is string => !!x).sort();
  const [a, b] = [dots(d[0]), dots(d[d.length - 1])];
  return a === b ? a : `${a} 〜 ${b}`;
}

/** 話の紹介のすぐ下に並べる事実。 [大きい字, 小さい字]。 数え方は見ている版に合わせる。 */
export function specs(o: {
  vols: Volume[];
  status: Status;
  yearStarted?: number | null;
  yearEnded?: number | null;
  editions: number;
  anime: boolean;
  animeYear?: number | null;
  today: string | null;
}): [string, string][] {
  const { vols, status } = o;
  const last = vols[vols.length - 1];
  const soon = isUpcoming(last.release_date, o.today);
  const out: [string, string][] = [];
  if (status === "completed") {
    out.push([`全${volCount(vols)}巻`, vols.length === 1 ? "1冊で読み終わる" : "完結"]);
    if (vols.length === 1) {
      if (last.release_date) out.push([dots(last.release_date), soon ? "発売予定" : "発売"]);
    } else if (o.yearStarted) {
      out.push([o.yearEnded && o.yearEnded !== o.yearStarted ? `${o.yearStarted}–${o.yearEnded}` : `${o.yearStarted}年`, "刊行"]);
    }
  } else {
    const none = vols.every((v) => isUpcoming(v.release_date, o.today));
    out.push([`${none ? "" : "既刊"}${outCount(vols, o.today)}巻`, none ? "これから発売" : status === "hiatus" ? "休載中" : "連載中"]);
    if (last.release_date) out.push([dots(last.release_date), vols.length === 1 ? (soon ? "発売予定" : "発売") : `${volName(last)}${soon ? "発売予定" : "(最新)"}`]);
  }
  if (o.editions > 1) out.push([`${o.editions}種類`, "版"]);
  if (o.anime) out.push(["アニメ化", o.animeYear ? `${o.animeYear}年` : "された作品"]);
  return out;
}

/** 紹介文の無い作品で、紹介の代わりに置く一文(頁が持つ事実だけ)。 */
export function factLine(o: { originals: string[]; authors: string[]; genres: string[]; publisher?: string | null; year?: string | number | null }): string {
  const names = (a: string[]) => a.slice(0, 3).join("・") + (a.length > 3 ? "ほか" : "");
  const who = [o.originals.length ? `${names(o.originals)}原作` : "", names(o.authors)].filter(Boolean).join("、");
  const when = [o.publisher ? `${o.publisher}から` : "", o.year ? `${o.year}年に` : ""].join("");
  return `${who ? `${who}による` : ""}${o.genres.slice(0, 2).join("・")}漫画。${when ? `${when}刊行。` : ""}`;
}

/** 「!?」の直後で折り返せるよう区切る(長い一続きの句の途中で「毎|日」と切れるのを防ぐ)。 区切りの所に <wbr> を入れて使う */
export const breakParts = (t: string): string[] => t.replace(/([!?!?]+)(?=[^!?!?」』)\s])/g, "$1\u0001").split("\u0001");
