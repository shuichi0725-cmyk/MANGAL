import Link from "next/link";
import { isOpaque } from "@/lib/coverSlim";
import { isAhead } from "@/lib/lite";
import { coverUrl, type Manga } from "@/lib/schema";
import { volCount } from "@/lib/volNotes";

/** 作品頁の「次に読むなら」= ①シリーズ/フランチャイズ(題名の前方一致) ②同作者(作画/原作の名前共有)
 *  ③穴埋め(同誌/同ジャンル×近い年 2026-08-31 SEO)。 まとまりの最初の1冊の上に、何のつながりかを書く。
 *  ★短い紹介つき(2026-12-25 見直し案 4A)= 次の頁へ進むきっかけ。 見えるのは3行(30字ほど)なので、先を切って埋め込む
 *   (全頁 × 最大10作 × HTMLと.txtの両方に書かれる)。
 *  ★選定ロジックは lib/related.ts(vitest が JSX 変換なし構成のため .tsx から分離)。 */
export { computeRelated } from "@/lib/related";

const LEAD = 44;
const cut = (s: string) => ([...s].length > LEAD ? `${[...s].slice(0, LEAD).join("")}…` : s);

export default function RelatedWorks({
  items,
  magazine,
}: {
  items: Array<{ m: Manga; why: string; who?: string }>;
  /** この作品の連載誌の名前 */
  magazine?: string | null;
}) {
  const people = new Set(items.filter((x) => x.why === "同作者").map((x) => x.who));
  const label: Record<string, string> = {
    シリーズ: "同じシリーズ",
    同作者: people.size === 1 ? `${[...people][0]}のほかの漫画` : "同じ作者の漫画",
    同誌: magazine ? `${magazine}の漫画` : "同じ雑誌の漫画",
    同ジャンル: "似たジャンル",
  };
  return (
    <ul className="ms-rl">
      {items.map(({ m, why }, i) => {
        // 検索索引・詳細ページ本体と同じフォールバック(1巻に書影が無ければ表紙のある巻へ)。
        // 主版1巻だけ書影未取得の作品(うる星やつら型)が関連欄で欠落するのを防ぐ。
        const cover = coverUrl(m);
        const first = i === 0 || items[i - 1].why !== why;
        const n = Math.max(1, ...m.editions.map((e) => volCount(e.volumes)));
        // 予約の巻まで数えている時は「既刊」と言わない(lib/lite.ts の vols と同じ)
        const ahead = isAhead(m.editions.flatMap((e) => e.volumes.map((v) => v.release_date ?? "")).sort().pop());
        const lead = m.catch || m.synopsis;
        return (
          <li key={m.slug} className={first && i > 0 ? "g" : undefined}>
            <p>{first ? label[why] : ""}</p>
            <Link href={`/manga/${m.slug}`}>
              {cover ? (
                // eslint-disable-next-line @next/next/no-img-element -- 外部CDN直リンク(images.unoptimized)
                <img src={cover} alt="" className={isOpaque(cover) ? undefined : "bg-white"} loading="lazy" decoding="async" />
              ) : (
                <span className="ms-tc" aria-hidden="true" style={{ "--l": Math.max(5, Math.min(13, [...m.title].length)) } as React.CSSProperties}>
                  <span>{[...m.title].slice(0, 24).join("")}</span>
                </span>
              )}
              <b>{m.title}</b>
              <small>{m.status === "completed" ? `全${n}巻・完結` : `${ahead ? "" : "既刊"}${n}巻`}</small>
              {lead && <span className="ms-rt">{cut(lead)}</span>}
            </Link>
          </li>
        );
      })}
    </ul>
  );
}
