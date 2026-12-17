#!/usr/bin/env python3
"""Build data/members.json from data/vic_official.json (stdlib only)."""

from __future__ import annotations

import json
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

import guards

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data" / "vic_official.json"
VACANCIES_PATH = ROOT / "data" / "vacancies.json"
OUT = ROOT / "data" / "members.json"

PARTY_SHORT = {
    "Australian Labor Party": "ALP",
    "Liberal Party": "LIB",
    "The Nationals": "NAT",
    "The Australian Greens - Victoria": "GRN",
    "Independent": "IND",
    "Legalise Cannabis Victoria": "LCV",
    "Libertarian Party": "LIB-TARIAN",
    "Animal Justice Party": "AJP",
    "Shooters, Fishers and Farmers Party Victoria": "SFF",
    "Family First Victoria": "FFV",
    "One Nation Victoria": "ONP",
}

# Legislative Council region names. An Assembly row whose "Member for" is one
# of these cannot be published as a district member without inventing a seat.
VIC_COUNCIL_REGIONS = {
    "Eastern Victoria",
    "North-Eastern Metropolitan",
    "Northern Metropolitan",
    "Northern Victoria",
    "South-Eastern Metropolitan",
    "Southern Metropolitan",
    "Western Metropolitan",
    "Western Victoria",
}


def slugify(name: str) -> str:
    text = unicodedata.normalize("NFKD", name)
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = text.lower().strip()
    text = re.sub(r"[^a-z0-9]+", "-", text)
    return text.strip("-") or "member"


def unique_id(name: str, used: set[str]) -> str:
    base = slugify(name)
    candidate = base
    n = 2
    while candidate in used:
        candidate = f"{base}-{n}"
        n += 1
    used.add(candidate)
    return candidate


def iso_date(value: str | None) -> str:
    return guards.iso_date(value)


def party_short(party: str) -> str:
    if party in PARTY_SHORT:
        return PARTY_SHORT[party]
    print(f"WARNING: unmapped party {party!r} → OTH", file=sys.stderr)
    return "OTH"


def skip_reason(raw: dict) -> str | None:
    """Why this official row must not enter members.json (or None to keep).

    Never invent party/electorate/region. Incomplete rows and Assembly rows
    that name a Council region as their seat stay out of the directory until
    Parliament publishes usable membership facts.
    """
    name = (raw.get("name") or "").strip() or None
    if not name:
        return "missing name"
    if not raw.get("party"):
        return "missing party"
    if not raw.get("url"):
        return "missing official url"
    chamber_raw = raw.get("chamber")
    if chamber_raw == "Assembly":
        seat = raw.get("electorate")
        if not seat:
            return "Assembly missing electorate"
        if seat in VIC_COUNCIL_REGIONS:
            return (
                f"Assembly row names Council region {seat!r} as Member for; "
                "not inventing a district"
            )
        return None
    if chamber_raw == "Council":
        if not raw.get("region"):
            return "Council missing region"
        return None
    return f"unknown chamber {chamber_raw!r}"


def transform(raw: dict, used_ids: set[str], last_updated: str) -> dict:
    chamber_raw = raw.get("chamber")
    if chamber_raw == "Assembly":
        chamber = "lower"
        electorate = raw.get("electorate")
        region = None
    elif chamber_raw == "Council":
        chamber = "upper"
        electorate = None
        region = raw.get("region")
    else:
        raise ValueError(f"Unknown chamber: {chamber_raw!r} for {raw.get('name')!r}")

    party = raw.get("party") or ""
    return {
        "id": unique_id(raw.get("name") or "", used_ids),
        "name": raw.get("name"),
        "chamber": chamber,
        "parliament": "vic",
        "state": "VIC",
        "electorate": electorate,
        "region": region,
        "party": party,
        "party_short": party_short(party),
        "independent": party == "Independent",
        "official_url": raw.get("url"),
        "x_handle": None,
        "photo_url": None,
        "photo_credit": None,
        "photo_licence": None,
        "source": "Parliament of Victoria",
        "last_updated": last_updated,
    }


def load_vacancies() -> list[dict]:
    if not VACANCIES_PATH.exists():
        print(
            f"WARNING: missing {VACANCIES_PATH.relative_to(ROOT)}; using empty vacancies",
            file=sys.stderr,
        )
        return []
    data = json.loads(VACANCIES_PATH.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError("data/vacancies.json must be a JSON array")
    return data


def main() -> int:
    if not SRC.exists():
        print(f"ERROR: missing {SRC.relative_to(ROOT)}", file=sys.stderr)
        return 1

    official = json.loads(SRC.read_text(encoding="utf-8"))
    vacancies = load_vacancies()
    try:
        last_updated = iso_date(official.get("fetched_at"))
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    used_ids: set[str] = set()
    members: list[dict] = []
    skipped = 0
    for raw in official.get("members") or []:
        reason = skip_reason(raw)
        if reason:
            skipped += 1
            print(
                f"SKIP (not inventing): {raw.get('name')!r} — {reason}",
                file=sys.stderr,
            )
            continue
        members.append(transform(raw, used_ids, last_updated))
    members.sort(key=lambda m: ((m.get("name") or "").lower(), m.get("chamber") or ""))

    problem = guards.member_build_error("vic", members, vacancies)
    if problem:
        print(problem)
        if problem.startswith("VACANCY FILLED:"):
            print(
                "A human must edit the vacancy file in the same change as the new member. "
                "members.json was not written."
            )
        return 1

    lower = sum(1 for m in members if m["chamber"] == "lower")
    upper = sum(1 for m in members if m["chamber"] == "upper")

    notes: list[str] = []
    if upper != 40:
        region_counts = Counter(
            m.get("region") for m in members if m.get("chamber") == "upper" and m.get("region")
        )
        uneven = ", ".join(
            f"{r}={n}" for r, n in sorted(region_counts.items()) if n != 5
        )
        notes.append(
            "Legislative Council sitting count "
            f"{upper} differs from nominal 40 (8 regions × 5). "
            "Published as listed on Parliament of Victoria current members; "
            "no invented exclusions."
            + (f" Region counts not 5: {uneven}." if uneven else "")
        )

    payload = {
        "source": "Parliament of Victoria",
        "source_url": "https://www.parliament.vic.gov.au/members/",
        "parliament": "vic",
        "last_updated": last_updated,
        "vacancies": vacancies,
        "members": members,
    }
    if notes:
        payload["notes"] = notes

    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print("=== build_members ===")
    print(f"Wrote {OUT.relative_to(ROOT)}")
    print(f"Read vacancies from {VACANCIES_PATH.relative_to(ROOT)}")
    print(f"members: {len(members)} (lower={lower}, upper={upper})")
    if skipped:
        print(f"skipped official rows: {skipped}")
    print(f"vacancies: {len(vacancies)}")
    for v in vacancies:
        seat = v.get("electorate") or v.get("region") or "?"
        print(f"  {v.get('chamber')} / {seat}: {v.get('reason')}")
    for note in notes:
        print(f"NOTE: {note}")
    print(f"last_updated: {last_updated}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
