import fs from "node:fs";
import { authorMap } from "../../lib/authors";
const o: Record<string, [string, string | null, number, number]> = {};
for (const [k, a] of authorMap()) o[a.name] = [k, a.kana, a.works.length, a.originals.length];
fs.writeFileSync(process.argv[2], JSON.stringify(o));
console.log(Object.keys(o).length);
