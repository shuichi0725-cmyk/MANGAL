#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""差分ビルドエンジン (= トリガー「差分反映して」= diff-deploy skill。 2026-07-04新設)

変更ページだけを部分ビルドして本番R2へ選択PUTする。フル(週次蒸留~3h)に対し数分。

安全設計(慎重):
 1. ★コードドリフトガード: 前回フルビルド以降に「漫画頁に効くコード」
    (app/manga, app/layout.tsx, components/, lib/, next.config.ts, package.json)が
    変わっていたら abort → 週次蒸留を要求。部分ビルドHTMLが参照するチャンクが
    本番に無い事故を構造的に封鎖(buildId固定 "mangal-static" が前提)。
 2. 対象自動検出: marker(前回本番反映commit) → HEAD の data/manga.v2 差分。
 3. 部分ビルド: 公開済み全頁+対象頁を hardlink した一時データdir(.cache/diffdata)で next build。
    生成は対象頁だけ(MANGAL_ONLY_MANGA_FILE)。★2026-09-23 まで対象頁だけのデータで建てており、
    関連作品・著者key(-2連番)が部分集合から計算されていた(うる星やつら→同じ回の44頁から関連を選出)。
 4. ★選択同期: 対象頁ファイル(out/manga/<内部slug>.html/.txt) + 本番索引3本(ルートキー)のみPUT。
    部分ビルドのホーム/一覧等は subset データで焼かれた汚染物 = **絶対に同期しない**。
 5. 削除: marker比で消えた yml は R2 の該当頁を DELETE。
 6. edge cache purge: worker /api/purge (token認証) で対象URLの旧キャッシュを即時解消。
 7. manifest(.cache/r2-manifest.json) と marker(.cache/prod-deploy-marker.json) を更新。

使い方:
  python scripts/_deploy-differential.py                 # marker→HEAD 自動検出
  python scripts/_deploy-differential.py --only a,b,c    # 明示指定(SRC stem)
  python scripts/_deploy-differential.py --dry           # 検出と計画のみ
