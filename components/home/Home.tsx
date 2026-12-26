import { preconnect } from "react-dom";
import { homePicks } from "@/app/compass/homePicks";
import "@/app/compass/door.css";
import "@/app/compass/home-entry.css";
import "@/components/nx/nx.css";
import { homeData } from "@/lib/homeData";
import { SeasonLine } from "./AnimeRow";
import Hero from "./Hero";
import HomeBody from "./HomeBody";
import HomeSearch from "./HomeSearch";
import "./home.css";

/** ホーム(2026-12-26 見直し案の採用 = 案1「惹句と大きな表紙」)。 一番上の1冊 → きょう → さがす → めぐる。
 *  旧 = 案12「D3ダークブルータル」(/home-design-12・テスト環境だけ)。 中身の選び方 = lib/homeData.ts */
export default function Home() {
  preconnect("https://thumbnail.image.rakuten.co.jp"); // 一番上の表紙を少しでも早く
  const { hero, ...d } = homeData();
  return (
    <div className="nx ho">
      <h1 className="vh">MANGAL — 漫画を探す・全巻一覧がわかる日本の漫画データベース</h1>
      <section className="ho-h" aria-label="今日の一冊">
        <HomeSearch />
        {hero.every((l) => l.length > 0) && <Hero b={d.b} hero={hero} />}
        <SeasonLine rows={d.anime.map(({ k, n }) => ({ k, n }))} b={d.b} />
      </section>
      <HomeBody d={d} compass={homePicks(6)} />
    </div>
  );
}
