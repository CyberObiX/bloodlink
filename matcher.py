"""BloodLink — core donor-matching engine.

Matches a hospital blood need against a registry of registered donors.

Matching rules (in this order):
  1. ABO/Rh compatibility — a donor's blood type must be safe for the
     patient. The full compatibility table is encoded below.
  2. Donor eligibility — the donor must be flagged available and their
     last donation must be at least 56 days ago (the standard whole-blood
     donation interval).
  3. Distance — nearer donors rank first. Distances come from a small
     built-in table of APPROXIMATE demo values between Nigerian towns.
  4. Urgency — a critical need widens the search (no distance cap);
     urgent caps at 400 km; routine caps at 150 km.

The donor registry is fictional DEMO data (see data/donors.json). This
tool never invents a donor: when no compatible donor exists it says so
plainly, and when the need exceeds the available compatible donors it
reports the shortfall instead of padding the list.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

DATA_FILE = Path(__file__).parent / "data" / "donors.json"

# ---------------------------------------------------------------------------
# ABO/Rh compatibility
# ---------------------------------------------------------------------------

# For each patient (recipient) blood type, the donor blood types that are
# safe to give them. Rules encoded here:
#   - O- is the universal donor: it can be given to every blood type.
#   - AB+ is the universal recipient: it can receive from every type.
#   - Rh-negative patients can only receive Rh-negative blood.
#   - ABO rules: O can give to anyone; A can give to A and AB; B can give
#     to B and AB; AB can give only to AB.
BLOOD_TYPES = ("O-", "O+", "A-", "A+", "B-", "B+", "AB-", "AB+")

COMPATIBLE_DONORS: dict[str, tuple[str, ...]] = {
    "O-": ("O-",),
    "O+": ("O-", "O+"),
    "A-": ("O-", "A-"),
    "A+": ("O-", "O+", "A-", "A+"),
    "B-": ("O-", "B-"),
    "B+": ("O-", "O+", "B-", "B+"),
    "AB-": ("O-", "A-", "B-", "AB-"),
    "AB+": ("O-", "O+", "A-", "A+", "B-", "B+", "AB-", "AB+"),
}

# Inverse of the table above: for each donor type, the patient types it
# can be given to. Derived, not hand-written, so the two can never drift.
CAN_DONATE_TO: dict[str, tuple[str, ...]] = {
    donor: tuple(
        patient
        for patient in BLOOD_TYPES
        if donor in COMPATIBLE_DONORS[patient]
    )
    for donor in BLOOD_TYPES
}

URGENCIES = ("routine", "urgent", "critical")

# Distance caps (km) by urgency. Critical needs search everywhere;
# routine needs only look close by so local donors are not bypassed.
URGENCY_DISTANCE_CAP_KM: dict[str, int | None] = {
    "routine": 150,
    "urgent": 400,
    "critical": None,
}

# Minimum gap between whole-blood donations, in days.
MIN_DONATION_INTERVAL_DAYS = 56

# ---------------------------------------------------------------------------
# Approximate distances between towns (km)
# ---------------------------------------------------------------------------

# APPROXIMATE DEMO VALUES. These are rough road-distance estimates
# between Nigerian towns, used only to rank donors by nearness. They are
# not surveyed figures and must not be used for navigation or logistics.
# Same town = 0 km. Any pair not listed here is treated as far away
# (UNKNOWN_DISTANCE_KM) rather than guessed.
UNKNOWN_DISTANCE_KM = 9999

_APPROXIMATE_DISTANCES_KM: dict[frozenset, int] = {
    frozenset({"Keffi", "Abuja"}): 50,
    frozenset({"Keffi", "Lafia"}): 75,
    frozenset({"Keffi", "Jos"}): 230,
    frozenset({"Keffi", "Kaduna"}): 240,
    frozenset({"Keffi", "Lagos"}): 700,
    frozenset({"Keffi", "Ibadan"}): 620,
    frozenset({"Keffi", "Enugu"}): 380,
    frozenset({"Keffi", "Kano"}): 420,
    frozenset({"Abuja", "Lafia"}): 120,
    frozenset({"Abuja", "Jos"}): 280,
    frozenset({"Abuja", "Kaduna"}): 190,
    frozenset({"Abuja", "Lagos"}): 750,
    frozenset({"Abuja", "Ibadan"}): 660,
    frozenset({"Abuja", "Enugu"}): 400,
    frozenset({"Abuja", "Kano"}): 390,
    frozenset({"Lafia", "Jos"}): 200,
    frozenset({"Lafia", "Enugu"}): 330,
    frozenset({"Jos", "Kaduna"}): 200,
    frozenset({"Jos", "Kano"}): 340,
    frozenset({"Kaduna", "Kano"}): 200,
    frozenset({"Kaduna", "Lagos"}): 800,
    frozenset({"Lagos", "Ibadan"}): 130,
    frozenset({"Lagos", "Enugu"}): 430,
    frozenset({"Ibadan", "Enugu"}): 380,
    frozenset({"Enugu", "Port Harcourt"}): 240,
    frozenset({"Lagos", "Port Harcourt"}): 620,
    frozenset({"Enugu", "Kano"}): 700,
}


def distance_km(town_a: str, town_b: str) -> int:
    """Approximate distance in km between two towns (demo values)."""
    if town_a == town_b:
        return 0
    return _APPROXIMATE_DISTANCES_KM.get(
        frozenset({town_a, town_b}), UNKNOWN_DISTANCE_KM
    )


def is_compatible(donor_type: str, patient_type: str) -> bool:
    """True if a donor of ``donor_type`` can safely give to a patient
    of ``patient_type``."""
    return donor_type in COMPATIBLE_DONORS.get(patient_type.upper(), ())


# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------


@dataclass
class Donor:
    """One registered donor. All demo records are fictional (DEMO)."""

    name: str
    blood_type: str
    town: str
    phone: str  # DEMO number, e.g. 0800-000-0000 — not a real number
    last_donation: str  # ISO date, e.g. "2026-09-01"
    available: bool = True

    def days_since_last_donation(self, today: date) -> int | None:
        try:
            last = date.fromisoformat(self.last_donation)
        except ValueError:
            return None
        return (today - last).days

    def is_eligible(self, today: date) -> bool:
        """Available and past the minimum donation interval."""
        if not self.available:
            return False
        days = self.days_since_last_donation(today)
        if days is None:
            return False
        return days >= MIN_DONATION_INTERVAL_DAYS


@dataclass
class Match:
    donor: Donor
    distance_km: int


@dataclass
class MatchResult:
    """The outcome of matching one hospital need."""

    blood_type: str
    units: int
    location: str
    urgency: str
    matches: list[Match] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def units_found(self) -> int:
        return len(self.matches)

    @property
    def shortfall(self) -> int:
        return max(0, self.units - self.units_found)

    @property
    def fully_covered(self) -> bool:
        return self.units_found >= self.units


# ---------------------------------------------------------------------------
# Registry loading
# ---------------------------------------------------------------------------


def load_donors(path: Path | None = None) -> list[Donor]:
    """Load the DEMO donor registry from data/donors.json."""
    donors = json.loads((path or DATA_FILE).read_text(encoding="utf-8"))
    return [Donor(**record) for record in donors]


# ---------------------------------------------------------------------------
# Matching
# ---------------------------------------------------------------------------


def match_need(
    blood_type: str,
    units: int,
    location: str,
    urgency: str = "routine",
    donors: list[Donor] | None = None,
    today: date | None = None,
) -> MatchResult:
    """Rank compatible, eligible donors for a hospital blood need.

    Ranking: compatible blood type first (only compatible donors are
    listed at all), then nearest town, then longest since last donation
    (so the most-rested donor is contacted first). Urgency widens the
    distance cap: routine 150 km, urgent 400 km, critical unlimited.
    """
    blood_type = blood_type.upper()
    urgency = urgency.lower()
    if blood_type not in BLOOD_TYPES:
        raise ValueError(f"Unknown blood type: {blood_type!r}")
    if urgency not in URGENCIES:
        raise ValueError(f"Unknown urgency: {urgency!r}")
    if units < 1:
        raise ValueError("Units must be at least 1")

    today = today or date.today()
    donors = donors if donors is not None else load_donors()

    compatible = COMPATIBLE_DONORS[blood_type]
    cap = URGENCY_DISTANCE_CAP_KM[urgency]
    warnings: list[str] = []

    eligible: list[Match] = []
    incompatible_count = 0
    ineligible_count = 0
    too_far_count = 0
    for donor in donors:
        if donor.blood_type not in compatible:
            incompatible_count += 1
            continue
        if not donor.is_eligible(today):
            ineligible_count += 1
            continue
        dist = distance_km(donor.town, location)
        if cap is not None and dist > cap:
            too_far_count += 1
            continue
        eligible.append(Match(donor=donor, distance_km=dist))

    # Nearest first; among equally near donors, the one who last donated
    # longest ago goes first.
    eligible.sort(
        key=lambda m: (
            m.distance_km,
            -(m.donor.days_since_last_donation(today) or 0),
        )
    )

    matches = eligible[:units]
    if not matches:
        warnings.append(
            f"No compatible, eligible donor found for blood type {blood_type} "
            f"near {location}. Do not invent a donor — contact the nearest "
            "blood bank or hospital blood service instead."
        )
    elif len(matches) < units:
        warnings.append(
            f"Only {len(matches)} of {units} requested unit(s) can be "
            f"covered by compatible, eligible donors "
            f"(shortfall: {units - len(matches)} unit(s))."
        )
    if too_far_count and matches:
        warnings.append(
            f"{too_far_count} compatible donor(s) were outside the "
            f"{urgency} distance limit ({cap} km); widen the urgency to "
            "critical to include them."
        )
    if ineligible_count and not matches:
        warnings.append(
            f"{ineligible_count} compatible donor(s) exist but are not "
            "eligible right now (unavailable or donated too recently)."
        )

    return MatchResult(
        blood_type=blood_type,
        units=units,
        location=location,
        urgency=urgency,
        matches=matches,
        warnings=warnings,
    )
