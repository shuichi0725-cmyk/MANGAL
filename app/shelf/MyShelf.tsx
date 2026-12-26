"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { Amb } from "@/components/nx/parts";
import { fullCover } from "@/lib/coverSlim";
import {
  type FetchFinal,
  type ImportMode,
  type ShelfId,
  type ShelfItem,
  SHELVES,
  countByShelf,
  importShelf,
  itemKey,
  moveItem,
  ownedNote,
  putItem,
  removeItem,
  renameSlug,
  resolveMovedSlug,
  setOwned,
} from "@/lib/myShelf";
import type { MangaListItem } from "@/lib/schema";
import {
  type BackupMark,
  type ImportMark,
  BACKUP_MARK_KEY,
  IMPORT_MARK_KEY,
  codeSig,
  encodeShelfCode,
  mergeWithMark,
  parseMark,
  readShelfCode,
  shelfCodeUrl,
} from "@/lib/shelfCode";
import { type DivideEntry, type DivideMode, DIVIDE_KEY, DIVIDE_MODES, divide, isDivideMode } from "@/lib/shelfDivide";
import { type Soon, jstIso, loadSoon, releasedOf, soonOf } from "@/lib/shelfSoon";
import type { Starter as StarterBook } from "@/lib/shelfStarters";
import { useMangaIndex, ensureFullIndex, isFullIndexLoaded } from "@/lib/useMangaIndex";
import { useMyShelf } from "@/lib/useMyShelf";
import { useRailMasters } from "@/lib/useRailMasters";
import { type EditionFacts, loadEditionFacts } from "@/lib/volCovers";
import AddBox from "./AddBox";
import Backup, { useSend } from "./Backup";
import { type View, Board } from "./Boards";
import Book from "./Book";
import { type Card, type PutTo, useWide } from "./parts";
import Starter from "./Starter";

type GenreDef = { key: string; name: string };
const TABS = SHELVES.map((s) => s.id);
const nameOf = (id: ShelfId) => SHELVES.find((s) => s.id === id)!.label;

/** 旧 slug の作品頁を HEAD で取りに行き、301 を辿った先の URL を返す(同一オリジン=fetch が自動で辿る)。 */
const fetchFinal: FetchFinal = async (path) => {
  const r = await fetch(path, { method: "HEAD", cache: "no-store" });
  return { url: r.url, ok: r.ok };
};

/** 日付「11/17」(端末の暦) */
const md = (t: number) => {
  const d = new Date(t);
  return `${d.getMonth() + 1}/${d.getDate()}`;
};

/** 端末の小さな控え。 保存できない環境は黙って無し */
function readLocal(key: string): string | null {
  try {
    return window.localStorage.getItem(key);
  } catch {
    return null;
  }
}
function writeLocal(key: string, value: string | null): void {
  try {
    if (value === null) window.localStorage.removeItem(key);
    else window.localStorage.setItem(key, value);
  } catch {
    /* 覚えられなくても棚は動く */
  }
}

/** 棚ごとの見せ方と並べ方。 もってる = 続きの様子で段に分ける / おすすめ！ = 何の話だったか思い出せるよう、題と一文の一覧 */
type Look = Record<ShelfId, { v: View; d: DivideMode }>;
const LOOK: Look = { own: { v: "grid", d: "state" }, wish: { v: "grid", d: "none" }, curious: { v: "rows", d: "none" } };
const LOOK_KEY = "mangal:shelf:look:v1";
const TAB_KEY = "mangal:shelf:tab";
function readLook(): Look {
  try {
    const x = JSON.parse(readLocal(LOOK_KEY) ?? "null") as Look | null;
    if (x) return Object.fromEntries(TABS.map((id) => [id, { v: x[id]?.v === "rows" || x[id]?.v === "grid" ? x[id].v : LOOK[id].v, d: isDivideMode(x[id]?.d) ? x[id].d : LOOK[id].d }])) as Look;
  } catch {
    /* 壊れていたら既定 */
  }
  // 2026-12-27 より前の控え(棚で共通の1つ)。 当時の既定 = 仕切りなし・書影 なので、変えていた時だけ引き継ぐ
  const d = readLocal(DIVIDE_KEY);
  return { ...LOOK, own: { v: readLocal("mangal:shelf:view") === "rows" ? "rows" : "grid", d: isDivideMode(d) && d !== "none" ? d : "state" } };
}

const hot = (c: Card) => !!c.note?.next.length;

