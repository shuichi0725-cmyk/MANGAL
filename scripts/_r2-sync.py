"""R2 一括/差分アップロード(S3互換API・並列)。 [[hosting_worker_r2_architecture]]

out/(next export 出力)を R2 バケットへ同期する。
- ★初回フル(~14万ファイル)も増分(月次蒸留=数百ファイル)も同じ経路。並列なので per-file wrangler より桁違いに速い。
- 各ファイルの sha256 を manifest(.cache/r2-manifest.json)と比較し、変更/新規のみ PUT。
- ★manifest が壊れた/キーが欠けた時は、R2 の ETag(単一partは=MD5)と照合して「本番と中身が同一」の
  キーを PUT 省略し、manifest を書き戻して復元する(= 全件上げ直しを避ける。--no-reconcile で無効化)。
- Content-Type を拡張子から付与(配信WorkerもCT再設定するが倉庫側も正しく持つ)。
- --prune でローカルに無いキーを R2 から削除。 --create-bucket で無ければバケット作成。

認証(env、Cloudflare ダッシュボード R2 → "Manage R2 API Tokens" で発行):
  R2_ACCOUNT_ID         = 774e95ed884a48e76ffb5aa78ae7e037
  R2_ACCESS_KEY_ID      = <R2 Access Key ID>
  R2_SECRET_ACCESS_KEY  = <R2 Secret Access Key>

使い方:
  python scripts/_r2-sync.py --bucket mangal-site --create-bucket   # 初回(バケット作成+全PUT)
  python scripts/_r2-sync.py --bucket mangal-site                   # 増分(差分PUTのみ)
  python scripts/_r2-sync.py --bucket mangal-site --prune           # 差分PUT + 不要キー削除
  python scripts/_r2-sync.py --dry                                  # 計算だけ(PUTしない)
"""
import os, sys, json, time, hashlib, argparse
from concurrent.futures import ThreadPoolExecutor, as_completed

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _r2_manifest

ROOT = os.getcwd()
OUT = os.path.join(ROOT, "out")
MANIFEST = os.path.join(ROOT, ".cache", "r2-manifest.json")

CT = {
    ".html": "text/html; charset=utf-8", ".json": "application/json; charset=utf-8",
    ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
    ".svg": "image/svg+xml", ".webp": "image/webp", ".png": "image/png",
    ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif",
    ".woff2": "font/woff2", ".woff": "font/woff", ".ttf": "font/ttf",
    ".xml": "application/xml; charset=utf-8", ".txt": "text/plain; charset=utf-8",
    ".ico": "image/x-icon", ".webmanifest": "application/manifest+json",
}

def content_type(key):
    _, ext = os.path.splitext(key)
    return CT.get(ext.lower(), "application/octet-stream")

def walk(d):
    for root, _, files in os.walk(d):
        for name in files:
            yield os.path.join(root, name)

def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

