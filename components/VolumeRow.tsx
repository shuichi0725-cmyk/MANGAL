import type { Edition, Manga } from "@/lib/schema";
import CoverImage from "./CoverImage";
import EditionVolumes from "./EditionVolumes";
import { shareKindle } from "@/lib/storeLinks";
import { getTameshiyomi } from "@/lib/tameshiyomi";

type Props = { manga: Manga };

/** 表示ブロック構成(2026-07-12 ユーザ裁定・うる星パイロット):
 *  ① 刷(versions)のISBN集合が互いに素 = 別ISBNの新装版等 → 別ブロックに分離(タブをやめる)。
 *     ISBNが重なる刷(同一ISBNのカバー違い)は従来どおりタブ維持(分離すると同ISBNが二重になる)。
 *  ② 並び = 「書影あり×最大巻数(=初版と同巻割りの代表)」を先頭 → 残りは新しい順 →
 *     書影なし(旧初版等)は最後。データは温存、表示順のみ変更。 */
export function displayBlocks(editions: Edition[]): Edition[] {
  const blocks: Edition[] = [];
  for (const ed of editions) {
    const vers = ed.versions;
    if (vers && vers.length > 1) {
      const sets = vers.map(
        (v) => new Set(v.volumes.map((x) => x.isbn13).filter(Boolean)),
      );
      const disjoint = sets.every((s, i) =>
        sets.every((t, j) => i === j || ![...s].some((x) => t.has(x))),
      );
      if (disjoint) {
        const prints = shareKindle(vers.map((v) => v.volumes));
        for (const [i, v] of vers.entries()) {
          blocks.push({
            ...ed,
            label: `${ed.label} ${v.label}`,
            year_started: v.year_started ?? ed.year_started,
            volumes: prints[i],
            versions: undefined,
          });
        }
        continue;
      }
    }
    blocks.push(ed);
  }
  // ★並び順 (2026-08-30 ユーザ裁定で全面差し替え):
  //   ①**全巻に書影がある版**を上へ ②その中では**1巻の発売日が古い順**。
  //   それまでは「書影があるか」+「最大巻数か」で代表を決めていたが、
  //   書影が1枚も無いタブが先頭に居座る頁が残っていた(ブラック・エンジェルズ=
  //   ジャンプ・コミックス全20巻が書影0/20で先頭、書影12/12の文庫版が2番目)。
  //   読者が最初に見るタブは「絵が揃っている版」であるべき、という裁定。
  //   ★書影の充足で3段(全部 / 一部 / ゼロ)に分け、各段の中は1巻が古い順に並べる。
  //   ★2026-09-01 追補(ユーザ報告=こち亀): 「全巻に書影」を **完全一致** で判定していたため、
  //   203巻中202巻に書影がある通常版が、未発売の最新1巻だけ書影が無いせいで tier1 に落ち、
  //   26巻フル書影の文庫版に先頭を奪われていた(北斗の拳/ハッピー!/エリア88 等 37頁で同型)。
  //   → **9割以上に書影がある版は「揃っている」扱い**にする(連載中の近刊が欠けても本編が先頭)。
  //   閾値方式にしたのは、静的書き出しで new Date() が使えない(=「未発売」を日付で判定できない)ため。
  const COVER_FULL_RATIO = 0.9;
  const coverTier = (b: Edition) => {
    const n = b.volumes.length;
    if (!n) return 0;
    const c = b.volumes.filter((v) => v.cover_url).length;
    return c === n || c / n >= COVER_FULL_RATIO ? 2 : c > 0 ? 1 : 0;
  };
  // 「1巻」= その版の最小巻番号の巻。 日付が無ければ版の中で最も古い日付を使う。
  const firstDate = (b: Edition) => {
    const vs = b.volumes;
    if (!vs.length) return "9999";
    const head = vs.reduce((m, v) => ((v.number ?? 9999) < (m.number ?? 9999) ? v : m), vs[0]);
    if (head.release_date) return String(head.release_date);
    const ds = vs.map((v) => String(v.release_date || "")).filter(Boolean).sort();
    return ds[0] || "9999";
  };
  const sorted = blocks.slice().sort((a, b) => {
    const ta = coverTier(a);
    const tb = coverTier(b);
    if (ta !== tb) return tb - ta;
    const da = firstDate(a);
    const db = firstDate(b);
    if (da !== db) return da < db ? -1 : 1;
    return b.volumes.length - a.volumes.length;   // 同着は巻数が多い方を上に
  });

  // ★2026-09-04 追補(ユーザ報告=うる星やつら): 上の tier 順だけだと、書影ゼロの旧初版が
  //   最下段に沈んだ結果、**巻割りの違う版**(うる星=ワイド版15巻)が先頭に来てしまう。
  //   ユーザ裁定: 「最初に発売された物の書影が無い場合は、**おなじ巻数**で書影がある物が一番上。
  //   無ければ書影がある物を上から発売された順」。
  //   = 最古の版に絵が無いときだけ、その版と**同じ冊数**(=同じ巻割りの新装版/復刻等)で
  //     書影が揃っている版を先頭に引き上げる。同じ冊数の代替が無ければ上の順(書影あり×発売順)のまま。
  if (blocks.length > 1) {
    const oldest = blocks.reduce((m, b) => (firstDate(b) < firstDate(m) ? b : m), blocks[0]);
    if (coverTier(oldest) < 2) {
      const sameShape = blocks.filter(
        (b) => b !== oldest && b.volumes.length === oldest.volumes.length && coverTier(b) === 2,
      );
      if (sameShape.length) {
        const pin = sameShape.reduce((m, b) => (firstDate(b) < firstDate(m) ? b : m), sameShape[0]);
        const i = sorted.indexOf(pin);
        if (i > 0) {
          sorted.splice(i, 1);
          sorted.unshift(pin);
        }
      }
    }
  }
  return sorted;
}

