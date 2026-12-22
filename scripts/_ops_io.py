#!/usr/bin/env python3
"""統合台帳 operations の読み書き(2026-12-13 新設)。

★なぜ分けたか: 1本の operations.jsonl が 53.7MB になり GitHub の推奨上限(50MB)を超えた。
  しかも集約のたびに全体を書き直すので、 commit ごとに約50MB の新しい blob が repo に積まれていた。
  → 月ごとの gzip(data/seeds/intake-manifest/operations/YYYY-MM.jsonl.gz)に分け、
    gzip は mtime=0 で書く(同じ中身なら同じバイト列)+ 中身が変わった月だけ書き直す
    = 過去の月は git 上で増えない。

読む側は iter_ops() だけを使う(並び = at 昇順。 旧 operations.jsonl が残っていればそれも読む)。
"""
from __future__ import annotations

import gzip
import io
import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAN = ROOT / "data" / "seeds" / "intake-manifest"
OPS_DIR = MAN / "operations"
LEGACY = MAN / "operations.jsonl"
STAMP = OPS_DIR / "_stamp.json"


def _month(at) -> str:
    m = str(at or "")[:7]
    return m if re.fullmatch(r"\d{4}-\d{2}", m) else "undated"


def _gz_bytes(text: str) -> bytes:
    buf = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", fileobj=buf, mtime=0, compresslevel=9) as g:
        g.write(text.encode("utf-8"))
    return buf.getvalue()


def parts() -> list[Path]:
    if not OPS_DIR.is_dir():
        return []
    ps = sorted(OPS_DIR.glob("*.jsonl.gz"))
    # undated を先頭に(at='' は at 昇順で先頭に来る=旧ファイルと同じ並び)
    return sorted(ps, key=lambda p: (p.name != "undated.jsonl.gz", p.name))


def iter_ops():
    """台帳の全行(dict)を at 昇順で返す。"""
    ps = parts()
    if not ps and LEGACY.exists():
        with LEGACY.open(encoding="utf-8") as f:
            for ln in f:
                try:
                    yield json.loads(ln)
                except Exception:
                    continue
        return
    for p in ps:
        with gzip.open(p, "rt", encoding="utf-8") as f:
            for ln in f:
                try:
                    yield json.loads(ln)
                except Exception:
                    continue


def stamp_mtime() -> float:
    """最後に集約した時刻(--stale 判定用)。 無ければ 0。"""
    for p in (STAMP, LEGACY):
        if p.exists():
            return p.stat().st_mtime
    return 0.0


def write_ops(rows: list[dict]) -> dict:
    """at 昇順に並んだ行を月ごとの gzip に書く。 中身が変わった月だけ書き直し、 無くなった月は消す。"""
    OPS_DIR.mkdir(parents=True, exist_ok=True)
    by: dict[str, list[str]] = {}
    for r in rows:
        by.setdefault(_month(r.get("at")), []).append(json.dumps(r, ensure_ascii=False))
    stats = {"months": len(by), "written": 0, "same": 0, "removed": 0}
    keep = set()
    for m, lines in by.items():
        p = OPS_DIR / f"{m}.jsonl.gz"
        keep.add(p.name)
        data = _gz_bytes("\n".join(lines) + "\n")
        if p.exists() and p.read_bytes() == data:
            stats["same"] += 1
            continue
        p.write_bytes(data)
        stats["written"] += 1
    for p in OPS_DIR.glob("*.jsonl.gz"):
        if p.name not in keep:
            p.unlink()
            stats["removed"] += 1
    # 時刻だけ進める印(中身は件数=同じなら git の差分にならない)
    STAMP.write_text(json.dumps({"rows": len(rows), "months": sorted(by)}, ensure_ascii=False) + "\n", encoding="utf-8")
    os.utime(STAMP, None)
    if LEGACY.exists():
        LEGACY.unlink()            # 旧1本ファイル(53.7MB)は分割に置き換える
        stats["legacy_removed"] = True
    return stats
