import { seasonReached } from "./animeSeason";
import type { MenuData } from "./menuData";

/** 数の小さなファイル(/data/nx/menu.v2.json)を1回だけ読む。 使う所 = ≡メニューとフッター(どちらも全頁に在る = 数をHTMLに焼かない)。 */
let got: Promise<MenuData> | null = null;
export function loadMenu(): Promise<MenuData> {
  return (got ??= fetch("/data/nx/menu.v2.json")
    .then((r) => (r.ok ? (r.json() as Promise<MenuData>) : Promise.reject(new Error(String(r.status)))))
    .catch((e) => {
      got = null; // 次の機会にもう一度
      throw e;
    }));
}

/** 新刊の冊数 = 今日。 発売の無い日は、次の発売日 */
export function nextOut(d: MenuData["d"]): { day: string; n: number } | null {
  const today = new Date(Date.now() + 9 * 3600 * 1000).toISOString().slice(0, 10);
  const k = Object.keys(d).find((x) => x >= today);
  return k ? { day: k === today ? "今日" : `${+k.slice(8)}日`, n: d[k] } : null;
}

/** 見ている日の季 */
export function seasonNow(a: MenuData["a"]): string | undefined {
  const keys = Object.keys(a);
  return keys.filter(seasonReached).at(-1) ?? keys[0];
}
