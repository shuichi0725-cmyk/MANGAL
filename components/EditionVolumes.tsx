"use client";

import { useState } from "react";
import type { Edition, Volume } from "@/lib/schema";
import VolumeCoverflow from "./VolumeCoverflow";

/**
 * 1 つの版 (edition) を描画。 ★複数の刷 (versions = 初版/新装版/復刻 等) がある場合は
 * 古い順タブで切替表示する。 既定で選ぶ刷 = 「全巻が購入可能 (ISBN/ASIN 有り) の最古の刷」。
 * (複数が全巻揃う場合も versions は古い順なので findIndex が最古を返す)
 * 刷が無い版は従来どおり edition.volumes をそのまま表示。
 * 版の名前・巻数と開け閉めは VolumeRow の <details> が持つ(2026-12-24)。
 */
function buyable(v: Volume): boolean {
  return !!(v.isbn13 || v.asin || v.kindle_asin);
}
function fullStock(vols: Volume[]): boolean {
  return vols.length > 0 && vols.every(buyable);
}

// ★作品データは丸ごと受け取らない(2026-09-24): 旧 = manga を受け取り title しか使っていなかったが、
//   client 部品の props は全項目が RSC(HTML内インライン + .txt の2箇所)に書き出される
//   = 著者の読み/ジャンル/あらすじ等 1頁約1KB × 2 × 6.9万頁 ≈ 130MB。使う物だけを渡す。
export default function EditionVolumes({
  title,
  author,
  bl,
  edition,
}: {
  title: string;
  /** 先頭の著者名だけ(Amazon を名前で探す巻の検索語・2026-10-15) */
  author?: string | null;
  bl?: { id: string; max: number; miss?: number[] } | null;
  edition: Edition;
}) {
  const versions = edition.versions;
  const hasTabs = !!versions && versions.length > 1;
  // 既定 = 全巻購入可の最古刷 (versions は古い順)。 無ければ先頭。
  const defaultIdx = hasTabs
    ? Math.max(0, versions!.findIndex((v) => fullStock(v.volumes)))
    : 0;
  const [sel, setSel] = useState(defaultIdx);
  const vols = hasTabs ? versions![sel].volumes : edition.volumes;

  return (
    <div>
      {hasTabs && (
        // ★採用デザイン: 3列・間隔0.125rem(gap-0.5)・高さ2.1rem。
        //   極太名を中央 + 年を右下隅。 選択中はアニメ化オレンジ塗り。 4つ目以降は左下に折返し。
        <div className="mb-3 grid grid-cols-3 gap-0.5" role="tablist" aria-label="刷の切替">
          {versions!.map((v, i) => {
            const active = i === sel;
            const full = fullStock(v.volumes);
            return (
              <button
                key={v.label}
                role="tab"
                aria-selected={active}
                onClick={() => setSel(i)}
                className={`relative flex items-center justify-center overflow-hidden rounded-[var(--radius-tag)] border px-2 transition active:scale-[0.98] ${
                  active ? "shadow-soft" : "border-[var(--color-line)] bg-[var(--color-surface-2)] text-ink/70"
                }`}
                style={
                  active
                    ? {
                        minHeight: "2.1rem",
                        paddingTop: "0.15rem",
                        paddingBottom: "0.15rem",
                        background: "var(--color-accent-warm)",
                        borderColor: "var(--color-accent-warm)",
                        color: "var(--color-on-accent)",
                      }
                    : { minHeight: "2.1rem", paddingTop: "0.15rem", paddingBottom: "0.15rem" }
                }
                title={full ? "全巻そろい" : "一部欠け"}
              >
                <span className="text-[18px] font-black leading-none">{v.label}</span>
                <span
                  className={`absolute bottom-0.5 right-1.5 text-[7px] tabular-nums ${active ? "text-white/70" : "opacity-40"}`}
                >
                  {v.year_started ?? ""}
                </span>
                {!full && (
                  <span
                    className="absolute left-1 top-0.5 text-[7px]"
                    style={{ color: active ? "rgba(255,255,255,0.85)" : "var(--color-accent)" }}
                  >
                    一部
                  </span>
                )}
              </button>
            );
          })}
        </div>
      )}
      {/* ★巻リスト = フリースクロール小サムネ + ループ + 選択巻の詳細パネル(案D・試作) */}
      <VolumeCoverflow
        title={title}
        author={author}
        volumes={vols}
        publisher={edition.publisher}
        imprint={edition.imprint}
        bl={bl}
      />
    </div>
  );
}
