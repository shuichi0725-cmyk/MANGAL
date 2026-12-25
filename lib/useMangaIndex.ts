"use client";

import { useEffect, useState } from "react";
import type { MangaListItem } from "./schema";
import { tagIndexVersion } from "./indexVersion";
import {
  decodeListIndex,
  decodeListIndexRange,
  indexRowCount,
  indexVersionOf,
  type RawListIndex,
} from "./listIndexDecode";
import { nowMs, perfDiag, since } from "./perfDiag";

// ★一覧索引をクライアントで遅延ロード (= SSR props で 65k を送らない)。
//   /manga-list-index.json を一度だけ fetch → module キャッシュで全ページ共有。
//   静的ファイル(R2/public)なので CDN キャッシュも効く ([[hosting_worker_r2_architecture]])。
// ★軽量化: 索引は {f:フィールド順, d:値配列[]} の配列形式(キー名の65,980回重複を排除)。
//   ここでオブジェクトに復元(デコード層)するので、コンポーネントは無改修で m.title 等が使える。
//   catch は別ファイル(manga-catch-index.json)を遅延ロードして後から merge = カード維持・主索引軽量。
type RawIndex = RawListIndex;
let _cache: MangaListItem[] | null = null;       // head(部分) → full に置換される
let _cacheIsFull = false;
let _inflight: Promise<MangaListItem[]> | null = null;
let _catchLoaded = false;
// ★キャッチ文(manga-catch-index.json 6.9MB)は【カード表示の画面だけ】読む(2026-08-01)。
//   旧: フル索引が揃ったら無条件に fetch して63,749件へ merge していたが、
//   実際に catch を描画するのは MangaCard(=ホームのカード一覧)だけ。
//   一覧表(/list は表形式)とカレンダーは一切使わないのに6.9MBを落としていた。
let _catchWanted = false;
const _catchListeners = new Set<() => void>();
// ★head→full 置換をフックへ通知(2026-07-14 コールドスタート対策: 先頭100件で即描画→全件差替)
const _indexListeners = new Set<() => void>();

// ★読み先の基点(2026-09-29 魔法の書架=羅針盤)。既定 "" = 今までどおり "/manga-*.json"。
//   テスト環境の羅針盤 /compass だけが setIndexBase("/prod-idx") で本番の全件索引を読む
//   (preview CI が public/prod-idx/ に置く)。module キャッシュは全頁共有なので、
//   基点を変えたら状態を捨てて読み直す。 _gen = 古い基点の読み込みが後から届いても書き込ませない番号。
let _base = "";
let _gen = 0;
// ★fetch先は必ず idxUrl("/manga-….json") の文字列リテラルで書く
//   (_audit-index-hygiene.py が fetch( / idxUrl( の直後の "/manga-*.json" を拾って実在確認する)。
function idxUrl(path: string): string {
  return _base + path;
}
let _fullSrc: string | null = null; // フル索引(列形式)の src = キャッチの並び版を当ててよいかの鍵
let _catchReady = false; // キャッチの merge まで終わったか(取得開始の _catchLoaded とは別)
let _failed = false;
let _catchFailed = false; // キャッチだけが届かなかった(索引は揃っている)
const _failListeners = new Set<() => void>();

/** 索引の読み先の基点を変える(最初の読み込み前に1回)。既定 "/" = 変えない。 */
export function setIndexBase(base: string): void {
  const b = base.replace(/\/+$/, "");
  if (b === _base) return;
  _base = b;
  _gen++;
  _cache = null;
  _cacheIsFull = false;
  _inflight = null;
  _catchLoaded = false;
  _catchReady = false;
  _fullSrc = null;
  _fullState = "idle";
  _dl = null;
  _dlT0 = 0;
  _failed = false;
  _catchFailed = false;
}

/** キャッチ文の merge まで終わったか(merge は items を書き換えるだけで配列は同じなので、別に旗を持つ)。 */
export function isCatchLoaded(): boolean {
  return _catchReady;
}

/** キャッチ文が届かなかったか(= 話の中身では探せない。 「0作」と言い切らないために見る)。 */
export function isCatchFailed(): boolean {
  return _catchFailed;
}