marker 初期化/更新は本スクリプトが成功時に自動。週次蒸留後は weekly 側が更新する。
"""
import argparse, hashlib, json, os, re, shutil, subprocess, sys, urllib.request
sys.stdout.reconfigure(encoding="utf-8")
import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _r2_manifest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "out")
DIFFDATA = os.path.join(ROOT, ".cache", "diffdata")  # ★2026-07-17 C:化(ユーザ裁定=D:はバックアップ倉庫のみ・ビルド経路に入れない)
MARKER = os.path.join(ROOT, ".cache", "prod-deploy-marker.json")
MANIFEST = os.path.join(ROOT, ".cache", "r2-manifest.json")
PAGE_SLUGS = os.path.join(ROOT, ".cache", "prod-page-slugs.json")   # stem → 公開slug(消えた頁用)
SLUG_RE = re.compile(rb"^slug:\s*(.+?)\s*$", re.M)
BUCKET = "mangal-site"
WORKER = "https://mangal-db.com"  # 2026-07-04 カスタムドメイン開通(workers.devも並行稼働)
# 漫画頁のHTML/チャンクに影響するコード面(ここが動いたら部分ビルド禁止)
CODE_SCOPE = ["app/manga", "app/layout.tsx", "app/globals.css", "components", "lib",
              "next.config.ts", "package.json", "tailwind.config.ts"]
from _index_files import INDEX_FILES, ensure_columnar  # 索引一覧の単一ソース(2026-09-23)
from _index_files import VC_FILES, VC_MIN_BYTES  # 本棚の巻の書影 vc/ 64本(2026-10-31)
IDX = INDEX_FILES
MASTERS = ("demographics.yml", "genres.yml", "magazines.yml", "publisher-aliases.yml",
           "publishers.yml", "slug-aliases.yml") + IDX


def sh(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", **kw)


def git_head():
    return sh(["git", "rev-parse", "HEAD"], cwd=ROOT).stdout.strip()


def load_env():
    env = {}
    for ln in open(os.path.join(ROOT, ".env.local"), encoding="utf-8"):
        ln = ln.strip()
        if "=" in ln and not ln.startswith("#"):
            k, v = ln.split("=", 1)
            env[k.strip()] = v.strip()
    return env


def s3_client(env):
    import boto3
    _r2_manifest.ensure_ca_bundle()
    return boto3.client("s3", endpoint_url=f"https://{env['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com",
                        aws_access_key_id=env["R2_ACCESS_KEY_ID"],
                        aws_secret_access_key=env["R2_SECRET_ACCESS_KEY"])


def vc_changes(manifest):
    """本棚の巻の書影(data/vc 64本)のうち本番(manifest)と中身が違う分。 data/vc が無い = None(週次 step1 の vol-covers 未実行)。"""
    if not all(os.path.exists(os.path.join(ROOT, "data", n)) for n in VC_FILES):
        return None
    total = sum(os.path.getsize(os.path.join(ROOT, "data", n)) for n in VC_FILES)
    if total < VC_MIN_BYTES:
        print(f"★abort: data/vc が計 {total/1048576:.1f}MB = テスト環境の抜粋疑い(本番は約14.7MB)"); sys.exit(3)
    return [n for n in VC_FILES
            if manifest.get(n, "")[:20] != hashlib.sha256(open(os.path.join(ROOT, "data", n), "rb").read()).hexdigest()[:20]]


def purge_paths(env, paths):
    """edge cache purge(10/batch・UA必須)。 戻り値 = (purged, 失敗batch数)。 token 無し = (0, -1)。"""
    token = env.get("R2_PURGE_TOKEN", "")
    if not token:
        return 0, -1
    import time as _t
    purged, pfail = 0, 0
    for i in range(0, len(paths), 10):
        try:
            req = urllib.request.Request(f"{WORKER}/api/purge", method="POST",
                                         data=json.dumps({"paths": paths[i:i + 10], "token": token}).encode(),
                                         headers={"content-type": "application/json", "User-Agent": "Mozilla/5.0"})
            purged += json.load(urllib.request.urlopen(req, timeout=60)).get("purged", 0)
        except Exception:
            pfail += 1
        _t.sleep(0.3)
    return purged, pfail


CT = {".html": "text/html; charset=utf-8", ".txt": "text/plain; charset=utf-8",
      ".json": "application/json"}


def load_slug_ledger(root):
    """stem → 公開slug の台帳。 2源を重ねる:
       ① data/seeds/slug-overrides.yml = **頁を消しても残る**恒久記録(改名の来歴。 flat と入れ子の2形あり)
       ② .cache/prod-page-slugs.json   = 週次/差分反映が残す「本番に出した時の対応表」(新しい方=優先)"""
    led = {}
    p = os.path.join(root, "data", "seeds", "slug-overrides.yml")
    if os.path.exists(p):
        try:
            # ★2形が同居する: 素の `stem: slug`(142件) と `overrides:` 配下の
            #   `stem: {slug:, at:, reason:}`(1,788件)。 片方だけ読むと静かに取り逃す。
            def _absorb(d):
                for st, v in (d or {}).items():
                    if isinstance(v, str):
                        led[str(st)] = v
                    elif isinstance(v, dict) and v.get("slug"):
                        led[str(st)] = str(v["slug"])
            top = yaml.safe_load(open(p, encoding="utf-8")) or {}
            _absorb(top)
            for k, v in top.items():          # `overrides:` 等のまとめキーを1段だけ潜る
                if isinstance(v, dict) and not v.get("slug"):
                    _absorb(v)
        except Exception:
            pass
    p2 = os.path.join(root, ".cache", "prod-page-slugs.json")
    if os.path.exists(p2):
        try:
            led.update(json.load(open(p2, encoding="utf-8")))
        except Exception:
            pass
    return led


def resolve_pub_slug(stem, ledger, manifest):
    """SRC stem → 公開slug。 消えた頁は yml が無いので台帳で引き、本番manifestの実在で検算する。
    台帳が無い/古い時は「本番に実在する方」を採り、どちらも無ければ台帳(無ければstem)を返す。"""
    cand = ledger.get(stem, stem)
    if f"manga/{cand}.html" in manifest:
        return cand
    if f"manga/{stem}.html" in manifest:
        return stem
    return cand


def _selftest():
    man = {"manga/yoake-yoshida.html": "h", "manga/one-piece.html": "h"}
    led = load_slug_ledger(ROOT)
    assert led.get("devilman-lady-2000") == "devilman-lady", "入れ子形の slug-overrides を読めていない"
    assert led.get("100-mandoru-naito") == "100-mandoru-night", "flat形の slug-overrides を読めていない"
    led = {"yoshida-akimi": "yoake-yoshida"}
    assert resolve_pub_slug("yoshida-akimi", led, man) == "yoake-yoshida"   # 台帳どおり
    assert resolve_pub_slug("one-piece", led, man) == "one-piece"           # stem=slug
    assert resolve_pub_slug("one-piece", {"one-piece": "zzz"}, man) == "one-piece"  # 台帳が古い→実在優先
    assert resolve_pub_slug("nowhere", {}, man) == "nowhere"                # どちらも無し
    assert SLUG_RE.search(b"# c\nslug: yoake-yoshida\ntitle: x\n").group(1) == b"yoake-yoshida"
    print("selftest OK")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="SRC stemカンマ区切り(省略=markerから自動検出)")
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--no-indexnow", action="store_true", help="変更/削除した頁URLを IndexNow へ送らない")
    ap.add_argument("--weekly-json", action="store_true",
                    help="週次データ週モード: calendar/shinkan/data/idx のJSON面もhash差分PUT+purge(+トップpurge)")
    a = ap.parse_args()

    if not os.path.exists(MARKER):
        print("★abort: marker無し(.cache/prod-deploy-marker.json)。週次蒸留の直後に初期化される。")
        print("  手動初期化: 前回フルビルド時のcommitで {\"code_commit\":..., \"data_commit\":...} を作る。")
        sys.exit(3)
    mk = json.load(open(MARKER, encoding="utf-8"))

    # ★r2-manifest は「その頁が本番で稼働中か」の判定源(下の was_live)。読めないまま空で進むと
    #   稼働中の頁を「元々未掲載」と誤判定して黙って除外する = 本番劣化。ビルド前に fail-closed。
    #   復元は「週次蒸留して」(= _r2-sync.py が R2 の ETag 照合で欠損キーを補完し書き戻す)。
    manifest, mstatus = _r2_manifest.load(MANIFEST, quarantine=False)
    if mstatus != "ok":
        print(f"★abort: r2-manifest が {mstatus} (.cache/r2-manifest.json) = 本番に何が在るか判定不能。"
              f"「週次蒸留して」で復元してから再実行。")
        sys.exit(3)

    # --- 1. コードドリフトガード ---
    r = sh(["git", "diff", "--name-only", f"{mk['code_commit']}..HEAD", "--", *CODE_SCOPE], cwd=ROOT)
    drift = [x for x in r.stdout.splitlines() if x.strip()]
    strict_chunks = bool(drift)
    if drift:
        print(f"コードドリフト検知({len(drift)}件) → ビルド後に★チャンク実測検証(参照_next資産が全てR2に実在するかをmanifestで確認。1つでも欠けたらabort→週次):")
        for d in drift[:6]:
            print("  ", d)
    else:
        print(f"コードドリフト: なし (marker {mk['code_commit'][:9]})")

    # --- 2. 対象検出 ---
    dropped = []
    if a.only:
        stems = [s.strip() for s in a.only.split(",") if s.strip()]
    else:
        # ★manga.v2はgit外(再生成物・.gitignore /data/manga.v2/)なのでgit diff検出は不可(2026-07-04発覚)。
        #   検出 = 前回デプロイ時のymlハッシュmanifest(.cache/prod-pages-manifest.json)との比較。
        import glob as _g
        pm_path = os.path.join(ROOT, ".cache", "prod-pages-manifest.json")
        if not os.path.exists(pm_path):
            print("★abort: prod-pages-manifest無し。週次蒸留後に scripts/_init-pages-manifest.py で初期化。")
            sys.exit(3)
        prev_pm = json.load(open(pm_path, encoding="utf-8"))
        cur, cur_slugs = {}, {}
        for p in _g.glob(os.path.join(ROOT, "data", "manga.v2", "*.yml")):
            st = os.path.basename(p)[:-4]
            raw = open(p, "rb").read()
            cur[st] = hashlib.sha1(raw).hexdigest()[:16]
            _m = SLUG_RE.search(raw)
            _sl = _m.group(1).decode("utf-8", "replace").strip().strip('"').strip("'") if _m else ""
            if _sl and _sl != st:
                cur_slugs[st] = _sl
        stems = [st for st, h in sorted(cur.items()) if prev_pm.get(st) != h]
        dropped = [st for st in sorted(prev_pm) if st not in cur]
        globals()["_CUR_PM"] = cur
        globals()["_CUR_SLUGS"] = cur_slugs
    if not stems and not dropped:
        # ★頁に変更が無くても、本棚の巻の書影(vc/)だけ作り直した時はそれだけ送る(2026-10-31: 刷の書影で補う修正を出す口)
        vcp = vc_changes(manifest) or []
        if not vcp:
            print("差分なし(marker以降 data/manga.v2 に変更がない)。")
            return
        print(f"頁の差分なし・巻の書影 vc/ だけ変更 {len(vcp)}/{len(VC_FILES)}本 → それだけ送る")
        if a.dry:
            return
        env = load_env()
        s3 = s3_client(env)
        for name in vcp:
            body = open(os.path.join(ROOT, "data", name), "rb").read()
            s3.put_object(Bucket=BUCKET, Key=name, Body=body, ContentType=CT[".json"])
            manifest[name] = hashlib.sha256(body).hexdigest()   # ★全長(2026-12-09: r2-sync は64桁で記録・20桁を書くと次のフル同期で上げ直しになる)
        json.dump(manifest, open(MANIFEST, "w", encoding="utf-8"))
        print(f"PUT {len(vcp)} (巻の書影のみ) / manifest更新(marker は頁の基準なので触らない)")
        try:
            import _r2_ops_ledger as _rl
            _rl.record(len(vcp), 0, "diff-deploy-vc")
        except Exception:
            pass
        purged, pfail = purge_paths(env, [f"/{n}" for n in vcp])
        print("purge token未設定 → 旧キャッシュは最長1日残る" if pfail < 0 else f"cache purge: {len(vcp)}パス / purged {purged} / 失敗batch {pfail}")
        return
    print(f"対象: 更新{len(stems)} / 削除{len(dropped)}")
    if a.dry:
        print(" 更新:", ",".join(stems[:30]), "..." if len(stems) > 30 else "")
        print(" 削除:", ",".join(dropped[:10]))
        return
    if len(stems) > 3000:
        print("★abort: 対象3000頁超はフル(週次蒸留)の方が安全・速い。"); sys.exit(5)

    env = load_env()
    s3 = s3_client(env)

    # --- 3. 部分ビルド用ステージング ---
    if os.path.exists(DIFFDATA):
        shutil.rmtree(DIFFDATA)
    os.makedirs(os.path.join(DIFFDATA, "manga"))
    # masters+索引 = 本番data/からコピー / seeds・art-books = 実体参照(junction相当のコピーで安全に)
    for f in MASTERS:
        shutil.copyfile(os.path.join(ROOT, "data", f), os.path.join(DIFFDATA, f))
    shutil.copytree(os.path.join(ROOT, "data", "seeds"), os.path.join(DIFFDATA, "seeds"))
    ab = os.path.join(ROOT, "data", "art-books.v2")
    if os.path.isdir(ab):
        shutil.copytree(ab, os.path.join(DIFFDATA, "art-books"))
    # ★全件ステージング(2026-09-23): 旧=対象頁だけを置いてビルド → 頁が参照する「全作品」がその部分集合に縮み、
    #   関連作品が「同じ回に差分反映した頁」から選ばれ(うる星やつら→赤いペガサス/おれは直角…の44頁)、
    #   著者key の -2 連番(同読み別人418人)も部分集合で振り直されてズレていた。
    #   → 公開済み頁(prod-pages-manifest = 機能蒸留と同じデータ凍結)+ 対象頁を hardlink で全部置き、
    #     **生成**だけを MANGAL_ONLY_MANGA_FILE で対象頁に絞る(app/manga の generateStaticParams)。
    pm_path_all = os.path.join(ROOT, ".cache", "prod-pages-manifest.json")
    if not os.path.exists(pm_path_all):
        print("★abort: prod-pages-manifest無し(全件ステージング不可)。週次蒸留後に scripts/_init-pages-manifest.py"); sys.exit(3)
    prod_stems = set(json.load(open(pm_path_all, encoding="utf-8")))
    target = set(stems)
    inner, linked = {}, 0
    for st in sorted((prod_stems - set(dropped)) | target):
        src = os.path.join(ROOT, "data", "manga.v2", f"{st}.yml")
        if not os.path.exists(src):
            if st in target:
                print(f"  skip(実体なし): {st}")
            continue
        dst = os.path.join(DIFFDATA, "manga", f"{st}.yml")
        try:
            os.link(src, dst)  # 同一ボリューム=hardlink(読み取り専用利用)
        except OSError:
            shutil.copyfile(src, dst)
        linked += 1
        if st in target:
            d = yaml.safe_load(open(src, encoding="utf-8"))
            inner[st] = d.get("slug") or st
    if not inner and not dropped:
        print("実体のある対象なし。"); return
    only_file = os.path.join(DIFFDATA, "_only-manga.txt")
    with open(only_file, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(sorted(set(inner.values()))) + "\n")
    print(f"ステージング 全{linked}頁(データ) / 生成対象 {len(inner)}頁 → {DIFFDATA}")

    # --- 4. 部分ビルド ---
    print("部分ビルド開始(対象頁のみ)…", flush=True)
    benv = dict(os.environ, MANGAL_DATA_DIR=DIFFDATA, MANGAL_ONLY_MANGA_FILE=only_file)
    # ★Nodeヒープ上限(既定~4GB)ではコンパイル段でOOM死(build worker exited with code: 134)。
    #   週次(_wkbuild.ps1)・機能蒸留(_deploy-feature.py)と同じ12GBを既定に。2026-09-22実踏。
    benv.setdefault("NODE_OPTIONS", "--max-old-space-size=12288")
    # ★全作品の前処理(2026-12-06 メモリ不足対策・案2): 各ワーカーの YAML 全件読込(~3分)を ~10秒に。
    #   増分(前回と同じ頁は流用)・失敗してもビルドは従来どおり YAML で進む(結果は同一)。
    _bundle = os.path.join(ROOT, ".cache", "manga-bundle.ndjson")
    _rb = subprocess.run(["node", "scripts/_build-manga-bundle.cjs", DIFFDATA, _bundle], cwd=ROOT)
    if _rb.returncode == 0:
        benv["MANGAL_MANGA_BUNDLE"] = _bundle
    r = subprocess.run(["npx.cmd", "next", "build"], cwd=ROOT, env=benv,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        print("★abort: build失敗"); print((r.stdout or "")[-1500:]); print((r.stderr or "")[-800:]); sys.exit(6)
    print("build OK")
    # ★部分ビルドの印(2026-12-19): この out/ は変わった漫画頁だけの一時データで作った=一覧/コーナー面は空のまま残る
    #   (本番へは選択PUTなので出ない)。 月次サニティの ssr-content がこれを読んで /titles を FAIL にした誤検知を防ぐ。
    try:
        with open(os.path.join(OUT, ".mangal-partial-build"), "w", encoding="utf-8") as _pf:
            _pf.write("diff-deploy partial build")
    except Exception:
        pass
    # ★起動ファイル名の安定化(2026-12-07・週次 postbuild と同じ): 意味が同じなら同じ名前=本番の起動ファイルをそのまま参照できる。
    try:
        import _stable_runtime_name
        print(_stable_runtime_name.apply(OUT), flush=True)
    except Exception as _e:
        print(f"  WARN 起動ファイル名の安定化 skip({_e})", flush=True)

    # --- 4.5 ★チャンク実測検証(コードドリフト時のみ): 対象頁HTMLが参照する /_next/ 資産が
    #     全て前回同期manifestに在る=本番R2に実在する、を確認。欠け=新チャンク=部分反映不可→abort
    if strict_chunks:
        import re as _re
        missing_assets = set()
        for st, slug in inner.items():
            hp = os.path.join(OUT, "manga", f"{slug}.html")
            if not os.path.exists(hp):
                continue
            html_txt = open(hp, encoding="utf-8", errors="replace").read()
            for m in _re.finditer(r'/_next/[A-Za-z0-9_\-./%\[\]]+?\.(?:js|css)', html_txt):
                key = m.group(0).lstrip("/")
                if key not in manifest:
                    missing_assets.add(key)
        if missing_assets:
            # ★欠けチャンクの追加PUT(2026-07-04拡張): content-hash名=衝突不能の純粋追加なので、
            #   ローカルoutに実体があれば本番へ追加して整合させる(旧頁は旧チャンク参照のまま無傷)。
            #   前提=遅延import(next/dynamic)不使用(検証済)。outに無い参照だけは真の不整合→abort。
            not_local = [k for k in missing_assets if not os.path.exists(os.path.join(OUT, k.replace("%5B", "[").replace("%5D", "]")))]
            if not_local:
                print(f"★abort: 参照資産がローカルoutにも無い({not_local[:3]}) → 「週次蒸留して」"); sys.exit(4)
            for k in sorted(missing_assets):
                lp = os.path.join(OUT, k.replace("%5B", "[").replace("%5D", "]"))
                body = open(lp, "rb").read()
                ctype = "application/javascript" if k.endswith(".js") else "text/css"
                s3.put_object(Bucket=BUCKET, Key=k.replace("%5B", "[").replace("%5D", "]"), Body=body, ContentType=ctype)
                manifest[k.replace("%5B", "[").replace("%5D", "]")] = hashlib.sha256(body).hexdigest()
            print(f"チャンク追加PUT: {len(missing_assets)}件(純粋追加・旧頁無傷) → 部分反映続行")
        else:
            print("チャンク実測検証: 参照資産すべて本番に実在 → 部分反映は安全")

    # --- 5. 選択同期(対象頁 + 索引3本のみ。他は絶対PUTしない) ---
    puts, misses = [], []
    for st, slug in inner.items():
        for ext in (".html", ".txt"):
            lp = os.path.join(OUT, "manga", f"{slug}{ext}")
            if os.path.exists(lp):
                puts.append((f"manga/{slug}{ext}", lp))
            elif ext == ".html":
                misses.append(slug)
    if misses:
        # ★本番に居る頁が出力に無い=そのまま進むと本番頁を劣化させる→abort。
        #   元々本番に無い頁(=以前からschema不良で未掲載)=除外して続行+worklist報告(2026-07-04)。
        was_live = [m for m in misses if f"manga/{m}.html" in manifest]
        never = [m for m in misses if f"manga/{m}.html" not in manifest]
        if was_live:
            print(f"★abort: 本番稼働中の頁がビルド出力に無い {len(was_live)}: {was_live[:5]} (= 今回の変更でschema落ち。先に修正)"); sys.exit(7)
        if never:
            print(f"skip(元々未掲載のschema不良 {len(never)}): {never[:8]} → docs/production-diagnostics/schema-invalid-pages.txt")
            os.makedirs(os.path.join(ROOT, "docs", "production-diagnostics"), exist_ok=True)
            open(os.path.join(ROOT, "docs", "production-diagnostics", "schema-invalid-pages.txt"), "w", encoding="utf-8").write(chr(10).join(sorted(never)) + chr(10))
            nv = set(never)
            inner = {st: sl for st, sl in inner.items() if sl not in nv and st not in nv}
            puts = [(k, lp) for k, lp in puts if not any(k == f"manga/{x}{ext}" for x in nv for ext in (".html", ".txt"))]
    print(f"列形式索引: {ensure_columnar(os.path.join(ROOT, 'data'))}")  # 行配列と内容ハッシュで照合
    for name in IDX:
        src = os.path.join(ROOT, "data", name)
        if os.path.getsize(src) < 5 * 1048576 and name == "manga-list-index.json":
            print("★abort: 一覧索引<5MB = subset疑い"); sys.exit(3)
        puts.append((name, src))
    # ★本棚の巻の書影(vc/ 64本・2026-10-31)= data/vc の中身が本番と違う分だけ PUT(作るのは週次 step1 の vol-covers。
    #   データ週の週次はこのルートで配るため必須)。 data/vc が無い = 週次 step1 未実行 → 今回は送らない(本番の vc はそのまま)
    vc_put = vc_changes(manifest)
    if vc_put is None:
        vc_put = []
        print("  ※ data/vc が無い(週次 step1 の vol-covers 未実行)→ 巻の書影は今回送らない")
    else:
        puts += [(n, os.path.join(ROOT, "data", n)) for n in vc_put]
        print(f"巻の書影 vc/: 変更 {len(vc_put)}/{len(VC_FILES)}本")
    for key, lp in puts:
        ext = os.path.splitext(key)[1]
        body = open(lp, "rb").read()
        s3.put_object(Bucket=BUCKET, Key=key, Body=body, ContentType=CT.get(ext, "application/octet-stream"))
        manifest[key] = hashlib.sha256(body).hexdigest()
    print(f"PUT {len(puts)} (頁{len(inner)}×2 + 索引{len(IDX)} + 巻の書影{len(vc_put)})")
    # ★索引の事前圧縮版(2026-11-17・scripts/_index_br.py)。 元を PUT した後に置く・失敗しても止めない
    try:
        from _index_br import BR_SOURCES, sync_br
        _br = {k: lp for k, lp in puts if k in BR_SOURCES}
        if _br:
            print(sync_br(s3, BUCKET, _br))
    except Exception as _e:
        print(f"(事前圧縮版 skip: {_e})")
    try:
        import _r2_ops_ledger as _rl
        _rl.record(len(puts), 0, "diff-deploy")
        print(_rl.report())
    except Exception:
        pass
    # ★消す頁は **公開slug** で消す (2026-09-04 修正)。 manifest/検出のキーは SRC stem で、
    #   公開URLの slug とは 1,759頁/69,223頁 で食い違う([[pubslug_src_stem_generator_trap]])。
    #   PUT 側は slug なのに DELETE/purge/IndexNow だけ stem を使っていたため、
    #   stem≠slug の頁を消すと **R2 に本物が残り(孤児頁)、存在しないURLを purge/通知**していた。
    #   消えた頁は yml が無いので、週次が残す台帳(_init-pages-manifest.py)+ 本番manifestの実在で決める。
    _slug_led = load_slug_ledger(ROOT)
    if dropped and not os.path.exists(PAGE_SLUGS):
        print("  ※ prod-page-slugs.json が無い(週次未実行) → slug-overrides と本番manifestで解決")

    drop_slugs = [resolve_pub_slug(st, _slug_led, manifest) for st in dropped]
    _renamed = [(st, sl) for st, sl in zip(dropped, drop_slugs) if st != sl]
    if _renamed:
        print(f"  削除頁の stem→公開slug 解決: {len(_renamed)}件 " +
              ", ".join(f"{s}→{l}" for s, l in _renamed[:5]) + (" …" if len(_renamed) > 5 else ""))
    del_keys = []
    for sl in drop_slugs:
        for ext in (".html", ".txt"):
            del_keys.append(f"manga/{sl}{ext}")
    if del_keys:
        s3.delete_objects(Bucket=BUCKET, Delete={"Objects": [{"Key": k} for k in del_keys]})
        for k in del_keys:
            manifest.pop(k, None)
        print(f"DELETE {len(del_keys)}")

    # --- 5.5 ★JSON面同期 (--weekly-json = 週次データ週モード 2026-08-27 ハイブリッド化) ---
    #   フルビルド無し週は out/ が先週のままなので、step1が再生成した JSON面
    #   (shinkan/コーナーstock/軽量idx)をソースから直接hash差分PUTする。
    json_synced = []
    if a.weekly_json:
        # ★2026-09-14: calendar は配信面から外した(ホームのCalendarView/TimeMachine撤去)。
        #   data/calendar は /shinkan の生成入力として残るが、R2へは出さない。
        SURFACES = [(os.path.join(ROOT, "public", "shinkan"), "shinkan"),
                    (os.path.join(ROOT, "public", "data"), "data"),
                    (os.path.join(ROOT, "public", "idx"), "idx")]
        for src_dir, prefix in SURFACES:
            if not os.path.isdir(src_dir):
                continue
            for dirpath, _, files in os.walk(src_dir):
                for fn in files:
                    if not fn.endswith(".json"):
                        continue
                    p = os.path.join(dirpath, fn)
                    rel = os.path.relpath(p, src_dir).replace("\\", "/")
                    key = f"{prefix}/{rel}"
                    body = open(p, "rb").read()
                    h = hashlib.sha256(body).hexdigest()
                    # ★先頭20桁で比べる(2026-12-09 週次リハーサルで発覚: manifest は r2-sync が64桁で書き、ここは20桁で
                    #   完全一致を見ていた=中身が同じでも毎回 shinkan/data/idx 全215本を上げ直していた。実差分は11本)
                    if manifest.get(key, "")[:20] == h[:20]:
                        continue
                    s3.put_object(Bucket=BUCKET, Key=key, Body=body, ContentType="application/json")
                    manifest[key] = h
                    json_synced.append(key)
        print(f"JSON面同期: PUT {len(json_synced)} (shinkan/data/idx のhash差分)")
        # ★羅針盤の隠し要素の事前圧縮版(2026-11-17・scripts/_index_br.py)。 失敗しても止めない
        try:
            from _index_br import BR_SOURCES, sync_br
            if "data/compass-hidden.v1.json" in json_synced:
                print(sync_br(s3, BUCKET, {"data/compass-hidden.v1.json":
                                           os.path.join(ROOT, "public", "data", "compass-hidden.v1.json")}))
        except Exception as _e:
            print(f"(事前圧縮版 skip: {_e})")
        try:
            import _r2_ops_ledger as _rl2
            _rl2.record(len(json_synced), 0, "diff-deploy-json")
        except Exception:
            pass

    # --- 6. edge cache purge ---
    token = env.get("R2_PURGE_TOKEN", "")
    page_urls = [f"/manga/{s}" for s in inner.values()] + [f"/manga/{s}" for s in drop_slugs]
    purge_failed = set()   # ★purge できなかった頁は IndexNow に流さない(旧HTMLを掴ませないため)
    if token:
        paths = page_urls + \
                [f"/{n}" for n in IDX] + [f"/{k}" for k in vc_put] + [f"/{k}" for k in json_synced] + (["/"] if a.weekly_json else [])
        # ★10/batch(実測: ≤10成功/≥50はworker CPU上限500)。UA必須(無し=CF 403)。失敗は致命でない(≤1日で自然失効)
        import time as _t
        purged, pfail = 0, 0
        for _i in range(0, len(paths), 10):
            try:
                req = urllib.request.Request(f"{WORKER}/api/purge", method="POST",
                                             data=json.dumps({"paths": paths[_i:_i + 10], "token": token}).encode(),
                                             headers={"content-type": "application/json",
                                                      "User-Agent": "Mozilla/5.0"})
                purged += json.load(urllib.request.urlopen(req, timeout=60)).get("purged", 0)
            except Exception:
                pfail += 1
                purge_failed.update(paths[_i:_i + 10])   # ★このバッチのURLは今回 IndexNow に流さない
            _t.sleep(0.3)
        print(f"cache purge: {len(paths)}パス / purged {purged} / 失敗batch {pfail}")
    else:
        print("purge token未設定 → 旧キャッシュは最長1日残る")
        purge_failed.update(page_urls)   # 落とせないので今回は IndexNow を打たない(pending に残す)

    # --- 7. manifest + marker 更新 ---
    json.dump(manifest, open(MANIFEST, "w", encoding="utf-8"))
    mk["data_commit"] = git_head()
    json.dump(mk, open(MARKER, "w", encoding="utf-8"), indent=1)
    print(f"marker更新 data_commit={mk['data_commit'][:9]}")
    # ★pages-manifest更新(検出の基準点)。--auto=全snapshot / --only=対象stemだけ差し替え
    pm_path = os.path.join(ROOT, ".cache", "prod-pages-manifest.json")
    if "_CUR_PM" in globals():
        json.dump(globals()["_CUR_PM"], open(pm_path, "w"))
        json.dump(globals().get("_CUR_SLUGS", {}), open(PAGE_SLUGS, "w"))
        print("pages-manifest全更新 / 公開slug台帳全更新")
    elif os.path.exists(pm_path):
        pm = json.load(open(pm_path, encoding="utf-8"))
        for st in inner:
            fp = os.path.join(ROOT, "data", "manga.v2", f"{st}.yml")
            if os.path.exists(fp):
                pm[st] = hashlib.sha1(open(fp, "rb").read()).hexdigest()[:16]
        for st in dropped:
            pm.pop(st, None)
        json.dump(pm, open(pm_path, "w"))
        # ★公開slug台帳も同じ歩調で(次に消える時のために stem→slug を残す)。
        #   書くのは sidecar 自身の内容だけ(解決用に重ねた slug-overrides は混ぜない)
        _sc = {}
        if os.path.exists(PAGE_SLUGS):
            try:
                _sc = json.load(open(PAGE_SLUGS, encoding="utf-8"))
            except Exception:
                _sc = {}
        for st, sl in inner.items():
            if sl != st:
                _sc[st] = sl
            else:
                _sc.pop(st, None)
        for st in dropped:
            _sc.pop(st, None)
        json.dump(_sc, open(PAGE_SLUGS, "w"))
        print("pages-manifest部分更新 / 公開slug台帳部分更新")

    # --- 8. 疎通 ---
    ok = 0
    for slug in list(inner.values())[:3]:
        try:
            _rq = urllib.request.Request(f"{WORKER}/manga/{slug}?v=diff", headers={"User-Agent": "Mozilla/5.0"})
            code = urllib.request.urlopen(_rq, timeout=20).status
            ok += (code == 200)
        except Exception:
            pass
    print(f"疎通: {ok}/{min(3, len(inner))} OK")

    # --- 9. ★IndexNow (2026-09-04): 自前 purge 済みなので、変更頁(公開slug)と削除頁を積んで即送信 ---
    # ★purge に失敗したURL・疎通が全滅した時は **送らない**(pending には残るので次の週次で送る)。
    #   旧: pfail を数えて print するだけで無条件に drain = 「旧HTMLが残る」と表示しながらクローラを呼んでいた。
    if not a.no_indexnow:
        try:
            import _indexnow
            print(_indexnow.pending_add([f"manga/{s}.html" for s in inner.values()],
                                        [f"manga/{s}.html" for s in drop_slugs], "diff-deploy"))
            if inner and ok == 0:
                print("IndexNow: 疎通が 0/3 → 送信見送り(pending に保持。 本番が応答しない状態で"
                      "クローラを呼ばない)")
            else:
                print(_indexnow.drain(exclude=purge_failed))
        except Exception as _e:
            print(f"(IndexNow skip: {_e}) → 手動: python scripts/_indexnow.py --drain")
    print("=== 差分反映 完了 ===")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        _selftest()
    else:
        main()
