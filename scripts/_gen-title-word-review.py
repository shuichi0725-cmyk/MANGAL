#!/usr/bin/env python3
"""題の言葉の規則だけで外れている漫画の表(ユーザに見せて返事をもらうページ)を作る。

材料: .cache/title-word-drops.json(= _audit-title-word-drops.py が作る証拠)+ data/seeds/title-word-rulings.tsv(判定)
出力: .cache/title-word-review/index.html(1枚で完結・外の画像なし)。 読むだけ = 本番のデータは変えない。

  python scripts/_audit-title-word-drops.py && python scripts/_gen-title-word-review.py

作者は「本に印刷された名前」を出す: 国会図書館の記録(役割つき)→ 楽天 → 元データ の順。
★元データ(種2)の作者名は、同じ人の別の筆名に置きかわっていることがある(例: 劇場版騙し絵の牙 = 本では鳩井文)。
"""
import collections
import csv
import html
import io
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
OUT = P(".cache", "title-word-review", "index.html")
E = lambda s: html.escape(str(s or ""), quote=True)

ROLE = re.compile(r"^(.*?)\s*\[?(まんが|マンガ|漫画|作画|コミック|編著|共著|著|画|作|原作|原案|キャラクター原案|キャラクターデザイン|"
                  r"映画脚本|脚本・構成|脚本|制作|監修|編)\]?$")
DRAW = {"まんが", "マンガ", "漫画", "作画", "コミック", "著", "共著", "画", "作"}


def squeeze(name):
    """「藤也　卓巳」→「藤也卓巳」。 英字どうしの空きは残す。"""
    name = re.sub(r"（[^）]*）$", "", str(name or "").strip())
    return re.sub(r"(?<![A-Za-z])[\s\u3000]+|[\s\u3000]+(?![A-Za-z])", "", name)


def people(r):
    draw, orig = [], []
    for k in r["ndl"]:
        for c in k["c"]:
            m = ROLE.match(c.strip())
            for n in (m.group(1) if m else c).split(","):
                n = squeeze(re.sub(r"\s*\[?ほか\]?$", "", n))
                role = m.group(2) if m else "著"
                if not n:
                    continue
                if role in DRAW:
                    draw.append(n)
                elif role == "原作":
                    orig.append(n)
        if draw:
            break
    if not draw:
        rk = next((k["author"] for k in r["rk"] if k.get("author")), "")
        draw = [squeeze(x) for x in rk.split("/") if x.strip()]
    if not draw:
        draw = [squeeze(a[0]) for a in r["authors"] if a[1] != "original_author"]
        orig = [squeeze(a[0]) for a in r["authors"] if a[1] == "original_author"]
    draw = list(dict.fromkeys(draw))[:3]
    orig = [o for o in dict.fromkeys(orig) if o not in draw][:1]
    return "・".join(draw) + (f"(原作 {orig[0]})" if orig else "")


def pub_names():
    out, key = {}, None
    for ln in io.open(P("data", "publishers.yml"), encoding="utf-8"):
        m = re.match(r"^([\w-]+):", ln)
        if m:
            key = m.group(1)
        m = re.match(r"^\s+name:\s*(.+?)\s*(#.*)?$", ln)
        if m and key:
            out[key] = m.group(1).strip("\"'")
    return out


def publisher(r):
    for k in r["ndl"]:
        if k["p"]:
            return k["p"][0]
    for k in r["rk"]:
        if k.get("publisherName"):
            return re.sub(r"（[^）]*）$", "", k["publisherName"])
    return ""


WORDS = [("の秘密", "の秘密"), ("の謎", "の謎"), ("大百科", "大百科"), ("画集", "画集"), ("大研究", "大研究"), ("^映画", "映画")]


def word_group(w):
    for k, lab in WORDS:
        if w == k:
            return lab
    return "ほかの言葉"


def word_label(w):
    if w.startswith("副題:"):
        return f"「{w[3:]}」(副題)"
    if w.startswith("^"):
        return f"「{w[1:]}」で始まる"
    return f"「{w}」"


