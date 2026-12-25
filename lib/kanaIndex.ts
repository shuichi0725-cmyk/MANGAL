/**
 * 頭の音で引く索引の頁割り(題名索引 /titles・著者一覧 /authors。 2026-12-25 見直し案で1つにまとめた)。
 * 行(あ・か…)→ 1文字目 → 2文字目(→ 数の多い所だけ3文字目)で、どの頁に在るかの表を作る。
 *
 * ★URL(/titles/ka-3・/authors/ta-1)は変えない。 sitemap は、題名 = data/titles-pages.json の頁の数、著者 = out/ の実在 から拾う
 *   = 題名は「行の分け方と頁の数」を Python(_gen-titles-pages.py)に合わせ、行の中の並びだけをここで決める。
 * ★並び = 濁点・小さい字・ひらがな/カタカナ・のばす音を区別しない(旧 = 文字コード順で、「か」と「が」が離れ離れだった)。
 */

const PAIR = "ァアィイゥウェエォオガカギキグクゲケゴコザサジシズスゼセゾソダタヂチヅツデテドトッツバハパハビヒピヒブフプフベヘペヘボホポホャヤュユョヨヮワヴウヵカヶケ";
const PLAIN = new Map<string, string>();
for (let i = 0; i < PAIR.length; i += 2) PLAIN.set(PAIR[i], PAIR[i + 1]);

/** よみ → 並べるための字(カタカナの清音だけ。 記号・英数字・のばす音は落とす) */
export function plain(s: string): string {
  let o = "";
  for (let i = 0; i < s.length; i++) {
    const x = s.charCodeAt(i);
    const c = x >= 0x3041 && x <= 0x3096 ? String.fromCharCode(x + 0x60) : s[i];
    if (c >= "ァ" && c <= "ヶ") o += PLAIN.get(c) ?? c;
  }
  return o;
}
/** かなで始まらない題名・名前の分け方 = A〜Z / 数字 / そのほか */
export function latin(s: string): string {
  const c = s.normalize("NFKC").charAt(0).toUpperCase();
  return /[A-Z]/.test(c) ? c : /[0-9]/.test(c) ? "0" : "~";
}
/** 札に書く字 */
export const headText = (h: string): string => (h === "0" ? "数字" : h === "~" ? "そのほか" : h.replace(/[ァ-ヶ]/g, (c) => String.fromCharCode(c.charCodeAt(0) - 0x60)));

export const KANA_GYO: { key: string; label: string; has: string }[] = [
  { key: "a", label: "あ行", has: "アイウエオ" },
  { key: "ka", label: "か行", has: "カキクケコ" },
  { key: "sa", label: "さ行", has: "サシスセソ" },
  { key: "ta", label: "た行", has: "タチツテト" },
  { key: "na", label: "な行", has: "ナニヌネノ" },
  { key: "ha", label: "は行", has: "ハヒフヘホ" },
  { key: "ma", label: "ま行", has: "マミムメモ" },
  { key: "ya", label: "や行", has: "ヤユヨ" },
  { key: "ra", label: "ら行", has: "ラリルレロ" },
  { key: "wa", label: "わ行", has: "ワヰヱヲン" },
  { key: "other", label: "英数他", has: "" },
];
/** よみの1文字目 → 行(かなで始まらなければ other) */
export function gyoOf(yomi: string): string {
  const c = plain(yomi.charAt(0));
  return (c && KANA_GYO.find((g) => g.has.includes(c))?.key) || "other";
}

/** [頭の字, 数, 最初の頁] */
export type Head = [head: string, count: number, page: number];
export type KanaGyo = { key: string; label: string; count: number; pages: number };
export type KanaIndex<T> = {
  gyo: KanaGyo[];
  /** "<行>-<頁>" → 行の中身と、その頭の字(3文字まで) */
  parts: Record<string, { rows: T[]; keys: string[] }>;
  /** 行 → 頭の2文字の表 */
  table: Record<string, Head[]>;
  /** 数の多い2文字 → 頭の3文字の表 */
  deep: Record<string, Head[]>;
};
export type KanaRow<T> = { g: string; /** よみ(無ければ題名・名前) */ y: string; r: T };

/** 同じ頭の字を数えて表にする(rows は並べ終わった物) */
function heads(keys: string[], len: number, page: (i: number) => number): Head[] {
  const out: Head[] = [];
  keys.forEach((k, i) => {
    const h = k.slice(0, len);
    if (h.length < len) return; // 「蛾」のような1文字だけの物は、上の段の札で見られる
    const at = out.at(-1);
    if (at && at[0] === h) at[1]++;
    else out.push([h, 1, page(i)]);
  });
  return out;
}

