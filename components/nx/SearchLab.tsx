"use client";

import { useEffect, useMemo, useState } from "react";
import { perfDiag } from "@/lib/perfDiag";
import type { MangaListItem } from "@/lib/schema";
import { isFullIndexLoaded } from "@/lib/useMangaIndex";
import "./search.css";

/** 検索の頁の、テスト環境だけの道具(計測・点検の絞り込み・コピー)。 本番には出ない(URL の末尾 #debug で出せる・#nodebug で消す)。
 *  2026-12-25: 結果の上にあった帯を、頁のいちばん下の折りたたみへ移した(中身は同じ)。 */
type Test = { k: string; label: string; f: (m: MangaListItem) => boolean };
const TESTS: Test[] = [
  { k: "noCover", label: "画像なし", f: (m) => !m.cover },
  { k: "solo", label: "1冊≠1巻", f: (m) => !!m.solo_nonfirst },
  { k: "multi", label: "複数巻", f: (m) => (m.total_volumes ?? 0) >= 2 },
  { k: "noAuthor", label: "著者なし", f: (m) => !m.authors?.length || m.authors.every((a) => !a.name || a.name === "(unknown)") },
  { k: "mv2026", label: "複数巻2026", f: (m) => (m.total_volumes ?? 0) >= 2 && m.year_started === 2026 },
  { k: "volGap", label: "巻抜け", f: (m) => !!m.vol_gap },
  { k: "coverGap", label: "書影欠け", f: (m) => !!m.cover_gap },
  { k: "anthology", label: "アンソロジー", f: (m) => !!m._anthology },
];

export type Lab = { on: boolean; picked: string[]; toggle: (k: string) => void; pass: ((m: MangaListItem) => boolean) | null };
export function useLab(): Lab {
  const [on, setOn] = useState(false);
  const [picked, setPicked] = useState<string[]>([]);
  useEffect(() => {
    const h = window.location.hostname;
    if (window.location.hash === "#debug") localStorage.setItem("mangal-diag", "1");
    if (window.location.hash === "#nodebug") localStorage.removeItem("mangal-diag");
    setOn(h.includes("preview") || h === "localhost" || h === "127.0.0.1" || localStorage.getItem("mangal-diag") === "1");
  }, []);
  const pass = useMemo(() => {
    const fs = TESTS.filter((t) => picked.includes(t.k)).map((t) => t.f);
    return fs.length ? (m: MangaListItem) => fs.every((f) => f(m)) : null;
  }, [picked]);
  return { on, picked, toggle: (k) => setPicked((p) => (p.includes(k) ? p.filter((x) => x !== k) : [...p, k])), pass };
}

export default function SearchLab({ lab, manga, list }: { lab: Lab; manga: MangaListItem[]; list: MangaListItem[] }) {
  const [open, setOpen] = useState(false);
  const [done, setDone] = useState("");
  const counts = useMemo(() => (open ? Object.fromEntries(TESTS.map((t) => [t.k, list.filter(t.f).length])) : {}), [open, list]);
  const copy = async (k: string, text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setDone(k);
      setTimeout(() => setDone(""), 2000);
    } catch {
      alert("コピー失敗(クリップボード権限)");
    }
  };
  const names = (m: MangaListItem, sep: string) => (m.authors || []).map((a) => a.name).join(sep);
  const p = perfDiag;
  return (
    <details className="lab" onToggle={(e) => setOpen(e.currentTarget.open)}>
      <summary>テスト環境だけの道具{lab.picked.length ? "(絞り込み中)" : ""}</summary>
      {open && (
        <>
          <p>
            索引({p.idxFormat === "col" ? "列形式" : p.idxFormat === "row" ? "行配列" : "–"}): 取得{p.fullFetchMs ?? "–"}ms / デコード{p.fullDecodeMs ?? "–"}ms ・ haystack同期{p.haySyncMs}ms({p.haySyncRows.toLocaleString()}行
            {p.romaSyncRows ? `+ローマ字${p.romaSyncRows.toLocaleString()}` : ""}) ・ 空き時間{p.hayIdleMs}ms({p.hayIdleRows.toLocaleString()}行{p.romaIdleRows ? `+ローマ字${p.romaIdleRows.toLocaleString()}` : ""}) ・ 端末保存{p.hayCache ?? "–"}
            {p.hayCacheMs != null ? `(${p.hayCacheMs}ms)` : ""} ・ 検索{p.searchMs ?? "–"}ms({p.searchHits ?? "–"}件) ・ 話の中身{p.storyMs ?? "–"}ms({p.storyHits ?? "–"}件) ・ 別名{p.altFetchMs ?? "–"}ms ・ 索引{isFullIndexLoaded() ? "完備" : "読込中"}({manga.length.toLocaleString()}件)
          </p>
          <div className="ch">
            {TESTS.map((t) => (
              <button key={t.k} type="button" aria-pressed={lab.picked.includes(t.k)} onClick={() => lab.toggle(t.k)}>{t.label}<small>{counts[t.k]}</small></button>
            ))}
            <button type="button" onClick={() => copy("a", `# ${list.length}件\nslug\ttitle\tauthors\tpublisher\tvols\tcover\n${list.map((m) => [m.slug, m.title, names(m, ",").slice(0, 50), m.publisher || "", m.total_volumes ?? "", m.cover ? "有" : "無"].join("\t")).join("\n")}`)}>{done === "a" ? "コピーした" : "コピー"}<small>{list.length}</small></button>
            <button type="button" onClick={() => copy("b", list.map((m) => `${m.title}　${names(m, "・")}`).join("\n"))}>{done === "b" ? "コピーした" : "コピー2"}<small>{list.length}</small></button>
          </div>
        </>
      )}
    </details>
  );
}
