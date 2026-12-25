"""週次蒸留の回ごとの記録(2026-12-07 新設)。

困りごと: ログは毎回上書きで名前も回ごとにばらばら → 所要時間・PUT数・空きメモリを週ごとに比べられなかった
(メモリ不足の調査で過去の数字が無かった)。

この道具は finalize の後に1回だけ回す:
  ① .cache の今回のログを .cache/weekly-runs/<日付>/ へ写す(原本は残す)
  ② 数字を1行にまとめて docs/weekly-runs.jsonl(git 追跡)へ追記する
読むだけ・本番に触らない。ログが無い項目は null(推測で埋めない)。

★2026-12-09 是正(同じ日に週次が2回=朝 CODE週・夜 DATA週): 「前後1日のログ」で今回分を決めていたため、夜の記録に
  朝のビルド/R2同期の数字(PUT 109,948)が写った。今は
  ・今回分の窓 = 前回の記録の recorded_at より後(無ければ最後の preflight の4時間前から)に書かれたログだけ
  ・DATA週(finalize.log に --data-week)はビルド/R2同期の欄を読まず、差分ルートのログ(.cache/diffdeploy.log)を読む
  ・r2_put は R2 操作台帳(data/seeds/r2-ops-ledger.jsonl)の窓内の合計を正とする(ログの書式に依らない)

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
        "preflight.log", "diffdeploy.log"]


RUN_DATE = None  # main で設定(記録の日付)
SINCE = None     # main で設定。★この時刻(epoch)より後に書かれたログだけ今回分として読む
STALE = []
R2_LEDGER = os.path.join(ROOT, "data", "seeds", "r2-ops-ledger.jsonl")


def _window_start():
    """今回分の窓の始まり。①前回の記録の recorded_at ②最後の preflight の4時間前 ③記録日の前日0時 の順。"""
    try:
        last = [json.loads(l) for l in io.open(LEDGER, encoding="utf-8") if l.strip()][-1]
        if last.get("recorded_at"):
            return float(last["recorded_at"])
    except Exception:
        pass
    pf = os.path.join(CACHE, "preflight.log")
    if os.path.exists(pf):
        return os.path.getmtime(pf) - 4 * 3600
    return datetime.datetime.combine(RUN_DATE - datetime.timedelta(days=1), datetime.time()).timestamp()


def _read(name):
    p = os.path.join(CACHE, name)
    if not os.path.exists(p):
        return None
    if SINCE is not None and os.path.getmtime(p) <= SINCE:
        STALE.append(f"{name}({datetime.datetime.fromtimestamp(os.path.getmtime(p)):%m-%d %H:%M})")
        return None
    return io.open(p, encoding="utf-8-sig", errors="replace").read()


def _r2_ops_since():
    """R2 操作台帳の窓内の合計(source 別)。台帳の at は 'YYYY-MM-DD HH:MM'(ローカル時刻)。"""
    out = {}
    if not os.path.exists(R2_LEDGER):
        return None
    since = datetime.datetime.fromtimestamp(SINCE).strftime("%Y-%m-%d %H:%M") if SINCE is not None else ""
    for l in io.open(R2_LEDGER, encoding="utf-8"):
        try:
            d = json.loads(l)
        except Exception:
            continue
        if str(d.get("at", "")) > since:
            s = d.get("source") or "?"
            out[s] = out.get(s, 0) + int(d.get("put") or 0)
    return out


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
    f = _read("finalize.log")
    data_week = bool(f and "--data-week" in f)
    r["mode"] = "DATA" if data_week else ("CODE" if f else None)
    ops = _r2_ops_since()
    r["r2_ops_by_source"] = ops
    if data_week:
        # ★DATA週はビルドも R2 同期もしない(out/ と r2sync.log は前の CODE週のもの)= 差分ルートのログだけ読む
        d = _read("diffdeploy.log")
        if d:
            m = re.search(r"対象: 更新(\d+) / 削除(\d+)", d)
            r["diff_pages_updated"], r["diff_pages_deleted"] = (int(m.group(1)), int(m.group(2))) if m else (None, None)
            m = re.search(r"JSON面同期: PUT (\d+)", d)
            r["diff_json_put"] = int(m.group(1)) if m else None
            m = re.search(r"巻の書影 vc/: 変更 (\d+)", d)
            r["diff_vc_put"] = int(m.group(1)) if m else None
        r["r2_put"] = sum(ops.values()) if ops else None
        m = re.search(r"結果: PASS (\d+) / FAIL (\d+)", f)
        r["smoke"] = {"pass": int(m.group(1)), "fail": int(m.group(2))} if m else None
        return r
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
        r["out_manga_files"] = len(os.listdir(os.path.join(ROOT, "out", "manga"))) if b else None   # ★今回ビルドした時だけ
    except Exception:
        r["out_manga_files"] = None
    # R2
    s = _read("r2sync.log")
    if s:
        m = re.search(r"完了: put (\d+)", s)
        r["r2_put"] = int(m.group(1)) if m else None
        # ★桁区切り「5,752」を先頭の 5 とだけ読んでいた(2026-12-26)。 上限で止まって2回流した週は、ログを続けて置けば後の回の数を読む
        m = re.search(r"prune判定: .*?\(削除 ([\d,]+)\)", s)
        r["r2_prune"] = _num(m.group(1)) if m else None
        m = re.search(r"本文ハッシュ判定: 通知 ([\d,]+) / 実質無変更 ([\d,]+) は送らず / 新規 ([\d,]+)", s)
        r["content_changed"], r["content_unchanged"], r["content_new"] = (
            (_num(m.group(1)), _num(m.group(2)), _num(m.group(3))) if m else (None, None, None))
        r["kv_ok"] = bool(re.search(r"KV投入完了", s))
    st, en = _times(_read("r2sync.time"))
    r["r2_min"] = _minutes(st, en) if st and en else None
    if ops and r.get("r2_put") is None:
        r["r2_put"] = sum(ops.values())
    if f:
        m = re.search(r"結果: PASS (\d+) / FAIL (\d+)", f)
        r["smoke"] = {"pass": int(m.group(1)), "fail": int(m.group(2))} if m else None
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=datetime.date.today().isoformat())
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    global RUN_DATE, SINCE
    RUN_DATE = datetime.date.fromisoformat(a.date)
    SINCE = _window_start()
    rec = {"date": a.date, **collect()}
    rec["window_since"] = datetime.datetime.fromtimestamp(SINCE).strftime("%Y-%m-%d %H:%M")
    rec["recorded_at"] = round(datetime.datetime.now().timestamp())
    rec["stale_logs_skipped"] = STALE
    print(json.dumps(rec, ensure_ascii=False, indent=1))
    if a.dry:
        return
    dst = os.path.join(CACHE, "weekly-runs", a.date)
    if os.path.exists(dst):   # ★同じ日の2回目(12/9 朝CODE・夜DATA)で前の回の写しを上書きしない
        dst = f"{dst}_{datetime.datetime.now():%H%M}"
    os.makedirs(dst, exist_ok=True)
    for n in LOGS:
        p = os.path.join(CACHE, n)
        if os.path.exists(p) and os.path.getmtime(p) > SINCE:
            shutil.copy2(p, os.path.join(dst, n))
    with io.open(LEDGER, "a", encoding="utf-8", newline="\n") as w:
        w.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(f"→ ログ写し {os.path.relpath(dst, ROOT)} / 記録 {os.path.relpath(LEDGER, ROOT)}")


if __name__ == "__main__":
    main()
