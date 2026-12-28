#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""全頁(data/manga.v2 の約6.9万枚の YAML)を速く読む共通の道具(2026-12-28)。

背景: 月次の点検のうち何本かは、頁を1枚ずつ yaml.safe_load で読むだけで4〜8分かかっていた。「重い」印が付いて、
  9月から12月までの月次6回とも飛ばされ、1度も動いていなかった(edition-mix / author-not-in-volumes ほか)。
やること: 読んだ中身を .cache/pages-fast.pkl に控え、次からは大きさと更新時刻が変わった頁だけ読み直す。
  中身は yaml.safe_load と同じ(同じ PyYAML の C 版で読む)。控えが無い・壊れている時は全部読み直すだけで、結果は変わらない。

  import _pages_fast as PF
  for name, doc in PF.pages():        # name = 'xxx.yml'、doc = dict(ファイル名の順)
      ...
  doc = PF.pages(only={'one-piece'})  # 一部だけ(控えを使わず、その場で読む)

  python scripts/_pages_fast.py       # 控えを作り直して、所要と枚数を出す
"""
import io
import os
import pickle
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "data", "manga.v2")
CACHE = os.path.join(ROOT, ".cache", "pages-fast.pkl")
_L = getattr(yaml, "CSafeLoader", yaml.SafeLoader)


def _read(path):
    try:
        with io.open(path, encoding="utf-8") as f:
            return yaml.load(f, Loader=_L)
    except Exception:
        return None


def _chunk(names):
    return [(n, _read(os.path.join(SRC, n))) for n in names]


def _load():
    try:
        with open(CACHE, "rb") as f:
            return pickle.load(f)
    except Exception:
        return {}


def pages(only=None, verbose=False):
    """[(ファイル名, 中身)] をファイル名の順で返す。中身が辞書でない頁は除く。"""
    if only is not None:
        out = [(s + ".yml", _read(os.path.join(SRC, s + ".yml"))) for s in sorted(only)]
        return [(n, d) for n, d in out if isinstance(d, dict)]
    t0 = time.time()
    st = {e.name: (e.stat().st_size, e.stat().st_mtime_ns) for e in os.scandir(SRC) if e.name.endswith(".yml")}
    old = _load()
    todo = [n for n, k in st.items() if n not in old or old[n][0] != k]
    new = {n: old[n] for n in st if n in old and old[n][0] == st[n]}
    if len(todo) > 400:
        cs = [todo[i:i + 200] for i in range(0, len(todo), 200)]
        with ProcessPoolExecutor(min(8, os.cpu_count() or 4)) as ex:
            for r in ex.map(_chunk, cs):
                new.update({n: (st[n], d) for n, d in r})
    else:
        new.update({n: (st[n], d) for n, d in _chunk(todo)})
    if todo or len(old) != len(new):
        tmp = f"{CACHE}.{os.getpid()}.tmp"
        try:
            with open(tmp, "wb") as f:
                pickle.dump(new, f, protocol=5)
            os.replace(tmp, CACHE)
        except OSError:                      # 同時に動いた別の点検が使っている = 控えを書かないだけ
            if os.path.exists(tmp):
                os.remove(tmp)
    if verbose:
        print(f"頁 {len(new)} / 読み直し {len(todo)} / {time.time() - t0:.1f}秒", flush=True)
    return [(n, new[n][1]) for n in sorted(new) if isinstance(new[n][1], dict)]


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    pages(verbose=True)
