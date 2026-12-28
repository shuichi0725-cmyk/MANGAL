#!/usr/bin/env python3
"""targeted 反映 = seed変更を「変わったページだけ」高速に本番+テストへ反映。

★フルpromote(66k・~110分)+cover stage(~52分)+全索引 の3時間コースを、
  変更N頁だけなら数分に。 per-case修正(edition-override/種4/drop/title fix)の既定にする。
  フルpromoteは月次蒸留の時だけ。

処理:
  1. --drop の頁を manga.v2 / .preview-data から削除 (内部slugは索引removeへ)
  2. promote --only <changed stems>  (★書影はpromoteに統合済=別cover stage不要)
  3. 索引を --update <changed> --remove <dropped internal slugs> で本番data + .preview-data 両方 増分更新
  4. preview同期: changed頁が.preview-dataに在れば新manga.v2で上書き
  5. --push: git add + commit + push (preview自動デプロイ)

使い方:
  python scripts/_reflect-targeted.py --only golgo-13,tsuribaka-nisshi
  python scripts/_reflect-targeted.py --only yoshida-akimi --drop kawaguchi-kaiji,mizuki-shigeru --push -m "..."

注意:
  --only / --drop は **manga.v2 のファイル名(=SRC slug)**。 slug-override頁もSRC名で指定
  (例: 夜明けは yoshida-akimi。 内部slugは yoake-yoshida2012)。
"""
import os, sys, subprocess, glob, argparse, json, datetime
sys.stdout.reconfigure(encoding="utf-8")
try:
    import yaml
    # ★頁の読み込みは C 版で(2026-12-27: 1万頁の反映で、前後の控えと検証だけで十数分かかる。 読む中身は同じ)
    if hasattr(yaml, "CSafeLoader"):
        yaml.safe_load = lambda f: yaml.load(f, Loader=yaml.CSafeLoader)
except ImportError:
    yaml = None
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MV2 = os.path.join(ROOT, "data", "manga.v2")
PV = os.path.join(ROOT, ".preview-data", "manga")
PY = sys.executable

def internal_slug(stem, base):
    p = os.path.join(base, stem + ".yml")
    if not os.path.exists(p) or yaml is None:
        return stem
    try:
        d = yaml.safe_load(open(p, encoding="utf-8"))
        return (d.get("slug") if isinstance(d, dict) else None) or stem
    except Exception:
        return stem

