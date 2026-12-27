"""data/slug-aliases.yml → ①public/_redirects ②.cache/redirects.json 生成。

★2026-08-14 全面改訂(記憶 redirect_layer_inactive): 旧出力はルート直下 `/旧 /新` 形状で、
  漫画頁の実URLは `/manga/<slug>` のため 301 がどこにも届いていなかった。以後は両出力とも
  `/manga/<旧> → /manga/<新>` 形状に固定する。

①public/_redirects = Cloudflare Pages(preview=mangal-preview)用ネイティブ301。build時 out/ に継承。
  ★Pages の静的redirect上限=2,000行(超過分は無視される)。previewはsubset環境なので
    部分カバーで許容=煙テスト用。本番の全件カバーは②が担う。
②.cache/redirects.json = 本番Worker(workers/r2-serve.js)が KV `REDIRECTS` の
  key `redirects.json` から読む {"/manga/旧": "/manga/新"} の全件map。
  KV投入 = `python scripts/_kv-redirects-sync.py`(週次蒸留 手順4の後)。
"""
import json
import re
from pathlib import Path

ALIAS = Path("data/slug-aliases.yml")
OUT = Path("public/_redirects")
OUT_JSON = Path(".cache/redirects.json")
# ★画集の棚から漫画へ移した頁(2026-12-25)。 slug-aliases.yml は漫画の頁どうしの表なので、ここに別に持つ。
#   題に「画集」と付くだけの漫画(晴智『魔女の怪画集』全8巻・横田幸子『夢色画集』)が画集の棚に入っていた。
ART_BOOK_MOVES = {"artbook-119338": "majo-no-kaigashuu", "artbook-94686": "yumeiro-gashuu"}
# ★棚をまたぐ引っ越しと、作者の頁の引っ越し(2026-12-27 新設)。 {"/manga/旧": "/art-books/新", "/author/旧": "/author/新" か "/browse?author=名前"}
#   作者の頁のアドレスは作者のよみから作るので、よみを直すと変わる。 前のアドレスで来た人を新しい頁へ送る。
URL_MOVES = Path("data/seeds/url-moves.json")
SITE_OUT = Path("out")   # 最後に作った本番のファイル(週次では KV に入れる直前 = いま上げた物)


def _url_moves(live: set[str] | None) -> tuple[dict[str, str], dict[str, str]]:
    """(テスト環境に出す分, 本番に入れる分)。 生きている頁からは飛ばさない・行き先の無い物は出さない。"""
    if not URL_MOVES.exists():
        return {}, {}
    pv: dict[str, str] = {}
    prod: dict[str, str] = {}
    skip = {"元の頁が生きている": 0, "行き先が無い": 0, "作者の頁はまだ前のまま": 0}
    for a, b in json.loads(URL_MOVES.read_text(encoding="utf-8")).items():
        if a.startswith("/manga/"):
            if live and a[len("/manga/"):] in live:
                skip["元の頁が生きている"] += 1
                continue
            ok = (b.startswith("/manga/") and (not live or b[len("/manga/"):] in live)) or (
                b.startswith("/art-books/") and Path(f"data/art-books/{b[len('/art-books/'):]}.yml").exists())
            if not ok:
                skip["行き先が無い"] += 1
                continue
            pv[a] = prod[a] = b
        elif a.startswith("/author/"):
            # ★作者の頁の有る無しは、作ったファイル(out/author/)で確かめる。 よみを直した後の週次より前に
            #   これを流しても、本番はまだ前のアドレスのまま = 1件も飛ばさない(先に飛ばすと 404 になる)。
            #   後で同じアドレスの作者が新しく現れた時も、生きている頁を隠さない。
            if not (SITE_OUT / "author").is_dir() or (SITE_OUT / f"{a[1:]}.html").exists():
                skip["作者の頁はまだ前のまま"] += 1
                continue
            if b.startswith("/author/") and not (SITE_OUT / f"{b[1:]}.html").exists():
                skip["行き先が無い"] += 1
                continue
            prod[a] = b
    print("  引っ越し表: 本番 {} 件 / テスト環境 {} 件 (出さなかった: {})".format(len(prod), len(pv), skip))
    return pv, prod


