// ★ビルド前に全作品 YAML を1本の NDJSON に前処理する(2026-12-06 週次のメモリ不足対策・案2)。
//   用法: node scripts/_build-manga-bundle.cjs <データdir(manga/ を含む)> <出力.ndjson>
//   1行 = {"f":ファイル名,"s":サイズ,"t":mtimeMs,"d":YAML.parseの結果}。
//   lib/loadData.ts の loadAllManga は env MANGAL_MANGA_BUNDLE がこのファイルを指す時だけ使い、
//   サイズと mtime が一致しない/載っていないファイルは従来どおり YAML を読む(=古くても結果は不変・遅くなるだけ)。
//   ★YAML.parse は loadData と同じパッケージ・同じ既定オプション。JSON往復で値が変わる頁(-0・NaN等)は載せない。
"use strict";
const fs = require("fs");
const path = require("path");
const { isDeepStrictEqual } = require("util");
const YAML = require(path.resolve(__dirname, "..", "node_modules", "yaml"));

const [dataDir, out] = process.argv.slice(2);
if (!dataDir || !out) {
  console.error("usage: node scripts/_build-manga-bundle.cjs <dataDir> <out.ndjson>");
  process.exit(2);
}
const mangaDir = path.join(path.resolve(dataDir), "manga");
const t0 = Date.now();
const files = fs.readdirSync(mangaDir).filter((f) => f.endsWith(".yml") || f.endsWith(".yaml"));
// ★増分: 前回の出力があれば、サイズと mtime が同じ頁はその行をそのまま流用(週次→差分反映のhardlink dirでは全部流用になる)
const prev = new Map();
if (fs.existsSync(out)) {
  const buf = fs.readFileSync(out);
  let a = 0;
  while (a < buf.length) {
    let b = buf.indexOf(10, a);
    if (b < 0) b = buf.length;
    const head = buf.toString("utf8", a, Math.min(b, a + 1024));
    const m = /^\{"f":("(?:[^"\\]|\\.)*"),"s":(\d+),"t":([0-9.eE+-]+),"d":/.exec(head);
    if (m) prev.set(JSON.parse(m[1]), { s: Number(m[2]), t: Number(m[3]), line: buf.subarray(a, b) });
    a = b + 1;
  }
}
let reused = 0;
const tmp = out + ".tmp";
const fd = fs.openSync(tmp, "w");
let n = 0, skipped = 0;
for (const f of files) {
  const p = path.join(mangaDir, f);
  const st = fs.statSync(p);
  const pv = prev.get(f);
  if (pv && pv.s === st.size && pv.t === st.mtimeMs) {
    fs.writeSync(fd, pv.line);
    fs.writeSync(fd, "\n");
    n++;
    reused++;
    continue;
  }
  let d;
  try {
    d = YAML.parse(fs.readFileSync(p, "utf8"));
  } catch {
    skipped++; // 読めない頁は載せない = loadData 側で従来どおり読んで従来どおり skip/警告
    continue;
  }
  const line = JSON.stringify({ f, s: st.size, t: st.mtimeMs, d });
  if (!isDeepStrictEqual(JSON.parse(line).d, d)) {
    skipped++;
    continue;
  }
  fs.writeSync(fd, line + "\n");
  n++;
}
fs.closeSync(fd);
fs.renameSync(tmp, out);
console.log(`manga-bundle: ${n} 頁 (流用 ${reused} / 載せない ${skipped}) → ${out}  ${((Date.now() - t0) / 1000).toFixed(0)}s`);
