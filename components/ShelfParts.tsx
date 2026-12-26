"use client";

import { useState } from "react";
import { SHELVES, type ShelfId, type ShelfItem, parseOwnedInput } from "@/lib/myShelf";
import { type Soon, nextSoon, releasedOf, soonDay } from "@/lib/shelfSoon";
// ★見た目の追加は専用CSSへ(Tailwind の新しいクラスを書くと、頁にならないファイルからも拾われて
//   本番の共通CSSが変わる=全頁のHTMLが変わる)
import "./shelf-parts.css";

/** 作品頁の「しまう」と本棚の頁で使い回す、入れる・直すの部品(2026-12-27)。 */

/** 版の選択肢(作品頁の巻一覧と同じ並び=先頭が既定)。 total = その版の巻数(発売前も数える・小数の番外編は数えない) / soon = これから出る巻 */
export type ShelveEdition = { label: string; total: number; soon?: Soon[] };

/** 巻数の − [数字] +。 数字は直接入れられる(112巻を＋で1つずつ送らない) */
export function VolStep({ n, max, onN }: { n: number; max: number; onN: (n: number) => void }) {
  const [draft, setDraft] = useState<string | null>(null); // 書きかけ(空にした時も棚は変えない)
  return (
    <span className="shf-st">
      <button type="button" aria-label="1巻減らす" disabled={n <= 0} onClick={() => onN(n - 1)}>
        −
      </button>
      {/* 16px以上 = iOS が入力時に拡大しない大きさ */}
      <input
        type="text"
        inputMode="numeric"
        enterKeyHint="done"
        aria-label="持っている最後の巻"
        value={draft ?? String(n)}
        onFocus={(e) => e.target.select()}
        onChange={(e) => {
          const v = parseOwnedInput(e.target.value, max);
          setDraft(v === null ? e.target.value : String(v));
          if (v !== null) onN(v);
        }}
        onBlur={() => setDraft(null)}
        onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()}
      />
      <button type="button" aria-label="1巻増やす" disabled={n >= max} onClick={() => onN(n + 1)}>
        +
      </button>
      <span>巻まで</span>
      {n < max && max < 9999 && (
        <button type="button" className="all" onClick={() => onN(max)}>
          {max}巻ぜんぶ
        </button>
      )}
    </span>
  );
}

/** 「何巻まで持っていますか?」→ 棚を押すと入る(1回押すだけ)。 既定 = 出ている巻ぜんぶ */
export function PutForm({ eds = [], total, soon, onPut }: { eds?: ShelveEdition[]; total: number; soon: Soon[]; onPut: (shelf: ShelfId, owned: number, ed: ShelveEdition | null) => void }) {
  const [ei, setEi] = useState(0);
  const [n, setN] = useState<number | null>(null);
  const ed = eds[ei];
  const up = ed ? (ed.soon ?? []) : soon;
  const out = releasedOf(ed?.total ?? total, up);
  const owned = Math.min(n ?? out, out);
  const next = nextSoon(out, up);
  return (
    <div className="shf">
      {eds.length > 0 && (
        <label className="shf-se">
          版
          <select
            value={ei}
            onChange={(e) => {
              setEi(Number(e.target.value));
              setN(null);
            }}
          >
            {eds.map((e, i) => (
              <option key={e.label} value={i}>
                {e.label}({releasedOf(e.total, e.soon ?? [])}巻)
              </option>
            ))}
          </select>
        </label>
      )}
      <p>{out > 1 ? "何巻まで持っていますか?" : "どの棚に入れますか?"}</p>
      {out > 1 && <VolStep n={owned} max={out} onN={setN} />}
      {next && (
        <p className="shf-n">
          {next[0]}巻は {soonDay(next[1])} 発売
        </p>
      )}
      <div className="shf-bs">
        {SHELVES.filter((s) => s.id !== "own" || out > 0).map((s) => (
          <button key={s.id} type="button" className={s.id === "own" ? "w" : undefined} disabled={s.id === "own" && !owned} onClick={() => onPut(s.id, owned, ed ?? null)}>
            {s.label}
          </button>
        ))}
      </div>
    </div>
  );
}

/** 入れた本の、巻数・棚を直す / 取り出す。 押すとすぐ変わる */
export function FixForm({ item, max, eds, onOwned, onMove, onRemove, onEdition }: { item: ShelfItem; /** 出ている巻の数(分からない時は null) */ max: number | null; /** 版を選んでいない1冊に、版を付ける時の選択肢 */ eds?: ShelveEdition[]; onOwned: (n: number) => void; onMove: (s: ShelfId) => void; onRemove: () => void; onEdition?: (ed: ShelveEdition) => void }) {
  const owned = item.owned ?? 0;
  return (
    <div className="shf shf-fx">
      {!!eds?.length && (
        <label className="shf-se">
          版
          <select value="" onChange={(e) => onEdition?.(eds[Number(e.target.value)])}>
            <option value="" disabled>
              選ぶ
            </option>
            {eds.map((e, i) => (
              <option key={e.label} value={i}>
                {e.label}({releasedOf(e.total, e.soon ?? [])}巻)
              </option>
            ))}
          </select>
        </label>
      )}
      {/* 出ている巻より多く持っている記録(版違い等)は、勝手に減らさない */}
      {item.shelf === "own" && <VolStep n={owned} max={Math.max(max ?? 9999, owned)} onN={onOwned} />}
      <div className="shf-sg" role="group" aria-label="棚">
        {SHELVES.map((s) => (
          <button key={s.id} type="button" aria-pressed={item.shelf === s.id} onClick={() => item.shelf !== s.id && onMove(s.id)}>
            {s.label}
          </button>
        ))}
      </div>
      <button type="button" className="shf-rm" onClick={onRemove}>
        棚から取り出す
      </button>
    </div>
  );
}
