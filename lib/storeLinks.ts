import { amazonDpUrlFromIsbn13, amazonQuerySearchUrls, hasRakutenPaper } from "./amazon";

/**
 * 作品頁の店リンクの組み立て(2026-12-24 components/VolumeCoverflow.tsx から切り出し = 上の舞台 MangaStage と共用)。
 * ★値段は持たない・出さない(価格の静的表示は禁止)。
 */

// 楽天アフィリエイトリンク化 (= 収益の根幹。 build時に NEXT_PUBLIC_RAKUTEN_AFFILIATE_ID が inline される。
//   未設定なら素リンクに fallback = 開発/preview でも壊れない)
const RAKUTEN_AFF = process.env.NEXT_PUBLIC_RAKUTEN_AFFILIATE_ID || "";
export function rakutenAff(url: string): string {
  if (!RAKUTEN_AFF) return url;
  const e = encodeURIComponent(url);
  return `https://hb.afl.rakuten.co.jp/hgc/${RAKUTEN_AFF}/?pc=${e}&m=${e}`;
}
// ★Amazonアソシエイト(2026-07-29 開設 mangal08-22)。未設定buildでは素リンクにfallback(楽天と同じ設計)。
// ★2026-10-15 ユーザ裁定「ブラウザで開くよりエラーを出さない方を優先」:
//   楽天に紙の本が在る巻(= Amazon に紙の商品頁が在る目安・全巻の約8割)だけ ISBN-10 の /dp/ 直リンク(その巻にまっすぐ着く)。
//   無い巻(電子版書影を借りている・書影なし・ISBN無し)は「題名 巻 著者」で検索 = 犬の404を出さない(旧 = こんにちはマイコン等で404)。
//   検索は Android ではアプリで開く(Kindle本はアプリで買えない)= 割り切り。 Creators API 解錠後に Kindle版ASINで /dp 直行へ戻す。
const AMZ_TAG = process.env.NEXT_PUBLIC_AMAZON_ASSOCIATE_TAG || "";
export function amazonFor(isbn: string, coverUrl: string | null | undefined, nameQ: string, paperListed?: boolean): { paper: string; kindle: string; dp: boolean } {
  const dp = isbn && (paperListed || hasRakutenPaper(coverUrl)) ? amazonDpUrlFromIsbn13(isbn, AMZ_TAG) : null;
  if (dp) return { paper: dp, kindle: dp, dp: true };
  return { ...amazonQuerySearchUrls(nameQ, AMZ_TAG), dp: false };
}
/** 名前で探す(作品の全巻・作者のほかの本)。 */
export function amazonByName(q: string): { paper: string; kindle: string } {
  return amazonQuerySearchUrls(q, AMZ_TAG);
}
// ★紙の楽天/Amazonボタンは「アプリで開く」(2026-07-29 ユーザ要望。紙はアプリ内購入OK=規約NGは電子のみ)。
//   httpsのままだとアプリが拾うかはアプリ側のApp Links設定次第(実機実測: amazon /dp・楽天hb.aflともブラウザ)
//   → Androidのみクリック時に intent:// へ差し替えアプリを明示起動。未インストール/非対応は
//   S.browser_fallback_url で従来URL(アフィ中継込み)へ自動フォールバック=現状と同じ挙動。
//   iOS/PCは従来のまま。hrefはhttpsを維持(SEO/非JS/hydration不一致回避)、クリック時にだけ切替。
//   Amazonはアプリ専用scheme(com.amazon.mobile.shopping.web)=App Links未claimの/dpでも確実にアプリへ。
export function openStoreApp(e: React.MouseEvent<HTMLAnchorElement>, href: string, store: "amazon" | "rakuten") {
  if (typeof navigator === "undefined" || !/Android/i.test(navigator.userAgent)) return;
  const fb = encodeURIComponent(href);
  const intent = store === "amazon"
    ? `intent://${href.replace(/^https:\/\/(www\.)?/, "")}#Intent;scheme=com.amazon.mobile.shopping.web;package=com.amazon.mShop.android.shopping;S.browser_fallback_url=${fb};end`
    : `intent://${href.replace(/^https:\/\//, "")}#Intent;scheme=https;package=jp.co.rakuten.android;S.browser_fallback_url=${fb};end`;
  e.preventDefault();
  window.location.href = intent;
}

/**
 * 同じ作品の刷(初版と新装版など)で、巻番号の並びがまったく同じ物は Kindle の番号を分け合う(2026-12-24)。
 * = Kindle版が新装版の名前でしか出ていない作品(うる星やつら・ZOMBIE-LOAN)で、旧い刷を見ている人も検索でなく商品ページへ直行する。
 * ★巻割りの違う版(文庫・ワイド)には使わない = 違う中身の巻を開かせない。
 */
export function shareKindle<V extends { number: number; kindle_asin?: string | null }>(prints: V[][]): V[][] {
  const key = (vs: V[]) => vs.map((v) => v.number).sort((a, b) => a - b).join(",");
  return prints.map((vs, i) =>
    vs.map((v) => {
      if (v.kindle_asin) return v;
      for (let j = 0; j < prints.length; j++) {
        if (j === i || key(prints[j]) !== key(vs)) continue;
        const asin = prints[j].find((w) => w.number === v.number)?.kindle_asin;
        if (asin) return { ...v, kindle_asin: asin };
      }
      return v;
    }),
  );
}

/** Kindle 版の商品ページ(/dp/ASIN)。 /dp/ はアプリに奪われずブラウザで開く(VolumeCoverflow の「電子書籍で買う」の注記参照)。 */
export function kindleDpLink(asin: string): string {
  const u = `https://www.amazon.co.jp/dp/${encodeURIComponent(asin)}`;
  return AMZ_TAG ? `${u}?tag=${encodeURIComponent(AMZ_TAG)}` : u;
}

/** 楽天ブックス・Yahoo!(ISBN が在れば ISBN、無ければ「題名 巻」で店内検索) */
export function paperSearchLinks(title: string, v: { isbn13?: string | number | null; number: number }): { rakuten: string; yahoo: string } {
  const q = encodeURIComponent(v.isbn13 ? String(v.isbn13) : `${title} ${v.number}`);
  return {
    rakuten: rakutenAff(`https://books.rakuten.co.jp/search?sitem=${q}`),
    yahoo: `https://shopping.yahoo.co.jp/search?p=${q}`,
  };
}

export function koboLink(koboUrl: string | undefined, q: string): string {
  return rakutenAff(koboUrl || `https://books.rakuten.co.jp/search?sitem=${encodeURIComponent(q)}&g=101`);
}

/** 試し読み(BookLive)。 cid = title_id + 巻番号3桁。 その巻に無ければ null。 */
export type TrialInfo = { id: string; max: number; miss?: number[] };
export function trialLink(bl: TrialInfo | null | undefined, n: number): string | null {
  if (!bl || n > bl.max || (bl.miss || []).includes(n)) return null;
  return `https://booklive.jp/bviewer/s/?cid=${bl.id}_${String(n).padStart(3, "0")}`;
}
