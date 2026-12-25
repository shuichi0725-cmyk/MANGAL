import Link from "next/link";
import { sourceLabel, type AnimeSeasonEntry } from "@/lib/animeSeason";
import { slim } from "@/lib/corner";
import { B2, Cv } from "./parts";

/** 1つの季の本(server)。 並びはデータのまま = 人気の順(2026-12-25 見直し案 17A の見本どおり)。 漫画が原作でない物だけ、何が原作かを書く */
export default function AnimeList({ list }: { list: AnimeSeasonEntry[] }) {
  return (
    <div className="gr c-cg">
      {list.map((e) => {
        const from = sourceLabel(e.source);
        return (
          <div key={e.slug} className="wb">
            <Link href={`/manga/${e.slug}`} className="v">
              <span className="im"><Cv c={slim(e.cover)} t={e.title} s={e.slug} /></span>
              <span className="lb">
                <b>{e.title}</b>
                {!!e.authors?.length && <small>{e.authors.slice(0, 2).join("・")}</small>}
                {from !== "漫画原作" && <small>{from}</small>}
                {e.anime_title && e.anime_title !== e.title && <small>アニメ: {e.anime_title}</small>}
              </span>
            </Link>
            <B2 w={{ s: e.slug, t: e.title }} author={e.authors?.[0]} o="kp" />
          </div>
        );
      })}
    </div>
  );
}

/** 頁の終わりの説明 */
export const ANIME_NOTE = "放送季・原作情報は AniList のデータを基にしています。原作が漫画以外(小説・ゲーム等)の作品は、コミカライズ版の漫画ページへリンクしています。";
