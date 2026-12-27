import fs from "node:fs";
import * as CS from "../../lib/clientSearch";
import * as D from "../../lib/listIndexDecode";
const raw = JSON.parse(fs.readFileSync("data/manga-list-index.json", "utf8"));
const dec = Object.values(D).find((f: any) => typeof f === "function" && /decode/i.test(f.name)) as any;
const items = dec(raw); console.log("作品", items.length, dec.name);
const alt = JSON.parse(fs.readFileSync("data/manga-alt-index.json", "utf8")); CS.setAltIndex(alt);
for (const q of ["漫・画太郎", "漫画太郎", "月ケ瀬ゆりの", "愁一樹", "なかはら★ももた", "なかはらももた", "秋枝", "くら・りっさ", "ゴツボマサル", "Jet", "ダイナミック・プロ", "さいとうプロ", "みいくん", "宮成楽", "紅月りと", "くまモン", "ジャンプ放送局"]) {
  const r = CS.searchWithTiers(q, items); const s = [...r.keys()];
  const by = new Map(items.map((m: any) => [m.slug, m])); 
  console.log(q, "→", s.length, s.slice(0, 5).map((x) => (by.get(x) as any)?.title).join(" / ").slice(0, 110));
}
