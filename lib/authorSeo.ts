/**
 * 作者の頁の「検索結果に出る説明文」(2026-12-30 ユーザ裁定「1A 2よい 3よい」)。
 * ★旧 = 発表の古い順に3作 → ちばてつやに『あしたのジョー』、浦沢直樹に『20世紀少年』が無かった
 *   (4作以上の作者 5,144人のうち 2,353人で、一番人気の作品が抜けていた)。
 * ★代表作 = 1つ目は人気、2つ目からは巻数の多い順(人気だけは海外寄り、巻数だけだと『あしたのジョー』が4番目)。
 * ★書かない事 = 活動した年(手元に在るのは単行本の年で、デビューの年ではない)。
 * ★Bing の言う150〜160字には合わせに行かない(日本語の検索結果は約110字で切れる)= 先頭に代表作、後ろに決まり文句。
 */
import { years, type Lite } from "./lite";

/** o = 原作だけを担当 / pop = 人気 / pub = 出版社の名前 */
export type SeoWork = Pick<Lite, "s" | "t" | "y" | "e" | "g" | "v" | "m" | "p"> & { o?: 1; pop?: number; pub?: string };

const MAX = 160;
/** 題名を並べる長さの上限(かぎかっこ込み。1つ目は長くても出す) */
const TITLES = 62;
const norm = (s: string) => s.normalize("NFKC").replace(/[\s・!?！？～~\-—:：☆★♥❤]/g, "").toLowerCase();
const kata = (s: string) => norm(s).replace(/[ぁ-ゖ]/g, (c) => String.fromCharCode(c.charCodeAt(0) + 0x60));
/** 寄せ集めの本(全集・短編集)。 ほかに作品が在れば代表作にしない */
const COLLECTION = /全集|短[編篇]集|作品集|傑作集|傑作選|自選|選集/;
const stop = (s: string) => (/[。!?！？…」』】)）]$/.test(s) ? s : `${s}。`);

/** 代表作(最大4)。 同じ作品の番外編・続編(題名がもう片方に入っている物)は1つだけ。 */
export function signature<T extends SeoWork>(ws: T[]): T[] {
  const own = ws.filter((w) => !COLLECTION.test(w.t));
  const pool = own.length ? own : ws;
  const long = [...pool].sort((a, b) => (b.v ?? 0) - (a.v ?? 0) || (b.pop ?? 0) - (a.pop ?? 0) || (a.y ?? 9999) - (b.y ?? 9999));
  // 自分で描いた作品が半分以上の人では、原作だけを担当した作品を1つ目にしない(手塚治虫が『Pluto』から始まっていた・2026-12-30 ユーザ裁定)。
  // ★「描いた作品が1つでも在れば」にすると原作者が壊れる(小池一夫が『子連れ狼』でなく『木偶』から始まった)
  const drew = long.filter((w) => !w.o);
  const artist = ws.filter((w) => !w.o).length * 2 >= ws.length;
  // 人気の情報が無ければ、いちばん長い作品のまま
  const top = (artist && drew.length ? drew : long).reduce((a, b) => ((b.pop ?? 0) > (a.pop ?? 0) ? b : a));
  const out: T[] = [];
  let len = 0;
  for (const w of [top, ...long]) {
    const n = norm(w.t);
    if (out.some((x) => norm(x.t).includes(n) || n.includes(norm(x.t)))) continue;
    if (out.length && len + w.t.length + 2 > TITLES) continue;
    out.push(w);
    len += w.t.length + 2;
    if (out.length === 4) break;
  }
  return out;
}

/** 上限を超えない所まで、前から足す */
const join = (parts: string[]) => parts.reduce((s, p) => (s && s.length + p.length > MAX ? s : s + p), "");
const quote = (ws: SeoWork[]) => ws.map((w) => `『${w.t}』`).join("");

export function authorDescription(name: string, kana: string | null, ws: SeoWork[]): string {
  const who = kana && kata(kana) !== norm(name) ? `${name}(${kana.replace(/[\s　]/g, "")})` : name;
  const manga = ws.every((w) => w.o) ? "が原作の漫画" : "の漫画";
  const tail = "全巻一覧・発売日・ISBNと、書店の購入リンクつき。";
  if (ws.length === 1) {
    const w = ws[0];
    const facts = [w.m && `${w.m}連載`, w.pub && `${w.pub}刊`, years(w as Lite)].filter(Boolean).join("、");
    return join([`${who}${manga}『${w.t}』。`, w.p ? stop(w.p) : "", facts ? `${facts}。` : "", tail]);
  }
  // 2〜3作の人は、長すぎなければ全部の題名を出す(「2作品」と言って1つしか見せないのを避ける)
  const all = ws.length <= 3 && ws.reduce((n, w) => n + w.t.length + 2, 0) <= 100;
  const sig = all ? ws : signature(ws);
  const mags = [...ws.reduce((m, w) => (w.m ? m.set(w.m, (m.get(w.m) ?? 0) + 1) : m), new Map<string, number>())]
    .filter(([, n]) => n > 1).sort((a, b) => b[1] - a[1]).slice(0, 2).map(([m]) => m);
  const head = sig.length === ws.length
    ? `${who}${manga}${ws.length}作品${quote(sig)}を発表年順に一覧。`
    : `${quote(sig)}など、${who}${manga}${ws.length}作品を発表年順に一覧。`;
  return join([head, mags.length ? `主な掲載誌は${mags.join("、")}。` : "", `各作品の${tail}`]);
}