def main() -> None:
    aliases: dict[str, str] = {}
    for line in ALIAS.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^(\S+):\s*(.+)$", line)
        if m and not line.startswith("#"):
            aliases[m.group(1)] = m.group(2).strip()

    # ★連鎖の平坦化(2026-08-17 GSC検証で発見: 1997→ochi-1994→ochi の2段301):
    #   yml は来歴として連鎖のまま残し、出力側だけ最終宛先へ畳んで1ホップにする。
    def _resolve(k: str, limit: int = 10) -> str:
        seen, cur = set(), aliases[k]
        while cur in aliases and cur not in seen and limit > 0:
            seen.add(cur)
            cur = aliases[cur]
            limit -= 1
        return cur

    aliases = {k: _resolve(k) for k in aliases}

    # ★宛先が本番に存在しない alias は出さない(2026-09-07 新設)。
    #   頁を drop すると、その頁を指していた 301 が **404 へ誘導する**ようになる
    #   ([[drop_page_redirect_chain]])。 yml 側の掃除を忘れても出力側で塞がるようにする。
    #   ★索引が読めない時は従来どおり全件出す(ガードで配信を壊さない)。
    try:
        _ix = json.loads(Path("data/manga-list-index.json").read_text(encoding="utf-8"))
        _live = {r[_ix["f"].index("slug")] for r in _ix["d"]}
    except Exception:
        _live = None
    if _live:
        _dead = {k: v for k, v in aliases.items() if v not in _live}
        if _dead:
            print("  ★宛先が本番に無い alias を除外: {} 件 (例 {})".format(
                len(_dead), list(_dead.items())[:5]))
            aliases = {k: v for k, v in aliases.items() if v in _live}

    # ★不変条件の検算(2026-09-05 実踏): 生成物を見ないと気付けない2型を必ず数える。
    #   A. alias のキーが公開slug = **生きた頁を404へ飛ばす**(slow-loop -> surooruupu で実踏)
    #   B. 平坦化後の宛先が未公開  = 301の先が404
    #   改名すると以前の逆向きaliasが残って A になる。改名作業のたびにここで気付けるようにする。
    try:
        import json as _json
        _idx = _json.loads(Path('data/manga-list-index.json').read_text(encoding='utf-8'))
        _si = _idx['f'].index('slug')
        _pub = {r[_si] for r in _idx['d']}
        _hijack = [k for k in aliases if k in _pub]
        _dead = [k for k, v in aliases.items() if v not in _pub]
        if _hijack:
            print('  ' + '\u2605' + 'WARN alias のキーが公開slug %d件(生きた頁を飛ばす): %s'
                  % (len(_hijack), ', '.join(_hijack[:5])))
        if _dead:
            print('  ' + '\u2605' + 'WARN 301の宛先が未公開 %d件: %s'
                  % (len(_dead), ', '.join(_dead[:5])))
        if not _hijack and not _dead:
            print('  OK  リダイレクト健全(キー衝突0 / 宛先未公開0)')
    except Exception as _e:
        print('  (リダイレクト検算skip: %s)' % _e)

    lines = [
        "# Auto-generated by scripts/_gen-redirects.py from data/slug-aliases.yml",
        "# 旧 slug → 新 slug の 301(漫画頁は /manga/ 配下=この形状以外は届かない)",
        "# ★Cloudflare Pages は静的redirect上限2,000行(preview=部分カバー)。本番全件は KV REDIRECTS 側。",
        "",
    ]
    # ★2,000行枠には **preview に実在する頁を宛先にする alias から**詰める(2026-09-10 実踏)。
    #   従来は素の sorted() だったので枠は「/manga/0..b」で埋まり、それ以降の頭文字の改名は
    #   preview で 301 が届かず 404 のままだった(let-s-go-nirvana → joubutsu-sasete-yo)。
    #   preview は subset 環境=煙テスト用なので、subset 宛てを先に置くのが本来の意図に合う。
    #   ★本番は .cache/redirects.json(KV 全件・順序無関係)なので、この並べ替えは preview 専用。
    try:
        _pv = json.loads(Path(".preview-data/manga-list-index.json").read_text(encoding="utf-8"))
        _pv_live = {r[_pv["f"].index("slug")] for r in _pv["d"]}
    except Exception:
        _pv_live = set()
    _head = sorted(k for k in aliases if aliases[k] in _pv_live)
    _tail = sorted(k for k in aliases if aliases[k] not in _pv_live)
    if _pv_live:
        print(f"  preview subset 宛ての alias を先頭へ: {len(_head)} 件 / 残 {len(_tail)} 件")
    for old in _head + _tail:
        new = aliases[old]
        lines.append(f"/manga/{old} /manga/{new} 301")

    # 画集 → 漫画(宛先が公開済みの物だけ)。 2,000行の枠の中に入るよう先頭へ
    moves = {f"/art-books/{a}": f"/manga/{b}" for a, b in ART_BOOK_MOVES.items() if not _live or b in _live}
    mv_pv, mv_prod = _url_moves(_live)
    lines[4:4] = [f"{a} {b} 301" for a, b in {**moves, **mv_pv}.items()]

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote: {OUT} ({len(aliases)} redirects)")

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    kv_map = {f"/manga/{old}": f"/manga/{new}" for old, new in aliases.items()}
    kv_map.update(moves)
    kv_map.update(mv_prod)
    OUT_JSON.write_text(json.dumps(kv_map, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"wrote: {OUT_JSON} ({len(kv_map)} entries, KV投入= python scripts/_kv-redirects-sync.py)")


if __name__ == "__main__":
    main()
