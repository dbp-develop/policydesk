#!/usr/bin/env python3
"""Build sourced historic election files (stdlib only).

Does not rebuild the Victoria 2022 pilot. Writes only elections whose official
source was reachable and whose commission licence allows reuse. See
docs/data-sources.md, section “Election history (past results)”.

Usage:
  python3 scripts/build_historic.py
  python3 scripts/build_historic.py --from-dir DIR
"""

from __future__ import annotations

import argparse
import html as html_lib
import json
import re
import sys
import time
import urllib.error
import urllib.request
import zlib
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HIST = ROOT / "data" / "historic"
UA = (
    "Mozilla/5.0 (compatible; PolicyDeskAU/1.0; +https://policydesk.au) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)
MAP_NOTE = (
    "Where a map is shown it uses hatch patterns and text labels only — "
    "no party colour fills."
)

VEC_LA_INDEX = "https://www.vec.vic.gov.au/results/2026-results/district-election-page"
VEC_LC_INDEX = "https://www.vec.vic.gov.au/results/2026-results/region-election-page"
VEC_ELECTION_DAY = "https://www.vec.vic.gov.au/voting/2026-state-election"
SA_DATES = "https://apim-ecsa-production.azure-api.net/results-display/ElectionDates"
SA_HA_STATIC = "https://apim-ecsa-production.azure-api.net/results-display/HAStatic/2026-03-21"
SA_HA_CHANGE = "https://apim-ecsa-production.azure-api.net/results-display/HAChange/2026-03-21/0"
SA_LC_PDF = "https://www.ecsa.sa.gov.au/images/2026SE/2026SE%20StatementResultReport.pdf"
SA_RESULTS = "https://result.ecsa.sa.gov.au/"
TAS_ELECTED = (
    "https://www.tec.tas.gov.au/house-of-assembly/elections-2025/candidates-elected.html"
)
TAS_HA = "https://www.tec.tas.gov.au/house-of-assembly/index.html"


def fail(msg: str) -> None:
    print(f"FAIL: {msg}", file=sys.stderr)
    raise SystemExit(1)


def now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    try:
        with urllib.request.urlopen(req, timeout=90) as resp:
            return resp.read()
    except (urllib.error.URLError, TimeoutError) as exc:
        fail(f"fetch failed for {url}: {exc}")
    raise AssertionError("unreachable")


def read_source(from_dir: Path | None, name: str, url: str) -> bytes:
    if from_dir is not None:
        path = from_dir / name
        if not path.is_file():
            fail(f"missing saved source {path}")
        return path.read_bytes()
    time.sleep(0.15)
    return fetch(url)


def textify(raw: str) -> str:
    return html_lib.unescape(re.sub(r"\s+", " ", raw)).strip()


def parse_int(raw: str | None) -> int | None:
    if raw is None:
        return None
    digits = re.sub(r"[^\d]", "", raw)
    if not digits:
        return None
    return int(digits)


def boundary_meta(rel: str, note: str) -> dict:
    path = ROOT / rel
    doc = json.loads(path.read_text(encoding="utf-8"))
    return {
        "file": rel,
        "boundary_version": doc.get("boundary_version"),
        "source": doc.get("source"),
        "dataset": doc.get("dataset"),
        "dataset_url": doc.get("dataset_url"),
        "licence": doc.get("licence"),
        "licence_url": doc.get("licence_url"),
        "credit": doc.get("credit"),
        "note": note,
    }


def seat_counts(seats: list[dict]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for seat in seats:
        for winner in seat["winners"]:
            party = winner.get("party") or "Party not published"
            counts[party] = counts.get(party, 0) + 1
    return dict(sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])))


def write_json(path: Path, doc: dict) -> None:
    path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {path.relative_to(ROOT)}")


def winner(
    name: str,
    party: str | None,
    source: str,
    source_url: str,
    order: int | None = None,
    first_preference_votes: int | None = None,
    votes_after_distribution: int | None = None,
) -> dict:
    return {
        "elected_name_as_published": name,
        "party": party,
        "party_abbr": None,
        "order_elected": order,
        "first_preference_votes": first_preference_votes,
        "votes_after_distribution": votes_after_distribution,
        "margin": None,
        "source": source,
        "source_url": source_url,
    }


