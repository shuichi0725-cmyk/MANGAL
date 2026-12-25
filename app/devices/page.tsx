import Link from "next/link";
import type { Metadata } from "next";
import { Crumb } from "@/components/nx/CornerParts";
import { Cv } from "@/components/nx/parts";
import { slim } from "@/lib/corner";
import { loadColorEditions } from "@/lib/cornerData";

/**
 * /devices = 電子書籍(漫画)を読むのにおすすめの端末(2026-11-24 ユーザ指示「電子書籍を読むのにおすすめのデバイスコーナー。
 *   この二つは私が使っているがとてもよい」)。 ★感想はユーザ(運営者)本人の言葉が芯 = 他サイトに無い価値。勝手に盛らない。
 * ★料金は書かない([[feedback_no_static_prices]])。 PR表記必須。 商品写真とリンクは Creators API getItems(2026-11-24)の
 *   images.primary.large / detailPageURL(tag 付き)をそのまま使う。
 * 仕様と寸法はメーカーの公式ページで確かめた(2026-12-25): apple.com/jp/ipad-mini/specs ・ onyxboox.com/boox_gocolor7g2 ・ shop.boox.com。
 * 端末を足す時は DEVICES に1件足す(運営者が実際に使ったものだけ)。 同じ縮尺の絵にも出すなら SCALE にも足す。
 * 形は 2026-12-25 見直し案 17A = 上に同じ縮尺の絵、下に2台を並べて比べる。
 */
type Device = {
  id: string;
  /** どんな時に向くか */
  use: string;
  name: string;
  kind: string;
  img: string;
  href: string;
  voice: string[];
  good: string[];
  weak: string[];
  spec: string[];
};

const DEVICES: Device[] = [
  {
    id: "ipad-mini",
    use: "寝る前・暗い部屋で / カラー漫画",
    name: "Apple iPad mini(A20 Pro)",
    kind: "8.5インチ 有機EL タブレット",
    img: "https://m.media-amazon.com/images/I/41WCLGzfzFL._SL500_.jpg",
    href: "https://www.amazon.co.jp/dp/B0HPC6RSC9?tag=mangal08-22&linkCode=ogi&th=1&psc=1",
    voice: [
      "普段使いはもちろん、ベッドで部屋を暗くして読むのに、今まで使った中で一番優れていました。",
      "有機ELでバックライトが無いからか、文字が読める明るさまで下げた時に一番まぶしくありません。",
    ],
    good: [
      "暗い部屋で明るさを絞っても読みやすい(運営者の実感)",
      "有機ELで色があざやか = カラー漫画・カラー版がきれい",
      "片手で持てる大きさ(約195×133×5.4mm)",
      "Kindle・楽天Kobo・BookLive! など、どのストアのアプリも入る",
      "耐水・防塵(IP67)= お風呂やキッチンでも安心",
    ],
    weak: ["見開きを実寸で読むには画面が小さめ"],
    spec: ["8.5インチ Super Retina XDR(有機EL)", "A20 Pro チップ", "容量 128GB〜", "USB-C", "Wi-Fi 7"],
  },
  {
    id: "boox-go-color-7",
    use: "外出先・明るい所で / 電池を気にせず",
    name: "BOOX Go Color 7 Gen II",
    kind: "7インチ カラー電子ペーパー端末",
    img: "https://m.media-amazon.com/images/I/4121CNawZnL._SL500_.jpg",
    href: "https://www.amazon.co.jp/dp/B0F58ZHCX2?tag=mangal08-22&linkCode=ogi&th=1&psc=1",
    voice: [
      "電池持ちがとても良く、持ち歩くのに軽い。明るい所で見やすいです。",
      "暗い所ではバックライト(フロントライト)でかなり明るくなるので読めますが、目が疲れます。",
    ],
    good: [
      "電池持ちがとても良い(運営者の実感)",
      "軽くて持ち歩きやすい(約156×137×6.4mm)",
      "光を反射して見る電子ペーパーなので、明るい所・屋外で見やすい",
      "カラー表示(白黒300ppi・カラー150ppi)= カラー表紙・カラー版も色つきで",
      "中身は Android = Kindle 以外の電子書籍ストアのアプリも入る(Kindle 端末との大きな違い)",
    ],
    weak: [
      "暗い所はライトで読めるが目が疲れる(運営者の実感)",
      "ページをめくる時の表示の切り替えが液晶より遅い",
    ],
    spec: ["7インチ Kaleido 3(カラー電子ペーパー)", "白黒300ppi / カラー150ppi", "Android", "容量 64GB(microSDで足せる)", "専用ペン対応(別売り・筆圧4096段階)"],
  },
];

/** 同じ縮尺の絵。 大きさは mm = [幅, 高さ]。 端末の本体は公式ページの寸法、画面は公式の画素数÷画素密度×25.4。
 *    iPad mini = 195.3×132.6mm ・ 2316×1512(326ppi) / BOOX = 156×137mm ・ 1680×1264(300ppi)
 *  単行本は少年漫画の新書判のおよその大きさ。 page = 画面に、単行本と同じ縦横の比の頁を収めた時の大きさ */
