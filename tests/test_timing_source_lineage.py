"""Synthetic checks of the lineage worksheet, with no published observations."""

import unittest
from fractions import Fraction


def targets(bias_us: tuple[int, ...]) -> tuple[int, Fraction, Fraction]:
    center = Fraction(sum(bias_us), len(bias_us))
    peak = max(abs(value - center) for value in bias_us) * Fraction("0.299792458")
    return len(bias_us), center, peak


def shared_keys(left: tuple[str, ...] | None, right: tuple[str, ...] | None) -> set[str] | None:
    """Example keys include the acquisition namespace. Missing provenance stays unknown."""
    if not left or not right:
        return None
    return set(left).intersection(right)


class LineageExamples(unittest.TestCase):
    def test_explicit_reuse_with_new_processing(self) -> None:
        log_a = ("log-7/m1", "log-7/m2", "log-7/m3", "log-7/m4")
        log_b = tuple(reversed(log_a))
        self.assertNotEqual(log_a, log_b)
        self.assertEqual(shared_keys(log_a, log_b), set(log_a))
        self.assertNotEqual(targets((-6, -1, 1, 6)), targets((7, 1, -1, -6)))

    def test_equal_metrics_leave_provenance_open(self) -> None:
        a, b = (-6, -1, 1, 6), (-6, -3, 3, 6)
        self.assertNotEqual(a, b)
        self.assertEqual(targets(a), targets(b))
        self.assertIsNone(shared_keys(("log-7/m1",), None))

    def test_partial_overlap_and_local_identifiers(self) -> None:
        self.assertEqual(shared_keys(("a/01", "a/02"), ("a/02", "b/01")), {"a/02"})
        self.assertEqual(shared_keys(("a/01",), ("b/01",)), set())

    def test_same_second_does_not_identify_a_message(self) -> None:
        records = [("12:01:00", "a/01"), ("12:01:00", "a/02")]
        self.assertEqual(len(dict(records)), 1)
        self.assertEqual(len({message_id for _, message_id in records}), 2)
