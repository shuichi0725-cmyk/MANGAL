#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""本番疎通確認 (2026-07-10 弱モデル耐性: URL手打ち誤検証=2026-07-04 /data/事故 の根絶)。

  python scripts/_prod-smoke.py             # 全チェック(contact POST含む)
  python scripts/_prod-smoke.py --no-post   # contact送信をskip(デプロイ直後以外の練習/検証用)
  python scripts/_prod-smoke.py --base https://... # ドメイン差し替え
  python scripts/_prod-smoke.py --force-post  # 直近に送っていても contact POST する
  ★contact POST は1回ごとにユーザへお問い合わせメールが1通届く(2026-12-09 ユーザ指摘「二回メール来てた」=
    finalize が途中abort→再実行で疎通が2回走った)。成功したら .cache/smoke-contact-post.json に時刻を残し、
    12時間以内の再実行では送らない(同じデプロイの検証は1通で足りる)。

チェック(skill weekly-distill 手順5の機械化。FAILが1つでも exit 1):
  / , /manga/urusei-yatsura , /contact , /about → 200(HTMLは ?v= でedge cacheバイパス)
  作品頁: 題を含む + ¥ 非含有(価格静的表示の禁止)
  ★索引はルート直下 /manga-list-index.json → 200 かつ 5MB超(preview索引66k化事故ガード)
  /data/anniversaries.json → 200
  POST /api/contact {"body":"smoke"} → {"ok":true}
