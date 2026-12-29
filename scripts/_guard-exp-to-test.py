# -*- coding: utf-8 -*-
"""git push の番人: サイトのコードが、ユーザの「テスト環境に移して」無しにテスト環境へ出るのを止める(2026-12-29 新設)。

なぜ: 2026-12-28、別の用件への「go」を許可と受け取って、実験環境の変更4つをテスト環境へ移した(決まりの文だけでは守れなかった)。
  ユーザ 12/29「週次蒸留で全出もしくはそれに近い数の更新になる物を勝手にテスト環境に出されると実験とテストと分けている意味がない」。

見る物: 作業ブランチ(=テスト環境・週次の本番ビルド元)への push に、見た目・機能のコードの変更が入っているか。
  入っていない → 何もしない(日次蒸留・漫画のデータ・道具・文書は素通り)。
  入っている   → 会話の記録に、**前にサイトのコードを送った後の**、ユーザ本人の「テスト環境に移して」(コピーして・移動して)が在るか見る。
                 無ければ止める。 = 合図1回で送れるのは1回だけ。 「go」「よい」「まとめて」は合図と数えない。
  例外         → ユーザがテスト環境そのものの直しを頼んだ時だけ .cache/allow-site-edit-main を置く(終わったら消す)。

使い方:
  python scripts/_guard-exp-to-test.py --install   # .git/hooks/pre-push を作る(この PC で1回・clone し直したらもう1回)
  python scripts/_guard-exp-to-test.py --check     # 今 push したらどうなるか(送らない)。 実験環境を合流する前に見る
"""
import argparse
import datetime
import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

for s in (sys.stdout, sys.stderr):
    s.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parent.parent
BRANCH = "claude/manga-database-affiliate-3x0ms"
TOKEN = ROOT / ".cache" / "allow-site-edit-main"
TALK = Path.home() / ".claude" / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(ROOT))
JST = datetime.timezone(datetime.timedelta(hours=9))
SAY = re.compile(r"テスト(?:環境)?[^。\n]{0,8}?(?:移し|うつし|移動し|コピーし)て"
                 r"(?!な|は|あ(?:る|っ|り)|い(?:な|た|る|ま)|た|る|しま|ほしくな|[」』、\s]{0,2}と(?:い|言))")

_s = importlib.util.spec_from_file_location("g", ROOT / ".claude" / "hooks" / "guard-site-code.py")
_g = importlib.util.module_from_spec(_s)
_s.loader.exec_module(_g)  # サイトのコードの範囲は、直す時の番人と同じ物を使う


