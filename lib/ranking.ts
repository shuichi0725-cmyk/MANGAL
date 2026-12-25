import { byName } from "./corner";
import { creditNames } from "./format";
import { liteOf, type Lite } from "./lite";
import type { MangaListItem } from "./schema";

/**
 * なんでもランキングの軸(/rankings)。 一覧索引(全作品)の数字だけで作る。
 *
 * ★「連載中/現役」は status !== "completed" = ★休載(hiatus)を含める(2026-09-05 ユーザ裁定)。
 *   ホームの件数タイル/帯は逆に厳密一致(status === "ongoing")で、あちらは数字がリンク先の件数と
 *   一致しなければならないため。ここは「いま追いかけられるか」の軸なので休載も現役に数える
 *   (ガラスの仮面/HUNTER×HUNTER/NANA 等)。 ★ここを厳密一致に「揃える」のは退行。触らないこと。
 */
export type RankRow = {
  w: Lite;
  /** 1人目の作者(店で探す言葉) */
  by?: string;
  /** 大きく出す値 = [前の小さい字, 数, 後の小さい字] */
  v: [before: string, value: string, after: string];
  /** 作者の次に書くこと(無ければ連載の年) */
  d?: string;
  /** 帯で見せる冊数 */
  n?: number;
  /** 1位でも表紙を大きくしない(大きく出すのに向かない表紙が多いジャンル) */
  sm?: 1;
};
export type RankAxis = { t: string; note: string; rows: RankRow[] };

const vol = (m: MangaListItem) => m.max_edition_volumes || 0;
/** "1973-06-21" → "1973年6月21日"(分かっている所まで) */
function dateText(d: string): string {
  const [y, m, day] = d.split("-");
  return `${y}年${m ? `${Number(m)}月` : ""}${day ? `${Number(day)}日` : ""}`;
}

export function rankAxes(manga: MangaListItem[], year: number, top = 10): RankAxis[] {
  const live = manga.filter((m) => m.status !== "completed");
  const done = manga.filter((m) => m.status === "completed");
  const pick = (list: MangaListItem[], cmp: (a: MangaListItem, b: MangaListItem) => number, v: (m: MangaListItem) => RankRow["v"], bar = false, d?: (m: MangaListItem) => string): RankRow[] =>
    [...list].sort((a, b) => cmp(a, b) || byName({ t: a.title, k: a.title_kana }, { t: b.title, k: b.title_kana })).slice(0, top).map((m) => {
      const by = creditNames(m)[0];
      return {
        w: liteOf(m, { by: true, text: false }),
        v: v(m),
        ...(by && by !== "(unknown)" && { by }),
        ...(bar && { n: vol(m) }),
        ...(d && { d: d(m) }),
        ...(m.genres.some((g) => g === "ecchi" || g === "bl") && { sm: 1 as const }),
      };
    });
  const most = (a: MangaListItem, b: MangaListItem) => vol(b) - vol(a);
  const all = (m: MangaListItem): RankRow["v"] => ["全", String(vol(m)), "巻"];
  return [
    { t: "巻数最長(連載中)", note: "いま追いかけられる最長シリーズ", rows: pick(live, most, (m) => ["", String(vol(m)), "巻"], true) },
    { t: "巻数最長(完結)", note: "読み切った人はいるのか", rows: pick(done, most, all, true) },
    { t: "最古の現役連載", note: "昭和から続く鉄人たち", rows: pick(live.filter((m) => m.year_started > 0), (a, b) => a.year_started - b.year_started, (m) => ["", String(year - m.year_started), "年目"]) },
    { t: `今年(${year}年)完結した大作`, note: "一気読みするなら今", rows: pick(done.filter((m) => m.year_ended === year && vol(m) >= 10), most, all, true) },
    // この軸だけは人気の順(数では並ばない = 2巻か3巻のどちらか)
    { t: "短期集中・全3巻以内の完結作", note: "週末で読み切れる・人気の順", rows: pick(done.filter((m) => vol(m) >= 2 && vol(m) <= 3 && (m.popularity ?? 0) > 0), (a, b) => (b.popularity ?? 0) - (a.popularity ?? 0), all, true) },
    { t: "1巻が出たのはいつ? 現役最長キャリア", note: "巻データで見る古参", rows: pick(live.filter((m) => m.first_volume_date), (a, b) => (a.first_volume_date! < b.first_volume_date! ? -1 : a.first_volume_date! > b.first_volume_date! ? 1 : 0), (m) => ["", m.first_volume_date!.slice(0, 4), "年"], false, (m) => `1巻は${dateText(m.first_volume_date!)}`) },
  ].filter((x) => x.rows.length > 0);
}