/**
 * マイ本棚(/shelf)。 中身は端末保存+棚のURLだけ(ログイン・サーバ保存なし)。
 * 2026-12-27 作り直し(実験環境): ①「出ています」= 本当に出た巻だけ ②題名を打って、その場で足す・さがす ③つぎの発売日
 *   ④棚の段の名前が、そのまま答え(続きが出ています → もうすぐ出ます → つぎを待っています → そろいました)
 *   ⑤空の棚 = 最初の1冊をその場で入れる ⑥見た目をサイトのほかの頁とそろえる(黒×黄緑・棚板)。
 */
export default function MyShelf({ genres, picks }: { genres: GenreDef[]; picks: StarterBook[] }) {
  const index = useMangaIndex({ withCatch: true });
  // ★この頁は索引が本文(表紙・題名・巻数・状態)= 手すき待ちにせず全件を即要求
  useEffect(() => ensureFullIndex(), []);
  const full = index !== null && isFullIndexLoaded();
  const bySlug = useMemo(() => new Map((index ?? []).map((m) => [m.slug, m])), [index]);
  const genreName = useMemo(() => new Map(genres.map((g) => [g.key, g.name])), [genres]);
  const wide = useWide();

  // これから出る巻。 待つのは3.5秒まで(届いたら後からでも直す)
  const [soon, setSoon] = useState<Map<string, Soon[]> | null>(null);
  const [soonDone, setSoonDone] = useState(false);
  useEffect(() => {
    const t = window.setTimeout(() => setSoonDone(true), 3500);
    loadSoon().then((x) => {
      setSoon(x);
      setSoonDone(true);
    });
    return () => window.clearTimeout(t);
  }, []);
  const facts = full && soonDone;
  const today = jstIso();

  const { items, ready, persisted, update } = useMyShelf();
  // 共有された棚(URL の #s= で開いた・貼って読んだ)。 kind = バックアップ / 旧URL / おすすめ(「おすすめ！」に入れるだけ)
  const [shared, setShared] = useState<{ items: ShelfItem[]; kind: "backup" | "v1" | "recommend" } | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [confirmOverwrite, setConfirmOverwrite] = useState(false);
  // 転送を確かめ終えても見つからなかった slug(= 見つからなくなった作品)
  const [lost, setLost] = useState<Set<string>>(new Set());
  const tried = useRef(new Set<string>());
  const [tab, setTab] = useState<ShelfId>("own");
  const [look, setLook] = useState<Look>(LOOK);
  // 開いている本。 ★開いた時の段と順(kind・at)のまま動かさない = 「買った」を押すと別の段へ飛んで、見失うため
  const [open, setOpen] = useState<{ key: string; kind: string | null; at: number } | null>(null);
  const jump = useRef(false);
  // 棚を変えた後に出す知らせ(取り消しつき)。 undo = 変える前の棚まるごと
  const [toast, setToast] = useState<{ text: string; undo: ShelfItem[] } | null>(null);
  useEffect(() => {
    if (!toast) return;
    const t = window.setTimeout(() => setToast(null), 6000);
    return () => window.clearTimeout(t);
  }, [toast]);

  const [importMark, setImportMark] = useState<ImportMark | null>(null);
  const [backupMark, setBackupMark] = useState<BackupMark | null>(null);
  const [panel, setPanel] = useState<"backup" | "select" | null>(null);
  const [picked, setPicked] = useState<Set<string>>(new Set());
  const [backupCode, setBackupCode] = useState<string | null>(null);
  const [recCode, setRecCode] = useState<string | null>(null);
  const [readError, setReadError] = useState<string | null>(null);
  const { copied, canShare, copy, share } = useSend();
  // 空の棚から始めた人 = 「棚を見る」を押すまで、候補を並べた画面のまま(1冊入れるたびに画面が替わらない)
  const [starting, setStarting] = useState(false);
  const first = useRef(true);
  useEffect(() => {
    if (!ready || !first.current) return;
    first.current = false;
    if (!items.length) setStarting(true);
  }, [ready, items]);
  // 出版社の名前は、並べ方を「出版社」にした時だけ取りに行く(1回だけ)
  const mode = look[tab].d;
  const publishers = useRailMasters(mode === "publisher").publishers;
  const publisherName = useMemo(() => new Map(publishers.map((p) => [p.key, p.name])), [publishers]);

  // 選んだタブ・並べ方・印は端末に覚える(水和後に読む)
  useEffect(() => {
    const v = readLocal(TAB_KEY);
    if (v === "own" || v === "wish" || v === "curious") setTab(v);
    setLook(readLook());
    setImportMark(parseMark<ImportMark>(readLocal(IMPORT_MARK_KEY), ["at", "n", "ack"]));
    setBackupMark(parseMark<BackupMark>(readLocal(BACKUP_MARK_KEY), ["at", "sig"]));
  }, []);
  const chooseTab = (id: ShelfId) => {
    setTab(id);
    setOpen(null);
    writeLocal(TAB_KEY, id);
  };
  const chooseLook = (x: Partial<{ v: View; d: DivideMode }>) => {
    const next = { ...look, [tab]: { ...look[tab], ...x } };
    setLook(next);
    setOpen(null);
    writeLocal(LOOK_KEY, JSON.stringify(next));
  };
  const saveImportMark = (m: ImportMark | null) => {
    setImportMark(m);
    writeLocal(IMPORT_MARK_KEY, m ? JSON.stringify(m) : null);
  };

  // 棚のURL(#s=…)で開かれたら、まず「見るだけ」で出す(取り込むかは本人が選ぶ)。 旧 v1. も読む
  //   本棚を開いたまま別の棚のURLを開いた時(# の後ろだけが変わる = 頁は読み直されない)も読む
  useEffect(() => {
    const read = async () => {
      if (!window.location.hash) return;
      const r = await readShelfCode(window.location.hash);
      if (r.ok) {
        setShared({ items: r.items, kind: r.kind });
        setPanel(null);
        setOpen(null);
        setMessage(null);
        setTab(r.kind === "recommend" ? "curious" : "own"); // おすすめは全部「おすすめ！」に並ぶ(選んだタブの記憶は変えない)
      } else if (r.reason === "broken") setMessage("開いたURLの棚の文字が欠けていて、読めませんでした。送ってもらったURLを、全部コピーし直してください。");
    };
    read();
    window.addEventListener("hashchange", read);
    return () => window.removeEventListener("hashchange", read);
  }, []);

  // ★slug の解決: 全件が揃ってから(先頭100件だけで「無い」と判断しない)。索引に無い slug だけ、
  //   作品頁の 301 転送先を1件ずつ確かめて保存値を書き換える。それでも無ければ「見つからなくなりました」。
  //   ★棚が変わっても確かめかけた分は打ち切らない(打ち切ると「確認済み・結果なし」で宙に浮く)。二重確認は tried で防ぐ。
  useEffect(() => {
    if (!full || !ready) return;
    const todo = items.filter((x) => !bySlug.has(x.slug) && !tried.current.has(x.slug));
    for (const x of todo) tried.current.add(x.slug);
    (async () => {
      for (const x of todo) {
        const to = await resolveMovedSlug(x.slug, fetchFinal);
        if (to) update((s) => renameSlug(s, x.slug, to));
        else setLost((prev) => new Set(prev).add(x.slug));
      }
    })();
  }, [full, ready, items, bySlug, update]);

  // 棚のURLや作品頁で入れた作品は、題名・表紙の控えを持たない = 索引から埋めておく(次に開いた時、索引を待つ間も表紙が出る)
  useEffect(() => {
    if (!ready || !index) return;
    // ★索引側にも表紙が無い作品は埋めようが無い = 「埋められる時だけ」書く(書き続けの輪を作らない)
    const fillable = (x: ShelfItem) => {
      const m = bySlug.get(x.slug);
      return !!m && ((!x.title && !!m.title) || (!x.cover && !!m.cover));
    };
    if (!items.some(fillable)) return;
    update((s) =>
      s.map((x) => {
        if (!fillable(x)) return x;
        const m = bySlug.get(x.slug)!;
        return { ...x, title: x.title || m.title, cover: x.cover ?? m.cover };
      }),
    );
  }, [ready, index, items, bySlug, update]);

  const viewing = shared !== null;
  const shown = viewing ? shared.items : items;

  // ★版ごとにしまった1冊は、その版の今の巻数・1巻の表紙・これから出る巻を、巻の書影データから引く(2026-10-31 本棚 A+1)。
  //   引けるまでは登録時点の巻数・索引の表紙で出す(引けない = 版の名前が変わった等もそのまま)。
  const [edFacts, setEdFacts] = useState<Map<string, EditionFacts>>(new Map());
  const edAsked = useRef(new Set<string>());
  useEffect(() => {
    const todo = shown.filter((x) => x.edition && !edAsked.current.has(itemKey(x)));
    if (!todo.length) return;
    for (const x of todo) edAsked.current.add(itemKey(x)); // 1冊につき1回(書影データは1本ずつ端末のメモリに残る)
    Promise.all(todo.map(async (x) => [itemKey(x), await loadEditionFacts(x.slug, x.edition!)] as const)).then((got) => {
      if (!got.some(([, f]) => f)) return;
      setEdFacts((prev) => {
        const next = new Map(prev);
        for (const [k, f] of got) if (f) next.set(k, f);
        return next;
      });
    });
  }, [shown]);

  // ★増えた本 = 最後の取り込みの時刻と addedAt が同じ本(本ごとの欄は増やさない)。 共有された棚を見ている間は付けない
  const newAt = !viewing && importMark && !importMark.ack ? importMark.at : null;

  const cards = useMemo<Card[]>(
    () =>
      shown.map((item) => {
        const m = bySlug.get(item.slug);
        const live = item.edition ? edFacts.get(itemKey(item)) : undefined;
        const up = item.edition ? (live?.soon ?? []) : m ? soonOf(m, soon, today) : [];
        const all = live?.total ?? item.editionTotal ?? m?.max_edition_volumes ?? null;
        const note = facts && item.shelf === "own" ? ownedNote(item, m ? { max_edition_volumes: m.max_edition_volumes, status: m.status } : null, live?.total, up) : null;
        return {
          key: itemKey(item),
          item,
          m,
          title: m?.title ?? (item.title || item.slug),
          cover: live?.cover ?? m?.cover ?? item.cover,
          author: m?.authors[0]?.name,
          lost: full && !m && (viewing || lost.has(item.slug)),
          note,
          total: note ? note.total : facts && all ? releasedOf(all, up) : null,
          soon: up,
          isNew: newAt !== null && item.addedAt === newAt,
        };
      }),
    [shown, bySlug, edFacts, soon, today, facts, full, viewing, lost, newAt],
  );

  /** 選んだ棚を段に分ける。 並び = 続きが出ている物は新しく出た順 / もうすぐ = 発売日の早い順 / 入れた順 / ほかは50音 */
  const sections = useMemo(() => {
    const kindOf = (c: Card) => (open?.key === c.key ? open.kind : (c.note?.kind ?? null));
    const at = (c: Card) => (open?.key === c.key ? open.at : c.item.updatedAt);
    const recent = (c: Card) => c.m?.latest_date ?? "";
    const cmp: Record<string, (a: Card, b: Card) => number> = {
      state: (a, b) =>
        (hot(a) && hot(b) && (recent(a) < recent(b) ? 1 : recent(a) > recent(b) ? -1 : 0)) ||
        (a.note?.soon && b.note?.soon && !hot(a) && !hot(b) && (a.note.soon[1] < b.note.soon[1] ? -1 : a.note.soon[1] > b.note.soon[1] ? 1 : 0)) ||
        at(b) - at(a),
      none: (a, b) => b.item.addedAt - a.item.addedAt,
    };
    const kana = (a: Card, b: Card) => (a.m?.title_kana ?? a.title).localeCompare(b.m?.title_kana ?? b.title, "ja");
    const d = facts ? mode : "none";
    const list = cards.filter((c) => c.item.shelf === tab).sort(cmp[d] ?? kana);
    // 同じ作品の別の版は隣どうしに
    const g = new Map<string, Card[]>();
    for (const c of list) g.set(c.item.slug, [...(g.get(c.item.slug) ?? []), c]);
    const near = [...g.values()].flat();
    const fresh = near.filter((c) => c.isNew);
    const entries: DivideEntry<Card>[] = near
      .filter((c) => !c.isNew)
      .map((c) => ({
        value: c,
        noteKind: kindOf(c),
        facts: c.m
          ? { status: c.m.status, genres: c.m.genres, author: c.m.authors[0] ? { name: c.m.authors[0].name, kana: c.m.authors[0].kana } : null, publisher: c.m.publisher, titleKana: c.m.title_kana }
          : null,
      }));
    const out = divide(entries, d, { genre: (k) => genreName.get(k), publisher: (k) => publisherName.get(k) })
      .filter((s) => s.entries.length)
      .map((s) => ({ id: s.id, label: s.label || (facts ? "入れた順" : ""), cards: s.entries.map((e) => e.value) }));
    if (fresh.length) out.unshift({ id: "new", label: "取り込みで増えた本", cards: fresh });
    return out;
  }, [cards, tab, mode, facts, open, genreName, publisherName]);

  const selecting = panel === "select" && !viewing;
  const count = countByShelf(shown);
  const front = sections[0]?.cards[0];
  const empty = ready && !viewing && (starting || !items.length);
  // PC = 右の札に、いつも1冊を出しておく(押していない時は先頭の本)
  const side = wide === 2 && facts && !selecting ? (cards.find((c) => c.key === open?.key) ?? front) : undefined;
  const openCard = (c: Card | undefined, scroll = false) => {
    jump.current = scroll;
    setOpen((o) => (!c || (o?.key === c.key && !scroll) ? null : { key: c.key, kind: c.note?.kind ?? null, at: c.item.updatedAt }));
  };
  // 題名でさがして開いた本 = その本まで画面を動かす
  useEffect(() => {
    if (!open || !jump.current) return;
    jump.current = false;
    document.querySelector(".sh-v.on")?.scrollIntoView({ block: "center" });
  }, [open]);

  // ── 棚を変える ──
  const change = (text: string, fn: (s: ShelfItem[]) => ShelfItem[]) => {
    setToast({ text, undo: items });
    update(fn);
  };
  const put: PutTo = (b, shelf, owned, ed) => {
    change(shelf === "own" ? `${b.title}を${owned}巻まで入れました` : `${b.title}を「${nameOf(shelf)}」に入れました`, (s) =>
      putItem(s, { slug: b.slug, title: b.title, cover: fullCover(b.cover), shelf, owned: shelf === "own" ? owned : undefined, edition: ed }),
    );
    if (!empty) chooseTab(shelf);
  };
  // 二度押しよけ: 買ったを押すと次の巻に進む = 直後の1押しは受けない
  const lastBought = useRef(0);
  const bought = (c: Card) => {
    const now = Date.now();
    if (now - lastBought.current < 600) return;
    lastBought.current = now;
    if (c.item.shelf !== "own") {
      change(`${c.title}を「もってる」へ移しました(1巻まで)`, (s) => setOwned(moveItem(s, c.key, "own"), c.key, 1));
      setOpen(null);
    } else if (c.note?.next.length) owns(c, c.note.next[0]);
  };
  const owns = (c: Card, n: number) => {
    if (c.item.owned !== n) change(`${c.title}を${n}巻までにしました`, (s) => setOwned(s, c.key, n));
  };
  const book = (c: Card, x?: string) => (
    <Book
      key={c.key}
      c={c}
      x={x}
      readOnly={viewing}
      onClose={x ? () => setOpen(null) : undefined}
      onOwned={(n) => owns(c, n)}
      onBought={() => bought(c)}
      onMove={(s) => {
        change(`${c.title}を「${nameOf(s)}」へ移しました`, (x2) => moveItem(x2, c.key, s));
        setOpen(null);
      }}
      onRemove={() => {
        change(`${c.title}を棚から取り出しました`, (s) => removeItem(s, c.key));
        setOpen(null);
      }}
    />
  );

  // ── 共有された棚 ──
  const leaveShared = (msg?: string) => {
    setShared(null);
    setOpen(null);
    setConfirmOverwrite(false);
    try {
      window.history.replaceState(window.history.state, "", window.location.pathname);
    } catch {
      /* URL を戻せなくても棚は動く */
    }
    setMessage(msg ?? null);
    window.scrollTo({ top: 0 });
  };
  /** 取り込む。 合流 = 手元に無かった本だけ「増えた本」の印(見本②-5a)。 上書き = 印は付けない(全部が新しくなるので) */
  const takeIn = (incoming: ShelfItem[], how: ImportMode): number => {
    const now = Date.now();
    let added = 0;
    setToast(null); // 取り消しは「直前の棚まるごと」= 取り込んだ後に押すと、取り込んだ分まで消えるため
    update((s) => {
      if (how === "overwrite") return importShelf(s, incoming, "overwrite");
      const r = mergeWithMark(s, incoming, (a, b) => importShelf(a, b, "merge"), itemKey, now);
      added = r.added;
      return r.items;
    });
    if (how === "merge" && added > 0) saveImportMark({ at: now, n: added, ack: false });
    return added;
  };
  const doImport = (how: ImportMode) => {
    if (!shared) return;
    if (how === "overwrite" && items.length > 0 && !confirmOverwrite) return setConfirmOverwrite(true);
    const n = shared.items.length;
    // ★おすすめは「手元に無い本だけ」入れる(手元の本の棚・巻数を「おすすめ！」で上書きしない)
    const have = new Set(items.map(itemKey));
    const added = takeIn(shared.kind === "recommend" ? shared.items.filter((x) => !have.has(itemKey(x))) : shared.items, how);
    setStarting(false);
    leaveShared(
      how === "overwrite"
        ? `棚を、読んだ${n}作に置き換えました`
        : shared.kind === "recommend"
          ? added ? `「おすすめ！」に${added}作を入れました` : "全部、もう棚に在りました"
          : `自分の棚に足しました(新しく増えたのは${added}作)`,
    );
  };
  const readInput = async (text: string) => {
    const r = await readShelfCode(text);
    if (!r.ok)
      return setReadError(
        r.reason === "broken"
          ? "文字が欠けているか、途中で変わっています。保存した時の文字を、全部コピーし直してください。"
          : "読めませんでした。バックアップの文字・棚のURL・おすすめのURL のどれかを貼ってください。",
      );
    setReadError(null);
    setPanel(null);
    setOpen(null);
    setMessage(null);
    setShared({ items: r.items, kind: r.kind });
    setTab(r.kind === "recommend" ? "curious" : "own");
    window.scrollTo({ top: 0 });
  };

  // ── バックアップ: 棚が変わるたびに今の文字列を作っておく(押した時に待たせない) ──
  useEffect(() => {
    if (!ready || viewing) return;
    if (!items.length) return setBackupCode(null);
    let alive = true;
    encodeShelfCode(items, "backup").then((c) => alive && setBackupCode(c));
    return () => {
      alive = false;
    };
  }, [ready, viewing, items]);
  const backupStale = !!backupCode && (!backupMark || backupMark.sig !== codeSig(backupCode));
  const markBackedUp = () => {
    if (!backupCode) return;
    const m = { at: Date.now(), sig: codeSig(backupCode) };
    setBackupMark(m);
    writeLocal(BACKUP_MARK_KEY, JSON.stringify(m));
  };
  const openPanel = (p: "backup" | "select") => {
    setPanel((cur) => (cur === p ? null : p));
    setOpen(null);
    setReadError(null);
    setToast(null);
    if (p === "select") setPicked(new Set());
    window.scrollTo({ top: 0 });
  };
  const backupOpen = ready && !viewing && (panel === "backup" || (!persisted && !!items.length));

  // ── 人にすすめる ──
  const pickedItems = useMemo(() => items.filter((x) => picked.has(itemKey(x))), [items, picked]);
  useEffect(() => {
    if (panel !== "select" || !pickedItems.length) return setRecCode(null);
    let alive = true;
    encodeShelfCode(pickedItems, "recommend").then((c) => alive && setRecCode(c));
    return () => {
      alive = false;
    };
  }, [panel, pickedItems]);
  const recUrl = recCode ? shelfCodeUrl(window.location.origin, recCode) : "";
  const send = selecting && (
    <div className="sh-sn" role="region" aria-label="人にすすめる">
      <p>
        <b>{picked.size ? `${picked.size}作を、人にすすめる` : "すすめる漫画を押してください"}</b>
        {picked.size > 0 && "相手が開くと、選んだ漫画が並びます。持っている巻数は送りません。"}
      </p>
      {picked.size > 0 && <pre className="sh-code">{recUrl || "作っています…"}</pre>}
      <div className="sh-bt">
        {picked.size > 0 && (
          <button type="button" className="b w" disabled={!recUrl} onClick={() => copy(recUrl, recUrl)}>
            {copied && copied === recUrl ? "コピーしました" : "URLをコピー"}
          </button>
        )}
        {picked.size > 0 && canShare && (
          <button type="button" className="b g" disabled={!recUrl} onClick={() => share(recUrl)}>
            共有…
          </button>
        )}
        <button type="button" className="b g" onClick={() => openPanel("select")}>
          やめる
        </button>
      </div>
    </div>
  );

  // 端末の中身を読むまで = 見出しだけ(高さは先に取ってある = 下の棚が動かない)
  if (!ready)
    return (
      <div className="nx sh">
        <div className="top">
          <Amb />
          <div className="sh-h">
            <div className="tl">
              <h1>本棚</h1>
              <p>開いています…</p>
            </div>
            <div className="sh-q" />
          </div>
          <div className="sh-t">
            <div className="tb" />
          </div>
        </div>
      </div>
    );

  const rows = look[tab].v === "rows";
  const vols = items.reduce((n, x) => n + (x.shelf === "own" ? (x.owned ?? 0) : 0), 0);
  const add = <AddBox index={full ? index : null} items={items} soon={soon} onPut={put} big={empty} onOpen={(x) => { chooseTab(x.shelf); setStarting(false); openCard(cards.find((c) => c.item === x), true); }} />;
  const colsOf = (big: boolean) => (big ? [4, 6, 6] : [5, 8, 8])[wide];

  return (
    <div className="nx sh">
      <div className="top">
        <Amb c={empty ? picks[4]?.[2] : front?.cover} />
        <div className={`sh-h${empty ? " st" : ""}`}>
          <div className="tl">
            <h1>{!viewing ? "本棚" : shared.kind === "recommend" ? "おすすめの漫画が届きました" : shared.kind === "backup" ? "バックアップの中身" : "共有された棚"}</h1>
            {viewing ? <p>{shared.items.length}作・まだ自分の棚には入っていません</p> : !empty && <p>{count.own}作・{vols.toLocaleString()}冊</p>}
          </div>
          {empty && (
            <div className="ld">
              <p className="bg">
                何巻まで持ってる?を、<span>覚えておく棚。</span>
              </p>
              <ul>
                <li>続きが出たら、いちばん上の段に並びます</li>
                <li>つぎの巻の発売日も、日付で分かります</li>
                <li>本屋で題名を打てば、何巻まで持っていたかが出ます</li>
              </ul>
              <p>登録はいりません。この端末の中だけに残ります。</p>
            </div>
          )}
          {!viewing && add}
          {!viewing && !empty && (
            <div className="ac2">
              <button type="button" aria-pressed={selecting} onClick={() => openPanel("select")}>
                人にすすめる
              </button>
              <button type="button" aria-pressed={backupOpen} onClick={() => openPanel("backup")}>
                バックアップ{backupStale && (backupMark || items.length >= 10) && <i role="img" aria-label="(まだ取っていない分があります)" />}
              </button>
            </div>
          )}
        </div>

        {viewing && (
          <div className="sh-vw">
            {shared.kind === "recommend" ? (
              <button type="button" className="b w" onClick={() => doImport("merge")}>
                自分の「おすすめ！」に入れる
              </button>
            ) : (
              <>
                <button type="button" className="b w" onClick={() => doImport("merge")}>
                  自分の棚に足す
                </button>
                <button type="button" className="b g" onClick={() => doImport("overwrite")}>
                  {confirmOverwrite ? `今の棚(${items.length}作)を消して置き換える` : "置き換える"}
                </button>
              </>
            )}
            <button type="button" className="b g" onClick={() => leaveShared()}>
              {shared.kind === "recommend" ? "自分の棚へ" : "閉じる"}
            </button>
          </div>
        )}
        {message && (
          <p className="sh-ms" role="status">
            {message}
          </p>
        )}
        {!persisted && <p className="sh-ms">この端末(ブラウザ)では保存できないため、頁を閉じると棚は消えます。下の「バックアップ」で持ち出せます。</p>}
        {backupOpen && (
          <Backup items={items} code={backupCode} mark={backupMark} stale={backupStale} onSaved={markBackedUp} onText={readInput} error={readError} onClose={persisted || !items.length ? () => setPanel(null) : undefined} />
        )}

        {!empty && (
          <div className="sh-t">
            {!(viewing && shared.kind === "recommend") && (
              <div className="tb" role="tablist" aria-label="棚">
                {TABS.map((id) => (
                  <button key={id} type="button" role="tab" aria-selected={tab === id} onClick={() => chooseTab(id)}>
                    {nameOf(id)}
                    <small>{count[id]}</small>
                  </button>
                ))}
              </div>
            )}
            {count[tab] > 1 && (
              <div className="ct">
                <label>
                  <span>並べ方</span>
                  <select value={mode} onChange={(e) => chooseLook({ d: e.target.value as DivideMode })}>
                    {DIVIDE_MODES.map((d) => (
                      <option key={d.id} value={d.id}>
                        {d.id === "state" && tab !== "own" ? "連載中・完結" : d.label}
                      </option>
                    ))}
                  </select>
                </label>
                <button type="button" aria-label={rows ? "表紙で並べる" : "題名の一覧にする"} title={rows ? "表紙で並べる" : "題名の一覧にする"} onClick={() => chooseLook({ v: rows ? "grid" : "rows" })}>
                  <svg viewBox="0 0 24 24" aria-hidden="true">
                    <path d={rows ? "M4 4h6v7H4zM14 4h6v7h-6zM4 14h6v7H4zM14 14h6v7h-6z" : "M4 5h4v4H4zM11 7h9M4 11h4v4H4zM11 13h9M4 17h4v4H4zM11 19h9"} />
                  </svg>
                </button>
              </div>
            )}
          </div>
        )}
      </div>

      {empty ? (
        <>
          <Starter picks={picks} items={items} latest={(s) => bySlug.get(s) as MangaListItem | undefined} soon={soon} today={today} cols={[4, 6, 8][wide]} onPut={put} />
          {!backupOpen && (
            <p className="sh-re">
              前の棚がある方は{" "}
              <button type="button" onClick={() => openPanel("backup")}>
                バックアップから戻す
              </button>
            </p>
          )}
          {items.length > 0 && (
            <div className="sh-go">
              <span>
                <b>{items.length}作</b>が棚に入りました
              </span>
              <button type="button" className="b w" onClick={() => { setStarting(false); setOpen(null); window.scrollTo({ top: 0 }); }}>
                棚を見る
              </button>
            </div>
          )}
        </>
      ) : (
        <div className="sh-w">
          <div>
            {!facts && <h2 className="sh-ld">棚を並べています…</h2>}
            {sections.map((s) => {
              const big = s.id !== "caught-up" && s.id !== "complete";
              const more = s.id === "behind" ? s.cards.reduce((n, c) => n + (c.note?.next.length ?? 0), 0) : 0;
              return (
                <section key={(facts ? "" : "w:") + s.id} className="sh-b">
                  {s.label && (
                    <h2>
                      {s.label}
                      <small>
                        {s.cards.length}作{more > 0 && `・${more}冊`}
                      </small>
                      {s.id === "new" && (
                        <button type="button" onClick={() => saveImportMark({ ...importMark!, ack: true })}>
                          確認した
                        </button>
                      )}
                    </h2>
                  )}
                  <Board
                    cards={s.cards}
                    view={selecting ? "grid" : look[tab].v}
                    cols={colsOf(big)}
                    small={!big}
                    open={side?.key ?? open?.key ?? null}
                    onOpen={(c) => openCard(c)}
                    pick={selecting ? { has: (k) => picked.has(k), toggle: (k) => setPicked((p) => { const n = new Set(p); if (!n.delete(k)) n.add(k); return n; }) } : null}
                    panel={wide === 2 ? null : book}
                  />
                </section>
              );
            })}
            {!sections.length && (
              <p className="sh-no">
                <b>「{nameOf(tab)}」は、まだ空です</b>
                {viewing ? "" : tab === "wish" ? "買いたい漫画を入れておく棚です。上の窓に題名を打つと、足せます。" : tab === "curious" ? "人にすすめられた漫画や、読むか迷っている漫画の棚です。上の窓に題名を打つと、足せます。" : "上の窓に題名を打つと、足せます。"}
              </p>
            )}
            {!viewing && (
              <div className="sh-k">
                <p>
                  <b>この棚は、この端末の中だけに在ります</b>
                  機種変更や、ブラウザの掃除で消えることがあります。{backupMark && `前のバックアップは ${md(backupMark.at)} です。`}
                </p>
                <button type="button" className="b g" onClick={() => openPanel("backup")}>
                  {backupStale && backupMark ? "バックアップを取り直す" : "バックアップ"}
                </button>
              </div>
            )}
            <p className="prn">[PR] 店舗リンクにはアフィリエイト広告を含みます。</p>
          </div>
          {wide === 2 && <div className="sh-sd">{send || (side && book(side))}</div>}
        </div>
      )}
      {wide < 2 && send && <div className="sh-sb">{send}</div>}

      {toast && (
        <div className={`sh-ts${selecting || (empty && items.length) ? " up" : ""}`} role="status">
          <span>{toast.text}</span>
          <button
            type="button"
            onClick={() => {
              const undo = toast.undo;
              update(() => undo);
              setToast(null);
            }}
          >
            取り消す
          </button>
        </div>
      )}
    </div>
  );
}
