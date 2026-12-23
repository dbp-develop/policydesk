#!/usr/bin/env python3
"""Rewrite data/news/index.json counts from the member news files.

Stdlib only. Does not fetch any publisher. Counts are the number of stored
items in each member file, so the list view's Recent news button matches the
popup. generated_at and the other index fields are left as they are.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NEWS = ROOT / "data" / "news"


def file_counts() -> dict[str, int]:
    counts: dict[str, int] = {}
    for path in sorted(NEWS.glob("*.json")):
        if path.name == "index.json":
            continue
        doc = json.loads(path.read_text(encoding="utf-8"))
        counts[path.stem] = len(doc.get("items") or [])
    return counts


def main() -> int:
    idx_path = NEWS / "index.json"
    if not idx_path.exists():
        print("ERROR: missing data/news/index.json", file=sys.stderr)
        return 1
    idx = json.loads(idx_path.read_text(encoding="utf-8"))
    counts = file_counts()
    if not counts:
        print("ERROR: no member news files", file=sys.stderr)
        return 1
    old = idx.get("counts") if isinstance(idx.get("counts"), dict) else {}
    # Keep the existing member order so a one-count fix does not rewrite the file.
    merged: dict[str, int] = {}
    for mid in old:
        merged[mid] = counts[mid] if mid in counts else old[mid]
    for mid, n in counts.items():
        if mid not in merged:
            merged[mid] = n
    if old == merged:
        print(f"index counts already match {len(counts)} member files")
        return 0
    changed = sorted(
        mid for mid in set(old) | set(merged) if old.get(mid) != merged.get(mid)
    )
    idx["counts"] = merged
    idx_path.write_text(json.dumps(idx, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"updated index counts for {len(changed)} member(s): {', '.join(changed[:12])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
