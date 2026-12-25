/**
 * 作品頁から羅針盤への入口 = 文字つきの赤い枠(2026-12-25 羅針盤の見直し案の採用)。 この作品を真ん中にして開く。
 * 旧 = 「同ジャンル検索」の右の、文字の無い小さなマーク(28日で約10回しか開かれていなかった)。
 * ★頁を丸ごと読み直す <a>(next/link にしない): テスト環境の羅針盤は索引の読み先を本番の全件(/prod-idx)に変えるため、
 *   サイト内遷移で入るとテスト環境の抜粋の索引を持ち込む(components/GlobalNav.tsx と同じ理由)。 本番では害は無い。
 */
export default function CompassLink({ slug, title }: { slug: string; title: string }) {
  return (
    <a href={`/compass?from=${encodeURIComponent(slug)}`} className="ms-cm" aria-label={`羅針盤で『${title}』のまわりを見る`}>
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <circle cx={12} cy={12} r={9.5} />
        <path className="compass-needle" d="M15.5 8.5l-2 5-5 2 2-5z" />
      </svg>
      <span>
        <b>羅針盤で、この漫画のまわりを見る</b>
        <small>作者・雑誌・年・ジャンルのつながりから探す</small>
      </span>
    </a>
  );
}