/** 頁の始まりの位置。 whole = 頭の2文字が同じ物を、頁をまたいで分けない(1頁の数を超える組は、それだけで1頁) */
function starts(keys: string[], per: number, whole: boolean): number[] {
  const n = keys.length;
  const need = Math.ceil(n / per);
  if (!whole) return Array.from({ length: need }, (_, i) => i * per);
  const cut: number[] = [];
  keys.forEach((k, i) => { if (!i || k.slice(0, 2) !== keys[i - 1].slice(0, 2)) cut.push(i); });
  // 組ごとに詰めると頁の数が減ることがある = 今ある頁を消さないよう、足りるまで1頁の数を下げる
  for (let cap = per; ; cap -= 10) {
    const s: number[] = [];
    cut.forEach((a, i) => {
      const end = cut[i + 1] ?? n;
      if (!s.length || end - s.at(-1)! > cap) s.push(a);
    });
    if (s.length >= Math.min(need, cut.length) || cap <= 10) return s;
  }
}

export function kanaIndex<T>(list: KanaRow<T>[], per: number, opt: { whole?: boolean; /** この数より多い2文字は、3文字目でも分ける */ deep: number }): KanaIndex<T> {
  const by = new Map<string, { k: string; y: string; r: T }[]>(KANA_GYO.map((g) => [g.key, []]));
  for (const { g, y, r } of list) {
    const h = g === "other" ? latin(y) : "";
    by.get(g)?.push({ k: g === "other" ? h : plain(y), y, r });
  }
  const out: KanaIndex<T> = { gyo: [], parts: {}, table: {}, deep: {} };
  for (const { key, label } of KANA_GYO) {
    const rows = by.get(key)!;
    const other = key === "other";
    const rank = (k: string) => (k === "~" ? 2 : k === "0" ? 1 : 0);
    rows.sort((a, b) => (other ? rank(a.k) - rank(b.k) : 0) || (a.k < b.k ? -1 : a.k > b.k ? 1 : a.y < b.y ? -1 : a.y > b.y ? 1 : 0));
    const keys = rows.map((x) => x.k);
    const from = starts(keys, per, !!opt.whole);
    const page = (i: number) => { let p = 1; while (p < from.length && from[p] <= i) p++; return p; };
    out.gyo.push({ key, label, count: rows.length, pages: from.length });
    from.forEach((a, i) => {
      const end = from[i + 1] ?? rows.length;
      out.parts[`${key}-${i + 1}`] = { rows: rows.slice(a, end).map((x) => x.r), keys: keys.slice(a, end).map((k) => k.slice(0, 3)) };
    });
    out.table[key] = heads(keys, other ? 1 : 2, page);
    if (!other) {
      const d3 = heads(keys, 3, page);
      for (const [h, n] of out.table[key]) if (n > opt.deep) out.deep[h] = d3.filter((x) => x[0].startsWith(h));
    }
  }
  return out;
}

/** 1頁ぶんの材料(app/titles/[part]・app/authors/[part] が共有)。 無い頁なら null */
export function kanaPart<T>(x: KanaIndex<T>, part: string) {
  const at = parsePart(part);
  const here = x.parts[part];
  const gyo = at && x.gyo.find((g) => g.key === at.key);
  if (!at || !here || !gyo) return null;
  const near = (d: number) => x.parts[`${at.key}-${at.page + d}`]?.keys;
  return {
    gyo,
    page: at.page,
    rows: here.rows,
    keys: here.keys,
    live: x.gyo.filter((g) => g.count).map((g) => g.key),
    table: x.table[at.key],
    deep: Object.fromEntries([...new Set(here.keys.map((k) => k.slice(0, 2)))].flatMap((h) => (x.deep[h] ? [[h, x.deep[h]] as const] : []))),
    edge: [near(-1)?.at(-1) ?? "", near(1)?.[0] ?? ""] as [string, string],
  };
}

/** "<行>-<頁>" → 行と頁番号。 不正なら null */
export function parsePart(part: string): { key: string; page: number } | null {
  const m = /^([a-z]+)-([1-9]\d*)$/.exec(part);
  return m ? { key: m[1], page: Number(m[2]) } : null;
}