/** 試し読みを出す版(上の舞台 MangaStage と共用)。 */
export function tameshiyomiBlocks(slug: string, blocks: Edition[]) {
  // ★試し読みは巻構成が合う版だけに出す(2026-08-10 ユーザ報告=あしたのジョー型):
  //   BookLiveのcidは「title_id+巻番号」なので、冊数の違う版(完全復刻16巻/文庫12巻等)に
  //   同じ番号で付けると別内容の試し読みになる。最大巻番号が bl.max と一致する版のみ対象。
  //   一致版が無い場合(連載中で電子が先行/遅行して±数巻ズレる型)は最大巻数の版だけに出す
  //   (=電子化の底本は原則その作品の基本巻割り。番号は揃っており cur.number<=bl.max ガードも効く)。
  const bl = getTameshiyomi(slug);
  const maxNum = (b: Edition) => Math.max(0, ...b.volumes.map((v) => v.number ?? 0));
  const blBlocks = new Set<Edition>();
  if (bl) {
    const exact = blocks.filter((b) => maxNum(b) === bl.max);
    if (exact.length) exact.forEach((b) => blBlocks.add(b));
    else {
      const top = Math.max(...blocks.map(maxNum));
      blocks.filter((b) => maxNum(b) === top).forEach((b) => blBlocks.add(b));
    }
  }
  return { bl, blBlocks };
}

export default function VolumeRow({ manga }: Props) {
  if (manga.editions.length === 0) return null;
  const blocks = displayBlocks(manga.editions);

  const { bl, blBlocks } = tameshiyomiBlocks(manga.slug, blocks);

  // ★版ごとに1行(表紙・名前・巻数)を最初から並べ、押した版だけ開く(2026-12-24)。
  //   全部の版を開いて並べると表紙が上の舞台と二重になり、全体を1行にたたむと「別の版が消えた」ように見えた(ユーザ報告=うる星やつら)。
  //   中身はサーバ描画のまま HTML に全部入っている(SEO)。 開いた時に巻の帯が動き出す(VolumeCoverflow)。
  return (
    <div className="ms-eds">
      <p className="ms-eds-h">{blocks.length > 1 ? `${blocks.length}つの版があります` : "発売日・ISBN・ほかの店"}</p>
      {blocks.map((ed) => {
        const cover = ed.volumes.find((v) => v.cover_url)?.cover_url;
        const years = ed.volumes.map((v) => String(v.release_date ?? "").slice(0, 4)).filter(Boolean).sort();
        const span = years.length ? (years[0] === years[years.length - 1] ? `${years[0]}年` : `${years[0]}〜${years[years.length - 1]}年`) : "";
        return (
          <details key={`${ed.type}-${ed.label}`} className="ms-fold">
            <summary>
              <span className="ms-fold-cv" aria-hidden="true">{cover && <CoverImage src={cover} alt="" sizes="40px" />}</span>
              <span>
                <h2>{ed.label}</h2>
                <small>{[`全${ed.volumes.length}巻`, span, ed.publisher].filter(Boolean).join("・")}</small>
              </span>
            </summary>
            <EditionVolumes
              title={manga.title}
              author={manga.authors?.[0]?.name ?? null}
              edition={ed}
              bl={blBlocks.has(ed) ? bl : null}
            />
          </details>
        );
      })}
    </div>
  );
}
