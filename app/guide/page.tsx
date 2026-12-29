import type { Metadata } from "next";
import Link from "next/link";
import { GUIDE_COMPASS, SEARCH_ANIM } from "./body";
import GuideOpen from "./GuideOpen";
import "./guide.css";

// ★使い方 = 上は「やりたいこと」から引く問いと答え(2026-12-25 見直し案 16A)、下は羅針盤のくわしい説明(2026-11-03 ユーザ裁定の、写真と軽いアニメの静的頁)。
//   ★飛び先 #search・#filter・#compass は、検索・羅針盤・/about から使われている = 名前を変えない。
//   ★画面の形を変えたら、写真(public/guide/)と文も直す。
export const metadata: Metadata = {
  alternates: { canonical: "/guide" },
  title: "使い方 — 検索と羅針盤",
  description:
    "MANGAL の使い方。題名がわかる時・話だけ覚えている時・条件で絞りたい時の検索、次の一冊を探す羅針盤、" +
    "昔の雑誌や年から思い出す本棚、作者の年表、新刊の見のがしを防ぐ本棚の使い方を、写真と動く図で説明します。",
};

type Mark = [left: number, top: number, width: number, height: number, side?: string];
/** 画面の写真 + 番号の枠(%)。 番号の説明は cap */
function Shot({ src, h, alt, marks, cap }: { src: string; h: number; alt: string; marks: Mark[]; cap: string }) {
  return (
    <figure>
      <div className="shot">
        <img src={`/guide/${src}.jpg?v=20261225`} width={640} height={h} loading="lazy" decoding="async" alt={alt} className="not-a-cover" />
        {marks.map(([l, t, w, x, side], i) => (
          <div key={i} className={`mark${side ? ` ${side}` : ""}`} style={{ left: `${l}%`, top: `${t}%`, width: `${w}%`, height: `${x}%` }}><b>{i + 1}</b></div>
        ))}
      </div>
      <figcaption className="cap">{cap}</figcaption>
    </figure>
  );
}
const Html = ({ html }: { html: string }) => <div dangerouslySetInnerHTML={{ __html: html }} />;

/** 組み合わせの例 = 押すと、その条件で開く */
const MIX: [tags: string[], what: string, href: string][] = [
  [["完結", "21巻以上", "スポーツ"], "長く一気に読めるスポーツ漫画", "/browse?status=completed&volume=21%2B&genre=sports"],
  [["1巻のみ", "恋愛"], "1冊で終わる恋の話", "/browse?volume=1&genre=romance"],
  [["グルメ", "お仕事"], "料理の仕事の話", `/browse?genre=gourmet&theme=${encodeURIComponent("お仕事")}`],
];
const CORNERS: [string, string][] = [["日替わり特集", "/tokushu"], ["カラー版", "/color-manga"], ["合本", "/gappon"], ["愛蔵版・完全版", "/aizouban"], ["特装版・限定版", "/tokusouban"], ["画集", "/art-books"], ["全集", "/zenshuu/mizuki"], ["なんでもランキング", "/rankings"], ["今日の一冊", "/sansedai-archive"], ["AI書評家リーグ", "/column-ai-league"], ["アニメの原作", "/anime"], ["おすすめの読書端末", "/devices"]];

