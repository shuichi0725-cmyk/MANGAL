---
name: manga_page_bar_swap_2026_12_30
description: 作品頁で題名が隠れたら上の帯が「題名・さがす・しまう・共有・メニュー」に入れ替わる(PCは左の本の下)=12/30 テスト環境へ移した・2027-01-01 本番公開済
metadata:
  type: project
---

2026-12-30 ユーザ「下に行くとタイトルとしまう、共有が見えなくなる」→ 案A(帯の入れ替え)・題名を押すと一番上へ・PCは左の本の下、の3つとも採用。同日「テスト環境に移して」で移した = 2027-01-01 本番公開済。
**Why:** しまいたくなるのは読み終えた後なのに、その時にボタンが無かった。1段足す案B(画面が44px狭くなる)と、画面の下に固定する案(本文と店に重なる)は不採用。
**How to apply:** 部品 = `components/MangaTools.tsx`(共通の帯 SiteHeader には何も足さない)、見た目 = `manga-stage.css`。同じ頁に「しまう」が2組あるので `useMyShelf` が知らせ合う。しまった後の字は「しまった」でなく棚の名前(ほしい等・黄緑)。全作品頁のHTMLが変わる = 出す週は全ページの更新。
関連 [[feedback_site_changes_in_exp_env]] [[feedback_agency_style_proposals]]
