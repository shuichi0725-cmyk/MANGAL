import { jaCollator } from "./collator";
import { slimCover } from "./coverSlim";
import { headText, plain } from "./kanaIndex";

/**
 * コーナーの頁(カラー版・合本・愛蔵版・特装版・画集・ランキング・アニメ・全集・特集・今日の一冊・AI書評)の計算
 * (2026-12-25 見直し案 17A「見本のまま」)。 画面に依らない物だけをここに置く = 試験は lib/corner.test.ts。
 */

/** 書影の可変部。 元データに 200x200 で入っている物も、ほかの頁と同じ 300x300 で読む */
export const slim = (c?: string | null): string | undefined => slimCover(c?.replace(/\?_ex=\d+x\d+$/, "?_ex=300x300")) ?? undefined;

/** 名前の順(フリガナ。 無い物は題名) */
export const byName = <T extends { t: string; k?: string }>(a: T, b: T): number => jaCollator.compare(a.k || a.t, b.k || b.t);

/** 名前の順の札 = 頭の1文字ごと(英数字 → あ〜ん)。 中身の無い字は出さない */
export function kanaGroups<T extends { t: string; k?: string }>(list: T[]): [head: string, list: T[]][] {
  const by = new Map<string, T[]>();
  for (const x of [...list].sort(byName)) {
    const h = plain((x.k || x.t).trim().charAt(0));
    const g = by.get(h);
    if (g) g.push(x);
    else by.set(h, [x]);
  }
  return [...by].sort((a, b) => (a[0] < b[0] ? -1 : 1)).map(([h, l]) => [h ? headText(h) : "ローマ字", l]);
}

/** 冊数の帯の区切り = 45冊までは1冊ずつ、それより多い時は10冊ずつ(細くなりすぎて数えられないため) */
export const barStep = (max: number): 1 | 10 => (max > 45 ? 10 : 1);

/** 合本1組(public/data/gappon-editions.json の1行)。 作る所 = scripts/_gappon-build.py */
export type GapponItem = {
  /** 作品の頁 */
  s: string;
  t: string;
  k?: string;
  a: string;
  /** 出版社 */
  p: string;
  /** 合本の言い方(超合本版・大合本…) */
  l: string;
  /** 合本の冊数 */
  m: number;
  /** 元の巻のうち、合本に入っている数(確かめられた時だけ) */
  n?: number;
  /** 各冊の終わりの巻(分かる時だけ) */
  b?: number[];
  /** 0巻から始まる */
  z?: 1;
  /** 巻の途中で次の冊へ移る */
  x?: 1;
  /** まだ全部は合本になっていない = 元の巻はこの数まで出ている */
  u?: number;
  /** 2作以上で1組 = 2作目からの [頁, 題] */
  w?: [slug: string, title: string][];
  c: string;
  /** 店で探す言葉 */
  q: string;
  /** Kindle の商品番号 */
  i?: string;
  /** 楽天Kobo の番号 */
  o?: string;
  /** 紙で「合本」と明記された本の ISBN */
  y?: string;
  /** 分野 */
  d?: string;
  /** 完結 */
  e?: 1;
};
/** 画面へ渡す分(よみと完結の印は使わない) */
export type GapponRow = Omit<GapponItem, "k" | "e">;
export const gapponRow = ({ k: _k, e: _e, c, ...x }: GapponItem): GapponRow => ({ ...x, c: slim(c) ?? c });
/** 「1冊に3〜4巻」「71巻のうち60巻まで」 */
export function gapponFill({ b, z, n, u, m }: Pick<GapponItem, "b" | "z" | "n" | "u" | "m">): string {
  const by = b?.map((to, i) => to - (i ? b[i - 1] : z ? -1 : 0)) ?? [];
  const lo = Math.min(...by), hi = Math.max(...by);
  return [
    u && n && `${u}巻のうち${b?.at(-1) ?? n}巻まで`,
    m > 1 && by.length > 0 && `1冊に${lo === hi ? lo : `${lo}〜${hi}`}巻`,
  ].filter(Boolean).join("・");
}

/** 愛蔵版・完全版の版の名 */
export const EDITION_NAME: Record<string, string> = { shinsoban: "新装版", deluxe: "デラックス版", wideban: "ワイド版", aizoban: "愛蔵版", kanzenban: "完全版", other: "特別な版" };
/** 版の名・始まりの年・レーベル(かっこの前まで。 版の名と同じなら書かない) */
export function editionLine(e: string, d?: string, l?: string): string {
  const name = EDITION_NAME[e] ?? "特別な版";
  const label = (l ?? "").replace(/\s*(?:[(（<＜]|\. ).*$/, "").trim();
  return [name, d && `${d}年〜`, label !== name && label].filter(Boolean).join("・");
}

/** 特装版に付く物。 上から順に当てる。 最後 = 何が付くかの記載が無い物(「特装版」「限定版」とだけ在る) */
export const EXTRAS = ["本や冊子が付く", "CD・ドラマCDが付く", "アニメ・DVDが付く", "グッズが付く", "表紙や装丁がちがう"] as const;
const EXTRA_WORDS = [
  /冊子|ブック(?!マーク)|BOOK(?!MARK)|絵本|豆本|フフ本|画集|絵集|イラスト集|スケッチ集|写真集|コンテ集|小説|ノベル|レシピ本|同人誌|別冊|手帖|アルバム|(マンガ|まんが|漫画)付/i,
  /CD|ドラマ/i,
  /DVD|BD|OVA|OAD|アニメ(?!化)|ブルーレイ|Blu-?ray/i,
  /付|つき|同梱/,
];
export function extraOf(label: string): number {
  const l = label.normalize("NFKC");
  const i = EXTRA_WORDS.findIndex((r) => r.test(l));
  return i < 0 ? EXTRA_WORDS.length : i;
}
/** 札に出す版の名(かっこを外す) */
export const labelText = (l: string): string => l.replace(/^[[【]([^\]】]*)[\]】]$/, "$1");

/** 画集の壁 = per 冊ごとに1冊を大きく見せる。 大きくしてよい物(ok)が無い組は、大きい物なし。 組の中では大きい物を先頭へ */
export function withLeads<T>(list: T[], per: number, ok: (x: T) => boolean): [item: T, big: boolean][] {
  const out: [T, boolean][] = [];
  for (let i = 0; i < list.length; i += per) {
    const g = list.slice(i, i + per);
    const at = g.length > per / 2 ? g.findIndex(ok) : -1;
    if (at >= 0) out.push([g[at], true]);
    g.forEach((x, j) => { if (j !== at) out.push([x, false]); });
  }
  return out;
}

/** 書評の書き出し(AI書評の5つの札)= 見出しの行(文の終わりの印が無い短い行)を飛ばし、初めの文から3行ぶんほど */
export function leadOf(text: string): string {
  const lines = text.split("\n").map((p) => p.trim()).filter(Boolean);
  const at = lines.findIndex((p) => p.length >= 50 || /[。!?！？…―—]$/.test(p));
  let out = "";
  for (const p of lines.slice(Math.max(0, at))) {
    out += p;
    if (out.length >= 80) break;
  }
  return out;
}