/** 届かなかった物(フル索引・キャッチ)を、もう一度読みに行く。 */
export function retryIndex(): void {
  _failed = false;
  if (!_cacheIsFull) {
    ensureFullIndex();
  } else if (_catchFailed) {
    _catchFailed = false;
    _catchReady = false;
    _catchLoaded = false;
    loadCatch();
  }
}

/** フル索引かキャッチの取得に失敗した時に知らせる(既に失敗していれば即時)。戻り値 = 解除。 */
export function onIndexFailed(fn: () => void): () => void {
  if (_failed) fn();
  _failListeners.add(fn);
  return () => {
    _failListeners.delete(fn);
  };
}

const decode = decodeListIndex; // 共有デコーダ(fl展開・authorsパック復元・cover復元)

// ★キャッチの並び版(2026-11-27): manga-catch.v1.json = slug を外し、列形式索引と同じ行順に並べた配列
//   (圧縮後 2.64MB → 2.20MB)。 列形式の src(元の行配列のハッシュ)と一致した時だけ並びで当てる。
//   不一致・取得失敗・行配列で動いている時は従来の manga-catch-index.json(slug 付き)を読む = 表示は同じ。
type CatchArr = { src?: string; n?: number; c?: (string | null)[] };

async function fetchCatchMerge(items: MangaListItem[], src: string | null): Promise<void> {
  if (src) {
    try {
      const r = await fetch(idxUrl("/manga-catch.v1.json"));
      if (r.ok) {
        const a = (await r.json()) as CatchArr;
        if (a.src === src && Array.isArray(a.c) && a.c.length === items.length) {
          perfDiag.catchFormat = "arr";
          for (let i = 0; i < items.length; i++) {
            const c = a.c[i];
            if (c) (items[i] as { catch?: string }).catch = c;
          }
          return;
        }
      }
    } catch {
      // 下の slug 付きへ
    }
  }
  const r = await fetch(idxUrl("/manga-catch-index.json"));
  if (!r.ok) throw new Error(`キャッチ取得失敗 ${r.status}`);
  const cm: Record<string, string> = await r.json();
  perfDiag.catchFormat = "keyed";
  for (const m of items) {
    const c = cm[m.slug];
    if (c) (m as { catch?: string }).catch = c;
  }
}

function loadCatch(): void {
  if (_catchLoaded || !_cache) return;
  _catchLoaded = true;
  const g = _gen;
  const items = _cache;
  fetchCatchMerge(items, _fullSrc)
    .then(() => {
      if (g !== _gen) return;
      _catchReady = true;
      _catchListeners.forEach((fn) => fn());
    })
    .catch(() => {
      if (g !== _gen) return;
      _catchReady = true;
      _catchFailed = true;
      _failed = true; // キャッチが届かない = 羅針盤の糸が張れない(一覧の頁は listener を持たないので無影響)
      _failListeners.forEach((fn) => fn());
    });
}

// ★初期サクサク化(2026-07-19 ユーザ体感報告): フル索引(22MB+67kデコード)を初描画と奪い合わない。
//   head(100件。manga-list-head.json の実体も100件)で即描画 → フルは
//   requestIdleCallback(初描画後の手すき・上限2秒)で開始。
//   デコードも8,000行ずつのチャンク処理=メインスレッドの長タスク(旧~数百ms一撃)を解消。
//   検索確定・フィルタ時は ensureFullIndex() で即時開始(headだけで検索する誤答窓を最小化)。
async function decodeChunked(raw: RawIndex): Promise<MangaListItem[]> {
  const CH = 8000;
  const n = indexRowCount(raw);
  const out: MangaListItem[] = [];
  for (let i = 0; i < n; i += CH) {
    out.push(...decodeListIndexRange(raw, i, i + CH));
    if (i + CH < n) await new Promise((r) => setTimeout(r, 0));
  }
  return out;
}

let _fullState: "idle" | "loading" | "done" = "idle";

// ★取得開始を早める(2026-09-23): 旧=初描画後の手すき(最大2秒待ち)まで通信自体を始めなかった。
//   通信は主スレッドを塞がないので先に始め、重い解析(JSON.parse+復元)だけを手すきに回す。
//   /browse・/list は HTML の <link rel=preload>(同じURL・同じ取得モード)でさらに前倒しする
//   (app/browse/page.tsx・app/list/page.tsx)。 priority=low = 書影やJSより先に帯域を奪わない。
let _dl: Promise<Response> | null = null;
let _dlT0 = 0;

