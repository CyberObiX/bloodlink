"""Tests for BloodLink."""

import unittest
from datetime import date

from matcher import (
    CAN_DONATE_TO,
    COMPATIBLE_DONORS,
    Donor,
    distance_km,
    is_compatible,
    load_donors,
    match_need,
)

TODAY = date(2026, 12, 28)


def _donor(name="Demo Donor (DEMO)", blood_type="O+", town="Keffi",
           phone="0800-000-0000", last_donation="2026-08-01",
           available=True):
    return Donor(name=name, blood_type=blood_type, town=town, phone=phone,
                 last_donation=last_donation, available=available)


class TestCompatibilityTable(unittest.TestCase):
    def test_o_negative_is_universal_donor(self):
        for patient in COMPATIBLE_DONORS:
            self.assertIn("O-", COMPATIBLE_DONORS[patient])
        self.assertEqual(CAN_DONATE_TO["O-"],
                         ("O-", "O+", "A-", "A+", "B-", "B+", "AB-", "AB+"))

    def test_ab_positive_is_universal_recipient(self):
        self.assertEqual(COMPATIBLE_DONORS["AB+"],
                         ("O-", "O+", "A-", "A+", "B-", "B+", "AB-", "AB+"))

    def test_rh_negative_patients_only_receive_rh_negative(self):
        for patient in ("O-", "A-", "B-", "AB-"):
            for donor in COMPATIBLE_DONORS[patient]:
                self.assertTrue(donor.endswith("-"),
                                f"{donor} should not go to {patient}")

    def test_o_positive_patient_cannot_receive_a_or_b(self):
        self.assertEqual(COMPATIBLE_DONORS["O+"], ("O-", "O+"))

    def test_ab_negative_patient_compatibility(self):
        self.assertEqual(COMPATIBLE_DONORS["AB-"],
                         ("O-", "A-", "B-", "AB-"))

    def test_a_positive_patient_compatibility(self):
        self.assertEqual(COMPATIBLE_DONORS["A+"],
                         ("O-", "O+", "A-", "A+"))

    def test_is_compatible_helper(self):
        self.assertTrue(is_compatible("O-", "AB+"))
        self.assertTrue(is_compatible("B+", "B+"))
        self.assertFalse(is_compatible("A+", "O-"))
        self.assertFalse(is_compatible("AB+", "A+"))
        self.assertFalse(is_compatible("O+", "A-"))  # Rh+ into Rh- patient

    def test_table_is_complete_and_symmetric(self):
        self.assertEqual(set(COMPATIBLE_DONORS), {
            "O-", "O+", "A-", "A+", "B-", "B+", "AB-", "AB+"})
        for donor, patients in CAN_DONATE_TO.items():
            for patient in patients:
                self.assertIn(donor, COMPATIBLE_DONORS[patient])


class TestDistances(unittest.TestCase):
    def test_same_town_is_zero(self):
        self.assertEqual(distance_km("Keffi", "Keffi"), 0)

    def test_known_pair_is_symmetric(self):
        self.assertEqual(distance_km("Keffi", "Abuja"),
                         distance_km("Abuja", "Keffi"))
        self.assertEqual(distance_km("Keffi", "Abuja"), 50)

    def test_unknown_pair_is_treated_as_far(self):
        self.assertEqual(distance_km("Keffi", "Nowhere Town"), 9999)


