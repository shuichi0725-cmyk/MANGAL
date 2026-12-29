import Link from "next/link";
import { isOpaque } from "@/lib/coverSlim";
import { ZEN_SPINES, type ShelfPics } from "@/lib/rareShelf";
import "./rare-shelf.css";

const src = (c: string, x: number) => (c.startsWith("http") ? c : `https://thumbnail.image.rakuten.co.jp/@0_mall/${c}?_ex=${x}x${x}`);
/** 飾りの表紙(名前は、となりの字で分かる) */
export const Pic = ({ c, x = 240 }: { c: string; x?: number }) => <img src={src(c, x)} alt="" loading="lazy" className={isOpaque(c) ? undefined : "bg-white"} />;

/** [名前, 行き先, 数の単位, 本の形] */
const FORMS: [k: keyof ShelfPics, name: string, href: string, unit: string, cls: string][] = [
  ["color", "カラー版", "/color-manga", "点", "rsf-c"], // 左は白黒・右は色
  ["art", "画集", "/art-books", "冊", "rsf-o"], // 開いた大きな本
  ["aizou", "愛蔵版・完全版", "/aizouban", "点", "rsf-t"], // 厚い本
  ["gappon", "合本", "/gappon", "作", "rsf-g"], // 何冊かを重ねて、帯で1つに束ねた本
  ["tokusou", "特装版・限定版", "/tokusouban", "点", "rsf-b"], // 箱から出る本
];

/** いつもの本屋に無い棚。 2026-12-26: 「表紙3枚と名前」の札では何の棚か分からない(ユーザ)→ 本の形そのもので見せる。
 *  スマホ = 2段 / 広い所 = 1段(置いた場所の幅で決まる)。 使う所 = ホームの「めぐる」と ≡メニュー(leave = 押した時に閉じる) */
export default function RareShelf({ s, leave }: { s?: ShelfPics; leave?: () => void }) {
  const go = { replace: !!leave, onClick: leave };
  return (
    <div className="rsf">
      <div>
        <ul className="rsf-a">
          {FORMS.map(([k, name, href, unit, cls]) => {
            const [c, n] = s?.[k] ?? ["", 0];
            return (
              <li key={k}>
                <Link href={href} {...go}>
                  <span aria-hidden="true"><i className={cls}>{c && <Pic c={c} />}{c && (k === "color" || k === "art") && <Pic c={c} />}</i></span>
                  <b>{name.replace("・", "・\u200b")}</b>
                  <small>{n ? `${n.toLocaleString()}${unit}` : "\u00a0"}</small>
                </Link>
              </li>
            );
          })}
        </ul>
        <div className="rsf-z">
          <ul>
            {ZEN_SPINES.map(([k, name, bg, ink, h]) => (
              <li key={k} style={{ "--b": bg, "--f": ink, "--p": h } as React.CSSProperties}>
                <Link href={`/zenshuu/${k}`} {...go}>{name}</Link>
              </li>
            ))}
          </ul>
          <p><b>作家の全集</b><small>{ZEN_SPINES.length}種</small></p>
        </div>
      </div>
    </div>
  );
}
