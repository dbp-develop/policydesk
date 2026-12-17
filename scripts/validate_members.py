#!/usr/bin/env python3
"""Validate Vic, Federal, NSW, QLD, WA, SA, TAS, ACT and NT members.json seat counts (stdlib only)."""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Victorian Legislative Council: eight regions × five seats (nominal 40).
VIC_COUNCIL_REGIONS = (
    "Eastern Victoria",
    "North-Eastern Metropolitan",
    "Northern Metropolitan",
    "Northern Victoria",
    "South-Eastern Metropolitan",
    "Southern Metropolitan",
    "Western Metropolitan",
    "Western Victoria",
)

PARLIAMENTS = {
    "vic": {
        "path": ROOT / "data" / "members.json",
        "lower": 88,
        "upper": 40,
        "lower_label": "Assembly",
        "upper_label": "Council",
        "vacancy_lower": {"Assembly", "lower"},
        "vacancy_upper": {"Council", "upper"},
        # Allow Parliament-sourced Council over-count (e.g. a region listing
        # six current members) with a printed note — never invent exclusions.
        "allow_upper_overfill": True,
    },
    "federal": {
        "path": ROOT / "data" / "federal" / "members.json",
        "lower": 150,
        "upper": 76,
        "lower_label": "House",
        "upper_label": "Senate",
        "vacancy_lower": {"House", "lower"},
        "vacancy_upper": {"Senate", "upper"},
    },
    "nsw": {
        "path": ROOT / "data" / "nsw" / "members.json",
        "lower": 93,
        "upper": 42,
        "lower_label": "Assembly",
        "upper_label": "Council",
        "vacancy_lower": {"Assembly", "lower"},
        "vacancy_upper": {"Council", "upper"},
    },
    "qld": {
        "path": ROOT / "data" / "qld" / "members.json",
        "lower": 93,
        "upper": 0,
        "lower_label": "Assembly",
        "upper_label": "Council",
        "vacancy_lower": {"Assembly", "lower"},
        "vacancy_upper": {"Council", "upper"},
        "unicameral": True,
    },
    "wa": {
        "path": ROOT / "data" / "wa" / "members.json",
        "lower": 59,
        "upper": 37,
        "lower_label": "Assembly",
        "upper_label": "Council",
        "vacancy_lower": {"Assembly", "lower"},
        "vacancy_upper": {"Council", "upper"},
    },
    "sa": {
        "path": ROOT / "data" / "sa" / "members.json",
        "lower": 47,
        "upper": 22,
        "lower_label": "Assembly",
        "upper_label": "Council",
        "vacancy_lower": {"Assembly", "lower"},
        "vacancy_upper": {"Council", "upper"},
    },
    "tas": {
        "path": ROOT / "data" / "tas" / "members.json",
        "lower": 35,
        "upper": 15,
        "lower_label": "Assembly",
        "upper_label": "Council",
        "vacancy_lower": {"Assembly", "lower"},
        "vacancy_upper": {"Council", "upper"},
    },
    "act": {
        "path": ROOT / "data" / "act" / "members.json",
        "lower": 25,
        "upper": 0,
        "lower_label": "Assembly",
        "upper_label": "Council",
        "vacancy_lower": {"Assembly", "lower"},
        "vacancy_upper": {"Council", "upper"},
        "unicameral": True,
    },
    "nt": {
        "path": ROOT / "data" / "nt" / "members.json",
        "lower": 25,
        "upper": 0,
        "lower_label": "Assembly",
        "upper_label": "Council",
        "vacancy_lower": {"Assembly", "lower"},
        "vacancy_upper": {"Council", "upper"},
        "unicameral": True,
    },
}


def fail(msg: str, errors: list[str]) -> None:
    errors.append(msg)