def md5(p):
    h = hashlib.md5()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bucket", default="mangal-site")
    ap.add_argument("--create-bucket", action="store_true")
    ap.add_argument("--prune", action="store_true")
    ap.add_argument("--prune-max", type=int, default=3000,
                    help="prune の削除上限(既定3000)。 超えたら削除せず報告のみ = ビルド事故の全消し防止")
    ap.add_argument("--prune-floor", type=float, default=0.9,
                    help="prune を許す最低ビルド率(既定0.9)。 out/ の manga頁数 < 前回×これ なら削除中止")
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--no-kv", action="store_true",
                    help="同期成功後の _kv-redirects-sync.py 自動連鎖を抑止(既定=mangal-siteなら実行)")
    ap.add_argument("--no-reconcile", action="store_true",
                    help="manifest 欠損キーの ETag 照合補完をしない(= 欠損は全て PUT し直す)")
    ap.add_argument("--no-indexnow", action="store_true",
                    help="変更/削除した頁URLを IndexNow pending に積まない(既定=mangal-siteなら積む。送信は finalize)")
    ap.add_argument("--workers", type=int, default=32)
    a = ap.parse_args()

    if not os.path.isdir(OUT):
        print("out/ が無い。 先に next build(static export)。"); sys.exit(1)

    # --- ★本番索引 overlay (= 構造欠陥の恒久対策 2026-07-02) ---
    # public/ の索引は **preview専用(1400件subset)** で、next export が out/ にそのまま継承する。
    # 上書きせず R2 同期すると本番の一覧/検索が 1400件になる。ここで data/ の本番索引で必ず上書きする。
    import shutil
    # ★索引の一覧は scripts/_index_files.py が単一ソース(2026-09-23 列形式索引の追加で集約)。
    #   列形式は行配列から派生 = 送る直前に内容ハッシュを照合し、古ければ作り直す。
    from _index_files import INDEX_FILES, ensure_columnar
    print(f"  列形式索引: {ensure_columnar(os.path.join(ROOT, 'data'))}")
    _IDX = INDEX_FILES
    for name in _IDX:
        src = os.path.join(ROOT, "data", name)
        dst = os.path.join(OUT, name)
        if not os.path.exists(src):
            print(f"★abort: 本番索引が無い data/{name} (= _build-list-index.py data/manga.v2 data を先に)"); sys.exit(3)
        shutil.copyfile(src, dst)
        print(f"  本番索引 overlay: {name} ({os.path.getsize(src)/1048576:.1f}MB)")
    # guard: 一覧索引が小さすぎる(<5MB)= preview subset を焼こうとしている
    if os.path.getsize(os.path.join(OUT, "manga-list-index.json")) < 5 * 1048576:
        print("★abort: manga-list-index.json が 5MB 未満 = preview subset 疑い。data/ の生成元を確認。"); sys.exit(3)
    # ★本棚の巻の書影(vc/NN.json 64本・2026-10-31)も同じ理由で data/vc の本番版で必ず上書きする
    #   (public/vc はテスト環境用。 無いまま --prune すると本番の vc/ が消えて本棚のタイルが書影なしになる)
    from _index_files import VC_FILES, VC_MIN_BYTES
    _vc_total = 0
    for name in VC_FILES:
        src = os.path.join(ROOT, "data", name)
        if not os.path.exists(src):
            print(f"★abort: 本番の巻の書影索引が無い data/{name} (= python scripts/_build-vol-covers.py data/manga.v2 data。週次は step1 の vol-covers)"); sys.exit(3)
        dst = os.path.join(OUT, name)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(src, dst)
        _vc_total += os.path.getsize(src)
    if _vc_total < VC_MIN_BYTES:
        print(f"★abort: data/vc が計 {_vc_total/1048576:.1f}MB = テスト環境の抜粋疑い(本番は約14.7MB)。生成元を確認。"); sys.exit(3)
    print(f"  本番 巻の書影 overlay: vc/ {len(VC_FILES)}本 ({_vc_total/1048576:.1f}MB)")
    # --- 本番カレンダー overlay は廃止 (2026-09-14) ---
    #   ホームの CalendarView / TimeMachine を撤去し、サイト上に /calendar/*.json を
    #   読む所が無くなったため out/calendar を作らない。data/calendar 自体は残す
    #   (= _gen-shinkan-data.py の入力。配信しない内部中間物)。
    #   ★R2に残っている既存の calendar/** は別途 prune が要る(このscriptは消さない)。

    # ★.env.local から R2_* を自動読込(CR/空白strip。 bash export経由のCRLF事故 2026-07-03 の恒久対策)
    envp = os.path.join(ROOT, ".env.local")
    if os.path.exists(envp) and not os.environ.get("R2_ACCOUNT_ID"):
        for ln in open(envp, encoding="utf-8"):
            ln = ln.strip()
            if ln.startswith("R2_") and "=" in ln:
                k, v = ln.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())
    acct = os.environ.get("R2_ACCOUNT_ID")
    akid = os.environ.get("R2_ACCESS_KEY_ID")
    secret = os.environ.get("R2_SECRET_ACCESS_KEY")
    if not a.dry and not (acct and akid and secret):
        print("認証 env が無い: R2_ACCOUNT_ID / R2_ACCESS_KEY_ID / R2_SECRET_ACCESS_KEY を設定。 (--dry なら不要)")
        sys.exit(2)

    # --- 差分計算 ---
    prev, mstatus = _r2_manifest.load(MANIFEST)   # 破損は退避され {} (= 全キー欠損)で返る
    nextm, to_put = {}, []
    for p in walk(OUT):
        key = os.path.relpath(p, OUT).replace("\\", "/")
        h = sha(p)
        nextm[key] = h
        if prev.get(key) != h:
            to_put.append((key, p))
    to_del = [k for k in prev if k not in nextm]
    print(f"ローカル {len(nextm)} files / 変更 {len(to_put)} / 削除候補 {len(to_del)}")

    # ★prune の安全弁 (2026-07-26 導入)。
    #   背景: prune 無しで運用してきたため、非掲載判定でローカルから消した頁の HTML が R2 に残り続け、
    #   **孤児 1,041頁が本番で200のまま**だった([[r2_orphan_pages_prune_missing]])。
    #   一方 prune は「out/ に無いキーを全消し」なので、ビルドが途中で失敗した回に走ると本番が消し飛ぶ。
    #   そこで **消さない方向に倒す**ガードを置く(判定は --dry でも表示される)。
    _lo = sum(1 for k in nextm if k.startswith("manga/") and k.endswith(".html"))
    _pr = sum(1 for k in prev if k.startswith("manga/") and k.endswith(".html"))
    prune_block = None
    if _pr and _lo < _pr * a.prune_floor:
        prune_block = (f"ビルド不足の疑い: out/ の manga頁 {_lo:,} < 前回 {_pr:,} × {a.prune_floor} "
                       f"= {int(_pr * a.prune_floor):,}。 next build が途中で落ちた可能性")
    elif len(to_del) > a.prune_max:
        prune_block = f"削除候補 {len(to_del):,} > --prune-max {a.prune_max:,}"
    if a.prune:
        print(f"  prune判定: manga頁 前回{_pr:,} → 今回{_lo:,} / "
              + (f"★中止({prune_block})" if prune_block else f"実行可(削除 {len(to_del):,})"))

    if a.dry:
        print("(--dry: アップロードせず終了)"); return

    import boto3
    from botocore.config import Config
    _r2_manifest.ensure_ca_bundle()
    s3 = boto3.client(
        "s3", endpoint_url=f"https://{acct}.r2.cloudflarestorage.com",
        aws_access_key_id=akid, aws_secret_access_key=secret, region_name="auto",
        config=Config(retries={"max_attempts": 5, "mode": "standard"}, max_pool_connections=a.workers + 4),
    )

    if a.create_bucket:
        try:
            s3.head_bucket(Bucket=a.bucket); print(f"バケット {a.bucket} 既存")
        except Exception:
            s3.create_bucket(Bucket=a.bucket); print(f"バケット {a.bucket} 作成")

    # --- ★manifest 欠損キーの補完 (2026-07-17) ---
    # manifest 破損/欠落で「前回何を上げたか」を失うと、中身が同じでも全件 PUT し直しになる。
    # R2 の ETag(単一part upload では = 内容の MD5)と ローカルの MD5 を突き合わせ、
    # 同一のキーは PUT を省く(manifest 自体は末尾の json.dump(nextm) が全キー書き戻して復元する)。
    # ★対象は manifest に記録の無いキーだけ。記録が在るキーの差分判定(sha256)には触らない。
    # ★一致が保証するのは内容だけ。Content-Type は前回この同じスクリプトが PUT 時に付けている前提。
    missing = [(k, p) for (k, p) in to_put if k not in prev]
    # ★ETag実物照合の適用範囲を拡大 (2026-08-26 ユーザ裁定「こういうのは困る」):
    #   旧=「manifestに記録の無いキー」だけ照合。前回runが最後の1件失敗でmanifest未保存だと
    #   全キーが「記録あり・hash不一致(先週manifest比)」になり、R2に既に上がっている18万件を
    #   まるごと再PUTした(2026-08-26実害=Class A 37万回の無駄・$4.50超過)。
    #   新=要PUTが大きい時(>5,000)は全to_putをETag照合し、実物と同一なら省く。
    #   LISTは~1,000key/回=18万objでも約190回のClass A(PUT18万回の1/1000)。
    _recon = missing
    if len(to_put) > 5000 and not a.no_reconcile:
        _recon = to_put
    n_list_ops = 0
    _seed_pairs = []   # ETag照合でPUTを省いたキー(= R2に既に同内容が居る)。 通知しないが本文台帳には記録する
    if _recon and not a.no_reconcile:
        print(f"ETag実物照合 {len(_recon)} キー(manifest={mstatus}) → R2と同一内容はPUT省略")
        etags = {}
        for page in s3.get_paginator("list_objects_v2").paginate(Bucket=a.bucket):
            n_list_ops += 1
            for o in page.get("Contents", []):
                et = o["ETag"].strip('"')
                if "-" not in et:   # multipart の ETag は MD5 でない = 照合不可 → PUT 対象のまま残す
                    etags[o["Key"]] = et
        skip = {k for k, p in _recon if etags.get(k) == md5(p)}
        _seed_pairs = [it for it in to_put if it[0] in skip]
        to_put = [it for it in to_put if it[0] not in skip]
        print(f"  同一 {len(skip)} キー(PUT省略) / 要PUT {len(to_put)}")

    # ★PUT開始前の予算予告 (2026-08-26): 今回のPUT予定を今期累計に足した見込みを先に言う。
    #   超過見込みでも中断はしない(週次は必ず出す=ユーザ裁定)が、驚き請求を根絶する。
    try:
        import _r2_ops_ledger as _rl
        _used = _rl.period_total()
        _after = _used + len(to_put) + n_list_ops
        print(f"予算予告: 今期Class A {_used:,} + 今回予定 {len(to_put) + n_list_ops:,} = {_after:,} / 枠 1,000,000"
              + ("  ★★この同期で超過見込み($4.50)。中断するなら今(Ctrl+C=PUT開始前)" if _after > 1_000_000 else ""))
    except Exception:
        pass

    done = [0]
    def put(item):
        key, p = item
        # ★個別リトライ(2026-08-26 実害: 18万PUT中1-2件がServiceUnavailable
        #   「Reduce your concurrent request rate for the same object」でrun全体が失敗し、
        #   manifest未保存→再走=全量PUTのループに。R2の一時エラーはbackoffで即回復する)
        for _try in range(4):
            try:
                with open(p, "rb") as f:
                    s3.put_object(Bucket=a.bucket, Key=key, Body=f.read(), ContentType=content_type(key))
                break
            except Exception as _e:
                if _try == 3 or not any(t in str(_e) for t in
                        ("ServiceUnavailable", "SlowDown", "Reduce your concurrent", "InternalError", "RequestTimeout")):
                    raise
                time.sleep(2 ** _try + 1)
        done[0] += 1
        if done[0] % 500 == 0:
            print(f"  ...{done[0]}/{len(to_put)} put")
        return key

    errs = []
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = {ex.submit(put, it): it[0] for it in to_put}
        for fu in as_completed(futs):
            try:
                fu.result()
            except Exception as e:
                errs.append((futs[fu], str(e)))

    if a.prune and to_del:
        _blocked = prune_block
        # ★削除キーは必ず先にログへ(消した後で「何を消したか」を辿れるように。 再生成は build で可能)
        _log = os.path.join(ROOT, ".cache", f"r2-pruned-{time.strftime('%Y%m%d-%H%M%S')}.txt")
        os.makedirs(os.path.dirname(_log), exist_ok=True)
        with open(_log, "w", encoding="utf-8") as f:
            f.write("\n".join(to_del))
        if _blocked:
            print(f"★prune 中止({_blocked})。 削除は行わず PUT のみ完了。")
            print(f"  意図した削除なら内容を確認のうえ再実行: --prune --prune-max {len(to_del) + 100}")
            print(f"  削除候補一覧 → {_log}")
        else:
            for i in range(0, len(to_del), 1000):
                batch = to_del[i:i + 1000]
                s3.delete_objects(Bucket=a.bucket, Delete={"Objects": [{"Key": k} for k in batch]})
            print(f"prune: {len(to_del):,} 削除 (一覧 → {_log})")

    if errs:
        print(f"★失敗 {len(errs)} 件(manifest更新せず再実行で再試行):")
        for k, e in errs[:10]:
            print(f"  {k}: {e}")
        sys.exit(3)

    os.makedirs(os.path.dirname(MANIFEST), exist_ok=True)
    # ★消さなかったキーは台帳に残す(2026-12-26 週次で実踏): 旧=削除を止めた回(prune_block)も --prune 無しの回も、
    #   台帳を out/ の中身だけで上書きしていた。案内どおり `--prune --prune-max N` で再実行しても候補が0件になり、
    #   改名・非掲載の旧ページ(この日は 5,752 キー)が本番に200で残り続ける(孤児1,041頁と同じ型)。
    _kept = [k for k in to_del if not a.prune or prune_block]
    for k in _kept:
        nextm[k] = prev[k]
    if _kept:
        print(f"  消していないキー {len(_kept):,} 件は台帳に残した(次の --prune で消せる)")
    json.dump(nextm, open(MANIFEST, "w", encoding="utf-8"))
    print(f"完了: put {len(to_put)} / manifest更新 {MANIFEST}")

    # ★索引の事前圧縮版(2026-11-17・scripts/_index_br.py)。 元を全部置いた後に、out/ の中身と同じ MD5 の版を置く。
    #   変わっていなければ head だけ(圧縮も PUT もしない)。 manifest には載せない(= --prune の対象外・古い版は sync_br が消す)。
    #   失敗しても止めない(Worker は従来の配り方に戻るだけ)。
    try:
        from _index_br import BR_SOURCES, sync_br
        print(sync_br(s3, a.bucket, {k: os.path.join(OUT, k) for k in BR_SOURCES if k in nextm}))
    except Exception as _e:
        print(f"(事前圧縮版 skip: {_e})")

    # ★IndexNow (2026-09-04): 変更/削除した頁URLを pending に積む。 送信は _weekly-finalize.py の
    #   edge purge 後(= エンジンが取りに来た時に旧キャッシュを掴ませない)。 失敗しても同期は止めない。
    # ★積むのは pending_add_files = **本文が変わった頁だけ**(2026-09-04 案A-2)。 全頁HTMLに
    #   ハッシュ付きチャンク名が埋まる以上、ここの to_put(byte差分)は「コードを直した週=全頁」になる。
    #   PUT は全部要る(byteが違う)が、IndexNow に流すのは中身が変わった頁だけ。
    if a.bucket == "mangal-site" and not a.no_indexnow:
        try:
            import _indexnow
            _dels = to_del if (a.prune and to_del and not prune_block) else []
            print(_indexnow.pending_add_files(to_put, _dels, "r2-sync", seed_pairs=_seed_pairs))
        except Exception as _e:
            print(f"(IndexNow pending 積み skip: {_e})")

    # ★Class A 使用量の簿記+予算番人 (2026-08-26 ユーザ裁定「週次は絶対毎週やる」=共通module化)
    try:
        import _r2_ops_ledger as _rl
        _rl.record(len(to_put), n_list_ops, "r2-sync")
        print(_rl.report())
    except Exception as _e:
        print(f"(ops簿記スキップ: {_e})")

    # ★KVリダイレクト自動連鎖 (2026-08-26 恒久化): _kv-redirects-sync.py は「r2-sync直後のみ実行可」
    #   (途中実行=未deploy宛先への301で404化、2026-08-17実害900件)という一点タイミングを人が
    #   覚える構造だった。同期成功のここで自動実行=タイミング制約をコードで強制。--no-kv で抑止可。
    if a.bucket == "mangal-site" and not a.no_kv:
        print("\n→ KVリダイレクト同期(_kv-redirects-sync.py 自動連鎖)")
        import subprocess as _sp
        _r = _sp.run([sys.executable, os.path.join(ROOT, "scripts", "_kv-redirects-sync.py")], cwd=ROOT)
        if _r.returncode != 0:
            print("★KVリダイレクト同期 失敗: R2は同期済みだが301が旧mapのまま"
                  "(rename頁の旧URLが404の窓)。`python scripts/_kv-redirects-sync.py` を単独で再実行すること")
            sys.exit(4)

if __name__ == "__main__":
    main()
