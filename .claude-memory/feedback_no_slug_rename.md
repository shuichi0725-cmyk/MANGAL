---
name: feedback_no_slug_rename
description: "★公開済み頁のslug(フォルダ名・URL)は今後変更しない。例外=slugに巻数が入っている物だけ。フリガナ是正は可"
metadata:
  type: feedback
---
2026-12-24 ユーザ裁定「フォルダ名は巻数が入っている物以外は今後は基本変更しないものとする。フリガナなどは問題ない。忘れないように」。

**Why:** 後から変える物があまりに多すぎる(同日に1,739頁を改名した直後の裁定)。
**How to apply:** 誤読・機械英訳・綴り揺れのslugを見つけても直さない・改名の候補表や提案も出さない。読み違い疑い389頁の改名は打ち切り(フリガナ自体の誤りは直してよい・slugは据え置き)。slugは公開前(新規登録・日次の出荷前レビュー)に一度で正しく決める。例外の巻数入りの候補 = kaigo-to-high-ena-ichi / maousama-…-1-… / shinigami-to-reijou-1-kan / jingai-karute-1。作品題の数字(15-sai-no-chizu 等)は巻数ではない。道具 `_rename-slugs-bulk.py --apply` は `--user-go` が無いと止まる。関連 [[slug_rename_plan_2026_12_24]]