"""
import json, os, sys, time, urllib.request, urllib.error

sys.stdout.reconfigure(encoding="utf-8")
BASE = "https://mangal-db.com"
results = []
POST_STAMP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".cache", "smoke-contact-post.json")
POST_WINDOW_H = 12


def req(path, method="GET", body=None, bypass=False):
    url = BASE + path + (("&" if "?" in path else "?") + f"v={int(time.time())}" if bypass else "")
    r = urllib.request.Request(url, method=method,
                               data=json.dumps(body).encode() if body else None,
                               headers={"Content-Type": "application/json", "User-Agent": "mangal-smoke"})
    try:
        with urllib.request.urlopen(r, timeout=60) as resp:
            return resp.status, resp.read(), dict(resp.headers)
    except urllib.error.HTTPError as e:
        return e.code, b"", {}
    except Exception as e:
        return None, str(e).encode(), {}


def check(name, cond, detail=""):
    results.append(cond)
    print(("  PASS " if cond else "  FAIL ") + name + (f"  [{detail}]" if detail and not cond else ""))


def main():
    global BASE
    if "--base" in sys.argv:
        BASE = sys.argv[sys.argv.index("--base") + 1].rstrip("/")
    do_post = "--no-post" not in sys.argv
    print(f"本番疎通: {BASE}")

    for path in ("/", "/contact", "/about"):
        st, _, _ = req(path, bypass=True)
        check(f"GET {path} = 200", st == 200, f"got {st}")

    st, body, _ = req("/manga/urusei-yatsura", bypass=True)
    check("GET /manga/urusei-yatsura = 200", st == 200, f"got {st}")
    if st == 200:
        html = body.decode("utf-8", "replace")
        check("作品頁に題(うる星やつら)がある", "うる星やつら" in html)
        check("作品頁に ¥ が無い(価格静的表示禁止)", "¥" not in html,
              f"¥ 出現 {html.count('¥')} 回(動的取得に直すまで公開不可)")

    # ★索引=ルート直下(/data/ ではない)+5MBガード
    st, body, hdr = req("/manga-list-index.json")
    size = int(hdr.get("Content-Length") or len(body))
    check("GET /manga-list-index.json = 200 (★ルート直下)", st == 200, f"got {st}")
    check(f"索引サイズ {size/1e6:.1f}MB > 5MB(preview索引化ガード)", size > 5_000_000)

    st, _, _ = req("/data/anniversaries.json")
    check("GET /data/anniversaries.json = 200", st == 200, f"got {st}")

    # ★索引ハブ(2026-08-31 新設面): /titles空ビルド事故(staging未同期→_emptyのみ)の恒久番人。
    #   a-1(あ行1頁目)は作品が存在する限り必ず在る安定キー。
    st, body, _ = req("/titles/a-1", bypass=True)
    check("GET /titles/a-1 = 200(題名索引ハブ)", st == 200, f"got {st}")
    if st == 200:
        check("題名索引に作品リンクがある", b'href="/manga/' in body,
              "空ビルド疑い(titles-pages.json のstaging同期を確認)")
    st, _, _ = req("/authors", bypass=True)
    check("GET /authors = 200(著者索引)", st == 200, f"got {st}")

    # ★301リダイレクト追跡 (2026-08-26 新設): KV `REDIRECTS` の陳腐化検出。
    #   slug-aliases.yml の1件を実プローブし「旧URL→200 かつ 最終URLが新slug」を確認。
    #   KV同期忘れ/失敗だと旧URLが404(=2026-08-17型の窓)でここが鳴る。
    try:
        import os as _os
        _root = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
        _al, _to = None, None
        for _ln in open(_os.path.join(_root, "data", "slug-aliases.yml"), encoding="utf-8"):
            _ln = _ln.strip()
            if _ln and not _ln.startswith("#") and ": " in _ln:
                _al, _to = (x.strip() for x in _ln.split(": ", 1))
                break
        if _al:
            _r2 = urllib.request.Request(BASE + f"/manga/{_al}", headers={"User-Agent": "mangal-smoke"})
            try:
                with urllib.request.urlopen(_r2, timeout=60) as _resp:
                    _fin, _stat = _resp.geturl(), _resp.status
            except urllib.error.HTTPError as _e:
                _fin, _stat = "", _e.code
            check(f"301追跡 /manga/{_al[:30]} → /manga/{_to[:30]} (KVリダイレクト生存)",
                  _stat == 200 and f"/manga/{_to}" in _fin,
                  f"got {_stat} final={_fin[:80]}(KV未同期なら python scripts/_kv-redirects-sync.py)")
        else:
            print("  SKIP 301追跡 (slug-aliases.yml から alias を取れず)")
    except Exception as _e:
        print(f"  SKIP 301追跡 ({_e})")

    # ★配信キャッシュの検査 (2026-09-09 実害の再発防止)。
    #   症状: リンクを押すと先週の頁・再読込で最新・エッジpurgeでも直らない。
    #   原因: RSCペイロード(.txt)が ASSET(ブラウザ24時間)に落ち、HTML(60秒)と1440倍ずれていた
    #        + Cloudflare「ブラウザ キャッシュ TTL=4時間」が短い値を引き上げていた。
    #   ★**bypass を使わない**のが肝: cache-buster付きだと Worker の生の値(正しい60)が見えてしまい、
    #     利用者が実際に受け取る値(エッジ経由で書き換えられた後)を検査できない。
    #   見るのは「HTMLと.txtが一致していること」と「両方とも短いこと」= 機構が変わっても効く不変条件。
    import re as _re

    def _max_age(path):
        _st, _b, _h = req(path)
        _cc = _h.get("Cache-Control") or _h.get("cache-control") or ""
        _m = _re.search(r"max-age=(\d+)", _cc)
        return (int(_m.group(1)) if _m else None), _cc

    _html_ma, _html_cc = _max_age("/")
    _txt_ma, _txt_cc = _max_age("/index.txt")
    _mtxt_ma, _mtxt_cc = _max_age("/manga/urusei-yatsura.txt")

    check("HTMLのbrowser cacheが短い(<=300秒)", _html_ma is not None and _html_ma <= 300,
          f"/ = {_html_cc!r}(CFの『ブラウザ キャッシュ TTL』が『既存のヘッダーを尊重』か確認)")
    check("RSC(.txt)がHTMLと同じ寿命", _txt_ma is not None and _txt_ma == _html_ma,
          f"/index.txt = {_txt_ma} / HTML = {_html_ma}(workers/r2-serve.js の cacheControl を確認)")
    check("作品頁のRSC(.txt)も同じ寿命", _mtxt_ma is not None and _mtxt_ma == _html_ma,
          f"/manga/urusei-yatsura.txt = {_mtxt_ma} / HTML = {_html_ma}")

    _st_ma, _st_cc = _max_age("/_next/static/chunks/webpack-hash.js")
    if _st_ma is None:
        print("  SKIP /_next/static の検査 (プローブ用の固定キーが無い)")
    else:
        check("/_next/static は長期immutable", "immutable" in _st_cc and _st_ma >= 86400, f"{_st_cc!r}")

    if do_post and "--force-post" not in sys.argv:
        try:
            _last = json.load(open(POST_STAMP, encoding="utf-8"))
            _age = (time.time() - _last["at"]) / 3600
            if _last.get("base") == BASE and _age < POST_WINDOW_H:
                do_post = False
                print(f"  SKIP POST /api/contact (直近 {_age:.1f} 時間前に送信成功済み=メール二重送信を避ける。送るなら --force-post)")
        except (FileNotFoundError, ValueError, KeyError):
            pass
    if do_post:
        st, body, _ = req("/api/contact", method="POST", body={"body": "smoke"})
        okj = False
        try:
            okj = json.loads(body.decode("utf-8")).get("ok") is True
        except Exception:
            pass
        check('POST /api/contact → {"ok":true}', st == 200 and okj, f"got {st} {body[:80]!r}")
        if st == 200 and okj:
            os.makedirs(os.path.dirname(POST_STAMP), exist_ok=True)
            json.dump({"at": time.time(), "base": BASE}, open(POST_STAMP, "w", encoding="utf-8"))
    elif "--no-post" in sys.argv:
        print("  SKIP POST /api/contact (--no-post)")

    ng = results.count(False)
    print(f"\n結果: PASS {results.count(True)} / FAIL {ng}")
    sys.exit(1 if ng else 0)


if __name__ == "__main__":
    main()
