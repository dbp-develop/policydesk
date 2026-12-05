#!/usr/bin/env python3
"""Validate historic seat-map pilot data (stdlib only).

Currently checks Victoria Legislative Assembly 2022
(data/historic/vic_la_2022.json) against data/boundaries/vic_districts.json.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HIST = ROOT / "data" / "historic" / "vic_la_2022.json"
BOUNDARIES = ROOT / "data" / "boundaries" / "vic_districts.json"

REQUIRED_TOP = (
    "parliament",
    "chamber",
    "title",
    "election_date",
    "fetched_at",
    "source",
    "source_url",
    "licence",
    "licence_url",
    "credit",
    "boundaries",
    "party_abbr",
    "seat_counts",
    "seats",
    "map_style_note",
)
REQUIRED_SEAT = (
    "district",
    "elected_name_as_published",
    "party",
    "party_abbr",
    "election_event",
    "election_date",
    "source",
    "source_url",
)
EXPECTED_COUNTS = {"ALP": 56, "LIB": 19, "NAT": 9, "GRN": 4}
ALLOWED_ABBR = set(EXPECTED_COUNTS)


def fail(msg: str) -> None:
    print(f"FAIL: {msg}", file=sys.stderr)
    raise SystemExit(1)


def main() -> None:
    if not HIST.is_file():
        fail(f"missing {HIST}")
    if not BOUNDARIES.is_file():
        fail(f"missing {BOUNDARIES}")

    with HIST.open(encoding="utf-8") as f:
        doc = json.load(f)
    with BOUNDARIES.open(encoding="utf-8") as f:
        boundaries = json.load(f)

    for key in REQUIRED_TOP:
        if key not in doc:
            fail(f"missing top-level field {key!r}")

    if doc.get("parliament") != "vic":
        fail("parliament must be 'vic' for this pilot")
    if "party colour" in (doc.get("map_style_note") or "").lower():
        pass  # note should discourage party colours
    note = doc.get("map_style_note") or ""
    if "party colour" not in note.lower() and "no party" not in note.lower():
        fail("map_style_note must state that party colour fills are not used")

    for key in ("source", "licence", "credit", "file"):
        if key not in doc["boundaries"]:
            fail(f"boundaries missing {key!r}")
    if doc["boundaries"]["file"] != "data/boundaries/vic_districts.json":
        fail("boundaries.file must point at vic_districts.json for this pilot")

    boundary_names = {feat["name"] for feat in boundaries["features"]}
    if len(boundary_names) != 88:
        fail(f"expected 88 boundary features, got {len(boundary_names)}")

    seats = doc["seats"]
    if not isinstance(seats, list) or len(seats) != 88:
        fail(f"expected 88 seats, got {len(seats) if isinstance(seats, list) else type(seats)}")

    names: list[str] = []
    counts: dict[str, int] = {}
    for i, row in enumerate(seats):
        for key in REQUIRED_SEAT:
            if key not in row:
                fail(f"seat[{i}] missing {key!r}")
            if row[key] in (None, ""):
                fail(f"seat[{i}].{key} empty")
        if row["party_abbr"] not in ALLOWED_ABBR:
            fail(f"seat[{i}] unknown party_abbr {row['party_abbr']!r}")
        if row["source"] != "Victorian Electoral Commission":
            fail(f"seat[{i}] source must name Victorian Electoral Commission")
        if not str(row["source_url"]).startswith("https://www.vec.vic.gov.au/"):
            fail(f"seat[{i}] source_url must be a vec.vic.gov.au URL")
        names.append(row["district"])
        counts[row["party_abbr"]] = counts.get(row["party_abbr"], 0) + 1

    if len(names) != len(set(names)):
        fail("duplicate district in seats")
    if set(names) != boundary_names:
        fail(
            "seat districts must match boundary names exactly; "
            f"missing={sorted(boundary_names - set(names))!r} "
            f"extra={sorted(set(names) - boundary_names)!r}"
        )

    if doc.get("seat_counts") != EXPECTED_COUNTS:
        fail(f"seat_counts {doc.get('seat_counts')} != expected {EXPECTED_COUNTS}")
    if counts != EXPECTED_COUNTS:
        fail(f"tallied counts {counts} != expected {EXPECTED_COUNTS}")

    narracan = next((r for r in seats if r["district"] == "Narracan"), None)
    if not narracan:
        fail("Narracan seat missing")
    if narracan["election_event"] != "supplementary":
        fail("Narracan must be marked election_event=supplementary")
    if narracan["election_date"] != "2023-01-28":
        fail("Narracan election_date must be 2023-01-28 (VEC supplementary)")
    if narracan["party_abbr"] != "LIB":
        fail("Narracan winner must be LIB per VEC supplementary results")

    print("OK: historic Vic LA 2022 — 88 seats, sources present, counts ALP56/LIB19/NAT9/GRN4")


if __name__ == "__main__":
    main()