def vec_district_links(index_html: str) -> list[tuple[str, str]]:
    links = re.findall(
        r'href="(/results/2026-results/district-election-page/results-by-district/[^"]+)"',
        index_html,
    )
    out: list[tuple[str, str]] = []
    seen: set[str] = set()
    for href in links:
        if href in seen:
            continue
        seen.add(href)
        slug = href.rstrip("/").rsplit("/", 1)[-1]
        out.append((slug, "https://www.vec.vic.gov.au" + href))
    if len(out) != 88:
        fail(f"VEC 2026 district index listed {len(out)} districts, expected 88")
    return out


def vec_region_links(index_html: str) -> list[tuple[str, str]]:
    links = re.findall(
        r'href="(/results/2026-results/region-election-page/region-summary-page/[^"]+)"',
        index_html,
    )
    out: list[tuple[str, str]] = []
    seen: set[str] = set()
    for href in links:
        if href in seen:
            continue
        seen.add(href)
        slug = href.rstrip("/").rsplit("/", 1)[-1]
        out.append((slug, "https://www.vec.vic.gov.au" + href))
    if len(out) != 8:
        fail(f"VEC 2026 region index listed {len(out)} regions, expected 8")
    return out


def parse_pref_table(page: str, heading: str) -> dict[str, int]:
    i = page.find(heading)
    if i < 0:
        return {}
    chunk = page[i : i + 20000]
    end = chunk.find("</table>")
    if end < 0:
        return {}
    rows = re.findall(r"<tr>(.*?)</tr>", chunk[:end], re.S)
    votes: dict[str, int] = {}
    for row in rows:
        cells = [textify(re.sub(r"<[^>]+>", " ", c)) for c in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
        if len(cells) < 3:
            continue
        n = parse_int(cells[2])
        if cells[0] and n is not None:
            votes[cells[0]] = n
    return votes


def parse_vec_district(page: str, url: str) -> dict:
    title = re.search(r"<title>(.*?)</title>", page, re.S | re.I)
    title_text = textify(title.group(1)) if title else ""
    m = re.match(r"(.+?) election results 2026", title_text) or re.match(
        r"(.+?) District results", title_text
    )
    if not m:
        fail(f"VEC district title not recognised: {title_text!r} ({url})")
    district = m.group(1).strip()
    block = re.search(
        r"Elected member</h2>\s*<p>\s*<b>(.*?)</b>\s*<br\s*/>\s*<em>(.*?)</em>",
        page,
        re.S,
    )
    if not block:
        fail(f"VEC district page has no elected member: {url}")
    name = textify(block.group(1))
    party = textify(block.group(2))
    prefs = parse_pref_table(page, "1st pref. votes")
    dist = parse_pref_table(page, "Votes after distribution")
    return {
        "district": district,
        "winners": [
            winner(
                name,
                party or None,
                "Victorian Electoral Commission",
                url,
                first_preference_votes=prefs.get(name),
                votes_after_distribution=dist.get(name),
            )
        ],
    }


def parse_vec_region(page: str, url: str) -> dict:
    title = re.search(r"<h1[^>]*>(.*?)</h1>", page, re.S | re.I)
    heading = textify(re.sub(r"<[^>]+>", " ", title.group(1))) if title else ""
    region = heading.replace(" election results", "").replace(" Region", "").strip()
    if region.endswith(" results"):
        region = region[: -len(" results")].strip()
    found = re.findall(
        r"<b>\s*(\d+)(?:st|nd|rd|th) elected:\s*(.*?)</b>\s*<br\s*/>\s*<em>(.*?)</em>",
        page,
        re.S,
    )
    if len(found) != 5:
        fail(f"VEC region page {url} listed {len(found)} elected members, expected 5")
    prefs = parse_pref_table(page, "1st pref. votes")
    dist = parse_pref_table(page, "Votes after distribution")
    if "First preference results" in page and not prefs:
        fail(f"VEC region page printed first preferences that could not be read: {url}")
    winners = []
    for order, name, party in found:
        published = textify(name)
        if prefs and published not in prefs:
            fail(f"VEC region page {url} has no first-preference total for {published}")
        winners.append(
            winner(
                published,
                textify(party) or None,
                "Victorian Electoral Commission",
                url,
                order=int(order),
                first_preference_votes=prefs.get(published),
                votes_after_distribution=dist.get(published),
            )
        )
    if not region:
        fail(f"VEC region name missing on {url}")
    return {"district": region, "winners": winners}


def build_vic(from_dir: Path | None, fetched_at: str) -> list[dict]:
    la_index = read_source(from_dir, "vec-2026-la-index.html", VEC_LA_INDEX).decode("utf-8", "replace")
    if "Declared / Final" not in la_index and "Declared / Final" not in html_lib.unescape(la_index):
        # The live page encodes the slash as &gt; between Declared / Final and the count.
        if "88 / 88" not in la_index and "88 / 88" not in html_lib.unescape(la_index):
            fail("VEC 2026 district index does not show 88/88 declared")
    seats = []
    for slug, url in vec_district_links(la_index):
        page = read_source(from_dir, f"vec-2026-la/{slug}.html", url).decode("utf-8", "replace")
        seats.append(parse_vec_district(page, url))
    seats.sort(key=lambda s: s["district"])
    la = {
        "parliament": "vic",
        "chamber": "Legislative Assembly",
        "chamber_id": "la",
        "title": "Victoria Legislative Assembly — 2026 state election",
        "election_date": "2026-11-28",
        "election_date_note": (
            "VEC election page: “Election day: Saturday 28 November”. "
            "The year is taken from the 2026 results pages."
        ),
        "fetched_at": fetched_at,
        "source": "Victorian Electoral Commission",
        "source_url": VEC_LA_INDEX,
        "results_index_url": VEC_LA_INDEX,
        "licence": "CC BY 4.0",
        "licence_url": "https://creativecommons.org/licenses/by/4.0/",
        "licence_page_url": "https://www.vec.vic.gov.au/legal",
        "credit": "© Victorian Electoral Commission",
        "boundaries": None,
        "boundaries_note": (
            "List only. The stored Assembly boundary file is the 2022 map. "
            "No VEC page fetched for this build said those polygons applied in 2026."
        ),
        "map_style_note": MAP_NOTE,
        "seat_counts": seat_counts(seats),
        "seats": seats,
    }
    write_json(HIST / "vic_la_2026.json", la)

    lc_index = read_source(from_dir, "vec-2026-lc-index.html", VEC_LC_INDEX).decode("utf-8", "replace")
    regions = []
    for slug, url in vec_region_links(lc_index):
        page = read_source(from_dir, f"vec-2026-lc/{slug}.html", url).decode("utf-8", "replace")
        regions.append(parse_vec_region(page, url))
    regions.sort(key=lambda s: s["district"])
    lc = {
        "parliament": "vic",
        "chamber": "Legislative Council",
        "chamber_id": "lc",
        "title": "Victoria Legislative Council — 2026 state election",
        "election_date": "2026-11-28",
        "election_date_note": la["election_date_note"],
        "fetched_at": fetched_at,
        "source": "Victorian Electoral Commission",
        "source_url": VEC_LC_INDEX,
        "results_index_url": VEC_LC_INDEX,
        "licence": "CC BY 4.0",
        "licence_url": "https://creativecommons.org/licenses/by/4.0/",
        "licence_page_url": "https://www.vec.vic.gov.au/legal",
        "credit": "© Victorian Electoral Commission",
        "boundaries": None,
        "boundaries_note": (
            "List only. The stored Council boundary file is the 2022 map. "
            "No VEC page fetched for this build said those polygons applied in 2026."
        ),
        "map_style_note": MAP_NOTE,
        "seat_counts": seat_counts(regions),
        "seats": regions,
    }
    write_json(HIST / "vic_lc_2026.json", lc)
    return [
        catalog_entry("vic-la-2026", la, "vic_la_2026.json"),
        catalog_entry("vic-lc-2026", lc, "vic_lc_2026.json"),
    ]


def norm_person(name: str) -> str:
    name = textify(name).casefold().replace("’", "'")
    if "," in name:
        surname, given = [p.strip() for p in name.split(",", 1)]
        return f"{given} {surname}"
    return name


def build_sa(from_dir: Path | None, fetched_at: str) -> list[dict]:
    dates = json.loads(read_source(from_dir, "sa-election-dates.json", SA_DATES))
    general = [
        e
        for e in dates.get("elections", [])
        if e.get("electionType") == "State General Election" and e.get("electionDate") == "2026-03-21"
    ]
    if not general or general[0].get("electionStatus") != "final":
        fail("SA ElectionDates does not list the 2026-03-21 general election as final")

    static = json.loads(read_source(from_dir, "sa-ha-static-2026.json", SA_HA_STATIC))
    change = json.loads(read_source(from_dir, "sa-ha-change-2026.json", SA_HA_CHANGE))
    static_by = {d["districtName"]: d for d in static.get("districts", [])}
    seats = []
    for dist in change.get("districts", []):
        district = dist.get("districtId")
        rounds = dist.get("finalDistribution") or []
        if not district or not rounds:
            fail(f"SA district {district!r} has no final distribution")
        elected = [c for c in rounds[-1].get("candidateResults") or [] if c.get("isElected")]
        if len(elected) != 1:
            fail(f"SA district {district} elected count {len(elected)}")
        elected_name = textify(elected[0].get("candidateName") or "")
        info = static_by.get(district)
        if not info:
            fail(f"SA static file missing district {district}")
        match = None
        for cand in info.get("candidates") or []:
            if norm_person(cand.get("candidateName") or "") == norm_person(elected_name):
                match = cand
                break
        if not match:
            fail(f"SA elected name {elected_name!r} not in static candidates for {district}")
        # Candidate ids on the change-file ordinary rows differ from the
        # distribution rows. The FirstPreference round publishes the elected
        # candidate's first-preference total, including absent votes.
        first_round = rounds[0]
        if first_round.get("roundType") != "FirstPreference":
            fail(f"SA district {district} first distribution round is not FirstPreference")
        first_rows = [
            c
            for c in first_round.get("candidateResults") or []
            if norm_person(c.get("candidateName") or "") == norm_person(elected_name)
        ]
        if len(first_rows) != 1 or not isinstance(first_rows[0].get("progressiveTotal"), int):
            fail(f"SA district {district} has no FirstPreference total for {elected_name}")
        first_prefs = first_rows[0]["progressiveTotal"]
        tcp = elected[0].get("progressiveTotal")
        if not isinstance(tcp, int):
            tcp = None
        seats.append(
            {
                "district": district,
                "winners": [
                    winner(
                        match.get("candidateName") or elected_name,
                        match.get("partyName"),
                        "Electoral Commission of South Australia",
                        SA_HA_CHANGE,
                        first_preference_votes=first_prefs,
                        votes_after_distribution=tcp,
                    )
                ],
            }
        )
    seats.sort(key=lambda s: s["district"])
    if len(seats) != 47:
        fail(f"SA House of Assembly seats {len(seats)}, expected 47")

    bound = boundary_meta(
        "data/boundaries/sa_districts.json",
        "Boundary file records EFF_START 20260321, in force from the 2026 state general election. District names matched the 2026 results.",
    )
    ha = {
        "parliament": "sa",
        "chamber": "House of Assembly",
        "chamber_id": "ha",
        "title": "South Australia House of Assembly — 2026 state election",
        "election_date": "2026-03-21",
        "fetched_at": fetched_at,
        "source": "Electoral Commission of South Australia",
        "source_url": SA_RESULTS,
        "results_index_url": SA_DATES,
        "licence": "CC BY 3.0 AU",
        "licence_url": "https://creativecommons.org/licenses/by/3.0/au/",
        "licence_page_url": "https://www.ecsa.sa.gov.au/copyright",
        "credit": "Government of South Australia 2011",
        "boundaries": bound,
        "map_style_note": MAP_NOTE,
        "seat_counts": seat_counts(seats),
        "seats": seats,
    }
    write_json(HIST / "sa_ha_2026.json", ha)

    pdf = read_source(from_dir, "sa-lc-2026-statement.pdf", SA_LC_PDF)
    elected_rows = parse_sa_lc_pdf(pdf)
    lc_seats = [
        {
            "district": "South Australia",
            "winners": [
                winner(
                    row["name"],
                    row["party"],
                    "Electoral Commission of South Australia",
                    SA_LC_PDF,
                    order=row["order"],
                )
                for row in elected_rows
            ],
        }
    ]
    lc = {
        "parliament": "sa",
        "chamber": "Legislative Council",
        "chamber_id": "lc",
        "title": "South Australia Legislative Council — 2026 state election",
        "election_date": "2026-03-21",
        "election_date_note": (
            "ElectionDates lists the State General Election on 2026-03-21. "
            "The Council statement of results is dated Mon, 4 May 2026."
        ),
        "fetched_at": fetched_at,
        "source": "Electoral Commission of South Australia",
        "source_url": SA_LC_PDF,
        "results_index_url": "https://www.ecsa.sa.gov.au/elections/past-state-election-results",
        "licence": "CC BY 3.0 AU",
        "licence_url": "https://creativecommons.org/licenses/by/3.0/au/",
        "licence_page_url": "https://www.ecsa.sa.gov.au/copyright",
        "credit": "Government of South Australia 2011",
        "boundaries": None,
        "boundaries_note": "List only. The Legislative Council is elected statewide.",
        "map_style_note": MAP_NOTE,
        "seat_counts": seat_counts(lc_seats),
        "seats": lc_seats,
    }
    write_json(HIST / "sa_lc_2026.json", lc)
    return [
        catalog_entry("sa-ha-2026", ha, "sa_ha_2026.json"),
        catalog_entry("sa-lc-2026", lc, "sa_lc_2026.json"),
    ]


def pdf_strings(pdf: bytes) -> list[str]:
    strings: list[str] = []
    for match in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", pdf, re.S):
        data = match.group(1)
        try:
            data = zlib.decompress(data)
        except zlib.error:
            continue
        for raw in re.findall(rb"\((?:\\.|[^\\)])*\)\s*Tj", data):
            text = raw.rsplit(b")", 1)[0][1:]
            text = text.replace(rb"\(", b"(").replace(rb"\)", b")").replace(rb"\\", b"\\")
            strings.append(text.decode("latin1").replace("\r", "").strip())
    return strings


def parse_sa_lc_pdf(pdf: bytes) -> list[dict]:
    strings = pdf_strings(pdf)
    try:
        start = strings.index("Candidates Elected")
    except ValueError:
        fail("SA Council PDF has no Candidates Elected heading")
    rows: list[dict] = []
    i = start + 1
    if i < len(strings) and strings[i] == "Group Name":
        i += 1
    seen: set[int] = set()
    while i + 2 < len(strings):
        if strings[i] == "Order Excluded":
            break
        if not strings[i].isdigit():
            i += 1
            continue
        order = int(strings[i])
        name = strings[i + 1]
        party = strings[i + 2]
        if order in seen:
            break
        if not name or name == "Exclusion":
            fail(f"SA Council PDF elected row {order} is incomplete")
        seen.add(order)
        rows.append({"order": order, "name": name, "party": party})
        i += 3
    if [r["order"] for r in rows] != list(range(1, 12)):
        fail(f"SA Council PDF elected orders {[r['order'] for r in rows]}")
    return rows


def build_tas(from_dir: Path | None, fetched_at: str) -> list[dict]:
    page = read_source(from_dir, "tas-2025-elected.html", TAS_ELECTED).decode("utf-8", "replace")
    if "Final" not in page:
        fail("TAS 2025 elected page is not marked Final")
    seats = []
    for block in re.split(r"<!-- begin division-->", page):
        # Drop HTML comments so placeholder “To be determined” rows are ignored.
        block = re.sub(r"<!--.*?-->", "", block, flags=re.S)
        heading = re.search(r"<h3[^>]*>(.*?)</h3>", block, re.S)
        if not heading:
            continue
        division = textify(re.sub(r"<[^>]+>", " ", heading.group(1)))
        cands = re.findall(
            r"<strong>(.*?)</strong></div><div class=\"medium-7 small-12 columns\">(.*?)</div>",
            block,
            re.S,
        )
        if not cands:
            continue
        winners = []
        for order, (name, party) in enumerate(cands, start=1):
            winners.append(
                winner(
                    textify(name),
                    textify(party) or None,
                    "Tasmanian Electoral Commission",
                    TAS_ELECTED,
                    order=order,
                )
            )
        seats.append({"district": division, "winners": winners})
    if len(seats) != 5 or any(len(s["winners"]) != 7 for s in seats):
        fail(
            "TAS 2025 elected page did not yield 5 divisions of 7: "
            + ", ".join(f"{s['district']} {len(s['winners'])}" for s in seats)
        )
    seats.sort(key=lambda s: s["district"])
    bound = boundary_meta(
        "data/boundaries/tas_districts.json",
        "TEC House of Assembly page: the five divisions have the same boundaries as the Commonwealth divisions, with electoral names and boundaries updated 28 September 2018. The stored Assembly file is aligned from 2018. Division names matched.",
    )
    doc = {
        "parliament": "tas",
        "chamber": "House of Assembly",
        "chamber_id": "ha",
        "title": "Tasmania House of Assembly — 2025 state election",
        "election_date": "2025-07-19",
        "fetched_at": fetched_at,
        "source": "Tasmanian Electoral Commission",
        "source_url": TAS_ELECTED,
        "results_index_url": TAS_HA,
        "licence": "CC BY 4.0",
        "licence_url": "https://creativecommons.org/licenses/by/4.0/",
        "licence_page_url": "https://www.tec.tas.gov.au/info/Copyright.html",
        "credit": "© Tasmanian Electoral Commission",
        "boundaries": bound,
        "map_style_note": MAP_NOTE,
        "seat_counts": seat_counts(seats),
        "seats": seats,
    }
    write_json(HIST / "tas_ha_2025.json", doc)
    return [catalog_entry("tas-ha-2025", doc, "tas_ha_2025.json")]


def catalog_entry(eid: str, doc: dict, filename: str) -> dict:
    winners = sum(len(s["winners"]) for s in doc["seats"])
    return {
        "id": eid,
        "file": f"data/historic/{filename}",
        "parliament": doc["parliament"],
        "chamber": doc["chamber"],
        "chamber_id": doc["chamber_id"],
        "title": doc["title"],
        "election_date": doc["election_date"],
        "has_map": bool(doc.get("boundaries")),
        "areas": len(doc["seats"]),
        "winners": winners,
        "source": doc["source"],
        "source_url": doc["source_url"],
    }


def write_catalog(entries: list[dict], fetched_at: str) -> None:
    pilot = {
        "id": "vic-la-2022",
        "file": "data/historic/vic_la_2022.json",
        "parliament": "vic",
        "chamber": "Legislative Assembly",
        "chamber_id": "la",
        "title": "Victoria Legislative Assembly — 2022 state election",
        "election_date": "2022-11-26",
        "has_map": True,
        "areas": 88,
        "winners": 88,
        "source": "Victorian Electoral Commission",
        "source_url": "https://www.vec.vic.gov.au/results/state-election-results/2022-state-election-results",
        "model": "pilot",
    }
    gaps = [
        {"parliament": "vic", "gap": "Assembly and Council elections before 2022, and 2022 Council, were not parsed in this run."},
        {"parliament": "federal", "gap": "AEC Tally Room redirected to the AEC homepage during the holiday shutdown. No members-elected file was stored."},
        {"parliament": "nsw", "gap": "NSW Electoral Commission detailed results were unavailable from 5pm 24 December 2026 until 9am 4 January 2027."},
        {"parliament": "qld", "gap": "ECQ disclaimer says copyright is reserved. Results pages were readable, but winner files were not stored."},
        {"parliament": "wa", "gap": "WAEC copyright requires prior written permission to reproduce or re-use material. Winner files were not stored."},
        {"parliament": "sa", "gap": "2022 House results had no elected flag in the change file. Earlier elections, including the Jaensch histories, were not stored."},
        {"parliament": "tas", "gap": "House elections before 2025, recounts, and Legislative Council periodic elections were not stored."},
        {"parliament": "act", "gap": "Script fetch met a Cloudflare challenge, no official result file was saved, and Elections ACT requires permission for publication beyond the uses on its copyright page."},
        {"parliament": "nt", "gap": "Unattended fetch of ntec.nt.gov.au returned HTTP 403. No official result file was saved. Winners were not inferred from vote tables."},
    ]
    catalog = {
        "title": "Election history catalogue",
        "fetched_at": fetched_at,
        "default_election": "vic-la-2022",
        "note": "List every stored election. Show a map only when has_map is true. Gaps are blank on purpose.",
        "elections": [pilot] + entries,
        "gaps": gaps,
    }
    write_json(HIST / "catalog.json", catalog)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--from-dir", type=Path)
    args = parser.parse_args()
    HIST.mkdir(parents=True, exist_ok=True)
    fetched_at = now_utc()
    entries = []
    entries.extend(build_vic(args.from_dir, fetched_at))
    entries.extend(build_sa(args.from_dir, fetched_at))
    entries.extend(build_tas(args.from_dir, fetched_at))
    write_catalog(entries, fetched_at)
    print("OK: historic election files rebuilt")


if __name__ == "__main__":
    main()
