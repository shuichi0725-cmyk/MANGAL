import { hasRakutenPaper } from "./amazon";
import { authorDescription, signature, type SeoWork } from "./authorSeo";
import { keyFromKana, slugifyRomaji as slugify } from "./authorKey";
import { liteOf, type Lite } from "./lite";
import { loadAllManga, loadMangaListIndex, loadMasters } from "./loadData";
import { kanaToRomaji } from "./romaji";
import type { Manga, MangaListItem } from "./schema";
import { gyoOf, kanaIndex, type KanaIndex } from "./kanaIndex";

/** 著者静的ページ用マップ(2026-08-10 preview試作)。
 *  loadAllManga から著者→作品を組み立てる(ビルド時のみ・moduleキャッシュ)。
 *  key = 著者romaji(kana由来ヘボン連結形)をslug化。衝突は五十音順で -2 連番。
 *  romaji無し著者(ヨミ未解決372人層)は試作では対象外(チップ未差替なのでリンク切れは生じない)。 */

/** o = 原作を担当した作品 */
export type AuthorWork = Lite & { o?: 1 };

export type AuthorPage = {
  key: string;
  name: string;
  kana: string | null;
  works: AuthorWork[];      // 作画(authors)
  originals: AuthorWork[];  // 原作(original_authors)
};

let _map: Map<string, AuthorPage> | null = null;

/** 同名別人を生年つきの名前で分けた著者の頁key(2026-11-25 ユーザ裁定)。
 *  読みが同じなので romaji 由来の key が衝突し、-2 の割当が作品の読込順で入れ替わり得る。
 *  分けた側を固定keyにして、元からいる人の URL(連番なし)を動かさない。 */
const AUTHOR_KEY_PIN: Record<string, string> = {
  "前川かずお（1937-1993）": "maekawakazuo-1937",
  "あき（1951-）": "aki-1951",
  "佐藤良治（1931-）": "satouryouji-1931",
  // 生年不明=読みで区別。 romaji ryou は 凌/りょう と衝突するので固定(既存の -2/-3 を動かさない)
  "涼（リョウ）": "ryou-samesakura",
};

/** 1巻の Kindle の番号と、Amazon に紙の頁が在る ISBN(= 検索でなく商品の頁へ直行できる物だけ)。 */
function shopOf(m: Manga): Pick<Lite, "k" | "i"> {
  const vs = m.editions[0]?.volumes ?? [];
  const v = vs.find((x) => x.number === 1) ?? vs[0];
  if (!v) return {};
  return {
    ...(v.kindle_asin ? { k: String(v.kindle_asin) } : {}),
    ...(v.isbn13 && (v.paper_listed || hasRakutenPaper(v.cover_url)) ? { i: String(v.isbn13) } : {}),
  };
}

type Person = { name: string; kana?: string | null; romaji?: string | null };
type Source = { w: Lite; authors: Person[]; originals: Person[] };

/** 作品と、その作者。 中身(年・巻数・雑誌・紹介文)は一覧索引の値 = 雑誌や検索の頁と同じ数え方。
 *  ★MANGAL_AUTHORS_FROM_INDEX=1 は実験環境だけ(作品データが抜粋なので、本番の全件の一覧索引から組み立てる)。
 *    索引にはローマ字が無いので、よみから作る。 */
