import type { ZenshuuCollection } from "./zenshuu";

/** 全集の頁の「背表紙の棚」の材料(2026-12-25 見直し案 17A)。 */
export type Spine = {
  /** 作品の番号(works の何番目か) */
  g: number;
  /** 背の上に書く数 */
  n?: number;
  /** 背の下に書く数 = その作品の何巻目か(背の上が全集の巻の番号の時だけ) */
  m?: string;
  /** 背に書く題 */
  b: string;
  /** 題(全部) */
  t: string;
  /** 作品の頁(巻が分かる時は #vN まで) */
  s?: string;
  i?: string;
  d?: string;
  c?: string | null;
  /** 漫画でない巻(エッセイ・対談等の特例掲載) */
  x?: 1;
};
/** 店で探す言葉 = 今までと同じ「作品名 全集名」。 題が全集の名で始まる巻は、その題 */
export function zenQuery(v: Spine, work: string, name: string): string {
  return v.t.startsWith(name) || work === REST ? v.t.replace(/[[(（].*$/, "").trim() : `${work} ${name}`;
}
export type ZenWork = { t: string; n: number; /** 棚の何番目から */ at: number; x?: 1 };

/** 書誌の区切りの記号を、読める形にする */
export function tidy(t: string): string {
  const s = t.replace(/\s*;\s*/g, "・").replace(/\s+[:=]\s+/g, " ").replace(/\.\s+/g, " ").replace(/\s+/g, " ").trim();
  // 「四つの犯罪・七つの墓場 1 (四つの犯罪・七つの墓場)」= かっこの中が同じ題なら1回だけ
  const r = /^(.+?) \d+ \((.+)\)$/.exec(s);
  const flat = (x: string) => x.replace(/[・.]/g, "");
  return r && flat(r[1]) === flat(r[2]) ? r[1] : s;
}

/** "2013.9"・"2009-10"・"1977.6-"・"2006年05" → "2013年9月" */
export function zenDate(d?: string): string {
  const r = /^(\d{4})(?:\D+(\d{1,2}))?/.exec(d ?? "");
  return r ? `${r[1]}年${r[2] ? `${Number(r[2])}月` : ""}` : "";
}

const OTHER = /^その他/;
export const REST = "そのほか";
type Read = { /** 部の名(カムイ伝全集) */ part?: string; /** その作品の何巻目か */ vol?: string; /** 背に書く題 */ b: string; /** vol が、作品の頁の巻の番号と同じと言える */ sure?: boolean };
/** 巻の題を読む */
function read(full: string, work: string, name: string): Read {
  let s = full.startsWith(name) ? full.slice(name.length).replace(/^[\s.:=]+/, "") : full;
  s = s.replace(/決定版\s*/, "");
  if (s === work) return { b: work };
  const p = /^(第\d+部|外伝)\s*(\d+)(?:\((.+)\))?$/.exec(s);
  if (p) return { part: p[1], vol: p[2], b: p[3] ?? p[1], sure: true };
  const w = s.startsWith(work) ? /^\s*(\d+)(?:\s+(\D.*))?$/.exec(s.slice(work.length)) : null;
  if (w) return { vol: w[1], b: w[2]?.replace(/^\((.+)\)$/, "$1") ?? work, sure: true };
  const k = /^(.+?)\s*第(\d+)巻$/.exec(s);
  if (k) return { vol: k[2], b: k[1], sure: true };
  const vol = /(\d+)$/.exec(s)?.[1] ?? /[[(（](上|中|下)[\])）]/.exec(s)?.[1];
  const b = s.replace(/\s*\d+$/, "").replace(/[[(（].*$/, "").trim() || s;
  return { vol, b, sure: b === work.replace(/[[(（].*$/, "") };
}

/** 作品の名。 元のデータは終わりの数字を落としている(「ナンバー7 1」→「ナンバー」)ので、どの巻にも付く数字は名に戻す */
function workName(name: string, titles: string[]): string {
  const d = titles.map((t) => (t.startsWith(name) ? /^\d+/.exec(t.slice(name.length))?.[0] : undefined)).filter(Boolean);
  return new Set(d).size === 1 && d.length > titles.length / 2 ? name + d[0] : name;
}

/** 全集1つぶんの棚。 巻の番号がある全集は番号の順、無い全集は作品ごと・巻の順 */
export function zenShelf(c: ZenshuuCollection): { works: ZenWork[]; spines: Spine[] } {
  const num = c.axis === "num";
  const rows = (c.works ?? []).flatMap((w) => {
    const work = workName(tidy(w.name), w.vols.map((v) => tidy(v.t)));
    return w.vols.map((v) => {
      const t = tidy(v.t);
      const r = read(t, work, c.name);
      return { v, t, r, name: OTHER.test(work) ? (r.part ?? REST) : work };
    });
  });
  // 棚の順。 作品の番号は、棚に出てくる順
  const first = new Map<string, number>();
  for (const r of rows) if (!first.has(r.name)) first.set(r.name, first.size);
  const at = (x: (typeof rows)[number]) => (num ? x.v.n : Number(x.r.vol)) || 1e6;
  rows.sort((a, b) => (num ? 0 : first.get(a.name)! - first.get(b.name)!) || at(a) - at(b));
  const groups = new Map<string, typeof rows>();
  for (const r of rows) groups.set(r.name, [...(groups.get(r.name) ?? []), r]);
  // 巻の数が抜けている題(ブラック・ジャックの14〜17巻)= 前後の巻がきちんと並んでいれば、並びの番号で埋める
  for (const g of groups.values())
    if (g.length > 2 && g.some((x) => x.r.vol) && g.every((x, i) => (x.r.vol ? x.r.vol === String(i + 1) : x.t === x.name)))
      g.forEach((x, i) => { x.r = { ...x.r, vol: String(i + 1), sure: true }; });

  // その全集だけの頁(水木しげる漫画大全集など)= いくつもの作品の巻が、ほとんど同じ頁を指す。 頁の巻の番号は、全集の巻の番号と同じ
  const linked = rows.filter(({ v }) => v.s);
  const own = [...new Set(linked.map(({ v }) => v.s))].find((s) => {
    const mine = linked.filter(({ v }) => v.s === s);
    return mine.length > linked.length * 0.6 && new Set(mine.map((x) => (x.name === REST ? x.t : x.name))).size > 2;
  });

  const names = [...groups.keys()];
  const spines = rows.map(({ v, t, r, name }): Spine => {
    const n = num ? v.n : Number(r.vol);
    const to = !r.part && v.s === own ? v.n : r.sure ? r.vol : undefined;
    return {
      g: names.indexOf(name),
      b: r.b,
      t,
      ...(n && { n }),
      // 1冊だけの作品に「1巻」と書かない
      ...(num && r.vol && groups.get(name)!.length > 1 && { m: r.vol }),
      ...(v.s && { s: v.s + (to ? `#v${to}` : "") }),
      ...(v.i && { i: v.i }),
      ...(zenDate(v.d) && { d: zenDate(v.d) }),
      ...(v.c && { c: v.c }),
      ...(v.nm && { x: 1 as const }),
    };
  });
  const works = names.map((t, g): ZenWork => {
    const mine = spines.filter((x) => x.g === g);
    return { t, n: mine.length, at: spines.indexOf(mine[0]), ...(mine.every((x) => x.x) && { x: 1 as const }) };
  });
  return { works, spines };
}
