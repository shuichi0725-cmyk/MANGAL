import { prewarmAlt, prewarmSearch } from "./clientSearch";
import { ensureFullIndex, onFullIndex } from "./useMangaIndex";

/** ★ホームに来たら、検索の準備を全部済ませる(2026-08-31 ユーザ裁定「ホームに来たら全読み。フォーカス待ちにしない」)。
 *  手すきの間に、索引の取得+展開+検索用の前計算+別名索引まで(全部、細切れの実装 = 初めの描画を汚さない)。
 *  送信は router.push のサイト内移動にする = 温めた物が生きたまま検索の頁に着く(素のGET送信だと頁ごと捨てられ、解凍からやり直しになる)。
 *  節度: データ節約・2G では、到着では読まない(検索窓に触れた時だけ)。
 *  ★全頁の枠(layout から届く部品)では使わない = 作品の頁でも索引を読むことになる(番人 = scripts/_check-shell-wiring.py)。 */
let _hooked = false;
export function warmSearch(): void {
  ensureFullIndex(); // 何度呼んでもよい。 失敗した後の呼び直しで、もう一度読む
  if (_hooked) return;
  _hooked = true;
  onFullIndex((items) => {
    prewarmSearch(items);
    prewarmAlt();
  });
}

export function warmSearchIdle(): void {
  type NetInfo = { saveData?: boolean; effectiveType?: string };
  const conn = (navigator as { connection?: NetInfo }).connection;
  if (conn?.saveData || /2g/.test(conn?.effectiveType ?? "")) return;
  if (typeof requestIdleCallback === "function") requestIdleCallback(() => warmSearch(), { timeout: 4000 });
  else setTimeout(warmSearch, 1500);
}
