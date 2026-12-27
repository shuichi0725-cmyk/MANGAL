"""alias 301 の全件map を本番KV(REDIRECTS)へ投入する。★週次蒸留 手順4(R2同期)の後に**のみ**実行。

★★週の途中で実行するな(2026-08-17実害): aliasの宛先(rename後の新slug)は週次のR2同期まで
本番に存在しない。途中でKVだけ更新すると「旧URL→未deploy新slug」の301が生まれ、
以前は旧頁が見えていたURLが404に化ける(実測=7/20以降のrename約900件が404化→
本番生存probe(★ブラウザUA必須。素のUAはCloudflareが403で弾く)で dead宛先を除外した
縮小mapを投入して応急復旧した)。週次でr2-sync→本script、の順なら宛先は必ず実在する。

処理: ①_gen-redirects.py 再実行(.cache/redirects.json 再生成・連鎖は平坦化済み) ②検証(形状/件数)
     ③wrangler kv key put(認証=OAuth `wrangler login` 済み前提)
本番Worker(workers/r2-serve.js)は KV `REDIRECTS` の key `redirects.json` を読む。
Worker側は isolate 内 6h TTL キャッシュ=投入後は最長6hで全エッジに行き渡る
(Workerを deploy した週は新isolate起動で即反映)。
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
JSON_PATH = ROOT / ".cache" / "redirects.json"


def main() -> None:
    # ★引数は無い道具。--help 等を付けて打つと、以前はそのまま本番KVへ書いていた(2026-12-23 実害)。
    if sys.argv[1:]:
        print(__doc__)
        sys.exit("引数は受け付けない = 何も書かずに終了")

    # ① 再生成(slug-aliases.yml が正本。stale JSON を投入しないため毎回焼き直す)
    r = subprocess.run([sys.executable, "scripts/_gen-redirects.py"], cwd=ROOT)
    if r.returncode != 0:
        sys.exit("abort: _gen-redirects.py 失敗")

    # ② 検証: 全キー/宛先が決まった形・空でない(漫画・画集の棚・作者の頁。 作者の頁の行き先は作品さがしの作者しぼりでもよい)
    m = json.loads(JSON_PATH.read_text(encoding="utf-8"))
    bad = [k for k, v in m.items() if k == v or v in m or not (
        k.startswith(("/manga/", "/art-books/", "/author/"))
        and v.startswith(("/manga/", "/art-books/", "/author/", "/browse?author=")))]
    if not m or bad:
        sys.exit(f"abort: redirects.json 異常 (件数={len(m)}, 形がおかしい・二段になる={len(bad)}: {bad[:5]})")

    # ③ KV投入(--remote=本番。バインディングは wrangler-r2.jsonc の REDIRECTS)
    cmd = ("npx wrangler kv key put redirects.json "
           f"--path \"{JSON_PATH}\" --binding REDIRECTS --remote -c wrangler-r2.jsonc")
    r = subprocess.run(cmd, cwd=ROOT, shell=True)
    if r.returncode != 0:
        sys.exit("abort: wrangler kv put 失敗(`npx wrangler whoami` でOAuth確認)")
    print(f"KV投入完了: redirects.json {len(m)} 件(REDIRECTS)")


if __name__ == "__main__":
    main()
