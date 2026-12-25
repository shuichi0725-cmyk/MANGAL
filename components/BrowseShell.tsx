import type { Zero } from "@/lib/browseZero";
import SearchZero, { Lens } from "@/components/nx/SearchZero";

/**
 * /browse の、JSが動き出す前の姿(静的書き出しの Suspense の代わりの中身)。
 * ★null にしない(2026-08-01): 本文が丸ごと消え、開いた直後が白紙になる。
 * 検索窓はふつうの GET フォーム = JSの前でも探せる。 動き出した後は app/HomeClient.tsx の同じ形に入れ替わる。
 * ★言葉や条件つきで開いた時は、「まだ探していない時」の中身を先に隠す(一瞬だけ別の画面が見えるのを防ぐ・2026-08-10)。
 */
export default function BrowseShell({ zero }: { zero: Zero }) {
  return (
    <div className="nx sx">
      <div className="qb">
        <form role="search" action="/browse" method="get">
          <Lens />
          <input type="search" name="q" className="d3-plain" enterKeyHint="search" autoComplete="off" placeholder="題名・作者・話の中身" aria-label="漫画を探す" />
          <button type="submit">検索</button>
        </form>
        <div className="ch cond" aria-hidden="true">
          {["分野", "ジャンル", "要素", "巻数", "始まった年", "連載", "ほかの条件"].map((t) => <button key={t} type="button" tabIndex={-1}>{t}{t !== "ほかの条件" && <i />}</button>)}
        </div>
      </div>
      <div id="sx-zero"><SearchZero zero={zero} /></div>
      <p id="sx-wait" className="wait" hidden>作品データを読み込み中…</p>
      <script
        dangerouslySetInnerHTML={{
          __html:
            '(function(){try{if(location.search.length>1){document.getElementById("sx-zero").hidden=true;document.getElementById("sx-wait").hidden=false}}catch(_){}})()',
        }}
      />
    </div>
  );
}
