"""Synthetic manifests and counts only."""

import unittest
from dataclasses import replace
from importlib import import_module

holdout = import_module("methods.timing-holdout-protocol.holdout")

FIT = holdout.Flight("F1", "T1", "G1", frozenset({"burst-A", "position-A"}))
TEST = holdout.Flight("F2", "T2", "G2", frozenset({"burst-B", "position-B"}))
OTHER = holdout.Flight("F4", "T4", "G4", frozenset({"burst-D", "position-D"}))
CALIBRATION = frozenset({"static-A"})


class HoldoutTests(unittest.TestCase):
    def test_related_flights_stay_together(self) -> None:
        sibling = replace(FIT, flight="F3", terminal="T3", inputs=frozenset({"burst-C", "position-C"}))
        holdout.check_split([FIT, sibling], [TEST, OTHER], calibration=CALIBRATION)
        with self.assertRaisesRegex(ValueError, "family"):
            holdout.check_split([FIT], [TEST, sibling], calibration=CALIBRATION)

    def test_insufficient_reserved_families(self) -> None:
        with self.assertRaisesRegex(ValueError, "Insufficient"):
            holdout.check_split([FIT], [TEST], calibration=CALIBRATION)

    def test_whole_flights_and_terminals(self) -> None:
        for record in (replace(TEST, flight="F1"), replace(TEST, terminal="T1")):
            with self.subTest(record=record), self.assertRaises(ValueError):
                holdout.check_split([FIT], [record, OTHER], calibration=CALIBRATION)

    def test_shared_reference_even_with_new_ids(self) -> None:
        copy = replace(TEST, inputs=TEST.inputs | {"position-A"})
        with self.assertRaisesRegex(ValueError, "Shared input"):
            holdout.check_split([FIT], [copy], calibration=CALIBRATION)

    def test_exclude_calibration_on_both_sides(self) -> None:
        for key in ("static-A", "atsb-bto-2014"):
            with self.subTest(key=key):
                with self.assertRaisesRegex(ValueError, "Calibration"):
                    holdout.check_split(
                        [replace(FIT, inputs=FIT.inputs | {key})], [TEST], calibration=CALIBRATION
                    )
                with self.assertRaisesRegex(ValueError, "Calibration"):
                    holdout.check_split(
                        [FIT], [replace(TEST, inputs=TEST.inputs | {key})], calibration=CALIBRATION
                    )

    def test_incomplete_manifests(self) -> None:
        for rows in ([], [replace(TEST, inputs=frozenset())], [replace(TEST, family=" ")]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                holdout.check_split([FIT], [*rows, OTHER] if rows else [], calibration=CALIBRATION)

    def test_threshold_and_uncertainty(self) -> None:
        self.assertEqual(holdout.screen([(1, 0, 20)]), "within budget")
        self.assertEqual(holdout.screen([(1, 1, 20)]), "inconclusive")
        self.assertEqual(holdout.screen([(2, 1, 20)]), "reject")
        self.assertEqual(holdout.screen([(0, 20, 20)]), "inconclusive")

    def test_equal_flight_weight_despite_unequal_burst_counts(self) -> None:
        # Pooling bursts would hide the short flight's 20% miss rate.
        self.assertEqual(holdout.screen([(1, 0, 5), (0, 0, 95)]), "reject")

    def test_impossible_counts(self) -> None:
        for counts in ([], [(0, 0, 0)], [(-1, 0, 1)], [(1, 1, 1)], [(True, 0, 1)]):
            with self.subTest(counts=counts), self.assertRaises(ValueError):
                holdout.screen(counts)
