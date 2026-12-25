import Link from "next/link";
import { notFound } from "next/navigation";
import AnimeList, { ANIME_NOTE } from "@/components/nx/AnimeList";
import AnimeStage from "@/components/nx/AnimeStage";
import { Crumb } from "@/components/nx/CornerParts";
import view from "@/data/anime-seasons-view.json";
import { animeYears } from "@/lib/animePage";
import { adjacentSeasons, currentSeasonKey, seasonLabel, todaySeasonKey, type AnimeSeasonsView } from "@/lib/animeSeason";
import { PR_NOTE } from "@/lib/lite";

const V = view as unknown as AnimeSeasonsView;
const SITE = "https://mangal-db.com";

export function generateStaticParams() {
  return V.order.map((season) => ({ season }));
}

export async function generateMetadata({ params }: { params: Promise<{ season: string }> }) {
  const { season } = await params;
  if (!V.seasons[season]) return {};
  const label = seasonLabel(season);
  return {
    title: `${label}アニメの原作漫画一覧`,  // ★サフィックスは layout template が付ける(2026-09-04 二重是正)
    // ★2026-10-26 Bing「メタディスクリプションが短すぎる」(39字)→ 頁に載せている中身を具体的に
    description: `${label}に放送されるアニメの原作漫画・コミカライズ ${V.seasons[season].length}作品の一覧。` +
      "原作が何巻まで出ているか、完結か連載中か、最新刊の発売日を作品ごとに掲載。各作品の全巻一覧・書影・購入リンクへ進めます。",
    alternates: { canonical: `${SITE}/anime/${season}` },
  };
}

/** 1つの季のアニメの原作(2026-12-25 見直し案 17A で作り直し)。 上のナビ「アニメ化」の行き先でもある */
export default async function AnimeSeasonPage({ params }: { params: Promise<{ season: string }> }) {
  const { season } = await params;
  const entries = V.seasons[season];
  if (!entries) notFound();
  const { prev, next } = adjacentSeasons(V.order, season);
  const current = currentSeasonKey(V.order);
  return (
    <div className="nx">
      <AnimeStage key={season} at={season} years={animeYears(V)} now={Number(todaySeasonKey().split("-")[0])} />
      <section className="se t">
        <AnimeList list={entries} />
        <p className="note c-end">並びは人気の順です。</p>
      </section>
      <nav className="se" aria-label="ほかの季節">
        <div className="ch w">
          {prev && <Link href={`/anime/${prev}`}>← {seasonLabel(prev)}</Link>}
          {next && <Link href={`/anime/${next}`}>{seasonLabel(next)} →</Link>}
          {season !== current && <Link href={`/anime/${current}`}>今季 {seasonLabel(current)}</Link>}
          <Link href="/anime#all">すべての季節</Link>
        </div>
      </nav>
      <p className="prn c-pr">{PR_NOTE}<br />{ANIME_NOTE}</p>
      <Crumb><Link href="/anime">アニメの原作漫画</Link> › {seasonLabel(season)}</Crumb>
    </div>
  );
}
