/** 紹介文の一文を、縦書きの列に分ける(ホームの一番上)。 切りやすい所 = 読点のあと → 助詞のあと → ひらがなから漢字に変わる所。
 *  返す列の中の、半角の2文字(数字か !?)は、1文字ぶんの幅に横に並べて組む(画面側の約束)。 */
export type Tate = {
  /** 列(右から) */
  l: string[];
  /** いちばん下まで伸びる列の長さ(文字の大きさの何倍か。 列ごとに下げる分も入る) */
  e: number;
  /** 言葉の途中で切れた所が在る */
  bad: boolean;
};

/** 1列に入れる字の数 */
const MAX = 12;
/** 1字の送り(字の間を少し空ける) */
const STEP = 1.05;
/** 次の列を下げる分 */
export const dropOf = (n: number): number => (n > 3 ? 0.66 : n < 3 ? 1 : 0.78);

const wide = (c: string): string => String.fromCharCode(c.charCodeAt(0) + 0xfee0);
/** 切れない単位に分ける。 w = 縦に何字ぶんか */
function tokens(s: string): { t: string; w: number }[] {
  const out: { t: string; w: number }[] = [];
  const re = /\d+|[!?]+|[A-Za-z][A-Za-z.'&-]*|[\s\S]/gu;
  for (const [x] of s.matchAll(re)) {
    if (/^\d+$/.test(x) || /^[!?]+$/.test(x)) {
      if (x.length === 2) out.push({ t: x, w: 1 });
      else for (const c of x) out.push({ t: wide(c), w: 1 });
    } else if (/^[A-Za-z]/.test(x)) {
      // 3字までは1字ずつ立てる(VR・AI)。 長い言葉は横に寝かせる
      if (x.length <= 3 && /^[A-Z]+$/.test(x)) out.push({ t: [...x].map(wide).join(""), w: x.length });
      else out.push({ t: x, w: Math.ceil(x.length * 0.56) });
    } else out.push({ t: x, w: 1 });
  }
  return out;
}

/** a のうしろ・b の前で切る時の、切りにくさ(z = a の1つ前) */
function cost(a: string, b: string, z = ""): number {
  // 「ある日」「この世界」「その身」= 次の言葉にくっつく2字
  if ((a === "る" && z === "あ" && b === "日") || (a === "の" && /[このそあど]/.test(z) && z !== "の")) return 14;
  if (/^[、。）」』】！？ーぁぃぅぇぉっゃゅょァィゥェォッャュョ・〜…―—々!?]/.test(b)) return 99;
  if (/[（「『【]$/.test(a)) return 99;
  if (/[、。！？]$/.test(a)) return 0;
  if (/[」』）]$/.test(a)) return /^[とのにをはがでもへやなだ]/.test(b) ? 14 : 0.5;
  if (/[…―—〜]$/.test(a)) return 1.5;
  if (/し$/.test(a) && /^屋/.test(b)) return 99;
  if (/[がをにはでともへのや]$/.test(a) && !/^[ぁ-ん]/.test(b)) return 1.2;
  if (/・$/.test(a)) return 3;
  if (/[ぁ-ん]$/.test(a) && /^[一-龥ァ-ヶA-ZＡ-Ｚa-z0-9０-９「『]/.test(b)) return 2.2;
  return 14;
}

export function tate(sentence: string): Tate | null {
  const s = tokens(sentence.normalize("NFKC").replace(/\s+/g, ""));
  const n = s.reduce((k, x) => k + x.w, 0);
  if (!n) return null;
  const ideal = n / Math.max(1, Math.ceil(n / MAX));
  const best: ({ c: number; l: { t: string; w: number }[]; bad: boolean } | null)[] = Array(s.length + 1).fill(null);
  best[0] = { c: 0, l: [], bad: false };
  for (let i = 1; i <= s.length; i++) {
    let w = 0;
    for (let j = i - 1; j >= 0; j--) {
      w += s[j].w;
      if (w > MAX) break;
      const from = best[j];
      if (!from) continue;
      const k = i < s.length ? cost(s[i - 1].t, s[i].t, s[i - 2]?.t) : 0;
      const c = from.c + k * 4 + (w - ideal) ** 2 * 0.35 + 4 + (w < 4 ? 14 : 0);
      if (!best[i] || c < best[i]!.c) best[i] = { c, l: [...from.l, { t: s.slice(j, i).map((x) => x.t).join(""), w }], bad: from.bad || k >= 14 };
    }
  }
  const r = best[s.length];
  if (!r) return null;
  const d = dropOf(r.l.length);
  return { l: r.l.map((x) => x.t), e: Math.ceil(Math.max(...r.l.map((x, i) => x.w * STEP + i * d)) * 100) / 100, bad: r.bad };
}

/** 紹介文の、はじめの一文。 終わりの印が無い・長すぎる・かっこの説明が入る物は使わない */
export function hookOf(text: string | null | undefined): Tate | null {
  const s = /^[^。！？!?]+(?:[。！？!?]+」?)/.exec(text ?? "")?.[0];
  if (!s || s.length < 11 || s.length > 44 || /[（(〈《【\[]/.test(s)) return null;
  // 「」の途中で終わる一文は使わない
  if ((s.match(/[「『]/g)?.length ?? 0) !== (s.match(/[」』]/g)?.length ?? 0)) return null;
  const t = tate(s);
  return t && !t.bad && t.l.length >= 2 && t.l.length <= 4 ? t : null;
}