class TestMatching(unittest.TestCase):
    def test_ranking_nearest_first(self):
        donors = [
            _donor("Far (DEMO)", "O+", "Lagos"),
            _donor("Near (DEMO)", "O+", "Keffi"),
            _donor("Mid (DEMO)", "O+", "Abuja"),
        ]
        result = match_need("O+", 3, "Keffi", "critical",
                            donors=donors, today=TODAY)
        towns = [m.donor.town for m in result.matches]
        self.assertEqual(towns, ["Keffi", "Abuja", "Lagos"])

    def test_incompatible_donors_never_listed(self):
        donors = [_donor("Wrong type (DEMO)", "A+", "Keffi")]
        result = match_need("O-", 1, "Keffi", "critical",
                            donors=donors, today=TODAY)
        self.assertEqual(result.matches, [])
        self.assertTrue(any("No compatible" in w for w in result.warnings))

    def test_no_match_case_reports_honestly(self):
        result = match_need("AB-", 1, "Keffi", "critical",
                            donors=[], today=TODAY)
        self.assertEqual(result.matches, [])
        self.assertEqual(result.shortfall, 1)
        self.assertFalse(result.fully_covered)
        self.assertTrue(result.warnings)

    def test_units_exceeding_available_donors_reports_shortfall(self):
        donors = [_donor("Only One (DEMO)", "O-", "Keffi")]
        result = match_need("O-", 3, "Keffi", "critical",
                            donors=donors, today=TODAY)
        self.assertEqual(result.units_found, 1)
        self.assertEqual(result.shortfall, 2)
        self.assertFalse(result.fully_covered)
        self.assertTrue(any("shortfall" in w.lower()
                            for w in result.warnings))

    def test_unavailable_donor_is_excluded(self):
        donors = [_donor("Off duty (DEMO)", "O+", "Keffi", available=False)]
        result = match_need("O+", 1, "Keffi", "critical",
                            donors=donors, today=TODAY)
        self.assertEqual(result.matches, [])

    def test_recent_donation_is_excluded(self):
        # Donated 18 days ago — inside the 56-day minimum interval.
        donors = [_donor("Too recent (DEMO)", "O+", "Keffi",
                         last_donation="2026-12-10")]
        result = match_need("O+", 1, "Keffi", "critical",
                            donors=donors, today=TODAY)
        self.assertEqual(result.matches, [])

    def test_donation_exactly_56_days_ago_is_eligible(self):
        donors = [_donor("Just eligible (DEMO)", "O+", "Keffi",
                         last_donation="2026-11-02")]
        result = match_need("O+", 1, "Keffi", "critical",
                            donors=donors, today=TODAY)
        self.assertEqual(len(result.matches), 1)

    def test_urgency_widens_the_search(self):
        donors = [_donor("Far away (DEMO)", "O+", "Lagos")]
        routine = match_need("O+", 1, "Keffi", "routine",
                             donors=donors, today=TODAY)
        critical = match_need("O+", 1, "Keffi", "critical",
                              donors=donors, today=TODAY)
        self.assertEqual(routine.matches, [])
        self.assertEqual(len(critical.matches), 1)

    def test_urgent_cap_includes_mid_range_donors(self):
        donors = [_donor("Mid range (DEMO)", "O+", "Jos")]  # 230 km
        routine = match_need("O+", 1, "Keffi", "routine",
                             donors=donors, today=TODAY)
        urgent = match_need("O+", 1, "Keffi", "urgent",
                            donors=donors, today=TODAY)
        self.assertEqual(routine.matches, [])
        self.assertEqual(len(urgent.matches), 1)

    def test_invalid_blood_type_raises(self):
        with self.assertRaises(ValueError):
            match_need("X", 1, "Keffi", "routine", donors=[], today=TODAY)

    def test_invalid_urgency_raises(self):
        with self.assertRaises(ValueError):
            match_need("O+", 1, "Keffi", "extreme", donors=[], today=TODAY)

    def test_registry_loads_and_is_demo_only(self):
        donors = load_donors()
        self.assertGreaterEqual(len(donors), 10)
        for donor in donors:
            self.assertIn("(DEMO)", donor.name)
            self.assertTrue(donor.phone.startswith("0800-000-"),
                            donor.phone)
            self.assertIn(donor.blood_type, COMPATIBLE_DONORS)

    def test_example_need_from_the_cli_is_covered(self):
        # A+ in Keffi, urgent: O+/O-/A+/A- donors within 400 km.
        result = match_need("A+", 2, "Keffi", "urgent", today=TODAY)
        self.assertTrue(result.fully_covered)
        self.assertEqual(result.units_found, 2)
        for match in result.matches:
            self.assertIn(match.donor.blood_type,
                          COMPATIBLE_DONORS["A+"])


if __name__ == "__main__":
    unittest.main()
