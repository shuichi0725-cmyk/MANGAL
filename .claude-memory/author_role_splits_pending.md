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
