#!/usr/bin/env python3
"""Build Victoria 2022 Legislative Assembly historic seat-results data (stdlib only).

Sources (do not invent):
  - Elected members: Victorian Electoral Commission results-by-district page
    (general election 26 Nov 2022) and Narracan District supplementary election
    results (28 Jan 2023). Website material: CC BY 4.0; attribute
    © Victorian Electoral Commission.
  - Boundaries: reuse data/boundaries/vic_districts.json (Vicmap Admin State
    Assembly Polygon 2022 via DataVic, CC BY 4.0) — same boundaries applied at
    the 2022 state election (VEC / DataVic dataset description).

Usage:
  python3 scripts/build_historic_vic_2022.py
  python3 scripts/build_historic_vic_2022.py --from-dir DIR
    # DIR/results-by-district.html and DIR/narracan-supplementary.html
"""

from __future__ import annotations

import argparse
import html as html_lib
import json
import re
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "historic" / "vic_la_2022.json"
BOUNDARIES = ROOT / "data" / "boundaries" / "vic_districts.json"
USER_AGENT = "PolicyDeskAU/1.0 (https://policydesk.au)"

RESULTS_INDEX_URL = (
    "https://www.vec.vic.gov.au/results/state-election-results/"
    "2022-state-election-results/results-by-district"
)
NARRACAN_URL = (
    "https://www.vec.vic.gov.au/results/state-election-results/"
    "state-by-elections-timeline/narracan-district-supplementary-election-results"
)
ELECTION_PAGE_URL = (
    "https://www.vec.vic.gov.au/results/state-election-results/"
    "2022-state-election-results"
)
VEC_LEGAL_URL = "https://www.vec.vic.gov.au/legal"
LICENCE = "CC BY 4.0"
LICENCE_URL = "https://creativecommons.org/licenses/by/4.0/"
CREDIT = "© Victorian Electoral Commission"

# Short text abbreviations for the neutral legend (not trademarked logos).
PARTY_ABBR = {
    "Australian Labor Party - Victorian Branch": "ALP",
    "Liberal": "LIB",
    "The Nationals": "NAT",
    "Australian Greens": "GRN",
}


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=120) as resp:
        return resp.read().decode("utf-8", errors="replace")


def parse_general(html: str) -> list[dict]:
    """Parse VEC results-by-district tiles into seat rows."""
    seats: list[dict] = []
    # Each tile: <a href='...'><h2>Name District</h2><p>...<span>Elected…NAME</span><strong>PARTY</strong>
    tile_re = re.compile(
        r"<a\s+href=['\"]([^'\"]+)['\"][^>]*>\s*"
        r'<h2 class="grid-tile-title">([^<]+)</h2>\s*'
        r'<p class="grid-tile-text">\s*(.*?)</p>\s*</a>',
        re.I | re.S,
    )
    for href, title_raw, body in tile_re.findall(html):
        title = html_lib.unescape(title_raw).strip()
        if not title.endswith("District"):
            continue
        district = title[: -len(" District")].strip()
        em = re.search(r"Elected member:\s*<br\s*/?>\s*([^<]+)", body, re.I)
        party_m = re.search(r"<strong>([^<]+)</strong>", body)
        if not em or not party_m:
            # Narracan tile on the general page may say "Primary count in progress"
            if district == "Narracan":
                continue
            raise SystemExit(
                f"ERROR: could not parse elected member/party for {district!r}"
            )
        name_as_published = html_lib.unescape(em.group(1)).strip()
        party = html_lib.unescape(party_m.group(1)).strip()
        if party not in PARTY_ABBR:
            raise SystemExit(
                f"ERROR: unknown party string for {district!r}: {party!r}"
            )
        if href.startswith("/"):
            source_url = "https://www.vec.vic.gov.au" + href
        else:
            source_url = href

        seats.append(
            {
                "district": district,
                "elected_name_as_published": name_as_published,
                "party": party,
                "party_abbr": PARTY_ABBR[party],
                "election_event": "general",
                "election_date": "2022-11-26",
                "source": "Victorian Electoral Commission",
                "source_url": source_url,
                "note": None,
            }
        )
    return seats