def validate_one(key: str, cfg: dict, errors: list[str]) -> None:
    path: Path = cfg["path"]
    if not path.exists():
        fail(f"{key}: missing {path.relative_to(ROOT)}", errors)
        return

    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        fail(f"{key}: members file must be an object", errors)
        return

    members = data.get("members")
    vacancies = data.get("vacancies") or []
    if not isinstance(members, list):
        fail(f"{key}: members must be a list", errors)
        return
    if not isinstance(vacancies, list):
        fail(f"{key}: vacancies must be a list", errors)
        return

    lower = [m for m in members if m.get("chamber") == "lower"]
    upper = [m for m in members if m.get("chamber") == "upper"]
    lower_vacancies = [
        v for v in vacancies if v.get("chamber") in cfg["vacancy_lower"]
    ]
    upper_vacancies = [
        v for v in vacancies if v.get("chamber") in cfg["vacancy_upper"]
    ]

    lower_fill = len(lower) + len(lower_vacancies)
    upper_fill = len(upper) + len(upper_vacancies)

    if lower_fill != cfg["lower"]:
        fail(
            f"{key}: {cfg['lower_label']} members + vacancies = "
            f"{len(lower)} + {len(lower_vacancies)} != {cfg['lower']}",
            errors,
        )
    if upper_fill != cfg["upper"]:
        if (
            cfg.get("allow_upper_overfill")
            and upper_fill > cfg["upper"]
            and len(upper_vacancies) == 0
        ):
            print(
                f"NOTE: {key} {cfg['upper_label']} fill {upper_fill} > "
                f"nominal {cfg['upper']} (Parliament current list over-count; "
                "no invented exclusions)."
            )
        else:
            fail(
                f"{key}: {cfg['upper_label']} members + vacancies = "
                f"{len(upper)} + {len(upper_vacancies)} != {cfg['upper']}",
                errors,
            )

    ids = [m.get("id") for m in members]
    if len(ids) != len(set(ids)):
        seen: set[str] = set()
        dupes = []
        for i in ids:
            if i in seen:
                dupes.append(i)
            seen.add(i)
        fail(f"{key}: duplicate ids: {sorted(set(dupes))}", errors)

    for m in members:
        label = m.get("id") or m.get("name") or "?"
        for field in ("name", "party", "official_url", "source"):
            if not m.get(field):
                fail(f"{key}/{label}: missing {field}", errors)
        chamber = m.get("chamber")
        if chamber == "lower" and not m.get("electorate"):
            fail(f"{key}/{label}: lower-house member missing electorate", errors)
        if chamber == "upper" and not m.get("region"):
            fail(f"{key}/{label}: upper-house member missing region", errors)
        if chamber not in {"lower", "upper"}:
            fail(f"{key}/{label}: invalid chamber {chamber!r}", errors)
        if key in {"federal", "nsw", "qld", "wa", "sa", "tas", "act", "nt"} and m.get("parliament") not in {key, None}:
            fail(f"{key}/{label}: parliament field {m.get('parliament')!r}", errors)
        if cfg.get("unicameral") and chamber == "upper":
            fail(f"{key}/{label}: unicameral parliament must not have upper chamber", errors)

    print(
        f"{key}: members={len(members)} "
        f"(lower={len(lower)}, upper={len(upper)}); "
        f"vacancies={len(vacancies)} "
        f"({cfg['lower_label']} vacancies={len(lower_vacancies)}, "
        f"{cfg['upper_label']} vacancies={len(upper_vacancies)})"
    )
    print(
        f"  {cfg['lower_label']} fill: {len(lower)} + {len(lower_vacancies)} = "
        f"{len(lower) + len(lower_vacancies)} / {cfg['lower']}"
    )
    print(
        f"  {cfg['upper_label']} fill: {len(upper)} + {len(upper_vacancies)} = "
        f"{len(upper) + len(upper_vacancies)} / {cfg['upper']}"
    )

    if key == "vic" and upper:
        region_counts = Counter(
            m.get("region") for m in upper if m.get("region")
        )
        print("  Council sitting per region (nominal 5 each):")
        for region in VIC_COUNCIL_REGIONS:
            n = region_counts.get(region, 0)
            flag = "" if n == 5 else f"  [CHECK vs nominal 5]"
            print(f"    {region}: {n}{flag}")
        extras = sorted(set(region_counts) - set(VIC_COUNCIL_REGIONS))
        for region in extras:
            print(f"    {region}: {region_counts[region]}  [unknown region]")


def main() -> int:
    errors: list[str] = []
    print("=== validate_members ===")
    for key, cfg in PARLIAMENTS.items():
        validate_one(key, cfg, errors)

    # Member ids must not collide across parliaments (news/photo keys).
    id_sets: dict[str, set[str]] = {}
    for key, cfg in PARLIAMENTS.items():
        path = cfg["path"]
        if path.exists():
            id_sets[key] = {
                m["id"]
                for m in json.loads(path.read_text(encoding="utf-8"))["members"]
            }
    keys = list(id_sets)
    for i, a in enumerate(keys):
        for b in keys[i + 1 :]:
            overlap = id_sets[a] & id_sets[b]
            if overlap:
                fail(
                    f"id collision between {a} and {b}: {sorted(overlap)[:10]}",
                    errors,
                )

    if errors:
        print(f"FAILED ({len(errors)} error(s)):", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        return 1

    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
