import { jstNow, jstYm, sortedDays, type ShinkanMonth } from "./shinkanDates";

/**
 * これから出る巻(本棚と「しまう」・2026-12-27)。
 * ★一覧索引の巻数は、発売日が決まっているだけで「まだ出ていない巻」も数えている(予約の巻も漫画の頁に並べるため)。
 *   そのまま「○巻が出ています」と言うと約2,000作でうそになる → 発売日を見て、出た巻と出ていない巻に分ける。
 * 源 = 新刊の頁と同じ、月ごとの表 /shinkan/YYYY-MM.json(日次・週次・差分反映のどれでも新しくなる)の、今月から3か月先まで。
 */
export type Soon = [n: number, /** YYYY-MM-DD(日が決まっていない時は YYYY-MM) */ date: string];

/** 日本の今日 */
export const jstIso = (): string => jstNow().toISOString().slice(0, 10);

/** 「1/4」(日が決まっていない時は「1月」) */
export function soonDay(date: string): string {
  const [, m, d] = date.split("-");
  return d ? `${Number(m)}/${Number(d)}` : `${Number(m)}月`;
}

/** 月の表から、まだ出ていない巻を拾って out に足す(発売日の早い順・同じ巻は1つ) */
export function soonIn(ym: string, m: ShinkanMonth, today: string, out = new Map<string, Soon[]>()): Map<string, Soon[]> {
  const put = (slug: string, n: number | null, date: string) => {
    if (n === null || !Number.isInteger(n) || n < 1) return;
    const l = out.get(slug);
    if (!l) out.set(slug, [[n, date]]);
    else if (!l.some((x) => x[0] === n)) l.push([n, date]);
  };
  for (const day of sortedDays(m)) {
    const date = `${ym}-${day.padStart(2, "0")}`;
    if (date > today) for (const it of m.days[day]) put(it[0], it[1], date);
  }
  // 日が決まっていない巻 = 来月から先の分だけ(今月の分は、もう出ているかもしれない)
  if (ym > today.slice(0, 7)) for (const it of m.unknown ?? []) put(it[0], it[1], ym);
  return out;
}

let _p: Promise<Map<string, Soon[]>> | null = null;
/** これから出る巻の表(作品 → 巻)。 1回だけ読む。 読めない月は無い物として続ける */
export function loadSoon(): Promise<Map<string, Soon[]>> {
  return (_p ??= (async () => {
    const today = jstIso();
    const yms = [0, 1, 2, 3].map((i) => jstYm(i));
    const got = await Promise.all(
      yms.map((ym) =>
        fetch(`/shinkan/${ym}.json`)
          .then((r) => (r.ok ? (r.json() as Promise<ShinkanMonth>) : null))
          .catch(() => null),
      ),
    );
    const out = new Map<string, Soon[]>();
    got.forEach((m, i) => m && soonIn(yms[i], m, today, out));
    return out;
  })());
}

/** その作品の、これから出る巻。 表に無くても、最新の巻が来月より先なら、まだ出ていない(表は3か月先まで)。 表が無い時(null)は、最新の巻の日付だけで見る */
export function soonOf(m: { slug: string; max_edition_volumes: number; latest_date?: string | null }, table: Map<string, Soon[]> | null | undefined, today: string): Soon[] {
  const hit = table?.get(m.slug);
  if (hit) return hit;
  const last = m.latest_date ?? "";
  const ahead = !table && last.length > 7 ? last > today : last.slice(0, 7) > today.slice(0, 7);
  return ahead && m.max_edition_volumes > 0 ? [[m.max_edition_volumes, last.length > 7 && !table ? last : last.slice(0, 7)]] : [];
}

/** 出ている巻の数 = 全部の巻 − 新しい方に在る、まだ出ていない巻。 ★文庫版など、ほかの版の若い巻がこれから出る分は引かない */
export const releasedOf = (total: number, soon: Soon[]): number => total - soon.filter(([n]) => n > total - soon.length).length;

/** after 巻の次に出る巻 */
export const nextSoon = (after: number, soon: Soon[]): Soon | null => soon.filter(([n]) => n > after).sort((a, b) => a[0] - b[0])[0] ?? null;
