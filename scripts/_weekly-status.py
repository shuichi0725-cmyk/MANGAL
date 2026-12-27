"""週次蒸留の現在地(2026-12-07 新設・読み取り専用)。

困りごと: 週次は 手順1 → preflight → モード判定 → ビルド → postbuild → R2同期 → finalize → 記録 を
人が1つずつ起こし、どこまで進んだかを毎回ログを開いて確かめていた(月次には _monthly-distill.py status がある)。
この道具は各工程の「終わった印」(ログ・.exit・marker)を時刻順に見て、表と「次のコマンド」を出すだけ。
何も起動しない・何も書かない。

印の決め方(前の工程より新しい印だけを「今回の分」と数える):
  前回の完了 = .cache/prod-deploy-marker.json の更新時刻(finalize が全部通った時だけ書く)
  手順1      = .cache/weekly-step1.log に「✓ 手順1 完了」
  preflight  = .cache/preflight.log に「結果: FAIL 0」   (★ tee で残す)
  ビルド      = .cache/weekly-build.exit が EXIT=0 かつ log に「Exporting」
  postbuild  = .cache/postbuild.log に「FAIL 0」          (★ tee で残す)
  R2同期      = .cache/r2sync.exit が EXIT=0
  finalize   = marker が R2同期より新しい
  記録        = docs/weekly-runs.jsonl の最終行が今回の日付

使用: python scripts/_weekly-status.py
"""
import datetime
import io
import json
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
C = os.path.join(ROOT, ".cache")


def mt(p):
    p = os.path.join(ROOT, p)
    return os.path.getmtime(p) if os.path.exists(p) else None


def txt(p):
    p = os.path.join(ROOT, p)
    return io.open(p, encoding="utf-8-sig", errors="replace").read() if os.path.exists(p) else ""


def ts(t):
    return datetime.datetime.fromtimestamp(t).strftime("%m-%d %H:%M") if t else "-"


def node_count():
    try:
        out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq node.exe"], capture_output=True, text=True,
                             encoding="cp932", errors="replace").stdout
        return sum(1 for l in out.splitlines() if l.lower().startswith("node.exe"))
    except Exception:
        return None


def main():
    base = mt(".cache/prod-deploy-marker.json") or 0
    rows = []

    def stage(name, t, ok, detail, cmd):
        fresh = bool(t and t > prev[0])
        state = "済" if (fresh and ok) else ("失敗" if (fresh and ok is False) else "未")
        rows.append((name, state, ts(t) if fresh else "-", detail if fresh else "", cmd))
        if fresh and ok:
            prev[0] = t
        return state

    prev = [base]
    s1 = txt(".cache/weekly-step1.log")
    stage("手順1 事前再生成", mt(".cache/weekly-step1.log"), "✓ 手順1 完了" in s1 or (False if "ABORT" in s1 else None),
          "", "python scripts/_weekly-step1.py  (→ 生成物を commit+push)")
    pf = txt(".cache/preflight.log")
    m = re.search(r"結果: FAIL (\d+) / WARN (\d+)", pf)
    stage("preflight", mt(".cache/preflight.log"), (m.group(1) == "0") if m else None,
          f"FAIL {m.group(1)} / WARN {m.group(2)}" if m else "",
          "python scripts/_weekly-preflight.py --fix 2>&1 | tee .cache/preflight.log  (→ python scripts/_weekly-mode.py)")
    ex = txt(".cache/weekly-build.exit")
    bl = txt(".cache/weekly-build.log")
    code = re.search(r"EXIT=(-?\d+)", ex)
    ok = (code.group(1) == "0" and "Exporting" in bl) if code else None
    g = re.findall(r"Generating static pages \((\d+)/(\d+)\)", bl)
    det = f"{g[-1][0]}/{g[-1][1]}頁" if g else ""
    mem = txt(".cache/weekly-mem.log")
    frees = [int(l.split("\t")[1]) for l in mem.splitlines()[1:] if l.count("\t") == 3 and l.split("\t")[1].isdigit()]
    if frees:
        det += f" / 空きメモリ最小 {min(frees):,}MB"
    st = stage("ビルド(CODE週)", mt(".cache/weekly-build.exit"), ok, det,
               "skill 手順3 の Invoke-CimMethod 2本(記録係+scripts/weekly/_wkbuild.ps1)")
    if st == "未" and not code:
        n = node_count()
        if n:
            rows[-1] = (rows[-1][0], f"実行中(node {n}本)", "-", det, rows[-1][4])
    pb = txt(".cache/postbuild.log")
    m = re.search(r"配信HTMLの中身: FAIL (\d+)", pb)
    stage("postbuild", mt(".cache/postbuild.log"), (m.group(1) == "0") if m else None, f"中身FAIL {m.group(1)}" if m else "",
          "python scripts/_weekly-postbuild.py 2>&1 | tee .cache/postbuild.log")
    rx = txt(".cache/r2sync.exit")
    code = re.search(r"EXIT=(-?\d+)", rx)
    rl = txt(".cache/r2sync.log")
    m = re.search(r"完了: put (\d+)", rl)
    stage("R2同期", mt(".cache/r2sync.exit"), (code.group(1) == "0") if code else None,
          f"PUT {int(m.group(1)):,}" if m else (f"EXIT={code.group(1)}" if code else ""),
          "先に python scripts/_prune-check.py(消えるページの理由・-PruneMax の値)→ WMI で scripts/weekly/_r2sync.ps1(exit 4=KVだけ失敗→_kv-redirects-sync.py 単独・r2-sync 再実行禁止)")
    fin_t = mt(".cache/prod-deploy-marker.json")
    stage("finalize", fin_t, True if fin_t else None, "", "python scripts/_weekly-finalize.py 2>&1 | tee .cache/finalize.log")
    last = ""
    led = txt("docs/weekly-runs.jsonl").strip().splitlines()
    if led:
        try:
            last = json.loads(led[-1]).get("date", "")
        except Exception:
            pass
    done_rec = bool(fin_t and last == datetime.date.fromtimestamp(fin_t).isoformat())
    rows.append(("記録", "済" if done_rec else "未", last or "-", "", "python scripts/_weekly-record.py"))

    print(f"前回の週次完了(marker): {ts(base)}   ※DATA/SURFACE週はビルド・R2同期の代わりに差分ルート(skill 2.5)")
    print(f"{'工程':<16}{'状態':<14}{'時刻':<13}詳細")
    for n, s, t, d, _ in rows:
        print(f"{n:<16}{s:<14}{t:<13}{d}")
    nxt = next((r for r in rows if not r[1].startswith("済")), None)
    print("\n次: " + (f"[{nxt[0]}] {nxt[4]}" if nxt else "全工程済(報告へ)"))


if __name__ == "__main__":
    main()
