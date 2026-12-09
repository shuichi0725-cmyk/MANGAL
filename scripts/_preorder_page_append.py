# -*- coding: utf-8 -*-
"""予約頁(preorder-pages)への続巻の直接追記 (= 2026-12-09 _preorder-apply-zokkan.py から切り出し)。
予約頁出身の頁は種2に series が無く種4(series_keys逆引き)が効かない= seed yml の通常版の巻の並びへ直接差し込む
([[preorder_page_zokkan_direct_append]])。apply-zokkan(日次の①)と transfer-continuation(手の転送)の両方が使う。"""
import datetime, json, os
import yaml
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TODAY = datetime.date.today().isoformat()

PP_LOG = os.path.join(ROOT, "data", "seeds", "preorder-page-zokkan-changelog.jsonl")


def is_preorder_produced(stem):
    """頁が予約頁 seed から作られるか = preorder-pages/<stem>.yml が在り、本流の元頁(data/manga・source-pages)が無い。
    promote の予約合流は「本流が同じ stem を書いた時」だけ seed を退く(自己retire)ので、元頁が無ければ seed が頁の正。"""
    return (os.path.exists(f"{ROOT}/data/seeds/preorder-pages/{stem}.yml")
            and not os.path.exists(f"{ROOT}/data/manga/{stem}.yml")
            and not os.path.exists(f"{ROOT}/data/seeds/source-pages/{stem}.yml"))


def release_date_of(r):
    rd = r.get("ym")
    if rd and r.get("day"):
        rd = f"{rd}-{r['day']:02d}"
    return rd


from _preorder_title_lib import split_title as _split_title


def part_label(r, labels):
    """★上下巻の巻ラベル(2026-10-08 ＃介護ロボットが人類を削減している（下巻）型)。題が上/中/下なら
    頁の既存ラベルの書き方(「上」か「上巻」)に合わせて返す。上下でなければ None。"""
    part = _split_title(r.get("title"))["part"]
    if part not in ("上", "中", "下"):
        return None
    return part + ("巻" if any(str(x).endswith("巻") for x in labels if x) else "")


def append_to_preorder_page(stem, r, vol):
    """予約頁 seed の通常版の巻の並びに1冊差し込む。成功=None / 失敗=保留理由。"""
    import copy, shutil
    pp = f"{ROOT}/data/seeds/preorder-pages/{stem}.yml"
    txt = open(pp, encoding="utf-8").read()
    d0 = yaml.safe_load(txt) or {}
    eds = d0.get("editions") or []
    std = [i for i, e in enumerate(eds) if (e.get("type") or "standard") == "standard"]
    if len(std) != 1:
        return f"予約頁の通常版が{len(std)}個(足し先を決められない)"
    vols = eds[std[0]].get("volumes") or []
    if any(str(v.get("isbn13")) == str(r["isbn"]) for e in eds for v in e.get("volumes") or []):
        return "既在"   # 既に seed に在る=何もしない(呼び側は簿に書かない)
    nums = [v.get("number") for v in vols if isinstance(v.get("number"), int)]
    if int(vol) in nums:
        return f"同巻番号{vol}既在(予約頁)"
    mx = max(nums or [0])
    if int(vol) > mx + 3:   # 途中の欠けを埋める巻は通す(同じ回に3巻・4巻が逆順で来る型)。遠い飛び番だけ止める
        return f"巻が飛びすぎ(予約頁max{mx}→{vol}=全巻回収側)"
    cov = r.get("cover") if r.get("cover") and "noimage" not in str(r.get("cover")) else None
    newv = {"number": int(vol), "asin": None, "isbn13": str(r["isbn"]), "cover_url": cov,
            "release_date": release_date_of(r)}
    lab = part_label(r, [v.get("volume_label") for v in vols])
    # ★上巻だけ先に頁化された頁(巻1・ラベル無し)へ下巻/中巻が来たら、巻1にも「上」を付けて揃える
    label_first = bool(lab and lab[0] in "中下" and nums == [1] and not vols[0].get("volume_label"))
    if lab:
        newv["volume_label"] = lab
    # 通常版の volumes ブロックの末尾を探す(editions は col0 の「- 」、版のキーは2字下げ、巻は「  - 」+4字下げ)
    lines = txt.split("\n")
    try:
        ei = lines.index("editions:")
    except ValueError:
        return "editions: 行が無い(差し込めない)"
    starts, j = [], ei + 1
    while j < len(lines) and (lines[j].startswith("- ") or lines[j].startswith("  ") or lines[j] == ""):
        if lines[j].startswith("- "):
            starts.append(j)
        j += 1
    span_end = starts[std[0] + 1] if std[0] + 1 < len(starts) else j
    vi = next((k for k in range(starts[std[0]], span_end) if lines[k].startswith("  volumes:")), None)
    if vi is None:
        return "volumes: 行が無い(差し込めない)"
    snippet = ["  " + ln for ln in yaml.dump([newv], allow_unicode=True, sort_keys=False, width=200).rstrip("\n").split("\n")]
    if lines[vi].strip() == "volumes: []":
        lines[vi:vi + 1] = ["  volumes:"] + snippet
    else:
        k = vi + 1
        while k < span_end and (lines[k].startswith("  - ") or lines[k].startswith("    ")):
            k += 1
        lines[k:k] = snippet
        if label_first:
            # 巻1の項目(「  - number: 1」から次の「  - 」の手前まで)の末尾に1行足す
            s1 = next((x for x in range(vi + 1, k) if lines[x] == "  - number: 1"), None)
            if s1 is None:
                return "上巻ラベルの差し込み先(巻1)が見つからない"
            e1 = s1 + 1
            while e1 < k and lines[e1].startswith("    "):
                e1 += 1
            lines[e1:e1] = ["    volume_label: " + lab.replace(lab[0], "上", 1)]
    new_txt = "\n".join(lines)
    want = copy.deepcopy(d0)
    want["editions"][std[0]].setdefault("volumes", []).append(newv)
    if label_first:
        want["editions"][std[0]]["volumes"][0]["volume_label"] = lab.replace(lab[0], "上", 1)
    if yaml.safe_load(new_txt) != want:
        return "差し込み検算NG(読み直した内容が1冊追加と一致しない)"
    bak_dir = os.path.join(ROOT, ".cache", f"preorder-page-zokkan-bak-{TODAY}")
    os.makedirs(bak_dir, exist_ok=True)
    if not os.path.exists(os.path.join(bak_dir, f"{stem}.yml")):
        shutil.copy2(pp, os.path.join(bak_dir, f"{stem}.yml"))
    open(pp, "w", encoding="utf-8").write(new_txt)
    with open(PP_LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps({"op": "preorder_page_zokkan_append", "slug": stem, "isbn13": str(r["isbn"]), "number": int(vol),
                            "before": None, "after": newv, "at": TODAY, "reversible": True,
                            "backup": os.path.relpath(os.path.join(bak_dir, f"{stem}.yml"), ROOT),
                            "source": "rakuten-preorder", "title": r.get("title")}, ensure_ascii=False) + "\n")
    return None