def row(uid, r, on, extra=""):
    meta = "".join(f"<span>{E(x)}</span>" for x in (r["who"], r["pub"], r["when"], r["vols"], r["new"]) if x)
    why = f'<span class="why">{E(r["why"])}</span>' if r["why"] else ""
    return (f'<li><label for="{E(uid)}"><input type="checkbox" id="{E(uid)}" data-t="{E(r["title"])}"{" checked" if on else ""}>'
            f'<span class="tx"><b>{E(r["title"])}</b><span class="meta">{meta}</span>{why}{extra}</span>'
            f'<span class="st" aria-hidden="true"></span></label></li>')


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ev = {r["src"]: r for r in json.load(io.open(P(".cache", "title-word-drops.json"), encoding="utf-8"))}
    pubs = pub_names()
    rules = list(csv.DictReader(io.open(P("data", "seeds", "title-word-rulings.tsv"), encoding="utf-8"), delimiter="\t"))
    groups = collections.defaultdict(list)
    for t in rules:
        r = ev.get(t["src"])
        if not r and not t["src"].startswith("-"):
            sys.exit(f"証拠の無い判定: {t['src']}(先に _audit-title-word-drops.py を回す)")
        # r が無い行(src が「-」で始まる)= 元ページの無い作品。 判定表の列だけで出す
        if t["kind"] == "まとめる":
            continue        # 上の作品に版としてまとめる物は、行にしない(親の行の理由に書いてある)
        d0 = (r["dates"][0][:4] if r and r["dates"] else "")
        d1 = (r["dates"][-1] if r and r["dates"] else "")
        vols = t["vols"] or (str(r["nvol"]) if r else "")
        x = {
            "src": t["src"], "ruling": t["ruling"], "kind": t["kind"], "why": t["why"],
            "title": t["title"] or r["title"], "who": t["authors"] or people(r),
            "pub": pubs.get(t["publisher"], t["publisher"]) or publisher(r),
            "when": (t["year"] or d0) and (t["year"] or d0) + "年",
            "vols": vols if not vols.isdigit() else ("" if vols == "0" else f"{vols}巻"),
            "new": "", "word": t["word"] or (r["words"][0] if r else ""), "last": d1 if r else "",
            "isbn": next((v["i"] for v in r["vols"] if v.get("i") and r["rk"]), "") if r else "",
        }
        if x["when"] and d1[:4] >= "2025" and d1[:4] > d0 and r and vols == str(r["nvol"]):
            x["new"] = f"最新巻 {d1[:4]}年{int(d1[5:7])}月"
        g = ("新" if t["src"].startswith("-new") else "映" if t["kind"] == "映画の漫画版" else {"載せる": "載", "迷う": "迷", "外したまま": "外"}[t["ruling"]])
        groups[g].append(x)

    # 映画の漫画版のうち、しんちゃんの3行は1作にまとめる(親の行に書いてある)
    groups["映"] = [x for x in groups["映"] if not x["why"].startswith("上にまとめる")]
    newest = lambda x: (x["last"] or x["when"], x["title"])
    A = collections.OrderedDict((lab, []) for _, lab in WORDS)
    A["ほかの言葉"] = []
    for x in sorted(groups["載"], key=newest, reverse=True):
        A[word_group(x["word"])].append(x)
    na = sum(len(v) for v in A.values())
    top = max(len(v) for v in A.values())

    bars = "".join(f'<a href="#w{i}"><span class="w">{E("「" + k + "」" if k != "ほかの言葉" else k)}</span><span class="bar"><i style="width:{100 * len(v) / top:.1f}%"></i></span>'
                   f'<span class="n">{len(v)}</span></a>' for i, (k, v) in enumerate(A.items()))
    asec = ""
    for i, (k, v) in enumerate(A.items()):
        head = f"「{k}」" if k != "ほかの言葉" else k
        asec += (f'<h3 id="w{i}">{E(head)} <small>{len(v)}作</small></h3><ul class="rows">'
                 + "".join(row("a-" + x["src"], x, True, f'<span class="cause">外していた言葉 {E(word_label(x["word"]))}</span>' if k == "ほかの言葉" else "") for x in v) + "</ul>")
    bsec = '<ul class="rows">' + "".join(row("b-" + x["src"], x, True) for x in sorted(groups["映"], key=newest, reverse=True)) + "</ul>"
    csec = '<ul class="rows">' + "".join(
        row("c-" + x["src"], x, x["kind"] == "載せる案",
            f'<a class="see" href="https://books.rakuten.co.jp/search?sitem={E(x["isbn"])}">楽天で本を見る</a>' if x["isbn"] else "") for x in groups["迷"]) + "</ul>"
    dsec = '<ul class="rows">' + "".join(row("d" + x["src"], x, True) for x in groups["新"]) + "</ul>"
    kinds = collections.OrderedDict()
    for x in groups["外"]:
        kinds.setdefault(x["kind"], []).append(x)
    esec = "".join(f'<details><summary>{E(k)} <small>{len(v)}冊</small></summary><ul class="plain">'
                   + "".join(f'<li>{E(x["title"])}{"(" + E(x["why"]) + ")" if x["why"] else ""}</li>' for x in v) + "</ul></details>"
                   for k, v in sorted(kinds.items(), key=lambda z: -len(z[1])))
    n_out = len(groups["外"])
    con = sum(1 for x in groups["迷"] if x["kind"] == "載せる案")

    page = TEMPLATE
    for k, v in {
        "@@NA@@": na, "@@BARS@@": bars, "@@ASEC@@": asec, "@@NB@@": len(groups["映"]), "@@BSEC@@": bsec,
        "@@NC@@": len(groups["迷"]), "@@CON@@": con, "@@COFF@@": len(groups["迷"]) - con, "@@CSEC@@": csec,
        "@@ND@@": len(groups["新"]), "@@DSEC@@": dsec, "@@NE@@": n_out, "@@ESEC@@": esec,
        "@@REST@@": sum(1 for r in ev.values() if r["grp"] == "ほか" and not r["ruling"]), "@@HIT@@": len(ev),
    }.items():
        page = page.replace(k, str(v))
    assert "@@" not in page
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    io.open(OUT, "w", encoding="utf-8", newline="\n").write(page)
    print(f"載せる {na} / 映画の漫画版 {len(groups['映'])} / 迷う {len(groups['迷'])}(案=載せる {con}) / 新しく作る {len(groups['新'])} / 外したまま {n_out}")
    print({k: len(v) for k, v in A.items()}, {k: len(v) for k, v in kinds.items()})
    print(os.path.relpath(OUT, ROOT), f"{len(page.encode('utf-8')) // 1024}KB")


