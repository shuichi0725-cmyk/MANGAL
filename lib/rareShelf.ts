/** いつもの本屋に無い棚 = ホームの「めぐる」と ≡メニュー。 画面 = components/nx/RareShelf.tsx(画面側から読む = fs に触らない)。
 *  上の段 = 5つの版を「その本の形」で見せる / 下の段 = 作家の全集の背表紙(1冊ずつ、その全集へ)。 */

/** 上の段 = [表紙(可変部・無ければ空), 点数] */
export type ShelfPics = Record<"color" | "art" | "aizou" | "gappon" | "tokusou", [cover: string, n: number]>;

/** 下の段 = [全集の key(data/zenshuu-view.json), 背の字(8字まで), 地の色, 字の色, 高さ(%)]。
 *  ★全集を足したら、ここにも足す(lib/rareShelf.test.ts が見張る)。 色は飾り = 本物の装丁の色ではない */
export const ZEN_SPINES: [key: string, name: string, bg: string, ink: string, h: number][] = [
  ["mizuki", "水木しげる大全集", "#5b3a22", "#f1d9a0", 100],
  ["tezuka", "手塚治虫漫画全集", "#b8322a", "#fff", 96],
  ["tezuka-bunko", "手塚治虫文庫全集", "#e9e2cf", "#222", 93],
  ["kamuiden", "カムイ伝全集", "#2d3a2f", "#e2cd86", 84],
  ["tsuge-taizen", "つげ義春大全", "#d9d3c3", "#222", 88],
  ["hasegawa", "長谷川町子全集", "#e8a0a8", "#3a1820", 91],
  ["tsuge", "つげ義春全集", "#31414f", "#e7e2d2", 83],
  ["fujiko-f", "藤子・F・不二雄", "#1f6da8", "#fff", 100],
  ["fujiko-land", "藤子不二雄ランド", "#f0c531", "#2a2205", 96],
  ["ishinomori", "石ノ森章太郎", "#1f1f28", "#f08a6a", 90],
];
