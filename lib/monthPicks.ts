/** ホーム「今月の新刊」の札 = 同じ日に出る同じ作品を1枚にまとめ、文字だけの仮書影を後ろへ(2026-12-22 ユーザ裁定)。 */
export type MonthPick = {
  slug: string;
  title: string;
  authors: string;
  number: number | null; // リンクの #v フォーカス用(まとめた時は一番小さい巻)
  cover: string | null;
  vols?: string; // 札の表示「3巻」「1〜9巻」「1・3巻」。 巻番号なし = undefined
};

/** 楽天の「文字だけの仮書影」は URL が必ず .gif(本物が出ると .jpg に替わる)。 レーベルのロゴだけの仮画像(.jpg)は見分けられない。 */
export function isTextCover(cover: string | null): boolean {
  return !cover || /\.gif(\?|$)/i.test(cover);
}

/** [1,2,3,5] → "1〜3・5巻"(2冊続きは「12・13巻」)。 */
export function volsLabel(nums: number[]): string | undefined {
  const s = [...new Set(nums)].sort((a, b) => a - b);
  if (!s.length) return undefined;
  const parts: string[] = [];
  for (let i = 0; i < s.length; ) {
    let j = i;
    while (j + 1 < s.length && s[j + 1] === s[j] + 1) j++;
    if (j - i >= 2) parts.push(`${s[i]}〜${s[j]}`);
    else for (let k = i; k <= j; k++) parts.push(String(s[k]));
    i = j + 1;
  }
  return `${parts.join("・")}巻`;
}

/** 並びは入力順(= 呼ぶ側のシャッフル)のまま、本物の書影 → 仮書影 の2組に分ける。 */
export function groupPicks(items: MonthPick[]): MonthPick[] {
  const by = new Map<string, MonthPick[]>();
  for (const it of items) {
    const g = by.get(it.slug);
    if (g) g.push(it);
    else by.set(it.slug, [it]);
  }
  const out = [...by.values()].map((g) => {
    const s = [...g].sort((a, b) => (a.number ?? Infinity) - (b.number ?? Infinity));
    const nums = s.flatMap((x) => (x.number ? [x.number] : []));
    const cover = (s.find((x) => !isTextCover(x.cover)) ?? s.find((x) => x.cover) ?? s[0]).cover;
    return { ...s[0], cover, vols: volsLabel(nums) };
  });
  return [...out.filter((x) => !isTextCover(x.cover)), ...out.filter((x) => isTextCover(x.cover))];
}