function sources(): Source[] {
  const mags = new Map(loadMasters().magazines.map((x) => [x.key, x.name]));
  const magOf = (k?: string | null) => (k ? mags.get(k) : null);
  const list = loadMangaListIndex();
  if (process.env.MANGAL_AUTHORS_FROM_INDEX === "1") {
    const roma = (a: { name: string; kana?: string }): Person => ({ ...a, romaji: a.kana ? kanaToRomaji(a.kana) : null });
    return list.map((m) => ({ w: liteOf(m, { mag: magOf(m.magazine) }), authors: m.authors.map(roma), originals: m.original_authors.map(roma) }));
  }
  const at = new Map(list.map((m) => [m.slug, m]));
  return loadAllManga().manga.map((m) => {
    const vs = Math.max(0, ...m.editions.map((e) => e.volumes.length));
    // 索引に無い頁(作りたてなど)は、作品データから同じ形を作る
    const row = at.get(m.slug) ?? ({ ...m, cover: m.editions.flatMap((e) => e.volumes).find((v) => v.cover_url)?.cover_url ?? null, max_edition_volumes: vs } as unknown as MangaListItem);
    return { w: { ...liteOf(row, { mag: magOf(row.magazine) }), ...shopOf(m) }, authors: (m.authors ?? []) as Person[], originals: (m.original_authors ?? []) as Person[] };
  });
}

export function authorMap(): Map<string, AuthorPage> {
  if (_map) return _map;
  // 名前→集計(同名は現状1人扱い=データ構造の忠実な反映。NDL典拠分離は将来課題)
  type Acc = { name: string; kana: string | null; romaji: string | null; works: AuthorWork[]; originals: AuthorWork[] };
  const byName = new Map<string, Acc>();
  const push = (w: Lite, a: Person, role: "author" | "original") => {
    if (!a.name) return;
    let acc = byName.get(a.name);
    if (!acc) {
      acc = { name: a.name, kana: a.kana ?? null, romaji: a.romaji ?? null, works: [], originals: [] };
      byName.set(a.name, acc);
    }
    if (!acc.kana && a.kana) acc.kana = a.kana;
    if (!acc.romaji && a.romaji) acc.romaji = a.romaji;
    if (role === "author") acc.works.push(w);
    else acc.originals.push({ ...w, o: 1 });
  };
  for (const m of sources()) {
    for (const a of m.authors) push(m.w, a, "author");
    for (const a of m.originals) push(m.w, a, "original");
  }
  // key割当(romaji slug・衝突は五十音順-2)
  const list = [...byName.values()]
    .filter((a) => a.romaji && slugify(a.romaji))
    .sort((x, y) => (x.kana ?? x.name).localeCompare(y.kana ?? y.name, "ja"));
  const used = new Map<string, number>();
  _map = new Map();
  for (const a of list) {
    const pinned = AUTHOR_KEY_PIN[a.name];
    const base = slugify(a.romaji!);
    let key: string;
    if (pinned) {
      key = pinned;
    } else {
      const n = (used.get(base) ?? 0) + 1;
      used.set(base, n);
      key = n === 1 ? base : `${base}-${n}`;
    }
    const sortWorks = (ws: AuthorWork[]) =>
      ws.sort((p, q) => (p.y ?? 9999) - (q.y ?? 9999) || (q.v ?? 0) - (p.v ?? 0) || p.t.localeCompare(q.t, "ja"));
    _map.set(key, { key, name: a.name, kana: a.kana, works: sortWorks(a.works), originals: sortWorks(a.originals) });
  }
  return _map;
}

export function getAuthor(key: string): AuthorPage | null {
  return authorMap().get(key) ?? null;
}

export function allAuthorKeys(): string[] {
  // ★実験環境だけ: 作る頁の数に上限がある(Cloudflare Pages は1回2万ファイルまで)= 作品の多い人と、
  //   頁のある作品の作者に絞る。 残りは本番の頁へ送る(.github/workflows/deploy-preview.yml)。
  const cap = Number(process.env.MANGAL_AUTHOR_PAGES) || 0;
  if (!cap) return [...authorMap().keys()];
  const near = new Set(loadAllManga().manga.flatMap((m) => [...m.authors, ...m.original_authors].map((a) => a.name)));
  const n = (a: AuthorPage) => a.works.length + a.originals.length;
  const list = [...authorMap().values()].sort((a, b) => Number(near.has(b.name)) - Number(near.has(a.name)) || n(b) - n(a));
  return list.slice(0, cap).map((a) => a.key);
}

