/** ホームに出る表紙の一覧を出す(scripts/_gen-home-covers.py が呼ぶ)。
 *  使い方: npx tsx scripts/home-picks.ts <出さない表紙のjson> <出力先>
 *  出力 = {"big": [一番上の本], "small": [そのほか]}(可変部・重なりなし)
 *  ★今日と明日の2回ぶん: 週次の手順1が夜中をまたぐと、頁を作る日は1日進む = くじの始まりの日が変わり、出る本も少し変わる */
import fs from "node:fs";
import { homeData } from "../lib/homeData";
import { isoOf, todayNo } from "../lib/homeDays";

const [ngFile, out] = process.argv.slice(2);
const ng = JSON.parse(fs.readFileSync(ngFile, "utf8"));
const D = [0, 1].map((i) => homeData(isoOf(todayNo() + i), ng));
const big = D.flatMap((d) => d.hero.flat().map((b) => b.c));
const small = D.flatMap((d) => [
  ...d.news.flatMap((x) => x.b.map((b) => b[2])),
  ...d.anime.flatMap((x) => x.b.map((b) => b[2])),
  ...d.feature.flatMap((x) => x?.b.map((b) => b[2]) ?? []),
  ...d.birthday.flatMap((x) => (x ? [x.c] : [])),
  ...d.weekend.flatMap((x) => x.b.map((b) => b[2])),
  ...d.words.flatMap((x) => x.b.map((b) => b[2])),
  ...Object.values(d.shelf).flatMap(([c]) => (c ? [c] : [])),
]);
fs.writeFileSync(out, JSON.stringify({ base: D[0].base, days: D.map((d) => d.hero.map((l) => l.length)), big: [...new Set(big)], small: [...new Set(small)] }));
