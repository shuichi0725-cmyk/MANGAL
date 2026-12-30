// ★view = その本から次へ進んだ時に広げていた束と回(元の本へ戻ったら、同じ所を開き直す・送るリンクには入れない)
// ★旅路 = 通った本の列。 送るリンク(?trail=)と、詳細へ飛ぶ直前の控え。
import { resumeVerdict, type Regenre, type StepKind, type Tags } from "./compass";

/** kind = どの束から進んだか / seed = その本のまわりのくじの種(戻った時に同じ顔ぶれを出す) */
export type Step = { slug: string; kind: StepKind; seed: string; view?: Saved };

export const newSeed = (): string => Math.random().toString(36).slice(2, 10);
export const stepTo = (slug: string, kind: StepKind = "find"): Step => ({ slug, kind, seed: newSeed() });

// ───────────────────────── 送るリンク ─────────────────────────

/** いまの本に、広げていた束と回を覚えさせてから、次の本へ進む */
export const goOn = (path: readonly Step[], view: Saved | undefined, to: Step): Step[] => [...path.slice(0, -1), ...path.slice(-1).map((p) => ({ ...p, view })), to];

/** 長すぎる旅は最後の40冊だけ(URLの長さの上限) */
const TRAIL_MAX = 40;
const KINDS = new Set<string>(["author", "mag", "year", "elem", "genre", "sim", "simel"]);

/** 旅路のリンク。 from = いまの真ん中の本(trail を読めない時の入口) */
export function trailUrl(path: readonly Step[]): string {
  const part = ({ slug, kind }: Step, i: number) => encodeURIComponent(slug) + (i && KINDS.has(kind) ? `:${kind}` : "");
  return `https://mangal-db.com/compass?from=${encodeURIComponent(path[path.length - 1].slug)}&trail=${path.slice(-TRAIL_MAX).map(part).join(",")}`;
}

export function parseTrail(raw: string | null): Step[] {
  return (raw ?? "")
    .split(",")
    .slice(-TRAIL_MAX)
    .map((p, i) => {
      const [slug, kind] = p.split(":");
      return stepTo(slug.trim(), i && KINDS.has(kind) ? (kind as StepKind) : "back");
    })
    .filter((s) => s.slug);
}

// ───────────────────────── 控え ─────────────────────────

/** 羅針盤の、旅路のほかに戻したい物 */
export type Saved = { open: string | null; re: Regenre | null; tags: Tags; byYear: boolean; round: number; pick: string | null };
type Record_ = Saved & { id: string; path: Step[]; t: number };

const KEY = "mangal:compass:resume:v2";
/**
 * ★控えの持ち主の印(2026-11-17)。 控えを書く時に、いまの頁(履歴の1こま)の history.state にも同じ id を書く。
 *   開いた頁にこの印があり、控えの id と同じ時だけ「戻るで帰ってきた」と見て旅を戻す(判定 = resumeVerdict)。
 *   無条件に戻すと、作品頁の羅針盤マークで開いても前の旅が出る。 Next は自分の持ち物と一緒に、こちらが足した鍵も残す。
 */
const MARK = "__cpResume";

function readMark(): string | null {
  const v = (window.history.state as Record<string, unknown> | null)?.[MARK];
  return typeof v === "string" && v ? v : null;
}
function writeMark(id: string | null): void {
  const st: Record<string, unknown> = { ...((window.history.state as Record<string, unknown> | null) ?? {}) };
  if (id) st[MARK] = id;
  else delete st[MARK];
  window.history.replaceState(st, "");
}
function read(): Record_ | null {
  try {
    return JSON.parse(window.sessionStorage.getItem(KEY) || "null") as Record_ | null;
  } catch {
    return null;
  }
}

/** 詳細(作品頁)へ飛ぶ直前に書く */
export function saveTrip(path: Step[], s: Saved): void {
  try {
    const id = newSeed();
    window.sessionStorage.setItem(KEY, JSON.stringify({ ...s, id, path, t: Date.now() } satisfies Record_));
    writeMark(id);
  } catch {
    /* 書けなくても飛ぶ(戻った時は新しい旅) */
  }
}

/** 戻るで帰ってきた時だけ、飛ぶ前の旅を返す(1回だけ)。 別の頁で書いた控えには触らない */
export function takeTrip(): (Saved & { path: Step[] }) | null {
  try {
    if (!window.sessionStorage.getItem(KEY)) return null;
    const r = read();
    const v = resumeVerdict(r, readMark(), Date.now());
    if (v !== "keep") window.sessionStorage.removeItem(KEY);
    if (v !== "use") return null;
    writeMark(null);
    return r;
  } catch {
    return null;
  }
}

/** 戻るで「頁がそのまま生きて」帰ってきた時(bfcache)= 旅は画面に残っている。 使わずに済んだ控えを捨てる */
export function dropTripOnReturn(): () => void {
  const on = (e: PageTransitionEvent) => {
    try {
      const mark = e.persisted ? readMark() : null;
      if (!mark) return;
      if (read()?.id === mark) window.sessionStorage.removeItem(KEY);
      writeMark(null);
    } catch {
      /* 次に開いた時の判定で捨てられる */
    }
  };
  window.addEventListener("pageshow", on);
  return () => window.removeEventListener("pageshow", on);
}
