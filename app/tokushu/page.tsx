import { Suspense } from "react";
import TokushuClient from "@/components/TokushuClient";
import TokushuStatic from "@/components/TokushuStatic";
import PastFeatures, { type PastDay } from "@/components/nx/PastFeatures";
import { slim } from "@/lib/corner";
import { jstTodayStr, loadTokushuDay, loadTokushuIndexDays } from "@/lib/cornerData";
import { loadListBundle } from "@/lib/loadData";

export const metadata = {
  title: "日替わり特集 — 毎日変わる漫画セレクション",
  description:
    "年代×ジャンル×対象の組み合わせから毎日ひとつのお題を選び、人気順で最大100作を並べる日替わり特集。過去の号も読めます。",
  alternates: { canonical: "/tokushu" },
};

/** これまでの特集の材料 = 頁を作った日の30日前から、10日後まで(次に頁を作り直すまでの分)。
 *  札に出す表紙に、きわどい作品は使わない。 */
function pastDays(built: string): PastDay[] {
  const index = loadTokushuIndexDays();
  const end = new Date(Date.parse(built) + 10 * 864e5).toISOString().slice(0, 10);
  const hot = new Set(loadListBundle().manga.filter((m) => m.genres?.some((g) => g === "ecchi" || g === "bl")).map((m) => m.slug));
  const keys = Object.keys(index).filter((d) => d < end).sort().reverse();
  const from = keys.findIndex((d) => d < built);
  return keys.slice(0, (from < 0 ? 0 : from) + 30).map((d): PastDay => {
    const covers = (loadTokushuDay(d)?.items ?? []).filter((it) => it[3] && !hot.has(it[0])).slice(0, 3).map((it) => slim(it[3]));
    return [d, index[d].t, index[d].c.a, covers];
  });
}

/** 日替わり特集(2026-08-03 ユーザ採用)。本文はstock JSON+索引のクライアント描画
 *  (=毎日のデータ更新にビルド不要)。useSearchParams(?d=過去号)のためSuspense必須で、
 *  fallbackは空にしない(/browse白紙事故 358e9ceaf の教訓)。
 *  ★2026-09-18: その fallback に TokushuStatic(build時の号をfsで焼く)を置いた。
 *  ハイドレート後は TokushuClient が本当の「今日」/ ?d= の号に差し替えるので体験は不変。 */
export default function TokushuPage() {
  const built = jstTodayStr();
  return (
    <div className="mx-auto max-w-2xl lg:max-w-none">
      {/* ★2026-09-18: fallback を「読み込み中…」から **build時の号を焼いた実体**(TokushuStatic)へ。
          useSearchParams を使う client は静的出力では必ず fallback がHTMLになるので、ここが
          配信HTML=Googleが見る中身そのもの。旧は頁固有31字・作品リンク0本の空頁だった。 */}
      <Suspense fallback={<TokushuStatic />}>
        <TokushuClient />
      </Suspense>
      <PastFeatures built={built} days={pastDays(built)} />
    </div>
  );
}
