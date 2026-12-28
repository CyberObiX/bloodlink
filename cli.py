"""Command-line interface for BloodLink.

Usage:
    python cli.py --example
    python cli.py --blood-type A+ --units 2 --location Keffi --urgency urgent
    python cli.py --blood-type O- --units 1 --location Abuja --urgency critical --json
    python cli.py --list-donors

All donor data is fictional DEMO data (see data/donors.json). The tool
never invents a donor: if no compatible donor exists it says so.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date

from matcher import (
    BLOOD_TYPES,
    URGENCIES,
    load_donors,
    match_need,
)

EXAMPLE_NEED = {
    "blood_type": "A+",
    "units": 2,
    "location": "Keffi",
    "urgency": "urgent",
}


def _print_result(result) -> None:
    print(
        f"\nNeed: {result.units} unit(s) of {result.blood_type} "
        f"in {result.location} ({result.urgency})"
    )
    print("=" * 60)
    if not result.matches:
        print("NO MATCH — no compatible, eligible donor found.")
    else:
        for i, match in enumerate(result.matches, start=1):
            donor = match.donor
            print(f"{i}. {donor.name} — {donor.blood_type}")
            print(f"   Town: {donor.town} "
                  f"({match.distance_km} km away, approx.)")
            print(f"   Phone (DEMO): {donor.phone}")
            print(f"   Last donation: {donor.last_donation}")
    if result.warnings:
        print("\nWarnings:")
        for warning in result.warnings:
            print(f"  ! {warning}")
    if result.fully_covered:
        print(f"\nCovered: {result.units_found}/{result.units} unit(s).")
    else:
        print(f"\nShortfall: {result.shortfall} unit(s) not covered.")
    print("\nNote: all donors listed are fictional DEMO records. "
          "Verify every donor's blood type and consent before use.")


def _print_donors() -> None:
    print("\nRegistered donors (DEMO data — fictional, not real people):")
    print("=" * 60)
    for donor in load_donors():
        status = "available" if donor.available else "unavailable"
        print(f"- {donor.name} | {donor.blood_type} | {donor.town} | "
              f"{donor.phone} | last donation {donor.last_donation} | "
              f"{status}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Match a hospital blood need against registered donors."
    )
    parser.add_argument("--blood-type", choices=BLOOD_TYPES,
                        help="Patient blood type needed, e.g. A+")
    parser.add_argument("--units", type=int, default=1,
                        help="Units of blood required (default: 1)")
    parser.add_argument("--location",
                        help="Town where the blood is needed, e.g. Keffi")
    parser.add_argument("--urgency", choices=URGENCIES, default="routine",
                        help="routine, urgent or critical (default: routine)")
    parser.add_argument("--list-donors", action="store_true",
                        help="List all registered (DEMO) donors and exit")
    parser.add_argument("--example", action="store_true",
                        help="Run the built-in example need")
    parser.add_argument("--json", action="store_true",
                        help="Print the result as JSON")
    args = parser.parse_args(argv)

    if args.list_donors:
        _print_donors()
        return 0

    if args.example:
        need = EXAMPLE_NEED
    else:
        if not args.blood_type or not args.location:
            parser.error("--blood-type and --location are required "
                         "(or use --example / --list-donors)")
        need = {
            "blood_type": args.blood_type,
            "units": args.units,
            "location": args.location,
            "urgency": args.urgency,
        }

    result = match_need(**need, today=date.today())

    if args.json:
        print(json.dumps(
            {
                "blood_type": result.blood_type,
                "units": result.units,
                "location": result.location,
                "urgency": result.urgency,
                "matches": [
                    {
                        "name": m.donor.name,
                        "blood_type": m.donor.blood_type,
                        "town": m.donor.town,
                        "phone": m.donor.phone,
                        "distance_km_approx": m.distance_km,
                        "last_donation": m.donor.last_donation,
                    }
                    for m in result.matches
                ],
                "units_found": result.units_found,
                "shortfall": result.shortfall,
                "warnings": result.warnings,
                "demo_data": True,
            },
            indent=2,
        ))
    else:
        _print_result(result)
    return 0 if result.fully_covered else 1


if __name__ == "__main__":
    raise SystemExit(main())
