import { liteOf, type Lite } from "./lite";
import type { MangaListItem } from "./schema";

/** 一覧表の1行(サーバ描画の初めの40作と、読み込んだ後の全作品で、同じ物を使う) */
export type ListRow = Lite & { /** 最新刊の日 */ d?: string };
export function listRow(m: MangaListItem, mag?: string | null): ListRow {
  const w: ListRow = liteOf(m, { by: true, text: false, mag });
  if (m.latest_date) w.d = m.latest_date;
  return w;
}