const SCALE: { name: string; sub: string; id?: string; look?: string; body?: [number, number]; screen?: [number, number]; page: [number, number] }[] = [
  { name: "単行本", sub: "少年漫画など", page: [113, 176] },
  { name: "iPad mini", sub: "8.5インチ", id: "ipad-mini", look: "c-pd", body: [132.6, 195.3], screen: [117.8, 180.4], page: [115.8, 180.4] },
  { name: "BOOX Go Color 7", sub: "7インチ", id: "boox-go-color-7", look: "c-bx", body: [137, 156], screen: [107, 142.2], page: [91.3, 142.2] },
];
/** 絵の中の漫画(カラー版の1巻の表紙)。 書影は作品の頁へのリンクと一緒に載せる決まり(/terms の3) */
const SAMPLE = { slug: "boku-no-hero-academia", title: "僕のヒーローアカデミア" };

export const metadata: Metadata = {
  alternates: { canonical: "/devices" },
  title: "電子書籍(漫画)を読むのにおすすめの端末 — iPad mini と BOOX Go Color 7",
  description:
    "MANGAL の運営者が実際に使っている、電子書籍・漫画を読むのにおすすめの端末を紹介します。" +
    "暗い部屋でもまぶしくない有機ELの iPad mini と、電池持ちが良く明るい所で見やすいカラー電子ペーパーの BOOX Go Color 7 Gen II。良い所も弱点も正直に。",
};

const mm = ([w, h]: [number, number]) => ({ "--w": w, "--h": h }) as React.CSSProperties;

export default function DevicesPage() {
  const cover = slim(loadColorEditions()[SAMPLE.slug]?.c);
  return (
    <div className="nx">
      <header className="ph">
        <p className="yo"><b className="c-pra">PR</b>このページには Amazon アソシエイトのリンクが含まれます。リンクから購入されると MANGAL に紹介料が入ります。</p>
        <h1>電子書籍を読むのにおすすめの端末</h1>
        <p className="le">MANGAL の運営者が実際に使って「とても良い」と感じた端末だけを載せています。感想は運営者本人のものです。</p>
      </header>

      <section className="se t">
        <h2>漫画の1ページが、どの大きさで見えるか</h2>
        <div className="c-dv">
          <div>
            {SCALE.map((d) => {
              const page = <i className="c-mm" style={mm(d.page)}><Cv c={cover} t={SAMPLE.title} eager /></i>;
              const fig = (
                <>
                  {d.body && d.screen ? <span className={`c-mm ${d.look}`} style={mm(d.body)}><i className="c-mm c-sc" style={mm(d.screen)}>{page}</i></span> : page}
                  <span className="c-dc"><b>{d.name}</b><small>{d.sub}</small></span>
                </>
              );
              return d.id ? <a key={d.name} href={`#${d.id}`}>{fig}</a> : <div key={d.name}>{fig}</div>;
            })}
          </div>
        </div>
        <p className="note">3つとも同じ縮尺です(端末はメーカー公式の寸法、単行本はおよその大きさ)。 絵の中の漫画は『<Link href={`/manga/${SAMPLE.slug}`}>{SAMPLE.title}</Link>』のカラー版です。</p>
      </section>

      <section className="se">
        <div className="c-cds c-pair">
          {DEVICES.map((d) => (
            <article key={d.id} id={d.id} className="c-cd">
              <div className="c-hd">
                <a href={d.href} target="_blank" rel="nofollow sponsored noopener" aria-label={`${d.name} をAmazonで見る`}>
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img src={d.img} width={500} height={500} alt={d.name} loading="lazy" className="bg-white" />
                </a>
                <div>
                  <small>{d.use}</small>
                  <h2>{d.name}</h2>
                  <small>{d.kind}</small>
                </div>
              </div>
              <div className="c-q">
                <small>運営者の感想</small>
                {d.voice.map((v) => <p key={v}>{v}</p>)}
              </div>
              <div>
                <h3>弱点</h3>
                <ul className="c-ul c-weak">{d.weak.map((t) => <li key={t}>{t}</li>)}</ul>
              </div>
              <a href={d.href} target="_blank" rel="nofollow sponsored noopener" className="b p">Amazon で見る</a>
              <div>
                <h3>良い所</h3>
                <ul className="c-ul">{d.good.map((t) => <li key={t}>{t}</li>)}</ul>
              </div>
              <div>
                <h3>主な仕様</h3>
                <p>{d.spec.join(" ・ ")}</p>
              </div>
            </article>
          ))}
        </div>
        <p className="note">価格は変わるため載せていません。最新の価格・在庫・容量や色の選択肢は Amazon の商品ページでご確認ください。</p>
        <p className="tx"><Link href="/service">読み放題・聴き放題のサービスは「Amazonのサービス」へ →</Link></p>
      </section>
      <Crumb>読書端末</Crumb>
    </div>
  );
}
