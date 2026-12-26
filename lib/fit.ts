import type { MangaListItem } from "./schema";

/** ★ホーム = 初めての人が最初に見る頁なので、お色気と、重い・性的な本は、先頭や入口に出さない。
 *  (羅針盤・新刊・アニメなど、それぞれの頁には出る。 ホームでも「続きを見る」の先には出る)
 *  使う所 = 羅針盤の入口(app/compass/homePicks.ts)・ホーム(lib/homeData.ts) */
const HEAVY = /官能|エログロ|残酷|拷問|猟奇|人肉|虐待|自殺|監禁|奴隷|麻薬|セフレ|^SM$|ヌード|フェチ|処女|童貞|変態|下ネタ|サキュバス|遊女|パパ活|ショタ|性教育|性愛|セックス|ティーンズラブ|大人の恋愛|不倫|幼女|^DV$/;
/** 出たばかりの本は、まだ要素が付いていない事が多い = 題名でも見る */
const TITLE = /裸|セフレ|夜伽|抱[いかきくけこっ]|淫|エロ|エッチ|快感|快楽|濡れ|調教|媚薬|絶倫|奴隷|童貞|処女|パパ活|不倫|寝取|巨乳|おっぱい|パンツ|下着|発情|初夜|サキュバス|変態|愛人|えーぶい|AV[監女男嬢な撮]|アダルト|ソープランド|デリヘル|風俗|ラブホ|官能|痴漢|えっち|えちえち|ヌード(?!ル)|セックス|SEX|つやごと|性[欲癖愛奴]|勃|孕|絶頂|愛撫|喘|舐め|疼|[爆超貧]乳|ビッチ|ヤリ[チマ]ン|[陵凌]辱|レイプ(?!ニル)|催眠|[緊束]縛|縛[らり]|監禁|情事|肉欲|欲情|劣情|色情|好色|艶|いやらし|ふしだら|ハレンチ|子作り|夜這|Hな/;
/** 題名だけで見る(版ごとに題が違う本 = カラー版などにも使う) */
export const okTitle = (t: string | null | undefined): boolean => !TITLE.test(t ?? "");
export const fit = (m: Pick<MangaListItem, "cover"> & Partial<Pick<MangaListItem, "genres" | "themes" | "title">>): boolean =>
  !!m.cover && !m.genres?.includes("ecchi") && !m.themes?.some((t) => HEAVY.test(t)) && okTitle(m.title);
