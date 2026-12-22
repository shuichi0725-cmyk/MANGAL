---
name: author-role-word-as-name-2026-12-22
description: 著者欄に「企画」や1文字(D/K)が入る型=57頁の是正案・掲載外候補3・版の重複8頁・鵺の後編(2026-12-22 案まで・適用はGoとKindle穴埋めの後)
metadata:
  type: project
---
巻書誌の「[企画・原作]サンライズ」「[原作]GJK」等を分解し損ねて「企画」「K」だけが著者名になった型。全頁走査で66頁(正しい1文字名6=D・P・W)。
**案** = `.cache/wm1222/author-plan.json`(作り直し = plan.py)、表 `.cache/chosha-naoshi-20261222.tsv`。適用先 = `data/seeds/author-overrides.json`(キー=公開slug・全員を書く=置換)。
**版の重複** 4頁(tenka-musou / kousaka-shachou… / ouji-sama-no-dakimakura / yappa-ningen…)= volumes-supplement(deluxe)と volumes-supplement-offset(standard)に同じISBN → offset 側の edition_type を deluxe に。ほか neo-devilman・2001yamonogatari・watari・inasaku。
**鵺**(nue-1998)後編 = 9784091912251(楽天・小学館文庫 1998-06)を種4へ3巻として追加。
**Why:** ユーザ「1と2すすめて」(調査と案まで)。**How to apply:** Goが出たらKindle131巻+Web材料2,428頁と一緒に1回で反映。[[feedback_confirm_merges_per_group]]

## 2026-12-22 ユーザ「両方はい」= seed は適用済み・頁への反映だけ残り
- 著者57頁(author-overrides)・版の重複8頁・鵺3巻(種4)・掲載外3頁(z-mazinger=イタリア語版 / rozen-maiden-entr-acte / yosshii-story-4-koma…=アンソロジー)。退避 `.cache/percase-20261222-bak/`。
- 反映(Kindle131巻+Web材料2,428頁と1回で): `--only-file` に `.cache/wm1222/reflect-percase.txt`(66頁)も合わせる・`--drop z-mazinger,rozen-maiden-entr-acte,yosshii-story-4-koma-gyagu-battle-nikoniko-hen`。反映後に著者のヨミと、各頁の版タブを確かめる。

**12/23 反映済**(本番は次の週次)。★author-overrides.json は `author-reparse-2026.json`(55頁)と `preorder-pages/*.yml` に**後勝ちされる**=直しても効かない(王家の紋章・退役魔法騎士で実踏)。著者を直したら反映後に頁の著者を必ず照合する。role=writer は頁では original_authors に出る(正常)。
12/23 予約4頁是正済: 『人生逆転』『こんなはずじゃなかった』の「D」は実在の原作者(NDL・連載告知)=1文字でもゴミと決めつけない。『俺の愛を読め』の「0」はゴミ。
⏳同じ型(ユーザのGo待ち): 予約頁の題ヨミ末尾に巻番号の読み「イチ」が残る 約122頁(機械で拾った数・目視前)+ローマ字だけに残る 約46頁。一覧 .cache/preorder-kana-volnum-20261223.json。題ヨミは副題の有無も食い違う物があり1件ずつ見る。
