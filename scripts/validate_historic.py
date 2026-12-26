#!/usr/bin/env python3
"""Validate historic election files (stdlib only).

Keeps the Victoria Legislative Assembly 2022 pilot checks, then checks every
election listed in data/historic/catalog.json.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HIST = ROOT / "data" / "historic" / "vic_la_2022.json"
BOUNDARIES = ROOT / "data" / "boundaries" / "vic_districts.json"
CATALOG = ROOT / "data" / "historic" / "catalog.json"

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

NEW_TOP = (
    "parliament",
    "chamber",
    "chamber_id",
    "title",
    "election_date",
    "fetched_at",
    "source",
    "source_url",
    "licence",
    "licence_url",
    "credit",
    "boundaries",
    "seat_counts",
    "seats",
    "map_style_note",
)
NEW_WINNER = (
    "elected_name_as_published",
    "party",
    "party_abbr",
    "first_preference_votes",
    "votes_after_distribution",
    "margin",
    "source",
    "source_url",
)


def fail(msg: str) -> None:
    print(f"FAIL: {msg}", file=sys.stderr)
    raise SystemExit(1)


def load(path: Path) -> dict:
    if not path.is_file():
        fail(f"missing {path}")
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def check_pilot() -> None:
    doc = load(HIST)
    boundaries = load(BOUNDARIES)

    for key in REQUIRED_TOP:
        if key not in doc:
            fail(f"missing top-level field {key!r}")

    if doc.get("parliament") != "vic":
        fail("parliament must be 'vic' for this pilot")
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


def check_vote(value, label: str) -> None:
    if value is None:
        return
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        fail(f"{label} must be a non-negative integer or null")


def check_new(entry: dict) -> None:
    path = ROOT / entry["file"]
    doc = load(path)
    for key in NEW_TOP:
        if key not in doc:
            fail(f"{entry['id']} missing top-level field {key!r}")
    if doc["parliament"] != entry["parliament"] or doc["chamber_id"] != entry["chamber_id"]:
        fail(f"{entry['id']} catalog parliament/house does not match the file")
    note = doc.get("map_style_note") or ""
    if "party colour" not in note.lower() and "no party" not in note.lower():
        fail(f"{entry['id']} map_style_note must say party colour fills are not used")
    if not doc.get("source") or not doc.get("source_url"):
        fail(f"{entry['id']} missing source")

    seats = doc["seats"]
    if not isinstance(seats, list) or not seats:
        fail(f"{entry['id']} has no seats")
    names = []
    counts: dict[str, int] = {}
    winners_n = 0
    for i, seat in enumerate(seats):
        if not seat.get("district"):
            fail(f"{entry['id']} seat[{i}] missing district")
        names.append(seat["district"])
        winners = seat.get("winners")
        if not isinstance(winners, list) or not winners:
            fail(f"{entry['id']} seat[{i}] has no winners")
        for j, winner in enumerate(winners):
            for key in NEW_WINNER:
                if key not in winner:
                    fail(f"{entry['id']} seat[{i}] winner[{j}] missing {key!r}")
            if not winner["elected_name_as_published"]:
                fail(f"{entry['id']} seat[{i}] winner[{j}] name empty")
            if not winner["source"] or not winner["source_url"]:
                fail(f"{entry['id']} seat[{i}] winner[{j}] missing source")
            if winner["party_abbr"] not in (None, ""):
                fail(f"{entry['id']} party_abbr must stay null unless the source published one")
            for vote_key in ("first_preference_votes", "votes_after_distribution", "margin"):
                check_vote(winner[vote_key], f"{entry['id']} {seat['district']} {vote_key}")
            if entry["id"] == "vic-lc-2026" and not isinstance(winner["first_preference_votes"], int):
                fail(
                    f"{entry['id']} {seat['district']} {winner['elected_name_as_published']} "
                    "is missing the first-preference total printed on the VEC region page"
                )
            if entry["id"] == "sa-ha-2026" and not isinstance(winner["first_preference_votes"], int):
                fail(
                    f"{entry['id']} {seat['district']} is missing the FirstPreference total "
                    "published by the ECSA results API"
                )
            party = winner.get("party") or "Party not published"
            counts[party] = counts.get(party, 0) + 1
            winners_n += 1
    if len(names) != len(set(names)):
        fail(f"{entry['id']} duplicate area name")
    if doc.get("seat_counts") != counts:
        fail(f"{entry['id']} seat_counts do not match winner parties")
    if entry.get("areas") != len(seats) or entry.get("winners") != winners_n:
        fail(f"{entry['id']} catalog counts do not match the file")

    bounds = doc.get("boundaries")
    if bounds:
        if not bounds.get("file") or not bounds.get("source") or not bounds.get("licence"):
            fail(f"{entry['id']} boundaries missing source fields")
        bpath = ROOT / bounds["file"]
        geo = load(bpath)
        boundary_names = {feat["name"] for feat in geo["features"]}
        if set(names) != boundary_names:
            fail(
                f"{entry['id']} map names must match boundaries; "
                f"missing={sorted(boundary_names - set(names))!r} "
                f"extra={sorted(set(names) - boundary_names)!r}"
            )
        if entry.get("has_map") is not True:
            fail(f"{entry['id']} catalog has_map should be true")
    else:
        if entry.get("has_map"):
            fail(f"{entry['id']} catalog has_map is true but the file has no boundaries")

    print(f"OK: {entry['id']} — {len(seats)} areas, {winners_n} winners, map={'yes' if bounds else 'no'}")


def main() -> None:
    check_pilot()
    catalog = load(CATALOG)
    elections = catalog.get("elections")
    if not isinstance(elections, list) or not elections:
        fail("catalog.json has no elections")
    ids = [row.get("id") for row in elections]
    if "vic-la-2022" not in ids:
        fail("catalog must keep the Victoria 2022 pilot")
    if len(ids) != len(set(ids)):
        fail("catalog election ids are not unique")
    for entry in elections:
        for key in ("id", "file", "parliament", "chamber", "chamber_id", "election_date", "source", "source_url"):
            if not entry.get(key):
                fail(f"catalog entry missing {key}")
        if entry["id"] == "vic-la-2022":
            if entry["file"] != "data/historic/vic_la_2022.json":
                fail("Victoria 2022 catalog file changed")
            continue
        check_new(entry)
    gaps = catalog.get("gaps")
    if not isinstance(gaps, list) or not gaps:
        fail("catalog must list gaps left blank")
    for gap in gaps:
        if not gap.get("parliament") or not gap.get("gap"):
            fail("catalog gap missing parliament or gap text")
    print(f"OK: historic catalogue — {len(elections)} elections, {len(gaps)} gap notes")


if __name__ == "__main__":
    main()