def parse_narracan(html: str) -> dict:
    """Parse Narracan supplementary elected member page."""
    # Pattern seen on page: Elected member ... FARNHAM, Wayne ... Liberal
    m = re.search(
        r"Elected member[\s\S]{0,400}?([A-Z][A-Z'’\-]+,\s*[A-Za-z][A-Za-z\-']+)"
        r"[\s\S]{0,200}?(Liberal|Australian Labor Party[^<\n]*|"
        r"The Nationals|Australian Greens)",
        html,
        re.I,
    )
    if not m:
        raise SystemExit("ERROR: could not parse Narracan supplementary elected member")
    name_as_published = html_lib.unescape(m.group(1)).strip()
    party_raw = html_lib.unescape(m.group(2)).strip()
    # Normalise Labor string if page uses short form
    party = party_raw
    if party.startswith("Australian Labor Party") and party not in PARTY_ABBR:
        party = "Australian Labor Party - Victorian Branch"
    if party not in PARTY_ABBR:
        raise SystemExit(f"ERROR: unknown Narracan party {party_raw!r}")
    return {
        "district": "Narracan",
        "elected_name_as_published": name_as_published,
        "party": party,
        "party_abbr": PARTY_ABBR[party],
        "election_event": "supplementary",
        "election_date": "2023-01-28",
        "source": "Victorian Electoral Commission",
        "source_url": NARRACAN_URL,
        "note": (
            "Narracan was not decided at the 26 November 2022 general election "
            "(candidate death). VEC supplementary election held 28 January 2023."
        ),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--from-dir",
        type=Path,
        help="Read saved HTML from DIR instead of fetching",
    )
    args = ap.parse_args()

    if not BOUNDARIES.is_file():
        raise SystemExit(f"ERROR: missing boundaries file {BOUNDARIES}")

    with BOUNDARIES.open(encoding="utf-8") as f:
        boundaries = json.load(f)
    boundary_names = {feat["name"] for feat in boundaries["features"]}
    if len(boundary_names) != 88:
        raise SystemExit(
            f"ERROR: expected 88 boundary districts, got {len(boundary_names)}"
        )

    if args.from_dir:
        general_html = (args.from_dir / "results-by-district.html").read_text(
            encoding="utf-8"
        )
        narracan_html = (args.from_dir / "narracan-supplementary.html").read_text(
            encoding="utf-8"
        )
    else:
        print(f"fetch {RESULTS_INDEX_URL}", file=sys.stderr)
        general_html = fetch(RESULTS_INDEX_URL)
        print(f"fetch {NARRACAN_URL}", file=sys.stderr)
        narracan_html = fetch(NARRACAN_URL)

    seats = parse_general(general_html)
    seats.append(parse_narracan(narracan_html))
    seats.sort(key=lambda r: r["district"].casefold())

    names = [r["district"] for r in seats]
    if len(names) != len(set(names)):
        raise SystemExit("ERROR: duplicate district in results")
    if set(names) != boundary_names:
        missing = sorted(boundary_names - set(names))
        extra = sorted(set(names) - boundary_names)
        raise SystemExit(
            f"ERROR: results/boundaries name mismatch. "
            f"missing={missing!r} extra={extra!r}"
        )

    # Expected seat tallies after Narracan supplementary (VEC overall general
    # was 56/18/9/4 across 87 decided seats; Narracan added one Liberal).
    counts: dict[str, int] = {}
    for r in seats:
        counts[r["party_abbr"]] = counts.get(r["party_abbr"], 0) + 1
    expected = {"ALP": 56, "LIB": 19, "NAT": 9, "GRN": 4}
    if counts != expected:
        raise SystemExit(
            f"ERROR: party seat counts {counts} != expected {expected} "
            "(check VEC source; do not invent)"
        )

    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    doc = {
        "parliament": "vic",
        "chamber": "Legislative Assembly",
        "title": "Victoria Legislative Assembly — 2022 state election",
        "election_date": "2022-11-26",
        "fetched_at": now,
        "source": "Victorian Electoral Commission",
        "source_url": ELECTION_PAGE_URL,
        "results_index_url": RESULTS_INDEX_URL,
        "licence": LICENCE,
        "licence_url": LICENCE_URL,
        "licence_page_url": VEC_LEGAL_URL,
        "credit": CREDIT,
        "boundaries": {
            "file": "data/boundaries/vic_districts.json",
            "boundary_version": boundaries.get("boundary_version"),
            "source": boundaries.get("source"),
            "dataset": boundaries.get("dataset"),
            "dataset_url": boundaries.get("dataset_url"),
            "licence": boundaries.get("licence"),
            "licence_url": boundaries.get("licence_url"),
            "credit": boundaries.get("credit"),
            "note": (
                "Same 2022 Assembly district boundaries used on the live map. "
                "VEC/DataVic: these boundaries applied at the 2022 Victorian "
                "state election."
            ),
        },
        "party_abbr": [
            {"abbr": "ALP", "party": "Australian Labor Party - Victorian Branch"},
            {"abbr": "LIB", "party": "Liberal"},
            {"abbr": "NAT", "party": "The Nationals"},
            {"abbr": "GRN", "party": "Australian Greens"},
        ],
        "map_style_note": (
            "Map uses hatch patterns and text abbreviations only — no party "
            "colour fills."
        ),
        "seat_counts": expected,
        "seats": seats,
    }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {OUT} ({len(seats)} seats)", file=sys.stderr)


if __name__ == "__main__":
    main()
