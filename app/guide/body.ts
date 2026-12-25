// 使い方(/guide)の、動く図と羅針盤の説明。 静的な HTML(見本 2026-11-03 から生成)。 上の「やりたいこと」の答え = page.tsx
// 写真 = public/guide/*.jpg(スマホ幅で撮影)。 ★写真を撮り直したら、注記の枠(.mark の %)も一緒に直す。
export const SEARCH_ANIM = `<div class="stage s-anim"><span class="anim-label">ANIMATION</span>
  <div class="s-box"><div class="s-input"><svg viewBox="0 0 24 24" fill="none" stroke="#d9f843" stroke-width="2.2"><circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5l5 5"/></svg><span class="s-type">のだめ</span><span class="s-caret"></span></div><div class="s-btn">検索</div></div>
  <div class="s-hand"></div>
  <div class="s-res">
    <div class="s-card"><div class="s-cov" style="background:linear-gradient(135deg,#e85d3b,#f6d34a)"></div><div><div class="t">のだめカンタービレ</div><div class="a">二ノ宮知子 2002〜2010 完結</div></div></div>
    <div class="s-card"><div class="s-cov" style="background:linear-gradient(135deg,#3b7be8,#9ad1f5)"></div><div><div class="t">○○○○○</div><div class="a">作者名 2016〜2017 完結</div></div></div>
    <div class="s-card"><div class="s-cov" style="background:linear-gradient(135deg,#8a3be8,#f59ad1)"></div><div><div class="t">○○○○○○</div><div class="a">作者名 2015〜2022 完結</div></div></div>
  </div>
</div>`;

export const GUIDE_COMPASS = `<section id="compass" class="cpsec">
<h2><svg viewBox="0 0 24 24" fill="none" stroke="#ff5a5a" stroke-width="2"><circle cx="12" cy="12" r="9"/><path class="needle" d="M15.5 8.5l-2 5-5 2 2-5z"/></svg>羅針盤のくわしい使い方</h2>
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
</section>`;