def run(cmd):
    print(f"$ {' '.join(cmd)}", flush=True)
    r = subprocess.run(cmd, cwd=ROOT)
    if r.returncode != 0:
        print(f"  [warn] exit {r.returncode}", flush=True)
    return r.returncode

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="", help="再生成する manga.v2 stem(カンマ区切り)")
    # ★大量(数百頁〜)は1行1stemのファイルで(2026-10-20 予約頁 AniList 結線 約1,300頁。 Windows のコマンドライン長
    #   上限32k をカンマ列挙が超える)。 promote には --only-file、 索引には --update-file、 コーナーには --only-file で渡す
    ap.add_argument("--only-file", dest="only_file", default="", help="再生成する manga.v2 stem(1行1stemのファイル)")
    ap.add_argument("--drop", default="", help="削除する manga.v2 stem(カンマ区切り)")
    ap.add_argument("--push", action="store_true")
    ap.add_argument("--allow-loss", dest="allow_loss", action="store_true",
                    help="巻/版が減る反映を承認してpushする(既定は減少検出でpush中止=silent lossの防止)")
    ap.add_argument("--commit-only", dest="commit_only", action="store_true",
                    help="add+commitまでで止め、pushしない(日次/週次で途中反映を溜め、最後に1回だけpush=追いpush回避)")
    ap.add_argument("-m", "--msg", default="targeted反映")
    ap.add_argument("--no-preview", action="store_true", help="preview同期をskip")
    # ★2026-11-18: 並走中のほかの柱(完結判定・仮書影など)が data/seeds に書きかけた行を、この反映のコミットに巻き込まない。
    #   指定すると data/seeds まるごとではなく、ここに挙げた seed だけ add する(統合台帳 intake-manifest は常に add)。
    #   アイドル運転の柱⑥後段(アニメ化フラグ)は --seeds data/seeds/anime-season-links.jsonl で呼ぶ(skill idle-run)。
    ap.add_argument("--seeds", default="",
                    help="commit する seed をカンマ区切りで限定(省略 = data/seeds まるごと = 従来どおり)")
    a = ap.parse_args()
    only = [s.strip() for s in a.only.split(",") if s.strip()]
    if a.only_file:
        only += [s.strip() for s in open(a.only_file, encoding="utf-8") if s.strip()]
    only = list(dict.fromkeys(only))
    drop = [s.strip() for s in a.drop.split(",") if s.strip()]
    if not only and not drop:
        print("--only か --drop を指定", file=sys.stderr); sys.exit(1)
    # 下流(promote / 索引 / コーナー)へ渡す対象一覧。 長い時はファイルで渡す
    _only_list_file = None
    if len(",".join(only)) > 8000:
        _only_list_file = os.path.join(ROOT, ".cache", f"reflect-only-{datetime.datetime.now().strftime('%Y%m%d-%H%M%S')}.txt")
        with open(_only_list_file, "w", encoding="utf-8", newline="\n") as _lf:
            _lf.write("\n".join(only) + "\n")

    # 0. ★反映前スナップショット(2026-08-08 新設): 対象頁の ISBN集合/巻数 を控える。
    #    狙い= **実在する巻を黙って消す事故**の検出。ユーザは「不自然な数字」には気付けるが
    #    「本当にある物が無い」には**構造的に気付けない**(2026-08-08 ユーザ裁定)。
    #    増える分は無害なので通し、**減る分だけ**を反映後に必ず列挙する。
    def _snapshot(stems):
        snap = {}
        for _st in stems:
            _fp = os.path.join(MV2, _st + ".yml")
            if not os.path.exists(_fp):
                continue
            try:
                _d = yaml.safe_load(open(_fp, encoding="utf-8")) or {}
            except Exception:
                continue
            _is, _lbl = set(), set()
            for _e in (_d.get("editions") or []):
                _lbl.add(str(_e.get("label") or _e.get("type")))
                for _vs in [_e.get("volumes") or []] + [_vv.get("volumes") or [] for _vv in (_e.get("versions") or [])]:
                    for _v in _vs:
                        if _v.get("isbn13"):
                            _is.add(str(_v["isbn13"]))
                        # ★巻の版違い(特装版/限定版)も頁に載っている(2026-12-19: 特装版→通常版の入れ替え97頁で
                        #   variants へ移った38冊を「消えた」と数えて push を止めた。 _audit-isbn-loss は11/26に同じ是正済)
                        for _va in (_v.get("variants") or []):
                            if isinstance(_va, dict) and _va.get("isbn13"):
                                _is.add(str(_va["isbn13"]))
            snap[_st] = {"isbn": _is, "editions": _lbl,
                         "vols": sum(len(_e.get("volumes") or []) for _e in (_d.get("editions") or []))}
        return snap
    _before = _snapshot(only)

    # 1. drop頁削除 (内部slug回収→索引remove用)
    remove_slugs = []
    for st in drop:
        remove_slugs.append(internal_slug(st, MV2))
        for base in (MV2, PV):
            fp = os.path.join(base, st + ".yml")
            if os.path.exists(fp):
                os.remove(fp); print(f"  削除 {os.path.relpath(fp, ROOT)}", flush=True)

    # 1.2 ★drop した公開slugを prune待ち台帳へ自動記帳(2026-09-07 新設)。
    #     この台帳は3つの機構が読む唯一の接点で、**手で積み忘れると週次が止まる/穴が開く**:
    #       ① `_audit-isbn-loss.py` … 台帳に無い頁のISBN消失は「★理由なし」= preflight FAIL
    #       ② `_weekly-preflight.py` … prune待ちとして表示
    #       ③ `_weekly-finalize.py`  … 本番へ実プローブ(200ならprune忘れとしてabort)+行の自動消し込み
    #     2026-09-07 同人セレクション6頁のdropで、積み忘れ → ISBN消失10件が理由なしに出た。
    if remove_slugs:
        _pp = os.path.join(ROOT, "data", "seeds", "pending-r2-prune.jsonl")
        _have = set()
        if os.path.exists(_pp):
            for _ln in open(_pp, encoding="utf-8"):
                _ln = _ln.strip()
                if _ln.startswith("{"):
                    try:
                        _have.add(json.loads(_ln)["slug"])
                    except Exception:
                        pass
        _new = [x for x in remove_slugs if x and x not in _have]
        if _new:
            with open(_pp, "a", encoding="utf-8", newline='\n') as _f:
                for _sl in _new:
                    _f.write(json.dumps({"slug": _sl, "reason": a.msg,
                                         "at": datetime.date.today().isoformat(),
                                         "source": "reflect-targeted --drop"},
                                        ensure_ascii=False) + '\n')
            print(f"  prune待ち台帳へ記帳: {len(_new)}件 (data/seeds/pending-r2-prune.jsonl)", flush=True)

    # 1.5 ★canonicalゲート(2026-08-20 新設): 対象に edition-canonical 結線slugが含まれる時は
    #     番人(_check-edition-canonical.py)を先に通す。★壊れたcanonicalはpromoteが
    #     `except: continue` で無警告skipし、reflectは「成功」と表示する(実験人形
    #     ダミー・オスカーで実踏)ため、promoteに入る前に止めるのが唯一確実な位置。
    #     連載中の続巻取りこぼし(検査7)もここで鳴る。
    _canon_dir0 = os.path.join(ROOT, "data", "seeds", "edition-canonical")
    _gate_slugs = []
    if only and os.path.isdir(_canon_dir0):
        for st in only:
            for cand in dict.fromkeys([st, internal_slug(st, MV2)]):
                if os.path.exists(os.path.join(_canon_dir0, cand + ".yml")):
                    _gate_slugs.append(cand)
    if _gate_slugs:
        print(f"  canonicalゲート: {len(_gate_slugs)}slug を番人で検査", flush=True)
        rc = run([PY, "scripts/_check-edition-canonical.py", "--slugs", ",".join(_gate_slugs)])
        if rc != 0:
            print("★canonicalゲートNG(反映中止): 上のNGを直してから再実行。"
                  "壊れたまま進めるとpromoteが無警告skipし頁が直らない/巻が消える", file=sys.stderr)
            sys.exit(4)

    # 1.7 ★seed lintゲート(2026-08-26 新設): parse死/純粋追加台帳の減少/種4フィールド不正を
    #     promote前に止める(2スペsilent不着・全消しの汎用番人。~数秒)
    rc = run([PY, "scripts/_check-seeds.py"])
    if rc != 0:
        print("★seed lintゲートNG(反映中止): 上のFAILを直してから再実行。"
              "正当な台帳退役なら _check-seeds.py --allow-shrink を単独実行して確認後、"
              "該当seedをcommitしてから反映する", file=sys.stderr)
        sys.exit(5)

    # 2. promote --only (書影統合済)
    if only:
        # ★promote が落ちたら止める(2026-10-20 実踏: AniList dump 取り直し中に promote が EOFError で落ちたのに
        #   頁は前回のまま残るので検証ゲートを素通りし、直っていない頁で索引を作って push していた)
        _pargs = ["--only-file", _only_list_file] if _only_list_file else ["--only", ",".join(only)]
        if run([PY, "scripts/_promote-bulk-v2.py", *_pargs]) != 0:
            print("★promote が失敗した = 頁は再生成されていない。push せずに止める(上の traceback を見る)", file=sys.stderr)
            sys.exit(6)

    # 2.3 ★減少差分レポート(2026-08-08 新設): 反映で**消えた巻/版**を必ず表示する。
    #     熱愛プリンス誤deny(実在68巻)/ワイルド7の欠落13巻 のような silent loss を目に入れるのが目的。
    #     ★消えること自体は正当な場合もある(版分離で別頁へ移した/非掲載ISBNを除去した)ので止めはしないが、
    #     **--push 時だけは確認を要求**する(--allow-loss で明示承認)。
    _after = _snapshot(only)
    _loss = []
    for _st in only:
        _b, _af = _before.get(_st), _after.get(_st)
        if not _b or not _af:
            continue
        _gone = sorted(_b["isbn"] - _af["isbn"])
        _ged = sorted(_b["editions"] - _af["editions"])
        if _gone or _ged:
            _loss.append((_st, _gone, _ged, _b["vols"], _af["vols"]))
    if _loss:
        print("\n★減少検出(反映で消えた巻/版がある):", file=sys.stderr)
        for _st, _gone, _ged, _bv, _av in _loss:
            print(f"  {_st}: 巻 {_bv} → {_av}", file=sys.stderr)
            if _ged:
                print(f"     消えた版: {', '.join(_ged)}", file=sys.stderr)
            if _gone:
                print(f"     消えたISBN {len(_gone)}件: {', '.join(_gone[:12])}"
                      + (" …" if len(_gone) > 12 else ""), file=sys.stderr)
        print("  → 意図した除去(版分離で別頁へ移設/非掲載ISBN除去)ならそのまま。"
              "★心当たりが無ければ**実在する巻を消している**=止めて調べる", file=sys.stderr)
        if a.push and not a.allow_loss:
            print("  ★--push は中止した。意図した減少なら --allow-loss を付けて再実行", file=sys.stderr)
            sys.exit(3)
    elif only:
        print(f"  減少なし(対象{len(only)}頁: 巻・版とも減っていない)", flush=True)

    # 2.4 ★edition-canonical警告: canonical結線slug(golgo/釣りバカ等)は edition-overrides を
    #     直しても canonical が後勝ちで無効(2026-07-01の実事故)。修正先を間違えていないか警告。
    _canon_dir = os.path.join(ROOT, "data", "seeds", "edition-canonical")
    if os.path.isdir(_canon_dir):
        _canon = {os.path.splitext(f)[0] for f in os.listdir(_canon_dir) if f.endswith(".yml")}
        for st in only:
            if st in _canon or internal_slug(st, MV2) in _canon:
                print(f"  ★注意: {st} は edition-canonical 結線slug = 版/巻/ISBN修正は "
                      f"data/seeds/edition-canonical/{st}.yml が正(edition-overridesは上書きされ無効)", flush=True)

    # 2.5 ★検証ゲート(=Zod相当のquickチェック。落ちる頁をpush前に検出=検索404の再発防止)
    import re as _re
    _DATE = _re.compile(r"^\d{4}(-\d{2}(-\d{2})?)?$")
    _errs = []
    for st in only:
        fp = os.path.join(MV2, st + ".yml")
        if not os.path.exists(fp):
            _errs.append(f"{st}: promote後にファイル無し(SRC stem誤り?)"); continue
        try:
            d = yaml.safe_load(open(fp, encoding="utf-8"))
        except Exception as e:
            _errs.append(f"{st}: YAML parse失敗 {e}"); continue
        if not d.get("slug"): _errs.append(f"{st}: slug欠落")
        if not d.get("title"): _errs.append(f"{st}: title欠落")
        if not d.get("title_kana"): _errs.append(f"{st}: title_kana欠落")
        # ★著者role必須(Zod AuthorSchema)。eov手書きでrole忘れ→ビルドskip404の実害(ポケスペ 2026-07-11)
        _ROLES = {"writer", "artist", "writer_artist", "editor"}
        for fld in ("authors", "original_authors"):
            for _au in (d.get(fld) or []):
                if not isinstance(_au, dict) or _au.get("role") not in _ROLES:
                    _errs.append(f"{st}: {fld}にrole欠落/不正={_au!r}")
        for e in (d.get("editions") or []):
            for vs in [e.get("volumes") or []] + [vv.get("volumes") or [] for vv in (e.get("versions") or [])]:
                for v in vs:
                    n = v.get("number")
                    # ★0巻は実在する(前日譚の商業化等。可哀想な君は僕だけの甘やかな傷(0)=楽天題も(0) 2026-07-28実踏)
                    # ★.5 の半端巻も実在する(番外編。 トリニティセブン『七人の魔道士と日常風景 15.5』
                    #   9784040721446 = NDL dcndl:volume も "15.5" 2026-09-06実踏)。
                    #   規則は種4 seed lint(_check-seeds.py)と同一 = .5 以外の小数は誤記として弾く。
                    if not ((isinstance(n, int) and n >= 0) or
                            (isinstance(n, float) and n >= 0 and (n * 2) == int(n * 2)
                             and not float(n).is_integer())):
                        _errs.append(f"{st}: 不正number={n!r}")
                    rd = v.get("release_date")
                    if rd is not None and not _DATE.match(str(rd)):
                        _errs.append(f"{st}: 不正release_date={rd!r}")
                    ib = v.get("isbn13")
                    if ib is not None and len(str(ib)) != 13:
                        _errs.append(f"{st}: 不正isbn13={ib!r}")
    if _errs:
        print("\n★検証ゲートNG(push中止・修正してから再実行):", file=sys.stderr)
        for x in _errs[:20]: print(f"  {x}", file=sys.stderr)
        sys.exit(2)
    if only:
        print(f"  検証ゲートOK({len(only)}頁: slug/title/kana/number/date/isbn)", flush=True)

    # 3. 索引 増分更新 (本番 data/ + preview)
    # ★slug変更(slug-override)検知: 内部slugがSRC stemと違う頁は、旧stem名の索引エントリが
    #   残留し二重表示になる(SHERLOCK sherlock-ooinaru-game→sherlock事故 2026-07-08)。
    #   内部slug≠stem の stem を remove に追加し旧エントリを purge。
    # ★2026-12-12 実踏: SRC名 rin(ハロルド作石 RiN → 公開 rin-sakuishi2013)を purge したら、別の頁
    #   (新井英樹 RIN = SRC rin-arai-2006 → 公開 rin)の索引エントリと、そこ宛ての alias 2件まで消えた。
    #   SRC名が「別の頁の公開slug」になっている時は purge しない(slug-overrides の行き先で判定)。
    try:
        import yaml as _y
        _ov = _y.safe_load(open(os.path.join(ROOT, "data", "seeds", "slug-overrides.yml"), encoding="utf-8")) or {}
        _ov = _ov.get("overrides", _ov) if isinstance(_ov, dict) else {}
        _taken = {str((v or {}).get("slug")) for v in _ov.values() if isinstance(v, dict) and (v or {}).get("slug")}
    except Exception as _e:
        print(f"  ★slug-overrides を読めない({_e}) = slug変更purge を止める(誤purge防止)", flush=True)
        _taken = None
    for st in only:
        isl = internal_slug(st, MV2)
        if isl != st and st not in remove_slugs:
            if _taken is None or st in _taken:
                print(f"  slug変更検知: {st} → {isl} だが {st} は別の頁の公開slug = purge しない", flush=True)
                continue
            remove_slugs.append(st)
            print(f"  slug変更検知: {st} → {isl} (旧slug索引purge)", flush=True)
    upd = ",".join(only)
    rem = ",".join(remove_slugs)
    _rem_args = ["--remove", rem]
    if len(rem) > 8000:   # ★Windows のコマンドライン長(一括改名 1,735頁 2026-12-24)
        _rf = os.path.join(ROOT, ".cache", f"reflect-remove-{datetime.datetime.now():%Y%m%d-%H%M%S}.txt")
        with open(_rf, "w", encoding="utf-8", newline="\n") as _lf:
            _lf.write("\n".join(remove_slugs) + "\n")
        _rem_args = ["--remove-file", _rf]
    idx_data = [PY, "scripts/_build-list-index.py", "data/manga.v2", "data"]
    if only: idx_data += (["--update-file", _only_list_file] if _only_list_file else ["--update", upd])
    if remove_slugs: idx_data += _rem_args
    if only or remove_slugs: run(idx_data)

    # 2.9 ★drop した頁「宛て」の alias を消す(2026-11-07 新設)。
    #     後継の無い drop(非掲載)では、その頁を行き先にしていた古い alias が死に転送として残り、
    #     次の週次 preflight が「リダイレクト衛生 死に転送」で止まる(11/1〜2 の非掲載24頁+1で 32件)。
    #     消すのは「連鎖を解決した最終行先が今回 drop した slug で、かつ索引に無い」行だけ。
    #     統合 drop(drop→後継 の alias が在る)は連鎖が後継へ解決するので触らない。
    if remove_slugs:
        import re as _re, shutil as _sh
        _ap = os.path.join(ROOT, "data", "slug-aliases.yml")
        _idx = json.load(open(os.path.join(ROOT, "data", "manga-list-index.json"), encoding="utf-8"))
        _si = _idx["f"].index("slug")
        _pub = {r[_si] for r in _idx["d"]}
        _lines = open(_ap, encoding="utf-8").read().split("\n")
        _al = {}
        for _ln in _lines:
            _m = _re.match(r"^(\S+):\s*(.+)$", _ln)
            if _m:
                _al[_m.group(1)] = _m.group(2).strip()

        def _res(k):
            seen, cur = set(), _al[k]
            while cur in _al and cur not in seen:
                seen.add(cur); cur = _al[cur]
            return cur
        _gone = {x for x in remove_slugs if x and x not in _pub}
        _dead = {k: _res(k) for k in _al if _res(k) in _gone}
        if _dead:
            _bk = os.path.join(ROOT, ".cache", f"alias-bak-{datetime.datetime.now():%Y%m%d-%H%M%S}")
            os.makedirs(_bk, exist_ok=True)
            _sh.copy2(_ap, _bk)
            _keep = [l for l in _lines
                     if not ((_m := _re.match(r"^(\S+):\s*(.+)$", l)) and _m.group(1) in _dead)]
            open(_ap, "w", encoding="utf-8", newline="\n").write("\n".join(_keep))
            with open(os.path.join(ROOT, "data", "seeds", "audit-fix-changelog.jsonl"), "a",
                      encoding="utf-8", newline="\n") as _f:
                _f.write(json.dumps({"op": "alias_drop_dead", "at": datetime.date.today().isoformat(),
                                     "reason": a.msg, "removed": _dead,
                                     "backup": os.path.relpath(os.path.join(_bk, "slug-aliases.yml"), ROOT)},
                                    ensure_ascii=False) + "\n")
            print(f"  drop頁宛ての alias を削除: {len(_dead)}件 (backup {os.path.relpath(_bk, ROOT)})", flush=True)

    # 3b. ★コーナーstockの増分更新(2026-09-06 ユーザ発見「さっき消した2巻がコーナーに残ってる」)。
    #     public/data/{anniversaries,deluxe-stock,aizouban-stock,tokusouban-stock}.json は
    #     manga.v2 から作る**生成物**なので、per-case修正のたびに古くなる(週次まで直らなかった)。
    #     --only で該当頁の行だけ差し替える(66k再走査 ~5分 → 数秒)。
    if only:
        run([PY, "scripts/_gen-corner-auto.py", *(["--only-file", _only_list_file] if _only_list_file else ["--only", upd])])
        # 3c. ★試し読みの範囲(data/tameshiyomi-map.json)も作り直す(2026-10-04 ユーザ発見「9巻10巻試し読みがない」)。
        #     範囲は「索引の巻数まで構築で伸ばす」= 巻を足した頁は索引更新の後に作り直さないと週次まで古いまま。
        #     全件で数秒・BookLive へは1リクエストも出さない(title_id+巻番号の組み立てだけ)。
        run([PY, "scripts/_gen-tameshiyomi-map.py"])

    # 4. preview同期 (changed頁が.preview-dataに在れば新版で上書き) + preview索引
    #    ★内部slug≠SRC名の罠対応: preview側ファイル名はSRC名/内部slug名の両方があり得る→両方試す
    pv_changed = []
    if not a.no_preview:
        import shutil
        # ★表示語彙の seed(訳表・和名タグ表)は、テスト環境では .preview-data/seeds の「写し」を頁の要素欄が読む
        #   (loadTagI18n / loadWameiTags は DATA_DIR 配下)。 写しは手で同期する決まりしか無く、語彙に語を足しても
        #   テスト環境の頁にだけ出ない事故が起きた(2026-10-09 俺ガイル: 「ぼっち」を足したのに preview の頁に出ていなかった。
        #   索引は data/seeds を直に読むので一覧側には出る = 気づきにくい)。 反映のたびに差があれば写す。
        for _f in ("tag-i18n.yml", "wamei-tags.yml"):
            _s = os.path.join(ROOT, "data", "seeds", _f)
            _d = os.path.join(ROOT, ".preview-data", "seeds", _f)
            if os.path.exists(_s) and os.path.exists(_d):
                with open(_s, "rb") as _fs, open(_d, "rb") as _fd:
                    _same = _fs.read() == _fd.read()
                if not _same:
                    shutil.copyfile(_s, _d)
                    print(f"  preview の表示語彙を同期: .preview-data/seeds/{_f}", flush=True)
        for st in only:
            src = os.path.join(MV2, st + ".yml")
            if not os.path.exists(src):
                continue
            islug = internal_slug(st, MV2)
            for dst_name in dict.fromkeys([st, islug]):  # 順序保持dedup
                dst = os.path.join(PV, dst_name + ".yml")
                if os.path.exists(dst):
                    shutil.copyfile(src, dst); pv_changed.append(dst_name); break
        if pv_changed or remove_slugs:
            idx_pv = [PY, "scripts/_build-list-index.py", ".preview-data/manga", ".preview-data"]
            if pv_changed: idx_pv += ["--update", ",".join(pv_changed)]
            if remove_slugs: idx_pv += _rem_args
            run(idx_pv)

    # 4b. ★転送ファイル(public/_redirects + .cache/redirects.json)を slug-aliases.yml から作り直す(2026-10-22 新設)。
    #     drop/統合で alias を足しても再生成を誰も呼ばず、週次 preflight の「リダイレクト衛生 形状NG」で
    #     毎回止まっていた(10/20 の二重頁4+ギャングキング等 6件)。 ~1秒・冪等(alias 不変なら差分なし)なので毎回回す。
    #     本番KVへの投入は週次 r2-sync の自動連鎖 / _kv-redirects-sync.py の役目(ここでは書かない)。
    #     ★preview 索引を作り直した「後」に回す(2026-12-28): テスト環境(Pages)は先頭の2,000行しか読まず、preview に在る頁の分を
    #       索引で見て先頭に置く。前に回すと、同じ反映で preview に入った頁の転送が後ろに回り、テスト環境で404になる(銃夢)。
    run([PY, "scripts/_gen-redirects.py"])

    print(f"\n=== targeted反映 完了 === 再生成{len(only)} / drop{len(drop)} / preview同期{len(pv_changed)}", flush=True)

    # 5. commit(+push) (★seed変更(edition-overrides/種4/slug等)も含める=反映の source も永続化)
    #   --commit-only = pushせずcommitまで(日次/週次で途中反映を溜め、最後に1回だけpush=追いpush回避)。
    if a.push or a.commit_only:
        # ★統合台帳を自動集約(数秒)=「節目で手動」だと忘れて台帳が死ぬ、の恒久対策
        run([PY, "scripts/_manifest-consolidate-ops.py"])
        # ★slug-aliases/_redirects/主要索引も必ずadd(per-case修正で毎回触るのに漏れ→301切れ+版タブ消失事故 2026-07-08)
        # ★manga-alt-index/manga-list-head も索引出力(追跡対象)= addリスト漏れで未commitのまま残る事故
        #   (2026-07-27 日次蒸留で実踏)。list-index/search-index はgitignore(巨大)なので -f せず、
        #   ignored混在で git add が exit 1 を返しても他パスは add 済み = 続行してよい。
        seed_paths = ([x.strip() for x in a.seeds.split(",") if x.strip()] + ["data/seeds/intake-manifest"]) if a.seeds else ["data/seeds"]
        _add = (["git", "add", ".preview-data", "data/manga-catch-index.json", *seed_paths,
             "data/slug-aliases.yml", "public/_redirects",
             "data/manga-alt-index.json", "data/manga-list-head.json",
             "data/manga-list-index.json",
             # ★試し読みの範囲(3c で作り直す生成物)もadd。漏れていて反映のたびに未commitの差分が残っていた(2026-10-13)。
             "data/tameshiyomi-map.json",
             # ★コーナーstock(3b で増分更新した生成物)も必ずadd。addし忘れると本番/previewに
             #   古いstockが出続ける(2026-09-06 特装版コーナーに削除済みの巻が残っていた)。
             "public/data/anniversaries.json", "public/data/deluxe-stock.json",
             "public/data/aizouban-stock.json", "public/data/tokusouban-stock.json"])
        # ★書込拒否(exit 128)は、先に手で git add した物が在ると下の「何もステージされていない」では見つからず、
        #   種もデータも入らない commit ができる(2026-12-28 実踏)。終わり方の番号で見て、3回までやり直す。
        import time as _t
        for _n in range(4):
            _rc = run(_add)
            if _rc != 128:
                break
            _t.sleep(5)
        else:
            print("★git add が .git に書けない(exit 128 が4回)= commit せずに止める。git status を見て手で add/commit する", file=sys.stderr)
            sys.exit(7)
        # ★git add が .git への書込拒否(Permission denied / failed to insert into database = exit 128)で落ちると、
        #   何もステージされないまま commit が「no changes added」で終わり、反映は「完了」と出る(2026-12-11 日次で実踏:
        #   続巻81頁が未commitのまま残った)。ignored混在の exit 1 は従来どおり続行し、128 だけ1回やり直して、だめなら止める。
        if run(["git", "diff", "--cached", "--quiet"]) == 0 and run(["git", "diff", "--quiet", "--", *seed_paths, "data/manga-list-index.json"]) != 0:
            _t.sleep(3)
            run(["git", "add", *seed_paths, ".preview-data", "data/manga-list-index.json", "data/manga-catch-index.json",
                 "data/manga-alt-index.json", "data/manga-list-head.json", "data/tameshiyomi-map.json"])
            if run(["git", "diff", "--cached", "--quiet"]) == 0:
                print("★git add が何もステージできなかった(.git への書込拒否など)= commit せずに止める。"
                      "git status を見て手で add/commit する", file=sys.stderr)
                sys.exit(7)
        run(["git", "commit", "-q", "-m", a.msg])
        if a.push:
            run(["git", "push"])
        else:
            print("(--commit-only: pushは保留。最後に1回だけ git push する)", flush=True)

if __name__ == "__main__":
    main()
