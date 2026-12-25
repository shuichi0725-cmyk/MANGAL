import Link from "next/link";
import { notFound } from "next/navigation";
import view from "@/data/zenshuu-view.json";
import { Crumb } from "@/components/nx/CornerParts";
import { Cv } from "@/components/nx/parts";
import ZenShelf, { ZenTabs } from "@/components/nx/ZenShelf";
import { slim } from "@/lib/corner";
import { PR_NOTE } from "@/lib/lite";
import { zenShelf } from "@/lib/zenShelf";
import type { ZenshuuCollection, ZenshuuView } from "@/lib/zenshuu";

const V = (view as unknown as ZenshuuView).collections;

/** 全集の中身ページ(2026-07-19 新設 → 2026-12-25 見直し案 17A で「背表紙の棚」に作り直し)。
 *  コーナーから直接ここへ(一覧ページ無し)= 上の札で10種を行き来する。 石ノ森=期セット型の特別レイアウト。 */
export function generateStaticParams() {
  return V.map((c) => ({ key: c.key }));
}

/** 収録作品数の一文。 作品名が「その他・巻題確認中」の束は数えない / 期セット型(石ノ森)は期の数 */
function nWorks(c: ZenshuuCollection): string {
  if (c.sets?.length) return `全${c.sets.length}期のセット構成で、`;
  const n = (c.works ?? []).filter((w) => !w.name.startsWith("その他")).length;
  return n > 1 ? `${n}作品を巻の順に、` : "";
}

export async function generateMetadata({ params }: { params: Promise<{ key: string }> }) {
  const { key } = await params;
  const c = V.find((x) => x.key === key);
  // ★description が既定のままだった(2026-09-15 番人 _check-ssr-content.py が10頁を検出)。
  //   title は在ったので「同一descriptionが多すぎる」側だけの穴。帯に出している事実
  //   (出版社・刊行年・巻数)をそのまま使う。
  // ★作家名を先頭に(2026-09-23): Bing で「水木しげる 作品一覧」をこの頁が受けていた(8.9位・
  //   クリック0)。全集名は残す(「手塚治虫漫画全集」は4.4位・CTR25%で取れている語)。
  //   author が無い全集(カムイ伝全集=1作品)は従来形。
  const head = c?.author ? `${c.author} 作品一覧(${c.name} 全${c.total}巻)` : c ? `${c.name}(全${c.total}巻)` : "全集";
  return {
    title: head,
    // ★2026-10-26 Bing「メタディスクリプションが短すぎる」(66〜76字)→ 収録作品数と掲載項目を足す
    description: c
      ? c.author
        ? `${c.author}の作品一覧を、${c.name}(全${c.total}巻・${c.publisher}・${c.years}刊行)の` +
          `収録作品で。${nWorks(c)}全巻の収録作品・発売日・ISBN・書影と、各作品のページ・購入リンクを掲載。`
        : `${c.name}の全${c.total}巻一覧。${c.publisher}・${c.years}刊行。` +
          "各巻の収録作品・発売日・ISBN・書影と、購入リンクを掲載。"
      : "漫画全集の巻一覧。",
    alternates: { canonical: `/zenshuu/${key}` },
  };
}

const dateJa = (d: string) => d.replace(/(\d+)年0?(\d+)月0?(\d+)日/, "$1年$2月$3日");

export default async function ZenshuuPage({ params }: { params: Promise<{ key: string }> }) {
  const { key } = await params;
  const c = V.find((x) => x.key === key);
  if (!c) notFound();
  const sets = c.axis === "sets" ? (c.sets ?? []) : null;
  const { works, spines } = zenShelf(c);
  const told = sets?.filter((s) => s.lineup) ?? [];
  const rest = sets?.filter((s) => !s.lineup) ?? [];
  return (
    <div className="nx">
      <header className="ph">
        <h1>{c.name}</h1>
        <p className="le">
          {c.publisher}・{c.years.replace("-", "〜")}年・全{c.total}巻{sets && "・770作品(全12期の予約購読直販)"}
          {!sets && <small>{c.complete ? "全巻そろっています。" : `${c.linked}巻は、作品のページで全巻の一覧も見られます。`}背を押すと、その巻の中身が下に出ます。</small>}
        </p>
      </header>
      <section className="se c-zen">
        <ZenTabs list={V.map((x) => [x.key, x.name, x.total])} at={key} />
        {c.guinness && <p className="c-gu"><b>ギネス世界記録</b>「一人の著者による最多コミック出版」認定(2008年)——この全500巻がその記録。</p>}
        {!sets && <ZenShelf key={key} id={key} name={c.name} works={works} spines={spines.map((x) => (x.c ? { ...x, c: slim(x.c) } : x))} num={c.axis === "num"} />}
      </section>
      {told.map((s) => (
        <section key={s.n} className="se">
          <h2>{s.name}<small>{dateJa(s.date)}発売</small></h2>
          <p className="c-lu"><b>収録</b>{s.lineup!.split("/").map((x, i) => <span key={i}>{x}</span>)}</p>
        </section>
      ))}
      {rest.length > 0 && (
        <section className="se">
          <h2>{told.length ? "ほかの期" : "期ごとの発売日"}</h2>
          <p className="note">収録リストは調査中(当時の直販資料が現存せず)。判明分から順次追記します。</p>
          <div className="c-set2">{rest.map((s) => <p key={s.n}><b>{s.name}</b><small>{dateJa(s.date)}発売</small></p>)}</div>
        </section>
      )}
      <section className="se">
        <h2>ほかの全集</h2>
        <div className="rl c-wr">
          {V.filter((x) => x !== c).map((x) => (
            <Link key={x.key} href={`/zenshuu/${x.key}`} className="rc">
              <Cv c={slim(x.covers.find(Boolean))} t={x.name} />
              <b>{x.name}</b>
              <small>全{x.total}巻・{x.publisher}</small>
            </Link>
          ))}
        </div>
      </section>
      {!sets && <p className="prn">{PR_NOTE}</p>}
      <Crumb>全集 › {c.name}</Crumb>
    </div>
  );
}
