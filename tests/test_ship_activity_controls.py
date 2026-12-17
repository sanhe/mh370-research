"""Invented six-hour tracks in a flat local frame. No vessel identifiers or real positions."""

import unittest
from fractions import Fraction
from importlib import import_module

speed = import_module("methods.ship-activity-controls.speed")
CASES = speed.CASES
KN = speed.KN
bin_hours = speed.bin_hours
track = speed.track


def table(reports: dict[int, tuple[int, int]]) -> list[tuple[int, int, int]]:
    """Whole hours above, at or below and unknown for 15 and 60 min sampling at 3 and 4 kn."""
    rows = []
    for every, limit in speed.SETTINGS:
        hours = bin_hours(reports, end=360, every=every, threshold_kn=limit)
        rows.append(tuple(int(h) for h in hours))
        assert all(h.denominator == 1 for h in hours) and sum(hours) == 6
    return rows


class ShipActivityControls(unittest.TestCase):
    def test_hand_calculated_tables(self) -> None:
        # Rows: 15 min at 3 kn, 15 min at 4 kn, 60 min at 3 kn, 60 min at 4 kn.
        expected = {
            "transit": [(6, 0, 0)] * 4,
            "slow travel": [(0, 6, 0)] * 4,
            "repeated turns": [(6, 0, 0), (0, 6, 0), (0, 6, 0), (0, 6, 0)],
            "waiting": [(0, 6, 0)] * 4,
            "survey support": [(0, 6, 0)] * 4,
            "reporting gap": [(5, 0, 1), (5, 0, 1), (4, 0, 2), (4, 0, 2)],
        }
        self.assertEqual({case: table(reports) for case, reports in CASES.items()}, expected)

    def test_unit_and_threshold_equality(self) -> None:
        self.assertEqual(KN, 463)  # 1852 m per hour for 15 minutes
        steady = track([(4 * KN, 0)])
        self.assertEqual(bin_hours(steady, end=360, every=15, threshold_kn=4).at_or_below, 6)
        just_below = Fraction(3999, 1000)
        self.assertEqual(bin_hours(steady, end=360, every=15, threshold_kn=just_below).above, 6)
        # A 3-4-5 diagonal at 5 kn sits exactly on a 5 kn threshold.
        diagonal = track([(3 * KN, 4 * KN)])
        self.assertEqual(bin_hours(diagonal, end=360, every=15, threshold_kn=5).at_or_below, 6)

    def test_gaps_stay_unknown(self) -> None:
        gap = dict(CASES["reporting gap"])
        # Minutes 105 to 135 are missing. A straight bridge would be 10 kn, but is never drawn.
        self.assertEqual(bin_hours(gap, end=360, every=15, threshold_kn=3).unknown, 1)
        gap[127] = (127 * KN * 10 // 15, 0)  # An off-schedule fix does not fill the gap.
        self.assertEqual(bin_hours(gap, end=360, every=15, threshold_kn=3).unknown, 1)
        lost_start = dict(CASES["transit"])
        del lost_start[0]
        self.assertEqual(bin_hours(lost_start, end=360, every=60, threshold_kn=3).unknown, 1)
        self.assertEqual(bin_hours({}, end=360, every=60, threshold_kn=3).unknown, 6)

    def test_motion_alone_cannot_separate_the_pair(self) -> None:
        waiting, support = CASES["waiting"], CASES["survey support"]
        self.assertEqual(waiting, support)
        self.assertEqual(table(waiting), table(support))
        # Any rule that reads only these reports must give both the same answer,
        # so it can be right about at most one of the two activities.
        rules = [len, lambda r: max(abs(n) for fix in r.values() for n in fix), sorted]
        for rule in rules:
            self.assertEqual(rule(waiting), rule(support))

    def test_sampling_hides_repeated_turns(self) -> None:
        turns = CASES["repeated turns"]
        self.assertEqual(turns[60], turns[0])  # Four 4 kn legs close a square each hour.
        self.assertEqual(bin_hours(turns, end=360, every=15, threshold_kn=3).above, 6)
        self.assertEqual(bin_hours(turns, end=360, every=60, threshold_kn=3).at_or_below, 6)

    def test_invalid_inputs(self) -> None:
        transit = CASES["transit"]
        bad = [
            {"end": 360, "every": 50, "threshold_kn": 3},
            {"end": 360, "every": 0, "threshold_kn": 3},
            {"end": 360, "every": 15, "threshold_kn": -1},
            {"end": 360, "every": 15, "threshold_kn": 3.0},
        ]
        for kwargs in bad:
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                bin_hours(transit, **kwargs)
        with self.assertRaises(ValueError):
            bin_hours({0: (0.5, 0), 15: (0, 0)}, end=15, every=15, threshold_kn=3)