TEMPLATE = r"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<title>題の言葉で外れていた漫画</title>
<meta name="claude:search" content="題に「の秘密」「の謎」「大百科」などの言葉が入っているだけで、サイトに出ていなかった漫画の一覧。1行ずつ「載せる」と「外す」を切り替えて、返事の文をコピーできる確認表。黒い地に黄緑の、スマホ向けのチェックリスト。">
<meta name="viewport" content="width=device-width,initial-scale=1">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=DotGothic16&display=swap">
<style>
:root{color-scheme:dark;--bg:#0d0d0d;--ink:#f2f2ec;--sub:#b9b9ae;--line:#3a3a34;--card:#171717;--lime:#d9f843;--off:#ff8a7a}
*{box-sizing:border-box;min-width:0}
html{scroll-padding-top:16px;-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.65 system-ui,-apple-system,"Hiragino Sans","Hiragino Kaku Gothic ProN","Noto Sans JP","Yu Gothic UI",sans-serif;overflow-x:clip;padding-bottom:96px}
header,main{max-width:1040px;margin:0 auto;padding-inline:max(16px,4vw)}
header{padding-top:28px}
h1,h2,h3,.w{font-family:"DotGothic16","Hiragino Sans","Noto Sans JP",sans-serif;font-weight:400;line-height:1.25;margin:0}
h1{font-size:clamp(32px,8.4vw,48px)}
h2{font-size:clamp(25px,6vw,34px);margin-top:64px;padding-top:20px;border-top:4px solid var(--lime)}
h3{font-size:22px;margin:36px 0 4px;color:var(--lime)}
h2 small,h3 small,summary small{font:400 16px/1.2 system-ui,sans-serif;color:var(--sub);white-space:nowrap}
p{margin:12px 0;max-width:44em}
.lead{font-size:17px}.lead b{color:var(--lime);font-size:1.35em}
.bars{display:grid;margin:20px 0 8px}
.bars a{display:grid;grid-template-columns:7.2em minmax(0,1fr) 2.2em;gap:10px;align-items:center;min-height:44px;color:inherit;text-decoration:none;border-top:1px solid var(--line)}
.bars a:hover .w,.bars a:focus-visible .w{color:var(--lime)}
.w{font-size:18px}.bar{height:18px}.bar i{display:block;height:100%;background:var(--lime)}
.n{text-align:right;font-variant-numeric:tabular-nums}
ol{margin:12px 0;padding-left:1.4em;max-width:44em}ol li{margin:6px 0}
.rows{list-style:none;margin:8px 0 0;padding:0;border-bottom:1px solid var(--line)}
.rows li{border-top:1px solid var(--line)}
.rows label{display:grid;grid-template-columns:28px minmax(0,1fr) 56px;gap:10px;align-items:start;padding:12px 0;min-height:44px;cursor:pointer}
input{appearance:none;width:26px;height:26px;margin:1px 0 0;border:2px solid var(--sub);background:transparent;cursor:pointer}
input:checked{background:var(--lime) url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Cpath d='M5 12.5l5 5L19.5 7' fill='none' stroke='%230d0d0d' stroke-width='3.4'/%3E%3C/svg%3E") center/100% no-repeat;border-color:var(--lime)}
:focus-visible{outline:3px solid #fff;outline-offset:2px}
.tx{display:grid;gap:2px}.tx b{font-weight:700;overflow-wrap:anywhere}
.meta{display:flex;flex-wrap:wrap;gap:0 14px}
.meta,.why,.cause{font-size:14px;line-height:1.55;color:var(--sub);overflow-wrap:anywhere}
.why{color:var(--ink)}
.see{color:var(--lime);font-size:14px;justify-self:start;padding:11px 0}
.st{font-size:14px;text-align:right;padding-top:2px;white-space:nowrap}
.st::after{content:"外す";color:var(--off)}
label:has(:checked) .st::after{content:"載せる";color:var(--lime)}
label:not(:has(:checked)) b{color:var(--sub)}
.make label:has(:checked) .st::after{content:"作る"}.make .st::after{content:"作らない"}
details{border-top:1px solid var(--line)}details:last-of-type{border-bottom:1px solid var(--line)}
summary{min-height:48px;padding:11px 0;cursor:pointer}
.plain{margin:0 0 16px;padding-left:1.3em;font-size:15px}.plain li{margin:3px 0}
textarea{width:100%;min-height:9em;background:var(--card);color:var(--ink);border:1px solid var(--line);font:16px/1.6 system-ui,sans-serif;padding:12px;resize:vertical}
.dock{position:fixed;inset:auto 0 0;background:#0d0d0d;border-top:2px solid var(--lime);z-index:2}
.dock div{max-width:1040px;margin:0 auto;padding:10px max(16px,4vw);display:flex;gap:10px;align-items:center}
.dock span{flex:1;font-size:14px;line-height:1.35}
button{min-height:44px;font:700 16px/1 system-ui,sans-serif;padding:0 16px;border:2px solid var(--lime);background:var(--lime);color:#0d0d0d;cursor:pointer;white-space:nowrap}
button.sub{background:transparent;color:var(--ink);border-color:var(--sub);font-weight:400;padding:0 12px}
button[hidden]{display:none}
@media(min-width:900px){.rows{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));column-gap:44px}.bars{max-width:760px}}
</style>
</head>
<body>
<header>
<h1>題の言葉で外れていた漫画</h1>
<p class="lead">題に「の秘密」「の謎」などが入っているだけで、漫画<b>@@NA@@</b>作がサイトに出ていませんでした。1作ずつ確かめた表です。まだ何も載せていません。</p>
<nav class="bars" aria-label="外していた言葉ごとの数">@@BARS@@</nav>
</header>
<main>
<h2 id="how">返事のしかた</h2>
<ol>
<li>このままでよければ、チャットに<b>「表のとおり」</b>と書いてください。</li>
<li>変えたい本は、その行を押すと「載せる」と「外す」が切り替わります。</li>
<li>下の「返事をコピー」を押して、チャットに貼ってください。</li>
</ol>
<p>載せる時は、足りない巻・作者・よみ・表紙をそろえてからページにします。同じ事がまた起きないように、言葉だけで外す決まりもやめて、名前を確かめた本だけを外す形に直します。</p>

<h2 id="a">載せる漫画 <small>@@NA@@作</small></h2>
<p>どれも漫画家が描いた漫画で、名前の言葉だけで外れていました。</p>
@@ASEC@@

<h2 id="b">映画やアニメの漫画版 <small>@@NB@@作</small></h2>
<p>漫画家が描いた本です。6月に決めた「漫画家が描いた映画の漫画版は載せる・アニメの絵を並べた本は載せない」のとおりなら、載せる側に入ります。</p>
@@BSEC@@

<h2 id="c">決めてほしい本 <small>@@NC@@冊</small></h2>
<p>私の案は、載せる@@CON@@冊・外す@@COFF@@冊です。行の右に出ているのが案です。</p>
@@CSEC@@

<h2 id="d">新しくページを作る漫画 <small>@@ND@@件</small></h2>
<p>題に同じ言葉が入っていて、ページの元になるデータも無い作品です。載せる時は、全巻をそろえて新しく作ります。</p>
<div class="make">@@DSEC@@</div>

<h2 id="e">外したまま <small>@@NE@@冊</small></h2>
<p>確かめた結果、外れていて正しかった本です。載せたい本があれば、題をチャットで教えてください。</p>
@@ESEC@@
<p>このほか、題に「アンソロジー」「傑作選」「総集編」「ガイドブック」などが入る@@REST@@冊も目で見て、名前どおりの本だったので外したままにしました。ページの元が無い約250冊(研究本や、1冊だけの古い本が中心)も、前の決まりどおり出しません。</p>

<h2 id="r">返事の文</h2>
<p>「返事をコピー」が効かない時は、ここから写してください。</p>
<textarea id="reply" readonly aria-label="返事の文"></textarea>
</main>
<div class="dock"><div><span id="state" role="status"></span><button type="button" class="sub" id="undo" hidden>元に戻す</button><button type="button" id="copy">返事をコピー</button></div></div>
<script>
{
const $=i=>document.getElementById(i),KEY='title-word-review-1';
const boxes=[...document.querySelectorAll('input[type=checkbox]')];
const flipped=()=>boxes.filter(b=>b.checked!==b.defaultChecked);
const names=l=>l.map(b=>'『'+b.dataset.t+'』').join('');
function text(){
  const f=flipped();
  if(!f.length)return '題の言葉の表: 表のとおり';
  const on=f.filter(b=>b.checked),off=f.filter(b=>!b.checked);
  return ['題の言葉の表: 次のほかは、表のとおり',off.length?'外す: '+names(off):'',on.length?'載せる: '+names(on):''].filter(Boolean).join('\n');
}
function draw(){
  const f=flipped().length;
  $('state').textContent=f?'表から変えた所 '+f+'つ':'いまは「表のとおり」';
  $('undo').hidden=!f;
  $('reply').value=text();
}
function save(){try{localStorage.setItem(KEY,JSON.stringify(flipped().map(b=>b.id)))}catch{}}
function put(ids){for(const b of boxes)b.checked=ids.includes(b.id)?!b.defaultChecked:b.defaultChecked;draw()}
document.addEventListener('change',e=>{if(e.target.type==='checkbox'){draw();save()}});
$('undo').addEventListener('click',()=>{put([]);save()});
$('copy').addEventListener('click',async()=>{
  let ok=false;
  try{await navigator.clipboard.writeText(text());ok=true}catch{}
  if(!ok){const t=$('reply');t.scrollIntoView({block:'center'});t.focus();t.select()}
  $('state').textContent=ok?'コピーしました。チャットに貼ってください':'下の文を長押しして写してください';
});
const hot=window.claude?.hot;
hot?.snapshot?.(()=>({ids:flipped().map(b=>b.id)}));
const start=d=>{let ids=d&&d.ids;if(!Array.isArray(ids)){try{ids=JSON.parse(localStorage.getItem(KEY)||'[]')}catch{ids=[]}}put(Array.isArray(ids)?ids:[])};
draw();
hot?.ready?hot.ready(start):start(hot?.data);
}
</script>
</body>
</html>
"""

if __name__ == "__main__":
    main()
