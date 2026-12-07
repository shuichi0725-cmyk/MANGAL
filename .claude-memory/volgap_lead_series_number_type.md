---
name: volgap_lead_series_number_type
description: (12/7 裁定3件とも済)「1巻が無い」の大半は叢書の通し番号が巻番号に入った単独本(名香智子PF・永井豪 豪談・華夜叉)。12/6調査=122頁中 実際に足せたのは2作4冊
metadata:
  type: project
---
2026-12-06 巻抜け仮想の「1巻が無い」135頁(LEAD)を 手元の楽天キャッシュ→NDL全件データ→楽天live(新規5頁のみ・83頁は11/1照会済)→Wikipedia手元ダンプ の順に調べた。
- 足せた: 華星夜曲1巻(Wikipedia ISBN4785944854・NDLにも楽天にも無い)/ わたしのお嬢様1巻+4・5巻(Wikipedia+楽天)。華星夜曲3-7・9巻の日付も Wikipedia で release-date-supplement へ。
- **型①叢書番号**(約47頁): 頁に1冊だけ・巻番号2〜12。実体は単独本で、番号は叢書/シリーズの通し番号(名香智子 PFコミックス・永井豪「豪談」・田辺真由美「華夜叉 巻之N」・三山節子 等)。NDLは巻表記なし。欠けではない=足すものが無い。→12/7 ユーザ「1する」: 実は6/21に volnum-override.yml(isbn→1)で直したのに、当てるのが月次intake後工程だけ=反映のたびに戻っていた。promote本体(_final_fill_page→_apply_volnum_override)へ結線し59頁反映。★volnum-override は今後 promote で効く(同じ版に同番号が在れば当てない規則は継承)。
- **型②頁割れ**: モンでき。(2〜7巻)の1巻=「モンハン持ちができません。」が別頁 monhan-mochi-ga-dekimasen。→12/7 統合済(series-merge+page-dedup+slug-aliases・残す頁mondeki=1〜7巻)。
- **型③種2に在るのに出ない**: ハイパーレストラン1・2巻=ギャグ王コミックス(1998・エニックス)、3〜6巻=GANGAN WING COMICS。レーベル移籍の同じrun。→12/7「足す」=種4で通常版タブに1・2巻(種2 sid81429 は名義「霧香＆聖娜」なので series-merge にせず種4)。書影なし。
- 残り(約80頁)はアンソロジー/雑誌扱いの本(COMIC HERO・まんがタイムmini・サイバーコミックス等)や旧作で、どの源にも1巻が無い=無理に埋めない(ユーザ指示「無理やりする必要は無い」)。
**How to apply:** 次に「1巻が無い」を見る時は、まず「頁に1冊だけ+NDL巻表記なし」を型①として外してから数える。関連 [[volgap_per_case_cleanup_state]] [[feedback_confirm_merges_per_group]]