/** 作画と原作を合わせた全作品(年の順。 両方を担当した作品は1つ)。 */
export function allWorks(a: AuthorPage): AuthorWork[] {
  const own = new Set(a.works.map((w) => w.s));
  return [...a.works, ...a.originals.filter((w) => !own.has(w.s))].sort((p, q) => (p.y ?? 9999) - (q.y ?? 9999) || (q.v ?? 0) - (p.v ?? 0));
}

let _rows: Map<string, MangaListItem> | null = null;
/** 説明文に使う1作ぶん(人気と出版社は一覧索引から) */
function seoWorks(a: AuthorPage): SeoWork[] {
  _rows ??= new Map(loadMangaListIndex().map((m) => [m.slug, m]));
  const drew = new Set(a.works.map((w) => w.s));
  const pubs = loadMasters().publishers;
  return allWorks(a).map(({ o: _o, ...w }) => {
    const m = _rows!.get(w.s);
    return { ...w, ...(drew.has(w.s) ? {} : { o: 1 as const }), pop: m?.popularity ?? 0, pub: pubs.find((p) => p.key === m?.publisher)?.name };
  });
}
/** 検索結果に出る説明文(決まりは lib/authorSeo.ts) */
export const authorSeo = (a: AuthorPage): string => authorDescription(a.name, a.kana, seoWorks(a));
/** 代表の1作の題名(画集の頁の説明文に使う) */
export const signatureTitle = (a: AuthorPage): string | null => signature(seoWorks(a))[0]?.t ?? null;

/** 名義が多すぎる本(アンソロジー・寄稿集)は「いっしょに作った」と数えない(関連作品と同じ線引き)。 */
const MANY = 5;
type Credit = { m: MangaListItem; a: number; z: number; names: string[] };
let _credits: { bySlug: Map<string, Credit>; byMag: Map<string, Credit[]> } | null = null;
function credits() {
  if (_credits) return _credits;
  const now = new Date().getFullYear();
  const bySlug = new Map<string, Credit>();
  const byMag = new Map<string, Credit[]>();
  for (const m of loadMangaListIndex()) {
    const a = m.year_started || 0;
    const c: Credit = { m, a, z: m.status === "ongoing" ? now : Math.max(a, m.year_ended ?? 0), names: [...new Set([...m.authors, ...m.original_authors].map((x) => x.name).filter(Boolean))] };
    bySlug.set(m.slug, c);
    if (m.magazine && a) {
      const l = byMag.get(m.magazine);
      if (l) l.push(c);
      else byMag.set(m.magazine, [c]);
    }
  }
  return (_credits = { bySlug, byMag });
}

/** つながりのある作者。 co = いっしょに作った人(作品数の多い順)/ near = 同じ頃に同じ雑誌にいた作者(重なった年数の多い順)。 */
export type AuthorLink = { key: string; name: string; n: number; /** 代表の1作(いちばん長い) */ w?: Lite };
export function authorLinks(a: AuthorPage, limit = 10): { co: AuthorLink[]; near: AuthorLink[] } {
  const { bySlug, byMag } = credits();
  const mine = allWorks(a).map((w) => bySlug.get(w.s)).filter((c): c is Credit => !!c);
  const co = new Map<string, number>();
  for (const c of mine) if (c.names.length < MANY) for (const n of c.names) if (n !== a.name) co.set(n, (co.get(n) ?? 0) + 1);
  const near = new Map<string, { yr: number; rep: MangaListItem }>();
  const stay = mine.filter((c) => c.m.magazine && c.a);
  for (const mag of new Set(stay.map((c) => c.m.magazine!))) {
    const at = stay.filter((c) => c.m.magazine === mag);
    for (const c of byMag.get(mag) ?? []) {
      if (!c.m.cover || c.z - c.a > 60) continue;
      const yr = at.reduce((s, x) => s + Math.max(0, Math.min(c.z, x.z) - Math.max(c.a, x.a) + 1), 0);
      if (!yr) continue;
      for (const { name } of c.m.authors) {
        if (name === a.name || co.has(name)) continue;
        const q = near.get(name);
        if (!q) near.set(name, { yr, rep: c.m });
        else {
          q.yr += yr;
          if ((c.m.max_edition_volumes || 0) > (q.rep.max_edition_volumes || 0)) q.rep = c.m;
        }
      }
    }
  }
  const link = (name: string, n?: number, rep?: MangaListItem): AuthorLink | null => {
    const p = authorMap().get(authorKeyFor(name) ?? "");
    return p ? { key: p.key, name, n: n ?? allWorks(p).length, ...(rep ? { w: liteOf(rep, { text: false }) } : {}) } : null;
  };
  // 原作と作画の2人が同じ代表作で並ばないように、同じ表紙は1度だけ
  const top = <T>(list: [string, T][], f: (x: [string, T]) => AuthorLink | null, k: number) => {
    const out: AuthorLink[] = [];
    const seen = new Set<string>();
    for (const x of list) {
      const l = f(x);
      if (!l || (l.w && seen.has(l.w.s))) continue;
      if (l.w) seen.add(l.w.s);
      if (out.push(l) >= k) break;
    }
    return out;
  };
  return {
    co: top([...co].sort((x, y) => y[1] - x[1]), ([name, n]) => link(name, n), 12),
    near: top([...near].sort((x, y) => y[1].yr - x[1].yr), ([name, q]) => link(name, undefined, q.rep), limit),
  };
}