/** フル索引の通信だけを(まだなら)開始する。解析はしない。冪等。 */
export function startFullDownload(): void {
  if (_dl || _cacheIsFull) return;
  _dlT0 = nowMs();
  // ★列形式(ブラウザ専用・約3割軽い)。fetch先は文字列リテラルで書く
  //   (_audit-index-hygiene.py が lib/ の fetch(idxUrl("/manga-*.json")) を拾って実在確認する)。
  _dl = fetch(idxUrl("/manga-list-cols.v1.json"), { priority: "low" } as RequestInit);
  _dl.catch(() => {}); // 待つ前に失敗しても未処理エラーにしない(実処理は loadFullRaw)
}

/** フル索引の生データ。列形式が取れなければ行配列へ戻る。 */
async function loadFullRaw(): Promise<RawIndex> {
  startFullDownload();
  try {
    const r = await (_dl as Promise<Response>);
    if (!r.ok) throw new Error(`列形式索引 ${r.status}`);
    const raw = (await r.json()) as RawIndex;
    perfDiag.idxFormat = "col";
    return raw;
  } catch {
    // ★列形式が無い/壊れている → 従来の行配列で動かす(一覧・検索は同じ結果)。
    //   例: 機能蒸留(索引に触れない)で新コードだけ先に本番へ出た週。次の週次で列形式が上がれば自然に切り替わる。
    const r = await fetch(idxUrl("/manga-list-index.json"));
    if (!r.ok) throw new Error(`索引取得失敗 ${r.status}`);
    perfDiag.idxFormat = "row";
    return (await r.json()) as RawIndex;
  }
}

/** フル索引の取得を(まだなら)開始する。検索/フィルタ開始時に呼んで正確性を担保。冪等。 */
export function ensureFullIndex(): void {
  if (_fullState !== "idle") return;
  _fullState = "loading";
  startFullDownload();
  const g = _gen;
  const _t0 = _dlT0 || nowMs(); // 通信開始から数える(前倒しした分も含めて「取得」)
  let _tDecode = 0;
  loadFullRaw()
    .then((raw: RawIndex) => {
      if (g !== _gen) throw new Error("基点が変わった");
      perfDiag.fullFetchMs = since(_t0); // 取得+解凍+JSON.parse
      _tDecode = nowMs();
      return decodeChunked(raw).then((items) => {
        _fullSrc = indexVersionOf(raw); // 行配列(版なし)なら null = キャッチは slug 付きを読む
        tagIndexVersion(items, indexVersionOf(raw)); // 検索の下ごしらえ保存の鍵(版の無い行配列は保存しない)
        return items;
      });
    })
    .then((items) => {
      if (g !== _gen) return;
      perfDiag.fullDecodeMs = since(_tDecode);
      _failed = false; // 失敗の後の再試行(フォーカス等)で揃った
      _cache = items;
      _cacheIsFull = true;
      _fullState = "done";
      _indexListeners.forEach((fn) => fn());
      if (_catchWanted) loadCatch(); // ★キャッチを使う画面だけ(下の useMangaIndex 参照)
    })
    .catch(() => {
      if (g !== _gen) return;
      _fullState = "idle"; // 失敗時は再試行可能に
      _dl = null; // 通信もやり直せるように(失敗したResponseを握り続けない)
      _dlT0 = 0;
      _failed = true;
      _failListeners.forEach((fn) => fn());
    });
}

/** フル索引が手元に揃っているか(検索UIの「読み込み中」表示用)。full到着時は
 *  _indexListeners 経由で使用側が再レンダーされるため、レンダー中に読めば十分新しい。 */
export function isFullIndexLoaded(): boolean {
  return _cacheIsFull;
}

/** フル索引が揃った時に items を一度だけ渡す(既に揃っていれば即時)。
 *  ホームの検索ウォーム(到着時にhaystack前計算まで済ませる 2026-08-31)用。 */
