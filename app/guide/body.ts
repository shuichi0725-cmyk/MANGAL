// 使い方(/guide)の本文。 静的な HTML(見本 2026-11-03 から生成)。 写真 = public/guide/*.jpg(本番画面をスマホ幅で撮影)
// ★写真を撮り直したら注記の枠(.mark の %)も一緒に直す。
export const GUIDE_BODY = `

<h1>使い方</h1>
<p class="lead">MANGAL で次の一冊を見つける2つの方法。題名がわかっている時は「検索」、決まっていない時は「羅針盤」。</p>
<nav class="toc"><a href="#search">🔍 検索</a><a href="#compass" class="cp">🧭 羅針盤</a></nav>

<!-- ───────── 検索 ───────── -->
<section id="search">
<h2><svg viewBox="0 0 24 24" fill="none" stroke="#d9f843" stroke-width="2"><circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/></svg>検索</h2>
<p class="sec-lead">題名・よみがな・ローマ字・作者名のどれでも探せます。</p>

<div class="step">
<h3><span class="num">1</span>検索の窓に入れて「検索」</h3>
<p>トップページの窓か、上の「検索」から。ひらがなでも、ローマ字でもかまいません。</p>
<div class="stage s-anim"><span class="anim-label">ANIMATION</span>
  <div class="s-box"><div class="s-input"><span class="pr">mangal&gt;</span><span class="s-type">のだめ</span><span class="s-caret"></span></div><div class="s-btn">検索</div></div>
  <div class="s-hand"></div>
  <div class="s-res">
    <div class="s-card"><div class="s-cov" style="background:linear-gradient(135deg,#e85d3b,#f6d34a)"></div><div><div class="t">のだめカンタービレ</div><div class="a">二ノ宮知子 2002〜2010 完結</div></div></div>
    <div class="s-card"><div class="s-cov" style="background:linear-gradient(135deg,#3b7be8,#9ad1f5)"></div><div><div class="t">○○○○○</div><div class="a">作者名 2016〜2017 完結</div></div></div>
    <div class="s-card"><div class="s-cov" style="background:linear-gradient(135deg,#8a3be8,#f59ad1)"></div><div><div class="t">○○○○○○</div><div class="a">作者名 2015〜2022 完結</div></div></div>
  </div>
</div>
<div class="kw"><span>のだめ</span><span>nodame</span><span>二ノ宮</span><span>ノダメ</span></div>
<p class="cap">↑ どれでも同じ作品が出ます</p>
</div>

<div class="step">
<h3><span class="num">2</span>カテゴリで1回しぼる</h3>
<p>検索のあとに、カテゴリ(アニメ化・完結・連載中・少年・女性…)を押すと、1回で結果がしぼれます。もっと細かい条件は次の「フィルター」で。</p>
<div class="shot"><img src="/guide/browse.jpg" width="640" height="668" loading="lazy" decoding="async" alt="検索の画面"><div class="mark" style="left:2.8%;top:21.9%;width:94.4%;height:11.6%"><b>1</b></div><div class="mark" style="left:3.7%;top:46.6%;width:92.6%;height:34.7%"><b>2</b></div><div class="mark" style="left:3.7%;top:87.5%;width:92.6%;height:9.4%"><b>3</b></div></div>
<p class="cap">① 検索の窓 ② カテゴリ(数字はその件数) ③ フィルター</p>
</div>

<div class="step" id="filter">
<h3><span class="num">3</span>フィルターで細かく絞る</h3>
<p>カテゴリの下の「⚙ フィルターで絞り込む」を押すと、条件の札がならんだ画面が開きます。札を押すたびに結果が絞られ、いちばん下のボタンの数字がすぐ変わります。</p>
<div class="shot"><img src="/guide/f1.jpg" width="640" height="1381" loading="lazy" decoding="async" alt="フィルターの画面"><div class="mark" style="left:3.9%;top:9.2%;width:92.1%;height:8.2%"><b>1</b></div><div class="mark" style="left:54.0%;top:43.5%;width:18.9%;height:3.7%"><b>2</b></div><div class="mark" style="left:65.9%;top:23.0%;width:20.9%;height:3.4%"><b>3</b></div><div class="mark" style="left:4.9%;top:64.8%;width:90.1%;height:3.9%"><b>4</b></div><div class="mark" style="left:3.9%;top:92.7%;width:92.1%;height:5.5%"><b>5</b></div></div>
<p class="cap">① 選んでいる条件(×で1つずつ外す・「条件をリセット」で全部) ② 選んだ札は光る ③ 札の数字 = いまの条件に足した時に残る作品数 ④ 要素・出版社・連載誌・著者は押すと開く ⑤ 押すと一覧にもどる</p>
<table class="ftab">
<tr><th>種類</th><td>アニメ化作品のみ・受賞作品のみ</td></tr>
<tr><th>連載状態</th><td>完結・連載中・休載</td></tr>
<tr><th>巻数</th><td>1巻のみ / 2〜5巻 / 6〜10巻 / 11〜15巻 / 16〜20巻 / 21巻以上</td></tr>
<tr><th>分野</th><td>少年・少女・青年・女性・児童</td></tr>
<tr><th>ジャンル</th><td>アクション・恋愛・ミステリー・グルメ など32種</td></tr>
<tr><th>創刊</th><td>1巻が出た年代</td></tr>
<tr><th>要素</th><td>バンド・料理・成長 など、ジャンルより細かい特徴</td></tr>
<tr><th>出版社・連載誌・著者</th><td>名前の一覧から選ぶ(著者は五十音)</td></tr>
<tr><th>並び順</th><td>標準・年代(新しい順/古い順)・タイトル五十音・巻数の多い順</td></tr>
</table>
<div class="tip"><b>札の重なり方:</b> ジャンルと要素は「ぜんぶ持っている作品」にしぼります(音楽+コメディ = 両方ある作品)。連載状態・巻数・分野・出版社は「どれか」です(少年+青年 = どちらか)。数字が 0 の札は薄く表示されます。</div>
</div>

<div class="step">
<h3><span class="num">4</span>要素で「こういうの」を探す</h3>
<p>ジャンルだけでは広すぎる時は「要素」を開きます。いまの条件の中で多い順にならぶので、そのまま「この中にどんな話があるか」の目次にもなります。</p>
<div class="shot"><img src="/guide/f2.jpg?v=20261109" width="640" height="617" loading="lazy" decoding="async" alt="要素を開いたところ"><div class="mark" style="left:4.0%;top:3.1%;width:92.0%;height:8.9%"><b>1</b></div><div class="mark" style="left:4.0%;top:14.1%;width:19.7%;height:7.8%"><b>2</b></div></div>
<p class="cap">完結 × 音楽 で絞った後に要素を開いたところ。① 押すと開く ② バンド・アイドル・クラシック音楽…から選べる</p>
<div class="recipe">
<div class="rh">組み合わせの例</div>
<div><span>完結</span><span>21巻以上</span><span>スポーツ</span><em>→ 長く一気に読める完結スポーツ</em></div>
<div><span>1巻のみ</span><span>恋愛</span><em>→ 1冊で終わる恋の話</em></div>
<div><span>ジャンル:グルメ</span><span>要素:お仕事</span><em>→ 料理の仕事もの</em></div>
</div>
<div class="tip">絞った結果の画面の「共有」を押すと、その条件のまま友だちに送れます。</div>
</div>

<div class="step">
<h3><span class="num">5</span>一覧表で並べかえる</h3>
<p>全作品を表で見たい時は ≡メニューの「一覧表」。人気順・50音順・開始年・巻数で並べかえられ、同じフィルターも使えます。</p>
<div class="tip">うまく出ない時: 「の」「ノ」の違いや、のばし棒(ー)を抜いて試してください。</div>
</div>
<a class="cta" href="/browse">検索をひらく ›</a>
</section>

<!-- ───────── 羅針盤 ───────── -->
<section id="compass" class="cpsec">
<h2><svg viewBox="0 0 24 24" fill="none" stroke="#ff5a5a" stroke-width="2"><circle cx="12" cy="12" r="9"/><path class="needle" d="M15.5 8.5l-2 5-5 2 2-5z"/></svg>羅針盤</h2>
<p class="sec-lead">真ん中に1冊置くと、つながりのある漫画がまわりに集まります。作者・雑誌・年・ジャンル・要素をたどって、次の本へ進む道具です。読みたい本が決まっていない時に。</p>

<div class="step">
<h3><span class="num">1</span>ひらく</h3>
<p>この赤い針のマークが入口です。作品ページから開くと、その本が真ん中に来ます。</p>
<div class="ways">
  <div class="way"><span class="cicon"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="9"/><path class="needle" d="M15.5 8.5l-2 5-5 2 2-5z"/></svg></span><br>上の<br>「羅針盤」</div>
  <div class="way"><span class="cicon"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="9"/><path class="needle" d="M15.5 8.5l-2 5-5 2 2-5z"/></svg></span><br>作品ページの<br>赤い枠</div>
  <div class="way"><span class="cicon"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="9"/><path class="needle" d="M15.5 8.5l-2 5-5 2 2-5z"/></svg></span><br>トップページ</div>
</div>
<p class="cap">題名で検索した結果の下と、≡メニューからも開けます。</p>
</div>

<div class="step">
<h3><span class="num">2</span>画面の見かた</h3>
<div class="shot"><img src="/guide/main.jpg?v=20261225" width="640" height="1090" loading="lazy" decoding="async" alt="羅針盤の画面"><div class="mark" style="left:38.4%;top:30.5%;width:23.3%;height:18.9%"><b>1</b></div><div class="mark" style="left:69.2%;top:8.4%;width:28.9%;height:15.5%"><b>2</b></div><div class="mark u" style="left:11.3%;top:0.6%;width:34.1%;height:6.8%"><b>3</b></div><div class="mark e" style="left:1.5%;top:71.8%;width:36.0%;height:7.4%"><b>4</b></div><div class="mark e" style="left:1.0%;top:79.0%;width:97.9%;height:20.4%"><b>5</b></div></div>
<p class="cap">① 真ん中の本 ② まわりの束(つながりのある本が重なっています。札は、つながりの種類・冊数・名前) ③ 旅路(たどってきた本) ④ 針にまかせる ⑤ 真ん中の本がどんな話か</p>
<div class="legend">
  <div><i style="background:var(--c-author)"></i>同じ作者</div>
  <div><i style="background:var(--c-mag)"></i>同じ雑誌</div>
  <div><i style="background:var(--c-year)"></i>同じ年に開始</div>
  <div><i style="background:var(--c-genre)"></i>ジャンル</div>
  <div><i style="background:var(--c-theme)"></i>要素(料理・成長…)</div>
  <div><i style="background:var(--accent)"></i>ジャンルが近い</div>
  <div><i style="background:var(--c-simel)"></i>要素が近い</div>
</div>
</div>

<div class="step">
<h3><span class="num">3</span>束を押すと、本が広がる</h3>
<p>気になる束を押すと、その仲間の本がまわりに広がります。多い時は何回かに分けて出るので、「次の◯冊」を押すか、真ん中の輪を指で回すと、別の本に替わります。</p>
<div class="shot"><img src="/guide/c3.jpg?v=20261225" width="640" height="1090" loading="lazy" decoding="async" alt="束を広げたところ"><div class="mark e" style="left:1.5%;top:69.6%;width:22.3%;height:7.4%"><b>1</b></div><div class="mark" style="left:23.4%;top:69.6%;width:15.4%;height:7.4%"><b>2</b></div><div class="mark" style="left:38.2%;top:69.6%;width:19.1%;height:7.4%"><b>3</b></div><div class="mark" style="left:71.9%;top:69.6%;width:26.5%;height:7.4%"><b>4</b></div><div class="mark" style="left:41.9%;top:45.8%;width:16.2%;height:4.8%"><b>5</b></div></div>
<p class="cap">① 閉じる(束にもどる) ② 絞る ③ 年の順(始まった年の古い順にならべる) ④ 次の本を出す ⑤ いま何回目か</p>
</div>

<div class="step">
<h3><span class="num">4</span>1冊選んで、もう1回で進む</h3>
<p>広がった本を1回押すと、大きくなって、下に話の中身が出ます。気になったら「この本を真ん中に」(その本をもう1回押しても同じ)。その本が真ん中に来て、新しい束が集まります。</p>
<div class="shot"><img src="/guide/c8.jpg?v=20261225" width="640" height="1090" loading="lazy" decoding="async" alt="本を選んだところ"><div class="mark" style="left:27.2%;top:14.0%;width:26.8%;height:21.7%"><b>1</b></div><div class="mark e" style="left:1.5%;top:68.7%;width:39.7%;height:7.4%"><b>2</b></div><div class="mark e" style="left:2.6%;top:84.4%;width:94.9%;height:3.8%"><b>3</b></div></div>
<p class="cap">① 選んだ本 ② 押すと、この本が真ん中に来る ③ 真ん中の本と同じところ</p>
<div class="stage c-anim"><span class="anim-label">ANIMATION</span>
  <div class="c-path"><i style="background:linear-gradient(135deg,#e85d3b,#f6d34a)"></i><i class="p2" style="background:linear-gradient(135deg,#3b7be8,#9ad1f5)"></i><span class="dots">…</span></div>
  <div class="ring">
    <div class="thr" style="width:120px;transform:rotate(-90deg);background:var(--c-author)"></div>
    <div class="thr" style="width:120px;transform:rotate(-30deg);background:var(--c-author)"></div>
    <div class="thr" style="width:120px;transform:rotate(30deg);background:var(--c-author)"></div>
    <div class="thr" style="width:120px;transform:rotate(90deg);background:var(--c-author)"></div>
    <div class="thr" style="width:120px;transform:rotate(150deg);background:var(--c-author)"></div>
    <div class="thr" style="width:120px;transform:rotate(210deg);background:var(--c-author)"></div>
    <div class="bk" style="top:calc(48% - 120px);background:linear-gradient(135deg,#d64,#fb5)"></div>
    <div class="bk" style="left:calc(50% + 104px);top:calc(48% - 60px);background:linear-gradient(135deg,#2a8,#9e6)"></div>
    <div class="bk" style="left:calc(50% + 104px);top:calc(48% + 60px);background:linear-gradient(135deg,#c73,#fc8)"></div>
    <div class="bk" style="top:calc(48% + 120px);background:linear-gradient(135deg,#63c,#c9f)"></div>
    <div class="bk" style="left:calc(50% - 104px);top:calc(48% + 60px);background:linear-gradient(135deg,#27c,#8cf)"></div>
  </div>
  <!-- 押される本(左上=作者) -->
  <div class="bk target" style="left:calc(50% - 104px);top:calc(48% - 60px);--tx:104px;--ty:60px;background:linear-gradient(135deg,#3b7be8,#9ad1f5)"></div>
  <div class="dl"></div>
  <div class="dl"></div>
  <div class="dl"></div>
  <div class="bk center" style="background:linear-gradient(135deg,#e85d3b,#f6d34a)"></div>
  <div class="c-hand" style="left:calc(50% - 119px);top:calc(48% - 75px)"></div>
  <div class="ring2">
    <div class="thr" style="width:120px;transform:rotate(-60deg);background:var(--c-author)"></div>
    <div class="thr" style="width:120px;transform:rotate(0deg);background:var(--c-mag)"></div>
    <div class="thr" style="width:120px;transform:rotate(60deg);background:var(--c-year)"></div>
    <div class="thr" style="width:120px;transform:rotate(120deg);background:var(--c-theme)"></div>
    <div class="thr" style="width:120px;transform:rotate(180deg);background:var(--c-genre)"></div>
    <div class="bk" style="left:calc(50% + 60px);top:calc(48% - 104px);background:linear-gradient(135deg,#a33,#f77)"></div>
    <div class="bk" style="left:calc(50% + 120px);background:linear-gradient(135deg,#2a8,#9e6)"></div>
    <div class="bk" style="left:calc(50% + 60px);top:calc(48% + 104px);background:linear-gradient(135deg,#63c,#c9f)"></div>
    <div class="bk" style="left:calc(50% - 60px);top:calc(48% + 104px);background:linear-gradient(135deg,#27c,#8cf)"></div>
    <div class="bk" style="left:calc(50% - 120px);background:linear-gradient(135deg,#c73,#fc8)"></div>
  </div>
  <div class="c-sheet"><b>○○○○</b><br><span style="color:#aaa">どんな話かがここに出ます</span><br><span class="go">この本を真ん中に →</span></div>
  <div class="c-step"><span class="s1">① 広げた本を1回押す</span><span class="s3">③ 真ん中に来て、新しい束が集まる</span></div>
</div>
<p class="cap">進むたびに、上の旅路に本が1冊ずつ増えていきます。</p>
</div>

<div class="step">
<h3><span class="num">5</span>迷ったら「針にまかせる」</h3>
<p>赤い「針にまかせる」を押すと、針がくるくる回って束を1つ選び、その中の1冊まで見せてくれます。自分で選びたい時は、束の上を指でなぞってください。針が指についてきて、下に束の中身が見えます。指を離すと、その束が広がります。</p>
<div class="tip">パソコンでは、束にマウスを乗せると中身が見えます。矢印キーとEnterでも動かせます。</div>
</div>

<div class="step">
<h3><span class="num">6</span>真ん中を押すと、その本の紹介</h3>
<p>束がならんでいる時に真ん中の本を押すと、その本の紹介が<b>漫画の1ページ(コマ割り)</b>になって重なります。題名・作者・紹介文・巻数・ジャンル・要素がひと目でわかります。</p>
<div class="stage k-anim"><span class="anim-label">ANIMATION</span>
  <div class="k-path"><i style="background-image:url(https://thumbnail.image.rakuten.co.jp/@0_mall/book/cabinet/9681/9784063259681.jpg?_ex=120x120)"></i><span style="color:#888;font-size:11px">旅路</span></div>
  <div class="k-ring">
    <div class="thr" style="width:120px;transform:rotate(-90deg);background:var(--accent)"></div>
    <div class="thr" style="width:120px;transform:rotate(-30deg);background:var(--c-mag)"></div>
    <div class="thr" style="width:120px;transform:rotate(30deg);background:var(--c-genre)"></div>
    <div class="thr" style="width:120px;transform:rotate(90deg);background:var(--c-year)"></div>
    <div class="thr" style="width:120px;transform:rotate(150deg);background:var(--c-theme)"></div>
    <div class="thr" style="width:120px;transform:rotate(210deg);background:var(--c-author)"></div>
    <div class="bk" style="top:calc(48% - 120px);background:linear-gradient(135deg,#d64,#fb5)"></div>
    <div class="bk" style="left:calc(50% + 104px);top:calc(48% - 60px);background:linear-gradient(135deg,#2a8,#9e6)"></div>
    <div class="bk" style="left:calc(50% + 104px);top:calc(48% + 60px);background:linear-gradient(135deg,#c73,#fc8)"></div>
    <div class="bk" style="top:calc(48% + 120px);background:linear-gradient(135deg,#63c,#c9f)"></div>
    <div class="bk" style="left:calc(50% - 104px);top:calc(48% + 60px);background:linear-gradient(135deg,#27c,#8cf)"></div>
    <div class="bk" style="left:calc(50% - 104px);top:calc(48% - 60px);background:linear-gradient(135deg,#3b7be8,#9ad1f5)"></div>
    <div class="dl"></div>
    <div class="dl"></div>
    <div class="dl"></div>
    <div class="bk k-center" style="background-image:url(https://thumbnail.image.rakuten.co.jp/@0_mall/book/cabinet/9681/9784063259681.jpg?_ex=200x200)"></div>
  </div>
  <div class="k-hand"></div>
  <div class="k-wrap"><div class="k-page">
    <div class="ck ck-cov" style="--d:0s"><img src="https://thumbnail.image.rakuten.co.jp/@0_mall/book/cabinet/9681/9784063259681.jpg?_ex=400x400" alt=""></div>
    <div class="ck ck-title" style="--d:.15s"><div class="ck-t">のだめカンタービレ</div><div class="ck-kana">ノダメカンタービレ</div><div class="ck-auth">二ノ宮知子</div></div>
    <div class="ck ck-say" style="--d:.3s"><div class="ck-bubble">指揮者を志すエリート音大生が出会ったのは、料理も片付けもできないのに類まれなピアノを奏でる風変わりな少女。凸凹コンビが奏でる音楽ラブコメ。</div></div>
    <div class="ck ck-data" style="--d:.45s">
      <div class="ck-row"><b class="ck-years">2002〜2010 完結</b><b class="ck-vols">全25巻</b><span class="ck-stamp">アニメ化</span></div>
      <div class="ck-meta">講談社 ・ 女性</div>
      <div class="ck-tags"><span class="ck-tag g">コメディ</span><span class="ck-tag g">ギャグ</span><span class="ck-tag g">音楽</span><span class="ck-tag g">恋愛</span><span class="ck-tag g">ラブコメ</span><span class="ck-tag g">日常</span><span class="ck-tag">ミュージカル</span><span class="ck-tag">言葉の壁</span><span class="ck-tag">成長</span><span class="ck-tag">オタク文化</span><span class="ck-tag">クラシック音楽</span><span class="ck-tag">大学</span><span class="ck-tag">ツンデレ</span></div>
      <div class="ck-btns"><span class="dt">詳細 ›</span><span class="kd">Kindle</span><span class="az">Amazon</span><span class="cl">閉じる</span></div>
    </div>
  </div></div>
  <div class="k-step"><span class="s1">① 真ん中の本を押す</span><span class="s2">② その本の紹介がコマ割りで出る</span><span class="s3">③「閉じる」か外を押すと束にもどる</span></div>
</div>
<p class="cap">「詳細 ›」で作品ページへ。Kindle・Amazon で本を探せます。</p>
</div>

<div class="step">
<h3><span class="num">7</span>「絞る」と「ほかの入口」</h3>
<p>広がった本が多すぎる時は「絞る」。真ん中の本が持っているジャンルと要素の札が出るので、押すたびに本がしぼられます。いくつでも重ねられます。</p>
<div class="shot"><img src="/guide/c5.jpg?v=20261225" width="640" height="443" loading="lazy" decoding="async" alt="絞るところ"><div class="mark e" style="left:2.6%;top:31.8%;width:20.4%;height:17.8%"><b>1</b></div><div class="mark e" style="left:2.6%;top:77.0%;width:19.1%;height:17.8%"><b>2</b></div><div class="mark u" style="left:78.3%;top:4.7%;width:19.1%;height:17.0%"><b>3</b></div></div>
<p class="cap">① ジャンルの札 ② 要素の札(数字は、重ねた時に残る冊数) ③ 押すと本にもどる</p>
<p>真下の「ほかの入口」には、輪に入りきらなかったジャンルや要素などがまとまっています。押すと、その束が広がります。</p>
<div class="shot"><img src="/guide/c6.jpg?v=20261225" width="640" height="560" loading="lazy" decoding="async" alt="ほかの入口"><div class="mark e" style="left:2.6%;top:25.1%;width:94.9%;height:49.9%"><b>1</b></div><div class="mark e" style="left:2.6%;top:76.7%;width:94.9%;height:19.2%"><b>2</b></div></div>
<p class="cap">① 残りのジャンルと要素 ② ジャンルを組み替える</p>
</div>

<div class="step">
<h3><span class="num">8</span>ジャンルを組み替える</h3>
<p>真ん中の本のジャンルを<b>外したり足したり</b>して、似た本を探せます。たとえば「ギャグ」を外せば、笑いより音楽ドラマ寄りの、のだめに似た本が出ます。</p>
<div class="shot"><img src="/guide/c7.jpg?v=20261225" width="640" height="773" loading="lazy" decoding="async" alt="ジャンルを組み替える"><div class="mark e" style="left:2.6%;top:18.1%;width:94.9%;height:20.2%"><b>1</b></div><div class="mark e" style="left:2.6%;top:44.0%;width:94.9%;height:44.3%"><b>2</b></div><div class="mark e" style="left:1.0%;top:88.5%;width:97.9%;height:10.6%"><b>3</b></div></div>
<p class="cap">① この本のジャンル(押すと外れる) ② 足すジャンル ③ 押すと広がる(数字は当てはまる冊数)</p>
</div>

<div class="step">
<h3><span class="num">9</span>戻る・しまう・送る</h3>
<p>左上の「‹」か、何もないところを押すと、1つ前に戻ります。上の<b>旅路</b>の本を押すと、その本まで戻れます。気に入った本は「詳細」で作品ページへ。「しまう」を押すと本棚に入ります。</p>
<div class="tip">右上の<b>送るマーク</b>で、<b>たどってきた旅路ごと</b>友だちに送れます。受け取った人の画面にも同じ旅路がならび、最後の本から続きを旅できます。</div>
</div>

<dl class="faq">
<dt>まわりの本が毎回ちがうのは?</dt><dd>近い本ほど出やすい「くじ」で選んでいるからです。人気の順ではありません。開き直すと別の出会いがあります。</dd>
<dt>「近い154冊」の「近い」とは?</dt><dd>同じ雑誌や同じ年の本は何百冊もあるので、その中から真ん中の本とジャンルや要素が近い本だけを出しています。その冊数です。</dd>
<dt>「ジャンル」と「ジャンルが近い」のちがいは?</dt><dd>ジャンル(橙)は「音楽」など1つのジャンルを持つ本。ジャンルが近い(黄緑)は、ジャンルの組み合わせ全体がこの本と近い本です。「要素」(青)と「要素が近い」(水色)も同じです。</dd>
<dt>好きな本から始めたい</dt><dd>右上の虫めがねを押すと、題名か作者で選べます。</dd>
</dl>
<a class="cta cp" href="/compass">羅針盤をひらく ›</a>
</section>

<p class="foot"><a href="/about">MANGAL について(サイトの目的・データの出どころ) ›</a></p>
`;
