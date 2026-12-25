import type { LeagueSection } from "@/components/nx/League";
import { visibleSectionCount } from "./aiLeagueSchedule";
import { liteOf } from "./lite";
import { loadAiReviews, loadListBundle } from "./loadData";

/** AI書評の頁の材料(server)。 全文は、開く節にだけ付ける
 *  = 決まった節の頁はその節 / 最新節の頁は、組み立てた時の最新と、次の週次までに開く2節 */
export function leagueSections(now: number, at?: number): LeagueSection[] {
  const covers = new Map(loadListBundle().manga.map((m) => [m.slug, m]));
  const open = visibleSectionCount(now);
  const list = loadAiReviews(); // 新しい節が先頭
  const last = list.find((s) => s.setsu <= open)?.setsu ?? 0;
  return list.map((s) => {
    const m = covers.get(s.slug);
    const c = m && liteOf(m).c;
    const full = at ? s.setsu === at : s.setsu >= last && s.setsu <= last + 2;
    return { n: s.setsu, s: s.slug, t: s.title, a: s.author, ...(c && { c }), ...(full && { prompt: s.prompt, reviews: s.reviews }) };
  });
}