export function onFullIndex(fn: (items: MangaListItem[]) => void): void {
  if (_cacheIsFull && _cache) {
    fn(_cache);
    return;
  }
  const h = () => {
    if (_cacheIsFull && _cache) {
      _indexListeners.delete(h);
      fn(_cache);
    }
  };
  _indexListeners.add(h);
}

function scheduleIdle(fn: () => void, timeout = 2000): void {
  if (typeof requestIdleCallback === "function") requestIdleCallback(fn, { timeout });
  else setTimeout(fn, 800);
}

function fetchIndex(): Promise<MangaListItem[]> {
  if (_cacheIsFull && _cache) return Promise.resolve(_cache);
  if (_inflight) return _inflight;
  startFullDownload(); // ★通信は head と並走で今すぐ(解析は下の手すき)
  const g = _gen;
  const headP: Promise<void> = _cache
    ? Promise.resolve()
    : fetch(idxUrl("/manga-list-head.json"))
        .then((r) => (r.ok ? r.json() : null))
        .then((raw: RawIndex | null) => {
          if (g === _gen && raw && !_cache) {
            _cache = decode(raw);
            _indexListeners.forEach((fn) => fn());
          }
        })
        .catch(() => {});
  const p: Promise<MangaListItem[]> = headP
    .then(() => {
      scheduleIdle(() => ensureFullIndex()); // フルは初描画後の手すきで
      return _cache ?? [];
    })
    .finally(() => {
      if (_inflight === p) _inflight = null;
    });
  _inflight = p;
  return p;
}

/** 一覧索引を返す。 未ロード時は null。 head→full差替/catchロード完了時は再レンダーで反映。
 *  @param opts.withCatch キャッチ文も必要な画面(=カード表示)だけ true。
 *         渡さなければ manga-catch-index.json(6.9MB) を落とさない。
 *  @param opts.enabled false = **索引の取得を要求しない**(既定 true)。
 *         ★2026-09-08: PC左レールが layout に入り「ホーム以外の全頁」でマウントされるように
 *         なったため、素通りの読者(漫画詳細に着地しただけ)にも 6.06MB + haystack前計算3.7秒を
 *         課していた。要求しない口を用意し、レール側が「見えている・検索する気がある」時だけ
 *         true にする。★他画面が既に読み終えていればそれは使う(listenerは張ったまま)ので、
 *         /browse を一度踏んだ後は全頁で件数が即出る。 */
export function useMangaIndex(opts?: { withCatch?: boolean; enabled?: boolean }): MangaListItem[] | null {
  const withCatch = !!opts?.withCatch;
  const enabled = opts?.enabled !== false;
  const [data, setData] = useState<MangaListItem[] | null>(_cache);
  const [, force] = useState(0);
  useEffect(() => {
    let alive = true;
    const onIndex = () => {
      if (alive) setData(_cache);
    };
    _indexListeners.add(onIndex);
    if (enabled) {
      fetchIndex().then((d) => {
        if (alive) setData(d);
      });
    } else {
      setData(_cache); // 取得はしないが、既に揃っている分は使う
    }
    const onCatch = () => {
      if (alive) force((v) => v + 1);
    };
    if (withCatch) {
      _catchWanted = true;
      if (_cacheIsFull) loadCatch(); // 先に別画面で索引だけ揃っていた場合の取り返し
      // ★「届いた」(_catchReady)で見る(2026-10-10)。 旧 = 「取得を始めた」(_catchLoaded)で見ていた =
      //   直前の loadCatch() が旗を立てた直後や取得中に来ると知らせの登録を飛ばし、届いても再描画されなかった
      //   (羅針盤がヘッダーの<Link>で入ると「準備中…」で止まる。 PC は左レールが索引だけ先読みするので頻発)。
      if (_catchReady) onCatch();
      else _catchListeners.add(onCatch);
    }
    return () => {
      alive = false;
      _indexListeners.delete(onIndex);
      _catchListeners.delete(onCatch);
    };
  }, [withCatch, enabled]);
  return data;
}

// (旧: 検索索引 manga-search-index.json の遅延ロード層は 2026-08-03 廃止。
//  検索は clientSearch.ts が一覧索引+alt索引を共有する方式に統一済みで呼び出し元ゼロだった。)
