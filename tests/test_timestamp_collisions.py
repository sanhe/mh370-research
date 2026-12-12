"""Synthetic burst messages only."""

import unittest
from fractions import Fraction
from importlib import import_module

tool = import_module("methods.timestamp-collisions.compare")
Message = tool.Message


class CollisionTests(unittest.TestCase):
    def test_losing_a_middle_value_can_preserve_both_metrics(self) -> None:
        report = tool.compare(
            [
                Message("00:00:01", 100, 100),
                Message("00:00:01", 110, 100),
                Message("00:00:02", 120, 100),
            ]
        )
        for name, kept, center, peak in (
            ("ordered", (1, 2, 3), 10, "2.99792458"),
            ("first", (1, 3), 10, "2.99792458"),
            ("last", (2, 3), 15, "1.49896229"),
        ):
            with self.subTest(name=name):
                result = report[name]
                self.assertEqual(result.retained_rows, kept)
                self.assertEqual(result.sample_count, len(kept))
                self.assertEqual(result.mean_bias_us, center)
                self.assertEqual(result.peak_path_error_km, Fraction(peak))

    def test_no_collisions_preserves_all_messages(self) -> None:
        rows = [Message("00:00:01", 7, 11), Message("00:00:02", 9, 12), Message("00:00:03", 7, 11)]
        report = tool.compare(iter(rows))
        for result in report.values():
            self.assertEqual(result.sample_count, 3)
            self.assertEqual(result.mean_bias_us, Fraction(-11, 3))
            self.assertEqual(result.peak_path_error_km, Fraction(2, 3) * Fraction("0.299792458"))

    def test_interleaved_and_identical_messages_keep_input_order(self) -> None:
        a, b = Message("00:00:01", 3, 10), Message("00:00:02", 9, 10)
        report = tool.compare([a, b, a])
        self.assertEqual(report["ordered"].sample_count, 3)
        self.assertEqual(report["first"].retained_rows, (1, 2))
        self.assertEqual(report["last"].retained_rows, (2, 3))
        self.assertEqual(report["first"].mean_bias_us, -4)
        self.assertEqual(report["last"].peak_path_error_km, Fraction("0.899377374"))

    def test_all_in_one_second(self) -> None:
        report = tool.compare([Message("00:00:01", v, 4) for v in (1, 4, 10)])
        self.assertEqual(report["ordered"].mean_bias_us, 1)
        self.assertEqual(report["first"].mean_bias_us, -3)
        self.assertEqual(report["last"].mean_bias_us, 6)
        for name in ("first", "last"):
            self.assertEqual(report[name].sample_count, 1)
            self.assertEqual(report[name].peak_path_error_km, 0)

    def test_empty_or_invalid(self) -> None:
        for rows in ([], [Message("", 1, 2)], [Message("00:00:01", 1.5, 2)]):
            with self.assertRaises(ValueError):
                tool.compare(rows)