export default function GuidePage() {
  return (
    <div className="gd">
      <GuideOpen />
      <div className="wrap">
        <h1>使い方</h1>
        <p className="lead">やりたいことを選んでください。</p>

        <div className="qa">
          <details id="search">
            <summary>題名か作者がわかる</summary>
            <div className="ans">
              <div>
                <p>どのページでも、上の検索窓に、題名・よみ・ローマ字・作者のどれかを入れます。途中まででも、ひらがなでもかまいません。</p>
                <div className="kw"><span>のだめ</span><span>nodame</span><span>二ノ宮</span><span>ノダメ</span></div>
                <p className="cap">どれでも『のだめカンタービレ』が出ます</p>
                <p className="tip">出ない時は、言葉を短くするか、のばし棒(ー)を抜いてみてください。</p>
              </div>
              <Html html={SEARCH_ANIM} />
              <p className="go"><Link href="/browse">検索をひらく</Link></p>
            </div>
          </details>

          <details id="words">
            <summary>題名を忘れた。話だけ覚えている</summary>
            <div className="ans">
              <div>
                <p>検索の窓に、覚えている言葉を2つ、間をあけて入れます。題名に無い言葉でも、紹介文の中から探します。</p>
                <p className="tip">出てこない時は、言葉を1つに減らすか、別の言い方にしてみてください。</p>
              </div>
              <Shot src="words" h={676} alt="「碁盤 霊」で探した画面" marks={[[3.1, 1.9, 93.8, 15, "e u"], [33, 76.4, 46.6, 6.3]]} cap="① 言葉を2つ入れる ② 当たった言葉は光ります" />
              <p className="go"><Link href={`/browse?q=${encodeURIComponent("碁盤 霊")}`}>「碁盤 霊」で探してみる</Link></p>
            </div>
          </details>

          <details id="filter">
            <summary>完結・巻数・ジャンルなどの条件で探したい</summary>
            <div className="ans">
              <div>
                <p>検索の窓の下にならんだ札を押すと、条件を選べます。いくつでも重ねられます。</p>
                <p>「ほかの条件」を押すと、出版社・雑誌・作者・アニメ化・受賞まで、全部の条件がならびます。パソコンでは、いつも左に出ています。</p>
                <div className="recipe">
                  <div className="rh">組み合わせの例(押すと開きます)</div>
                  {MIX.map(([tags, what, href]) => <Link key={href} href={href}>{tags.map((t) => <span key={t}>{t}</span>)}<em>{what}</em></Link>)}
                </div>
                <p className="tip"><b>札の重なり方:</b> ジャンルと要素は「全部持っている作品」(音楽+コメディ=両方ある作品)。分野・巻数・連載・出版社は「どれか」(少年+青年=どちらか)です。</p>
                <table className="ftab">
                  <tbody>
                    <tr><th>分野</th><td>少年・少女・青年・女性・児童</td></tr>
                    <tr><th>ジャンル</th><td>アクション・恋愛・ミステリー・グルメなど32種</td></tr>
                    <tr><th>要素</th><td>バンド・料理・成長など、ジャンルより細かい特徴</td></tr>
                    <tr><th>巻数</th><td>1巻のみから、21巻以上まで</td></tr>
                    <tr><th>始まった年</th><td>1巻が出た年代と年</td></tr>
                    <tr><th>連載</th><td>完結・連載中・休載</td></tr>
                    <tr><th>ほかの条件</th><td>アニメ化・受賞・出版社・連載誌・著者・並び順</td></tr>
                  </tbody>
                </table>
              </div>
              <Shot src="cond" h={656} alt="条件の札で「巻数」を開いた画面" marks={[[1, 17.8, 97.9, 13.5, "e"], [6.2, 34.5, 87.7, 22.8]]} cap="① 条件の札。横に動かすと続きがあり、選んだ物は黄緑に変わります ② 数字は、押した時に残る作品の数" />
              <p className="go"><Link href="/browse">検索をひらく</Link></p>
            </div>
          </details>

          <details id="next" className="r">
            <summary>次に読む本が決まらない</summary>
            <div className="ans one">
              <p>羅針盤を開くと、真ん中の1冊と、つながりのある漫画が、まわりに集まります。赤い「針にまかせる」を押すだけでも、次の1冊まで案内します。</p>
              <p className="go"><Link href="/compass" className="cp">羅針盤をひらく</Link><a href="#compass">くわしい使い方を見る</a></p>
            </div>
          </details>

          <details id="years">
            <summary>昔読んでいた漫画を思い出したい</summary>
            <div className="ans">
              <div>
                <p>雑誌のページで年を動かすと、その年に単行本が出ていた漫画の本棚が出ます。「何歳のころ?」に生まれた年を入れると、歳でも選べます(入れた年は、その端末の中だけで使います)。</p>
                <p>雑誌を覚えていない時は、年のページへ。その年に始まった漫画と、いちばん長く続いた漫画が見られます。</p>
              </div>
              <Shot src="mag" h={771} alt="週刊少年ジャンプの、1995年の本棚" marks={[[3.1, 22.5, 93.8, 17.4, "e"], [17.6, 41.3, 25.6, 9.8], [3.1, 63.1, 93.8, 27.1, "e"]]} cap="① 指で動かすと、年が変わります ② 歳で選びます ③ その年に単行本が出ていた漫画" />
              <p className="go"><Link href="/magazine">雑誌を選ぶ</Link><Link href="/year">年を選ぶ</Link></p>
            </div>
          </details>

          <details id="author">
            <summary>同じ作者の漫画を知りたい</summary>
            <div className="ans">
              <div>
                <p>作品のページで作者の名前を押すと、その人の漫画が、始まった年の順にならびます。気になる表紙を押すと、下にどんな話かが出ます。</p>
              </div>
              <Shot src="author" h={973} alt="高橋留美子の作品の年表" marks={[[3.1, 4.9, 93.8, 63.2, "e"], [1, 66.2, 97.9, 33.1, "e"]]} cap="① 表紙の下の線は、単行本が出ていた年数です ② 押した作品が、ここに出ます" />
              <p className="go"><Link href="/authors">著者を五十音で探す</Link></p>
            </div>
          </details>

          <details id="new">
            <summary>新しい巻を見のがしたくない</summary>
            <div className="ans">
              <div>
                <p>読んでいる漫画のページで「しまう」を押すと、本棚に入ります。新しい巻が出ると、本棚と、新刊のページの「本棚の続き」でわかります。</p>
              </div>
              <Shot src="new" h={689} alt="新刊のページ" marks={[[1, 1.9, 97.9, 28.6, "e u"], [27, 31.9, 24.5, 11], [61, 48.3, 35.9, 10]]} cap="① 日を選びます。棒が高い日ほど、多く出ます ② 1巻だけ・分野などでしぼれます ③ 前の日・次の日へ" />
              <p className="go"><Link href="/shinkan">今日の新刊を見る</Link><Link href="/shelf">本棚をひらく</Link></p>
            </div>
          </details>

          <details id="work">
            <summary>作品のページの見かた</summary>
            <div className="ans">
              <div>
                <p>真ん中が、いま選んでいる巻です。下へ動かすと、あらすじ・全部の巻・つながりのある漫画がならびます。</p>
                <p>読み終えた巻に印を付けておくと、次に開いた時は、続きの巻から始まります。</p>
                <p className="tip">表紙の下の帯とボタンは、Amazon の Kindle版と紙の本へのリンクです([PR])。</p>
              </div>
              <Shot src="work" h={783} alt="『ONE PIECE』のページ" marks={[[81.7, 30.8, 17.3, 55.9], [53.6, 89, 30.1, 8.8], [3.1, 14.4, 20, 6.7, "e"], [71.5, 1, 14.9, 11.6, "u"]]} cap="① 横に動かすと、ほかの巻が出ます ② 全部の巻がならぶ所へ ③ 作者の年表へ ④ 本棚に入れます" />
              <p className="go"><Link href="/manga/one-piece">『ONE PIECE』のページを見る</Link></p>
            </div>
          </details>

          <details id="list">
            <summary>たくさんの漫画を、並べかえて見たい</summary>
            <div className="ans">
              <div>
                <p>一覧表は、全部の漫画を1行ずつならべた表です。見出しを押すと、その順に並び替わります。もう一度押すと、逆の順になります。</p>
              </div>
              <Shot src="list" h={492} alt="一覧表" marks={[[3.1, 2.7, 93.8, 15.1, "e u"]]} cap="① 題名・始まった年・巻数・連載の見出し" />
              <p className="go"><Link href="/list">一覧表をひらく</Link></p>
            </div>
          </details>

          <details id="corner">
            <summary>特集や、カラー版・合本・愛蔵版から選びたい</summary>
            <div className="ans one">
              <p>右上の「メニュー」に、今日の読みものと、いつもの本屋に無い棚がならんでいます。</p>
              <p className="ln">{CORNERS.map(([t, h]) => <Link key={h} href={h}>{t}</Link>)}</p>
            </div>
          </details>
        </div>

        <Html html={GUIDE_COMPASS} />
        <p className="foot"><Link href="/about">MANGAL について(サイトの目的・データの出どころ)</Link><Link href="/contact">お問い合わせ</Link></p>
      </div>
    </div>
  );
}
