# -*- coding: utf-8 -*-
"""PreToolUse(Edit/Write/NotebookEdit): 作業ブランチの作業フォルダでサイトのコードを直そうとしたら止める。

2026-12-11 ユーザ裁定(2026-12-08「サイト改修は実験環境で」)を機械で守る仕掛け。
- 対象 = 作業フォルダ C:\\Users\\chiba shuichi\\code\\MANGAL の中の、見た目・機能のコード
  (app/ components/ lib/ workers/ worker.js next.config.* package*.json tsconfig.json postcss/tailwind/wrangler 設定・public/ の手書き素材)。
- 対象外 = データ・道具・文書(data/ scripts/ docs/ .claude/ .preview-data/ …)と、道具が作る生成物
  (public/data/・public/_redirects・public/ の .json)。実験フォルダ(mangal-site-exp)は別パスなので止まらない。
- 急ぎで作業ブランチを直す時だけ: .cache/allow-site-edit-main を置く(置いている間は止めない。終わったら消す)。
シェル経由の書き換え(sed・Python)は見ない=「うっかり」を止めるための仕掛け。
"""
import json
import os
import re
import sys

MAIN = os.path.normcase(os.path.normpath(r"C:\Users\chiba shuichi\code\MANGAL"))
BLOCK = re.compile(
    r"^(app|components|lib|workers|styles)/"
    r"|^(worker\.js|next\.config\.[a-z]+|package(-lock)?\.json|tsconfig\.json|postcss\.config\.[a-z]+"
    r"|tailwind\.config\.[a-z]+|middleware\.[a-z]+|wrangler[\w-]*\.jsonc?)$"
    r"|^public/"
)
ALLOW = re.compile(r"^public/(data/|_redirects$|.*\.json$)")


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")   # ★Windows 既定(cp932)だと理由の文が文字化けする
        d = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    except Exception:
        return 0
    ti = d.get("tool_input") or {}
    p = ti.get("file_path") or ti.get("notebook_path") or ""
    if not p:
        return 0
    full = os.path.normcase(os.path.normpath(os.path.abspath(p)))
    if not full.startswith(MAIN + os.sep):
        return 0
    rel = full[len(MAIN) + 1:].replace("\\", "/")
    if not BLOCK.search(rel) or ALLOW.search(rel):
        return 0
    if os.path.exists(os.path.join(MAIN, ".cache", "allow-site-edit-main")):
        return 0
    reason = (f"サイトのコード({rel})は作業ブランチで直さない決まり(2026-12-08 ユーザ裁定)。"
              r"実験環境 C:\Users\chiba shuichi\code\mangal-site-exp(ブランチ exp/site)の同じファイルを直すこと。"
              "急ぎで作業ブランチを直す必要がある時は、ユーザに確認してから .cache/allow-site-edit-main を置く。")
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                             "permissionDecision": "deny",
                                             "permissionDecisionReason": reason}}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
