"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { characterFor } from "@/lib/aiCharacters";
import { visibleSectionCount } from "@/lib/aiLeagueSchedule";
import { leadOf } from "@/lib/corner";
import type { AiReview } from "@/lib/loadData";
import { B2, Cv } from "./parts";
import "./corner.css";

/** 1節 = 課題図書。 reviews は、その頁で開く節にだけ付ける(全部の節の全文を1頁に持たない) */
export type LeagueSection = { n: number; s: string; t: string; a: string; c?: string; prompt?: string; reviews?: AiReview[] };

/** AIキャラのアバター(飾り)。 スプライト(img)があれば絵、 無ければ emoji フォールバック。
 *  ★ブランド名は名乗らせない=飾りのみ。 実名は別途テキストで表示([[ai_review_league_operation]])。 */
function Avatar({ vendor }: { vendor: string }) {
  const c = characterFor(vendor);
  return (
    <i className="c-av" aria-hidden="true" style={{ background: c.tint, borderColor: c.color }}>
      {c.img ? (
        // eslint-disable-next-line @next/next/no-img-element
        // not-a-cover: AI書評家のドット絵アバター(書影ではないので白地バックドロップ不要)
        <img src={c.img} alt="" width={28} height={28} style={{ imageRendering: "pixelated" }} />
      ) : (
        c.face
      )}
    </i>
  );
}

/** 1節ぶん = 課題図書 → 5つの書き出し → 選んだ1つの全文(ほかの全文も初めから HTML に在る) */
function Section({ x }: { x: LeagueSection }) {
  const [on, set] = useState(0);
  const top = useRef<HTMLDivElement>(null);
  const reviews = x.reviews ?? [];
  const go = (i: number) => {
    set(i);
    requestAnimationFrame(() => top.current?.scrollIntoView({ block: "start", behavior: "smooth" }));
  };
  const next = (on + 1) % reviews.length;
  return (
    <>
      <header className="ph">
        <p className="yo">AI書評家リーグ ・ 第{x.n}節</p>
        <h1 className="m">今回の課題図書『{x.t}』を、AI書評家{reviews.length}人が読んだら。</h1>
      </header>
      <section className="se t">
        <div className="c-lh">
          <Link href={`/manga/${x.s}`} aria-label={x.t}><Cv c={x.c} t={x.t} s={x.s} /></Link>
          <div>
            <small>課題図書</small>
            <h2>{x.t}</h2>
            <small>{x.a}</small>
            <B2 w={{ s: x.s, t: x.t }} author={x.a} o="dkp" />
          </div>
        </div>
      </section>
      <section className="se t c-rd1">
        <h2>書き出しを読み比べる<small>押すと、その全文が出ます</small></h2>
        <div className="c-op" role="group" aria-label="書評家">
          {reviews.map((r, i) => (
            <button key={i} type="button" aria-pressed={i === on} onClick={() => go(i)}>
              <b><Avatar vendor={r.vendor} />{r.model}</b>
              <span>{leadOf(r.text)}</span>
            </button>
          ))}
        </div>
        <div className="c-rv" ref={top}>
          {reviews.map((r, i) => (
            <article key={i} hidden={i !== on}>
              <h3><Avatar vendor={r.vendor} />{r.model}<small>（{r.vendor}）</small></h3>
              {r.text.split("\n").map((p, j) => p.trim() && <p key={j}>{p}</p>)}
            </article>
          ))}
          <button type="button" className="more" onClick={() => go(next)}>つぎは {reviews[next]?.model} の書評</button>
        </div>
        <p className="tx"><Link href={`/manga/${x.s}`}>課題図書のページへ {x.t}（{x.a}・完結） →</Link></p>
      </section>
      <section className="se">
        <p>同じ本、同じ依頼文。それでも書評はこんなに違う——複数のAIに全く同じお題を渡し、出てきた紹介文をそのまま並べました（ネタバレなし・完結作限定）。</p>
        <details className="c-ask"><summary>全員に渡した依頼文（共通）</summary><p>{x.prompt}</p></details>
        <p className="note">
          各書評は各AIサービスの出力をそのまま掲載（生成AI明記・無加工）。<br />
          キャラクターはイメージです。各AI企業・公式とは一切関係ありません。
        </p>
      </section>
    </>
  );
}

/** AI書評家リーグ(2026-12-25 見直し案 17A)。 at = 決まった節の頁(過去ログ)/ 無し = いま公開中の最新節。
 *  週次順出し(2026-07-03): 第1節から毎週日曜に1節ずつ公開。 ★公開週の計算は lib/aiLeagueSchedule に一本化(再実装は禁止)。
 *  ★initialNow = サーバーの組み立て時刻。 初めの描画に使う(2026-09-15 = 時刻待ちで静的HTMLが空だった穴の是正)。
 *    マウント後に実時刻で描き直すので、再ビルド不要で毎週1節ずつ増える */
export default function League({ sections, initialNow, at }: { sections: LeagueSection[]; initialNow: number; at?: number }) {
  const [now, setNow] = useState(initialNow);
  useEffect(() => setNow(Date.now()), []);
  const open = visibleSectionCount(now);
  const list = sections.filter((x) => x.n <= open).sort((a, b) => b.n - a.n);
  const cur = at ? sections.find((x) => x.n === at) : list.find((x) => x.reviews);
  if (!cur) return <p className="note">準備中です。</p>;
  const rest = list.filter((x) => x !== cur);
  return (
    <>
      <Section key={cur.n} x={cur} />
      {rest.length > 0 && (
        <section className="se">
          <h2>{at ? "ほかの節" : "これまでの節"}<small>過去ログ・{rest.length}作</small></h2>
          <div className="rl c-wr">
            {rest.map((x) => (
              <Link key={x.n} href={`/column-ai-league/${x.n}`} className="rc">
                <Cv c={x.c} t={x.t} s={x.s} />
                <b>{x.t}</b>
                <small>第{x.n}節・{x.a}</small>
              </Link>
            ))}
          </div>
        </section>
      )}
    </>
  );
}
