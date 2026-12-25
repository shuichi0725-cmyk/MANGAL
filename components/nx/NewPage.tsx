import Link from "next/link";
import { byDate, datesOf, monthSpan, openOn, packFields, slim, type DayBooks } from "@/lib/newDays";
import { PR_NOTE } from "@/lib/lite";
import { loadMangaListIndex } from "@/lib/loadData";
import { itemsInRange, jstNow, jstYm, knownSlugs, listShinkanMonths, loadShinkanMonth, monthsCovering, monthSignature, shinkanJsonLd, sortedDays, weekRange, ymLabel } from "@/lib/shinkanData";
import NewDays from "./NewDays";

/** 新刊の頁の器(サーバ描画)。 kind = 今月(帯は来月の終わりまで)/ 月別 / 来月 / 今週 */
type Kind = "now" | "month" | "next" | "week";

let _field: Map<string, string | null | undefined> | null = null;
const fieldOf = (slug: string) => (_field ??= new Map(loadMangaListIndex().map((m) => [m.slug, m.demographic]))).get(slug);

/** 描く前に、帯を今日(または # の日)の所へ動かす。 組み立てた日と違う日を見せる時は、日が決まるまで中身を伏せる(違う日が一瞬見えるのを防ぐ) */
const probe = (ym: string, first: string) =>
  `(function(){var s=document.getElementById("n-dy"),h=location.hash.slice(1).split(".")[0],m=/^day-(\\d+)$/.exec(h),q=m?"${ym}-"+("0"+m[1]).slice(-2):/^\\d{4}-/.test(h)?h:"",t=q||new Date(Date.now()+324e5).toISOString().slice(0,10),z=[].slice.call(s.querySelectorAll('[data-d^="2"]')),a=z.filter(function(x){return !x.disabled}),c=(q||z[z.length-1].dataset.d>=t)&&a.filter(function(x){return x.dataset.d<=t}).pop()||a[0];if(!c)return;s.scrollLeft=c.offsetLeft-(s.clientWidth-c.offsetWidth)/2;if(c.dataset.d!=="${first}")s.closest(".n-box").setAttribute("data-wait","")})()`;

export default function NewPage({ kind, ym, title, list, url, name }: { kind: Kind; ym: string; title: string; /** 文字の一覧の見出し */ list: string; /** 構造化データ */ url: string; name: string }) {
  const months = listShinkanMonths();
  const built = jstNow().toISOString().slice(0, 10);
  const next1 = jstYm(1);
  const [start, end] = kind === "week" ? [weekRange().start, weekRange().end] : [monthSpan(ym)[0], monthSpan(kind === "now" && months.includes(next1) ? next1 : ym)[1]];
  const all: DayBooks = {};
  for (const m of monthsCovering(start, end)) Object.assign(all, byDate(m, loadShinkanMonth(m) ?? { days: {}, unknown: [] }));
  const dates = datesOf(start, end);
  const days = dates.map((d): [string, number] => [d, all[d]?.length ?? 0]);
  const data = loadShinkanMonth(ym) ?? { days: {}, unknown: [] };
  const books = Object.fromEntries(Object.entries(all).filter(([d]) => (kind === "week" ? d >= start && d <= end : d.startsWith(ym))));
  const slugs = [...new Set([...Object.values(all).flat(), ...(data.unknown ?? [])].map((x) => x[0]))];
  const known = knownSlugs();
  const first = openOn(days, built);
  const a = months.indexOf(start.slice(0, 7));
  const z = months.indexOf(end.slice(0, 7));
  const rows = kind === "week" ? itemsInRange(start, end) : sortedDays(data).map((d) => ({ date: `${ym}-${d.padStart(2, "0")}`, items: data.days[d] }));
  return (
    <div className="nx">
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(shinkanJsonLd(name, url, rows, known)) }} />
      <NewDays
        title={title}
        ym={ym}
        days={days}
        books={books}
        unknown={kind === "week" ? undefined : data.unknown?.map(slim)}
        built={built}
        first={first}
        sig={kind !== "week" && ym >= jstYm(0) ? monthSignature(data) : undefined}
        week={kind === "week"}
        ahead={kind === "next"}
        miss={slugs.filter((s) => !known.has(s))}
        fields={packFields(slugs, fieldOf)}
        prev={kind === "week" ? null : months[a - 1]}
        next={kind === "week" || z < 0 ? null : months[z + 1]}
        range={[months[0], months[months.length - 1]]}
        list={list}
        probe={<script key="p" dangerouslySetInnerHTML={{ __html: probe(ym, first) }} />}
      />
      <Months months={months} kind={kind} ym={ym} />
      <section className="se">
        <h2>このページについて</h2>
        <div className="n-ab">
          <p>
            日本で出版される漫画・コミックの新刊を、<strong>発売日ごとに全冊</strong>載せています。
            発売日と書誌(巻数・ISBN・出版社・レーベル)は、文化庁メディア芸術データベース・国立国会図書館サーチ・楽天ブックスの情報をもとに作り、<strong>毎週更新</strong>しています。
            発売前の本は<strong>発売予定日</strong>です。地域や店によって、店頭に並ぶ日が前後することがあります。
          </p>
          <p>
            表紙を押すと Amazon で予約・購入でき、「詳細」や表紙の下の題名からは作品のページ(全巻の発売日・あらすじ・似た漫画)へ進めます。
            作品の名前が分かっている時は、<Link href="/browse">検索</Link>から作品のページを開くのが早いです。
          </p>
        </div>
      </section>
      <p className="prn">{PR_NOTE}</p>
    </div>
  );
}

/** 月ごとに見る = 年の段と月の段(2026-09-02 ユーザ裁定: 年が増えても高さが増えない形・月は折り返さず横に動かす)。 どの月へもふつうのリンク */
function Months({ months, kind, ym }: { months: string[]; kind: Kind; ym: string }) {
  const y = ym.slice(0, 4);
  const of = (x: string) => months.filter((m) => m.startsWith(x));
  // 年の行き先 = 同じ月。 無ければいちばん近い月
  const to = (x: string) => (months.includes(x + ym.slice(4)) ? x + ym.slice(4) : x < y ? of(x)[of(x).length - 1] : of(x)[0]);
  const at = (k: Kind) => (k === kind ? ("page" as const) : undefined);
  return (
    <section className="se">
      <h2>月ごとに見る</h2>
      <div className="ch w">
        <Link href="/shinkan/this-week" aria-current={at("week")}>今週の新刊</Link>
        <Link href="/shinkan" aria-current={at("now")}>今月の新刊</Link>
        <Link href="/shinkan/next-month" aria-current={at("next")}>来月の新刊</Link>
      </div>
      <div className="ch w">{[...new Set(months.map((m) => m.slice(0, 4)))].map((x) => <Link key={x} href={`/shinkan/${to(x)}`} aria-current={x === y ? "true" : undefined}>{x}年</Link>)}</div>
      <nav className="ch" id="n-mm" aria-label={`${y}年の月`}>
        {of(y).map((m) => <Link key={m} href={`/shinkan/${m}`} aria-current={m === ym ? (kind === "month" ? "page" : "true") : undefined}>{Number(m.slice(5))}月</Link>)}
      </nav>
      <script dangerouslySetInnerHTML={{ __html: `(function(){var r=document.getElementById("n-mm"),c=r.querySelector("[aria-current]");if(c)r.scrollLeft=c.offsetLeft-(r.clientWidth-c.offsetWidth)/2})()` }} />
      <p className="note">{ymLabel(months[0])}から{ymLabel(months[months.length - 1])}までの新刊を、月ごとに載せています。</p>
    </section>
  );
}
