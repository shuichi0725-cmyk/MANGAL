"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import CoverImage from "./CoverImage";
import MarqueeTitle from "./MarqueeTitle";
import { groupPicks, type MonthPick } from "@/lib/monthPicks";
import { useMangaIndex } from "@/lib/useMangaIndex";

const SHOW = 12;
/** ★2026-12-20 案C(ページめくり): 4列×2段=8枚ずつ ‹ › でめくる。コーナーの高さが日によって変わらない */
const PER = 8;

/** /shinkan/{ym}.json の行 = [slug, vol, title, cover, isbn13, authors, publisher, imprint] */
type ShinkanItem = [string, number | null, string, string | null, string | null, string, string, string];

function jstToday(): { ym: string; day: number } {
  const t = new Date(Date.now() + 9 * 3600 * 1000);
  return { ym: `${t.getUTCFullYear()}-${String(t.getUTCMonth() + 1).padStart(2, "0")}`, day: t.getUTCDate() };
}

function shuffle<T>(a: T[]): T[] {
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [a[i], a[j]] = [a[j], a[i]];
  }
  return a;
}

/** 📦 今月の新刊の表示部(client)。
 *  ★2026-08-27 ユーザ要望で「当月ランダム」→「**当日発売**をランダム表示」に変更:
 *  マウント後に /shinkan/{当月}.json(発売日ごと全冊・週次蒸留step1で再生成)を読み、
 *  JSTの今日の発売分だけをシャッフルして出す(=静的ビルドのままでも毎日中身が変わる)。
 *  今日に発売が無い日は**直近の発売日へ遡って**その日付を明示(「8/25発売」)。
 *  月初で過去が無い月は月内の次の発売日。fetch失敗/索引未着はSSRの当月poolのまま(従来表示)。
 *  死リンク防止: 一覧索引に居るslugだけ表示(preview=subsetでも安全)。
 *  リンクは #v<巻番号> 付き=作品ページで当月巻(最新刊)にフォーカス。 */
