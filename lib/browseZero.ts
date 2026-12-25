import { liteOf, type Lite } from "./lite";
import { loadIndexSummary, loadListBundle } from "./loadData";
import { slimCover } from "./coverSlim";
import { VOLUME_BUCKETS, volumeBucket } from "./filters";
import type { MangaListItem } from "./schema";

/** 検索の頁の、まだ何も探していない時の中身(ビルドの時に作る = 開いた瞬間から出ている)。 */
export type Zero = {
  total: number;
  /** 話の中身で探す例 */
  ex: { q: string; t: string; w: Lite }[];
  /** 長さで選ぶ */
  len: { k: string; t: string; n: number; c: string[] }[];
};

const EX: [string, string][] = [
  ["碁盤 霊", "碁盤に霊が取り憑いている話"],
  ["管理人 アパート", "アパートの管理人さんの話"],
  ["人魚 不老不死", "人魚の肉を食べると死ななくなる話"],
  ["不良 野球部 教師", "不良の野球部に来た先生の話"],
];

const hash = (s: string) => {
  let h = 0x811c9dc5;
  for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 0x01000193) >>> 0;
  return h;
};
/** 見本に出す表紙 = 紹介文のある作品から、題名ごとに決まる順(人気で選ばない・ビルドごとに入れ替わらない)。 */
export function sampleCovers(list: MangaListItem[], n: number): string[] {
  return list
    .filter((m) => m.cover && m.catch && !m.genres.some((g) => g === "ecchi" || g === "bl" || g === "horror"))
    .map((m) => ({ c: slimCover(m.cover)!, h: hash(m.slug) }))
    .sort((a, b) => a.h - b.h)
    .slice(0, n)
    .map((x) => x.c);
}

export function loadZero(): Zero {
  const all = loadListBundle().manga;
  const text = all.filter((m) => m.catch && m.cover);
  const ex = EX.flatMap(([q, t]) => {
    const w = q.split(" ");
    const hit = text
      .filter((m) => w.every((x) => m.catch!.includes(x) || m.themes?.some((h) => h.includes(x))))
      .sort((a, b) => (b.max_edition_volumes || 0) - (a.max_edition_volumes || 0))[0];
    return hit ? [{ q, t, w: liteOf(hit, { text: false }) }] : [];
  });
  const byLen = new Map<string, MangaListItem[]>();
  for (const m of all) {
    const k = volumeBucket(m);
    const l = k && byLen.get(k);
    if (l) l.push(m);
    else if (k) byLen.set(k, [m]);
  }
  const name: Record<string, string> = { "1": "1冊だけ" };
  const len = VOLUME_BUCKETS.filter((b) => ["1", "2-5", "6-10", "21+"].includes(b.key))
    .map((b) => ({ k: b.key, t: name[b.key] ?? b.label, n: byLen.get(b.key)?.length ?? 0, c: sampleCovers(byLen.get(b.key) ?? [], 3) }))
    .filter((x) => x.n);
  return { total: loadIndexSummary().total, ex, len };
}
