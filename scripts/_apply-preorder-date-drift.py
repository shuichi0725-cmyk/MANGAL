#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""発売日ドリフトの適用 (= `_audit-preorder-date-drift.py` の後段。 2026-09-04)

★★2027-01-01 ユーザ裁定「発売日の情報源の柱は楽天。楽天の情報が変わったのならそれに合わせて良い」
  = 楽天の今の値にそろえる。国会図書館との一致は求めない(旧ゲートは廃止・国会への照会もしない)。

止めるのは次の時だけ:
  1. 楽天の値が日まで無い / 3年より先(未定の仮の日付・打ち間違い)
  2. 同じISBNが2つ以上の頁に在る(isbn-dup 案件)
  3. 発売済みで、今の値が楽天由来でない(昔の本の初版/再版に触らない)
  4. 固定頁 edition-overrides.json の巻(本体を手で直す)

書くもの (= 純粋追加 + 可逆):
  - data/seeds/release-date-override.jsonl に1行追記 (reason: preorder-date-drift)
    ★promote は本流でも予約頁合流でもこれを最優先で読む(2026-09-04 に予約側も結線済)
  - PREORDER 層は data/seeds/preorder-pages/<stem>.yml の release_date も同値に更新
    (= 恒久保管庫が古い値を持ち続けないように。 行単位の外科的置換=書式を壊さない)
  - SEED4 層は data/seeds/volumes-supplement*.yml の release_date も同値に更新
  - extra-editions.yml / edition-canonical/*.yml の巻は本体の release_date も更新(上書きの種が効かないため)
  - .cache/preorder-date-drift-stems.txt に対象 stem (= `_reflect-targeted.py --only` に渡す)
  - 保留は docs/production-diagnostics/preorder-date-drift-review.tsv に理由つきで

使い方:
  python scripts/_apply-preorder-date-drift.py             # dry-run (既定)
  python scripts/_apply-preorder-date-drift.py --apply
"""
import argparse
import glob
import io
import json
import os
import re
import sys
from collections import Counter
from datetime import date, timedelta

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

TSV = os.path.join(ROOT, "docs", "production-diagnostics", "preorder-date-drift.tsv")
REVIEW = os.path.join(ROOT, "docs", "production-diagnostics", "preorder-date-drift-review.tsv")
OVR = os.path.join(ROOT, "data", "seeds", "release-date-override.jsonl")
PRE_DIR = os.path.join(ROOT, "data", "seeds", "preorder-pages")
SEED4 = [os.path.join(ROOT, "data", "seeds", "volumes-supplement.yml"),
         os.path.join(ROOT, "data", "seeds", "volumes-supplement-auto.yml")]
EXTRA = os.path.join(ROOT, "data", "seeds", "extra-editions.yml")
CANON_DIR = os.path.join(ROOT, "data", "seeds", "edition-canonical")
STEMS = os.path.join(ROOT, ".cache", "preorder-date-drift-stems.txt")

# ------------- 行単位の外科的置換 (書式を壊さない) -------------

def patch_release_date(path: str, isbn: str, new_date: str, window: int = 14):
    """`isbn13: 'X'` 行から **前方向にだけ** 走査し、同じ entry 内の release_date 行を new_date に。
    ★前後対称の窓だと隣の巻の release_date を拾って「候補2件」で降りてしまう(実測20件)。
      種2/種4/予約seed のどれも key 順は ... isbn13 → (cover_url/pages) → release_date なので
      前方向のみで一意に決まる。 次の entry の始まり(`- ` 始まり) か 次の isbn13 で打ち切る。
    戻り値 = (置換したか, 旧値, 情報)。"""
    lines = io.open(path, encoding="utf-8").read().split("\n")
    hits = [i for i, ln in enumerate(lines)
            if re.search(r"isbn13:\s*'?%s'?\s*$" % re.escape(isbn), ln)]
    if len(hits) != 1:
        return False, None, "isbn13 hits=%d" % len(hits)
    i = hits[0]
    j = None
    for k in range(i + 1, min(len(lines), i + 1 + window)):
        ln = lines[k]
        if re.match(r"\s*-\s", ln) or "isbn13:" in ln:
            break                      # 次の巻/entry に入った
        if re.match(r"\s*release_date:\s*", ln):
            j = k
            break
    if j is None:
        return False, None, "release_date が entry 内に無い"
    m = re.match(r"(\s*release_date:\s*)(.*)$", lines[j])
    old = m.group(2).strip().strip("'\"")
    lines[j] = "%s'%s'" % (m.group(1), new_date)
    io.open(path, "w", encoding="utf-8", newline="").write("\n".join(lines))
    return True, old, j + 1


def patch_years(path: str):
    """preorder-pages seed の year_started/year_ended を巻の年に追随させる。
    ★現在値が巻から導けている時だけ(手入力を壊さない)。 戻り値 = 変更内容 or None"""
    txt = io.open(path, encoding="utf-8").read()
    years = sorted({int(m) for m in re.findall(r"release_date:\s*'?(\d{4})-\d{2}-\d{2}'?", txt)})
    if not years:
        return None
    chg = {}
    for key, want in (("year_started", years[0]), ("year_ended", years[-1])):
        m = re.search(r"^(%s:\s*)(\d{4})\s*$" % key, txt, flags=re.M)
        if m and int(m.group(2)) != want:
            chg[key] = (int(m.group(2)), want)
            txt = txt[:m.start()] + "%s%d" % (m.group(1), want) + txt[m.end():]
    if chg:
        io.open(path, "w", encoding="utf-8", newline="").write(txt)
    return chg or None


def _origin_is_rakuten(stem: str, isbn: str) -> bool:
    """現在値が楽天由来か(= 同一源リフレッシュとして扱ってよいか)を seed の実物で確認する。
    PREORDER: preorder-pages/<stem>.yml の _note_origin が rakuten-preorder
    SEED4   : volumes-supplement*.yml の当該 entry の source が rakuten 系"""
    p = os.path.join(PRE_DIR, stem + ".yml")
    if os.path.exists(p):
        return "rakuten" in io.open(p, encoding="utf-8").read()
    for sp in SEED4:
        if not os.path.exists(sp):
            continue
        txt = io.open(sp, encoding="utf-8").read()
        i = txt.find("isbn13: '%s'" % isbn)
        if i >= 0:
            return "source: rakuten" in txt[i:i + 700]
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--allow-minor", action="store_true", default=True,
                    help="±3日のズレも適用する(既定=する。 源が同じ楽天のリフレッシュのため)")
    a = ap.parse_args()
    today = date.today().isoformat()

    rows = [l.rstrip("\n").split("\t") for l in io.open(TSV, encoding="utf-8")]
    hdr, rows = rows[0], rows[1:]
    I = {k: i for i, k in enumerate(hdr)}

    cand = [r for r in rows if r[I["class"]] in ("POSTPONED", "ADVANCED", "MINOR")]
    if not a.allow_minor:
        cand = [r for r in cand if r[I["class"]] != "MINOR"]
    print("候補 %d 行 (%s)" % (len(cand), Counter(r[I["class"]] for r in cand)))

    # ---- ゲート ----
    # ★2027-01-01 ユーザ裁定「発売日の情報源の柱は楽天。楽天の情報が変わったのならそれに合わせて良い」:
    #   国会との突き合わせ・日数の差では止めない(旧: ±2日は奥付日vs店頭日・国会に記録なし・三者食い違い・発売済みで保留していた)。
    #   止めるのは 直す先や値が確かでない時だけ。
    ok, held = [], []
    limit = (date.today() + timedelta(days=3 * 365)).isoformat()
    for r in cand:
        isbn, ours, theirs = r[I["isbn13"]], r[I["ours"]], r[I["theirs"]]
        why = None
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", theirs or ""):
            why = "楽天の日付が日単位でない"
        elif theirs > limit:
            why = "楽天の日付が3年より先(未定の仮の日付・打ち間違い)"
        elif r[I["fix_layer"]] == "OVERRIDES":
            why = "層=OVERRIDES(edition-overrides.json の本体を手で直す)"
        elif r[I["n_pages_with_isbn"]] != "1":
            why = "同ISBNが%s頁に在る(isbn-dup案件)" % r[I["n_pages_with_isbn"]]
        elif not (theirs >= today or (ours and ours >= today)) and not _origin_is_rakuten(r[I["stem"]], isbn):
            why = "発売済みで、今の値が楽天由来でない(昔の本の初版/再版に触らない)"
        else:
            r.append("rakuten")
        (held if why else ok).append((r, why))

    print("\n適用可 %d / 保留 %d" % (len(ok), len(held)))
    for r, why in held:
        print("  [保留] %-46s %s %s->%s : %s" % (r[I["stem"]][:46], r[I["isbn13"]],
                                                 r[I["ours"]], r[I["theirs"]], why))

    if not a.apply:
        print("\n(dry-run。 適用は --apply)")
        for r, _ in ok[:15]:
            print("  [適用予定] %-10s %-44s %s %s -> %s" % (
                r[I["fix_layer"]], r[I["stem"]][:44], r[I["isbn13"]], r[I["ours"]], r[I["theirs"]]))
        if len(ok) > 15:
            print("  ... 他 %d 行" % (len(ok) - 15))
        _write_review(held, hdr, I)
        return

    # ---- 適用 ----
    stamp = date.today().isoformat()
    stems, ovr_lines, seedlog = set(), [], []
    for r, _ in ok:
        isbn, theirs, stem, layer = r[I["isbn13"]], r[I["theirs"]], r[I["stem"]], r[I["fix_layer"]]
        ovr_lines.append(json.dumps({
            "isbn13": isbn, "date": theirs, "slug": stem,
            "vol": int(r[I["vol"]]) if r[I["vol"]].isdigit() else None,
            "reason": "preorder-date-drift", "was": r[I["ours"]],
            "src": (r[len(hdr)] if len(r) > len(hdr) else "rakuten"),
            "at": stamp}, ensure_ascii=False))
        stems.add(stem)
        if layer == "PREORDER":
            p = os.path.join(PRE_DIR, stem + ".yml")
            if os.path.exists(p):
                done, old, info = patch_release_date(p, isbn, theirs)
                seedlog.append(("preorder", stem, isbn, old, theirs, done, info))
                if done:
                    ch = patch_years(p)
                    if ch:
                        seedlog.append(("preorder-years", stem, "", "", str(ch), True, 0))
        elif layer == "SEED4":
            for p in SEED4:
                if not os.path.exists(p):
                    continue
                done, old, info = patch_release_date(p, isbn, theirs)
                if done or info != 0:
                    seedlog.append((os.path.basename(p), stem, isbn, old, theirs, done, info))
                if done:
                    break

        # ★版タブ(extra-editions)と canonical は release-date-override が効かない = 本体も直す(2027-01-01)
        for p in [EXTRA] + sorted(glob.glob(os.path.join(CANON_DIR, "*.yml"))):
            if isbn in io.open(p, encoding="utf-8").read():
                done, old, info = patch_release_date(p, isbn, theirs)
                seedlog.append((os.path.basename(p), stem, isbn, old, theirs, done, info))

    # ★冪等(2026-10-03 実踏: 監査TSVを取り直さずに --apply を2回走らせると同じ7行が二重に追記された)。
    #   同じ (isbn13, date) が既に台帳にあれば書かない。
    _have = set()
    if os.path.exists(OVR):
        for _l in io.open(OVR, encoding="utf-8"):
            try:
                _o = json.loads(_l)
                _have.add((str(_o.get("isbn13")), str(_o.get("date"))))
            except Exception:
                pass
    _new = []
    for ln in ovr_lines:
        _o = json.loads(ln)
        _k = (str(_o.get("isbn13")), str(_o.get("date")))
        if _k not in _have:
            _have.add(_k)
            _new.append(ln)
    if len(_new) != len(ovr_lines):
        print("  (台帳に既在 %d 行は追記しない)" % (len(ovr_lines) - len(_new)))
    ovr_lines = _new
    with io.open(OVR, "a", encoding="utf-8", newline="") as fh:
        for ln in ovr_lines:
            fh.write(ln + "\n")
    io.open(STEMS, "w", encoding="utf-8").write("\n".join(sorted(stems)) + "\n")  # ★末尾改行必須(無いと読み手が最終行を落とす=2026-09-04実害)

    print("\n=== 適用 ===")
    print("  release-date-override.jsonl に %d 行追記" % len(ovr_lines))
    nfail = 0
    for src, stem, isbn, old, new, done, info in seedlog:
        if not done:
            nfail += 1
            print("  ! seed未更新 %-24s %-40s %s (hits=%s)" % (src, stem[:40], isbn, info))
    print("  seed直接更新 %d 件 (失敗 %d = override層だけで効かせる)" %
          (sum(1 for s in seedlog if s[5]), nfail))
    print("  対象 stem %d -> %s" % (len(stems), STEMS))
    _write_review(held, hdr, I)
    print("\n★次: python scripts/_reflect-targeted.py --only $(cat .cache/preorder-date-drift-stems.txt | tr '\\n' ',')")


def _write_review(held, hdr, I):
    os.makedirs(os.path.dirname(REVIEW), exist_ok=True)
    with io.open(REVIEW, "w", encoding="utf-8", newline="") as fh:
        fh.write("\t".join(["hold_reason"] + hdr) + "\n")
        for r, why in held:
            fh.write("\t".join([why] + r) + "\n")
    print("保留表: %s (%d 行)" % (REVIEW, len(held)))


if __name__ == "__main__":
    main()
