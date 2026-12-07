"""週次蒸留の回ごとの記録(2026-12-07 新設)。

困りごと: ログは毎回上書きで名前も回ごとにばらばら → 所要時間・PUT数・空きメモリを週ごとに比べられなかった
(メモリ不足の調査で過去の数字が無かった)。

この道具は finalize の後に1回だけ回す:
  ① .cache の今回のログを .cache/weekly-runs/<日付>/ へ写す(原本は残す)
  ② 数字を1行にまとめて docs/weekly-runs.jsonl(git 追跡)へ追記する
読むだけ・本番に触らない。ログが無い項目は null(推測で埋めない)。

使用: python scripts/_weekly-record.py [--date YYYY-MM-DD] [--dry]   (--dry = 表示だけ・追記も写しもしない)
"""
import argparse
import datetime
import io
import json
import os
import re
import shutil
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, ".cache")
LEDGER = os.path.join(ROOT, "docs", "weekly-runs.jsonl")
LOGS = ["weekly-step1.log", "weekly-build.log", "weekly-build.time", "weekly-build.exit", "weekly-mem.log",
        "weekly-bundle.log", "r2sync.log", "r2sync.time", "r2sync.exit", "postbuild.log", "finalize.log",
        "preflight.log"]


RUN_DATE = None  # main で設定。★この日の前後1日に書かれたログだけ読む(古い回のログを今回の数字にしない)
STALE = []


def _read(name):
    p = os.path.join(CACHE, name)
    if not os.path.exists(p):
        return None
    if RUN_DATE:
        d = datetime.date.fromtimestamp(os.path.getmtime(p))
        if abs((d - RUN_DATE).days) > 1:
            STALE.append(f"{name}({d})")
            return None
    return io.open(p, encoding="utf-8-sig", errors="replace").read()


def _num(s):
    return int(s.replace(",", "")) if s is not None else None


def _times(txt):
    if not txt:
        return None, None
    a = re.search(r"START=(\S+)", txt)
    b = re.search(r"END=(\S+)", txt)
    return (a.group(1) if a else None), (b.group(1) if b else None)


def _minutes(a, b):
    try:
        return round((datetime.datetime.fromisoformat(b) - datetime.datetime.fromisoformat(a)).total_seconds() / 60, 1)
    except Exception:
        return None


def collect():
    r = {}
    # 手順1: step ごとの秒数
    s1 = _read("weekly-step1.log")
    if s1:
        steps = {m.group(1): int(m.group(2)) for m in re.finditer(r"✓ \[([^\]]+)\] done \((\d+)s\)", s1)}
        r["step1_sec_total"] = sum(steps.values()) or None
        r["step1_slowest"] = sorted(steps.items(), key=lambda x: -x[1])[:5]
        m = re.search(r"更新(\d+) / 同一(\d+) / 楽天無し(\d+)", s1)
        r["cover_refresh"] = {"updated": int(m.group(1)), "same": int(m.group(2)), "none": int(m.group(3))} if m else None
        m = re.search(r"日次の予約収集から: (\d+) 巻", s1)
        r["cover_from_harvest"] = int(m.group(1)) if m else None
        m = re.search(r"見た目判定: (.+)", s1)
        r["cover_visual"] = m.group(1).strip() if m else None
    # ビルド
    b = _read("weekly-build.log")
    if b:
        m = re.search(r"Compiled successfully in ([\d.]+)min", b)
        r["build_compile_min"] = float(m.group(1)) if m else None
        m = re.search(r"Generating static pages \(\d+/(\d+)\)", b)
        r["build_routes"] = int(m.group(1)) if m else None
        r["build_retry_attempt1"] = len(re.findall(r"attempt 1 of 3", b))
        r["build_retry_attempt2"] = len(re.findall(r"attempt 2 of 3", b))
        r["build_fatal"] = bool(re.search(r"FATAL ERROR|code: 134", b))
    st, en = _times(_read("weekly-build.time"))
    r["build_start"], r["build_end"] = st, en
    r["build_min"] = _minutes(st, en) if st and en else None
    ex = _read("weekly-build.exit")
    r["build_exit"] = int(re.search(r"EXIT=(-?\d+)", ex).group(1)) if ex and re.search(r"EXIT=(-?\d+)", ex) else None
    mem = _read("weekly-mem.log")
    if mem:
        rows = [l.split("\t") for l in mem.splitlines()[1:] if l.count("\t") == 3]
        frees = [int(x[1]) for x in rows if x[1].isdigit()]
        nodes = [int(x[3]) for x in rows if x[3].isdigit()]
        r["mem_free_min_mb"] = min(frees) if frees else None
        r["mem_node_max_mb"] = max(nodes) if nodes else None
        r["mem_samples"] = len(rows)
    bl = _read("weekly-bundle.log")
    if bl:
        m = re.search(r"manga-bundle: (\d+) 頁 \(流用 (\d+)", bl)
        r["bundle"] = {"pages": int(m.group(1)), "reused": int(m.group(2))} if m else None
    try:
        r["out_manga_files"] = len(os.listdir(os.path.join(ROOT, "out", "manga")))
    except Exception:
        r["out_manga_files"] = None
    # R2
    s = _read("r2sync.log")
    if s:
        m = re.search(r"完了: put (\d+)", s)
        r["r2_put"] = int(m.group(1)) if m else None
        m = re.search(r"prune判定: .*?削除 (\d+)", s)
        r["r2_prune"] = int(m.group(1)) if m else None
        m = re.search(r"本文ハッシュ判定: 通知 ([\d,]+) / 実質無変更 ([\d,]+) は送らず / 新規 ([\d,]+)", s)
        r["content_changed"], r["content_unchanged"], r["content_new"] = (
            (_num(m.group(1)), _num(m.group(2)), _num(m.group(3))) if m else (None, None, None))
        r["kv_ok"] = bool(re.search(r"KV投入完了", s))
    st, en = _times(_read("r2sync.time"))
    r["r2_min"] = _minutes(st, en) if st and en else None
    f = _read("finalize.log")
    if f:
        m = re.search(r"結果: PASS (\d+) / FAIL (\d+)", f)
        r["smoke"] = {"pass": int(m.group(1)), "fail": int(m.group(2))} if m else None
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=datetime.date.today().isoformat())
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    global RUN_DATE
    RUN_DATE = datetime.date.fromisoformat(a.date)
    rec = {"date": a.date, **collect()}
    rec["stale_logs_skipped"] = STALE
    print(json.dumps(rec, ensure_ascii=False, indent=1))
    if a.dry:
        return
    dst = os.path.join(CACHE, "weekly-runs", a.date)
    os.makedirs(dst, exist_ok=True)
    for n in LOGS:
        p = os.path.join(CACHE, n)
        if os.path.exists(p) and abs((datetime.date.fromtimestamp(os.path.getmtime(p)) - RUN_DATE).days) <= 1:
            shutil.copy2(p, os.path.join(dst, n))
    with io.open(LEDGER, "a", encoding="utf-8", newline="\n") as w:
        w.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(f"→ ログ写し {os.path.relpath(dst, ROOT)} / 記録 {os.path.relpath(LEDGER, ROOT)}")


if __name__ == "__main__":
    main()
