import DayPicks, { type PickDay } from "@/components/nx/DayPicks";
import { Crumb } from "@/components/nx/CornerParts";
import { slim } from "@/lib/corner";
import { loadSansedaiLog, loadSansedaiStock } from "@/lib/cornerData";
import { PR_NOTE } from "@/lib/lite";
import { jstDayIndex, PERSONA_BIOS, personaName, picksForDay, type SansedaiEntry } from "@/lib/sansedai";

/** 「三世代、今日の一冊」過去ログ(本実装 2026-07-03 → 2026-12-25 見直し案 17A で日めくりに作り直し)。
 *  いいねボタンは 2026-11-28 廃止(7月〜の累計8回・頁を開くたび数百回の件数取得が無駄だった)。
 *  ★2026-07-30 凍結ログ方式(ユーザ裁定「一度表示した日は永久に固定。変わったら過去ログではない」):
 *  過去日は public/data/sansedai-log.json(_gen-sansedai-log.py が stock改版前に純粋追記)を正とし、
 *  未凍結の日(直近のビルド後に増えた日)だけホームと同じ式(picksForDay)で出す。
 *  ★本番は週に1度しか作り直さない = 13日先まで焼いておき、見ている人の今日までを出す(DayPicks)。
 *   ≡メニューの「今日の一冊」を押した先に、同じ本が在るように(2026-12-26。 旧=次の週次までの数日分が出なかった) */
export const metadata = {
  alternates: { canonical: "/sansedai-archive" },
  title: "今日の一冊 − 過去ログ",
  // ★description が既定のままだった(2026-09-15 番人 _check-ssr-content.py が検出)。
  description:
    "毎日1作ずつ紹介してきた「今日の一冊」の過去ログ。" +
    "祖父母・親・子の三世代それぞれの時代から選んだ漫画を、発売日順にさかのぼって読めます。" +
    "各作品の全巻一覧・発売日へ進めます。",  // ★2026-10-26 Bing 短すぎる(68字)
};

const EPOCH_DAY = Date.UTC(2026, 5, 1) / 86400000; // 2026-06-01(JST) のdayIndex

export default function SansedaiArchive() {
  const stock: SansedaiEntry[] = loadSansedaiStock();
  const log: Record<string, SansedaiEntry[]> = loadSansedaiLog();
  const names = [...new Set(stock.map((e) => personaName(e.persona)))];
  const days: PickDay[] = [];
  const built = jstDayIndex();
  for (let day = built + 13; stock.length && day >= EPOCH_DAY; day--) {
    const date = new Date(day * 86400000).toISOString().slice(0, 10);
    // ★凍結ログ優先。未凍結日のみ現stock+式
    days.push([date, (log[date] ?? picksForDay(stock, day)).map((p) => {
      const who = personaName(p.persona);
      if (!names.includes(who)) names.push(who);
      return [names.indexOf(who), p.slug, p.title, p.comment, slim(p.cover)];
    })]);
  }
  return (
    <div className="nx">
      <header className="ph">
        <h1>今日の一冊 過去ログ</h1>
        <p className="le">案内人3人が毎日1冊ずつ。過去の推薦をさかのぼれます。</p>
      </header>
      {/* 案内人プロフィール(2026-07-06 ユーザ要望: 冒頭に全員分)。 スマホは横に流れる1列 = 日めくりを1画面目に出す */}
      <section className="se t c-wh">
        <h2 className="vh">案内人</h2>
        <ul className="c-who">{names.map((n) => <li key={n}><b>{n}</b>{PERSONA_BIOS[n] ?? ""}</li>)}</ul>
      </section>
      <section className="se t">
        <h2 className="vh">日ごとの一冊</h2>
        {days.length ? <DayPicks days={days} names={names} built={new Date(built * 86400000).toISOString().slice(0, 10)} /> : <p className="note">データがありません。</p>}
      </section>
      <p className="prn">{PR_NOTE}</p>
      <Crumb>今日の一冊 過去ログ</Crumb>
    </div>
  );
}