export default function MonthReleasesClient({ pool }: { pool: MonthPick[] }) {
  const [picks, setPicks] = useState<MonthPick[]>(() => groupPicks(pool.slice(0, SHOW)));
  const [dayLabel, setDayLabel] = useState<string | null>(null);
  const [books, setBooks] = useState(0); // その日に出る冊数(札は作品ごとにまとめるので枚数とは違う)
  const [page, setPage] = useState(0);
  const index = useMangaIndex();

  useEffect(() => {
    let dead = false;
    const { ym, day } = jstToday();
    fetch(`/shinkan/${ym}.json`)
      .then((r) => (r.ok ? r.json() : null))
      .then((d: { days?: Record<string, ShinkanItem[]> } | null) => {
        if (dead) return;
        const known = index ? new Set(index.map((it) => it.slug)) : null;
        const days = d?.days ?? {};
        const pick = (guard: boolean) => {
          const usable = (n: number) => {
            const items = (days[String(n).padStart(2, "0")] ?? days[String(n)] ?? []).filter(
              (it) => it[3] && (!guard || !known || known.has(it[0])),
            );
            return items.length >= 1 ? items : null;
          };
          // 今日→過去へ遡り→(月初で無ければ)未来へ、最初に発売のある日
          for (let n = day; n >= 1; n--) {
            const items = usable(n);
            if (items) return { n, items };
          }
          for (let n = day + 1; n <= 31; n++) {
            const items = usable(n);
            if (items) return { n, items };
          }
          return null;
        };
        // 索引guardで全滅(=preview subset等)の時だけguard無しで再選定(本番はguard付きで確定)
        const hit = pick(true) ?? pick(false);
        if (!hit) {
          setPicks(groupPicks(shuffle(pool.slice()).slice(0, SHOW)));
          return;
        }
        const label = `${Number(ym.slice(5))}/${hit.n}発売`;
        setDayLabel(hit.n === day ? `きょう ${label}` : label);
        setBooks(hit.items.length);
        setPicks(
          // ★2026-12-22: 同じ作品の複数巻は1枚に・文字だけの仮書影は後ろへ(lib/monthPicks.ts)。
          //   旧 = 作品名を key にしたまま同作の札が複数並び、めくると前の札が消えずに残っていた(8冊のはずが10冊)。
          // ★2026-12-15 ユーザ指示: 発売日の分は**全部**出す(旧 = ランダム12冊)。★2026-12-20 案C=8冊ずつページめくり(横スクロールをやめた)
          groupPicks(shuffle(hit.items.slice()).map((it) => ({
            slug: it[0],
            title: it[2],
            authors: it[5] ?? "",
            number: it[1],
            cover: it[3],
          }))),
        );
      })
      .catch(() => {
        if (!dead) setPicks(groupPicks(shuffle(pool.slice()).slice(0, SHOW)));
      });
    return () => {
      dead = true;
    };
  }, [pool, index]);

  useEffect(() => setPage(0), [picks]);

  if (picks.length === 0) return null;
  const pages = Math.max(1, Math.ceil(picks.length / PER));
  const cur = Math.min(page, pages - 1);
  const shown = picks.slice(cur * PER, cur * PER + PER);
  // 最終ページの空きは見えない枠で埋める(2段に満たない時もコーナーの高さを変えない)
  const fill = pages > 1 ? PER - shown.length : 0;

  return (
    <>
      {dayLabel && (
        <p className="mt-1 text-[11px] font-bold text-[var(--color-accent)]">
          🗓 {dayLabel}の新刊 {books}冊
        </p>
      )}
      <ul className="mt-2.5 grid grid-cols-4 gap-x-2.5 gap-y-3">
        {shown.map((r) => (
          <li key={r.slug} className="min-w-0">
            <Link
              href={`/manga/${r.slug}${r.number ? `#v${r.number}` : ""}`}
              className="block group spring-press"
            >
              <div className="relative aspect-[2/3] w-full overflow-hidden rounded border border-[var(--color-line)] bg-[var(--color-surface-2)]">
                {r.cover ? (
                  <CoverImage src={r.cover} alt={r.title} sizes="25vw" />
                ) : (
                  <div className="absolute inset-0 flex items-center justify-center p-2 text-center text-[11px] leading-tight text-ink/45">
                    {r.title.slice(0, 28)}
                  </div>
                )}
                {/* ★2026-12-20 案2: 巻は書影の右下に重ねる(発売日は見出しにあるのでカードには出さない) */}
                <span className="absolute bottom-[3px] right-[3px] rounded-[3px] border border-[var(--color-accent)]/50 bg-black/80 px-[5px] py-px text-[10px] font-extrabold leading-tight text-[var(--color-accent)]">
                  {r.vols ?? "新刊"}
                </span>
              </div>
              <MarqueeTitle text={r.title} className="mt-1 text-[12px] leading-snug text-ink/85 group-hover:text-[var(--color-accent)]" />
              <p className="truncate text-[10px] text-ink/50">{r.authors}</p>
            </Link>
          </li>
        ))}
        {Array.from({ length: fill }, (_, i) => (
          <li key={`fill-${i}`} aria-hidden className="invisible min-w-0">
            <div className="aspect-[2/3] w-full" />
            <p className="mt-1 text-[12px] leading-snug">&nbsp;</p>
            <p className="text-[10px]">&nbsp;</p>
          </li>
        ))}
      </ul>
      {pages > 1 && (
        <div className="mt-2.5 flex items-center justify-center gap-4">
          <button
            type="button"
            aria-label="前のページ"
            onClick={() => setPage((cur - 1 + pages) % pages)}
            className="spring-press h-8 w-10 rounded border border-[var(--color-line)] text-[16px] font-bold text-ink/80 hover:text-[var(--color-accent)]"
          >
            ‹
          </button>
          <span className="min-w-[3.5em] text-center text-[12px] font-semibold tabular-nums text-ink/70">
            {cur + 1} / {pages}
          </span>
          <button
            type="button"
            aria-label="次のページ"
            onClick={() => setPage((cur + 1) % pages)}
            className="spring-press h-8 w-10 rounded border border-[var(--color-line)] text-[16px] font-bold text-ink/80 hover:text-[var(--color-accent)]"
          >
            ›
          </button>
        </div>
      )}
    </>
  );
}