def git(*a):
    return subprocess.run(["git", *a], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout


def site_files(old, new):
    out = git("-c", "core.quotepath=false", "diff", "--name-only", old, new).splitlines()
    return [f for f in out if _g.BLOCK.search(f.lower()) and not _g.ALLOW.search(f.lower())]


def last_sent(remote_sha):
    """前にサイトのコードを作業ブランチへ送った時刻(この PC の push の記録から)。 記録が無ければ、最後の commit の時刻。"""
    log = []
    for x in git("reflog", "show", "--date=unix", "--format=%H %gd", f"origin/{BRANCH}").splitlines():
        m = re.match(r"(\w+) .*\{(\d+)\}$", x)
        if m:
            log.append((m[1], int(m[2])))
    log = log[next((i for i, x in enumerate(log) if x[0].startswith(remote_sha)), 0):]
    for (new, t), (old, _) in zip(log, log[1:]):
        if site_files(old, new):
            return t
    return int(git("log", "-1", "--format=%ct", remote_sha).strip() or 0) if not log else log[-1][1]


def said(since):
    """since(秒)より後の、ユーザ本人の合図 = [(時刻, 言葉)]。 自動の要約・通知・道具の結果・貼り付けた文は数えない。"""
    got = []
    for f in TALK.glob("*.jsonl"):
        if f.stat().st_mtime < since:
            continue
        for line in open(f, encoding="utf-8", errors="replace"):
            if '"user"' not in line or "テスト" not in line or '"tool_result"' in line:
                continue
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if d.get("type") != "user" or any(d.get(k) for k in ("isMeta", "isSidechain", "isCompactSummary", "isVisibleInTranscriptOnly")):
                continue
            t = datetime.datetime.fromisoformat(str(d.get("timestamp")).replace("Z", "+00:00")).timestamp()
            c = (d.get("message") or {}).get("content")
            c = " ".join(x.get("text", "") for x in c if isinstance(x, dict)) if isinstance(c, list) else str(c or "")
            c = re.sub(r"<(system-reminder|pasted_content)\b.*?</\1>", "", c, flags=re.S).strip()
            if t > since and not c.startswith(("<", "This session is being continued")) and SAY.search(c):
                got.append((t, SAY.search(c)[0]))
    return sorted(got)


def judge(old, new):
    files = site_files(old, new)
    if not files:
        return 0, ""
    head = f"サイトのコードの変更 {len(files)}ファイル({', '.join(files[:4])}{' …' if len(files) > 4 else ''})"
    if TOKEN.exists():
        return 0, f"[番人] {head} = 札 .cache/allow-site-edit-main が在るので通す(終わったら札を消す)"
    since = last_sent(old)
    hit = said(since)
    day = lambda t: datetime.datetime.fromtimestamp(t, JST).strftime("%m/%d %H:%M")
    if hit:
        return 0, f"[番人] {head} = 合図あり({day(hit[-1][0])}「{hit[-1][1]}」)"
    return 1, (f"★★[番人] 止めた: {head} がテスト環境へ出ようとしている。\n"
               f"  前に送った {day(since)} より後に、ユーザの「テスト環境に移して」が会話の記録に無い。 「go」「よい」「まとめて」は合図ではない。\n"
               "  する事: 合流を取り消す(まだ送っていない)か、ユーザに**それだけを別の問いで**聞く = 移す物を全部並べ、次の週次で全ページの更新になるかを添える。\n"
               "  札 .cache/allow-site-edit-main は、ユーザがテスト環境そのものの直しを頼んだ時だけ。")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--install", action="store_true", help=".git/hooks/pre-push を作る")
    g.add_argument("--check", action="store_true", help="今 push したらどうなるか(送らない)")
    g.add_argument("--push", action="store_true", help="git が呼ぶ(標準入力から送り先を読む)")
    g.add_argument("--try", nargs=2, metavar=("OLD", "NEW"), dest="pair", help="2つの記録の間を送るとしたら(試験用)")
    a = ap.parse_args()
    if a.install:
        p = Path(git("rev-parse", "--path-format=absolute", "--git-common-dir").strip()) / "hooks" / "pre-push"
        me = Path(__file__).resolve().as_posix()
        if p.exists() and "_guard-exp-to-test" not in p.read_text(encoding="utf-8", errors="replace"):
            print(f"★ 別の pre-push が在るので書かない: {p}")
            return 1
        p.write_bytes(f'#!/bin/sh\n# 番人: サイトのコードが「テスト環境に移して」無しにテスト環境へ出るのを止める(作るのは --install)\n'
                      f'S="{me}"\n[ -f "$S" ] || exit 0\nexec python "$S" --push\n'.encode("utf-8"))
        print(f"入れた: {p}")
        return 0
    if a.pair or a.check:
        code, msg = judge(*(a.pair or (f"origin/{BRANCH}", "HEAD")))
        print(msg or "サイトのコードの変更は無い = そのまま送れる")
        return code
    for x in sys.stdin.read().splitlines():
        _, new, ref, old = (x.split() + [""] * 4)[:4]
        if ref != f"refs/heads/{BRANCH}" or not old.strip("0") or not new.strip("0"):
            continue
        code, msg = judge(old, new)
        if msg:
            print(msg, file=sys.stderr)
        if code:
            return code
    return 0


if __name__ == "__main__":
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    sys.exit(main())