let _byName: Map<string, string> | null = null;

/** 著者名→著者頁key(詳細頁チップの行き先解決用)。romaji無し著者はnull=従来の?author=にフォールバック。 */
export function authorKeyFor(name: string): string | null {
  if (!_byName) {
    _byName = new Map();
    for (const [k, a] of authorMap()) _byName.set(a.name, k);
  }
  return _byName.get(name) ?? null;
}

/** よみから作ったアドレスと違う人だけ(名前 → key)。 ブラウザの検索が作者の頁へ送るのに使う(lib/authorKey.ts)。 */
export function authorKeyExceptions(): Record<string, string> {
  const x: Record<string, string> = {};
  for (const a of authorMap().values()) if (!a.kana || keyFromKana(a.kana) !== a.key) x[a.name] = a.key;
  return x;
}

/** 著者一覧の1人ぶん。 y・a・f は作品の多い人(表紙つきの行で出す人)だけ */
export type AuthorRow = { k: string; n: string; /** 作品の数 */ c: number; /** よみ */ y?: string; /** 最初の作品の年 */ a?: number; /** 表紙(可変部) */ f?: string[] };
/** この数から、表紙つきの行で出す */
export const AUTHOR_RICH = 4;
/** 1頁あたりの人数(ハブ面の頁割り300件と揃える)。 旧 /authors は2万人を1枚に並べて 8.6MB になり、Google の登録に失敗した(2026-09-23) */
const AUTHORS_PER_PAGE = 300;
let _pages: KanaIndex<AuthorRow> | null = null;

/** 著者一覧の頁割り(/authors と /authors/[part] が共有。割り方は lib/kanaIndex.ts)。 */
export function authorsPages(): KanaIndex<AuthorRow> {
  if (_pages) return _pages;
  const row = (a: AuthorPage): AuthorRow => {
    const ws = allWorks(a);
    const r: AuthorRow = { k: a.key, n: a.name, c: ws.length };
    if (ws.length < AUTHOR_RICH) return r;
    if (a.kana) r.y = a.kana.replace(/[\s　]/g, "");
    if (ws[0].y) r.a = ws[0].y;
    const f = ws.filter((w) => w.c).sort((p, q) => (q.v ?? 0) - (p.v ?? 0)).slice(0, 4).map((w) => w.c!);
    if (f.length) r.f = f;
    return r;
  };
  return (_pages = kanaIndex([...authorMap().values()].map((a) => ({ g: gyoOf(a.kana || a.name), y: a.kana || a.name, r: row(a) })), AUTHORS_PER_PAGE, { whole: true, deep: 60 }));
}
