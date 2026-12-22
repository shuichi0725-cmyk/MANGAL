---
name: seed_rename_dead_keys_2026_12_11
description: 改名で旧名キーのseedが頁に届かない型(8/10年サフィックス無印化754件が主因)=12/11に61件+版指定3件を今の名前へ移し37頁反映。道具=_seed-rekey-renamed.py。残りは残骸
metadata:
  type: project
---
2026-12-11 検出器#37(seed-key-reach)の UNREACHED 166 / AMBIGUOUS 50 を仕分けたら、**約半分は残骸でなく実害**だった(最初「大半は残骸」と確かめずに報告して訂正した=[[feedback_absence_needs_verification]])。
主因 = 2026-08-10 年サフィックス無印化(754件改名)で、公開slugキーの seed が旧名のまま残った。8/5に一度「死にキー是正」した源氏物語(江川)・RESET もこの改名で再び死んでいた。
実害例: S級鑑定士=完結なのに連載中 / 夜明け(吉田秋生)=小学館2012年版の版指定が効かずサンリオ1982・非ISBN 0371820482831 / 源氏物語(江川)=混入作画者バラエティ・アートワークスが復活 / RESET=題リセット未反映 / 追放系の長題頁のジャンル・要素・あらすじ。
対処 = 道具 `scripts/_seed-rekey-renamed.py`(候補表→目視→`--apply`・控え+台帳 seed-key-reach-changelog.jsonl)。edition-overrides は道具で移さず手で3件。dry-run 対照40頁変化0→37頁反映(6d189d09db)。
**Why:** promote の引き方は seed ごとに4通り。転送表(slug-aliases)を一律で足す案は、統合で消した別頁の値まで拾うので見送った(RIN=新井英樹頁にハロルド作石RiNの要素Drawingが紛れていた実例)。
**How to apply:** 頁を改名したら(特に一括改名)、直後に `_audit-seed-key-reach.py` → `_seed-rekey-renamed.py` を回す。残り UNREACHED 118 / AMBIGUOUS 34 は今の名前に値がある残骸・頁ごと消えた分(HOLD=シン幸せの時間/芦屋山手は今の当たりで正しいと確認済)。
副産物(2026-12-11 両方是正済): ハロルド作石『RiN』= 種2 39525 が新井英樹RIN(40240)と題の同読みで束ねられ新井頁に5-14巻混入・1-4巻不可視 → merge-exceptions block + page-dedup drop rin 退役 + 新頁 `rin-sakuishi2013`(KCDX全14巻・月刊少年マガジン・完結)。新井『RIN』は全4巻2006-2009に。要素鍵 rin→rin-sakuishi2013・新井のタグ「漫画家」除去・キャッチ/あらすじ=楽天1巻caption。賢者の弟子を名乗る賢者= genre-append で isekai を戻した。
