---
name: promote-empty-only-wipe-accident
description: "【戒め】promoteのフル誤発動で manga.v2 全削除(7/6 --only空・12/5 --help)。未知引数ガード実装済み・scriptsに--helpを打たない・復旧はフルpromote"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 1c2cd3c3-946e-46bd-ad68-956f057eed08
---

2026-07-06、`python scripts/_promote-bulk-v2.py --only "$ST"` で **$STが空**(前段の生成コマンドがエラーでファイル未作成)のまま実行→ promoteが「--only無し=フルモード」と解釈→ **フルモードは開始時に data/manga.v2 の全ymlを削除する仕様** → 全66,900頁削除→10分timeoutでkillされ13kで中断。

**Why:** シェルで `VAR=$(cmd)` が失敗しても後続は空文字で走る。promoteのフル/targetedの分岐が「ONLY_SLUGSが空か」だけだったため、空引数がフル(destructive)に落ちた。

**How to apply:**
1. **ガード実装済み**: promoteは `--only` 指定で中身が空なら即abort(sys.exit 2)。剥がさない。
2. シェルで `$VAR` をdestructiveコマンドに渡す前は**必ず `[ -n "$VAR" ] &&` を付ける**(自分の書くワンライナーでも)。
3. 長時間コマンド(フルpromote等)をBashのtimeout付きで直接実行しない(kill=中途半端な削除状態)。run_in_background か PowerShell 背景で。
4. **復旧手順**(実証済み): manga.v2は種2+seedからの純粋な派生物。全seedがcommit済みなら `python scripts/_promote-bulk-v2.py`(フル~50-110分)で全成果込みで完全復元できる。本番R2・preview・seedは独立で無傷。復元後は本番索引+カレンダー再生成+スポット検証(当日修正した頁のmax巻)を行う。
5. 索引フル再生成のskip数の平常値=**~923**(genre other 920=[[display_data_polish_tasks]]の既知未解決+微量)。0でないからと慌てない、悪化検知は「923から増えたか」で見る。

## 2回目 2026-12-05(--help でフル誤発動)
- 使い方を見ようと `_promote-bulk-v2.py --help` を打った → 引数解析が手書きで未知の旗を黙って捨てる → フルモード → 開始時に manga.v2 全削除 → 2分で止めた時点で 66k→7,993頁。フルpromoteで復旧(上の手順4)。
- ★ガード追加: 未知の旗・-h/--help・値なしの --only/--only-file は exit 2(写しで検証済み)。
- ★教訓: **このプロジェクトの scripts に `--help` を打たない**。使い方は冒頭の docstring / grep sys.argv で読む(argparse でない手書き解析の道具が多い)。
