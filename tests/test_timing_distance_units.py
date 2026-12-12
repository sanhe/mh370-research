"""Synthetic timing residuals only. No benchmark or input files are read."""

import subprocess
import sys
import unittest
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "methods/timing-distance-units/convert.py"


def run_converter(value: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-I", "-S", str(SCRIPT), "--", value],
        capture_output=True,
        text=True,
        timeout=5,
    )


def convert(value: str) -> tuple[Decimal, Decimal]:
    process = run_converter(value)
    process.check_returncode()
    fields = dict(line.split("=", 1) for line in process.stdout.splitlines())
    return Decimal(fields["total_path_km"]), Decimal(fields["symmetric_one_way_km"])


class TimingDistanceTests(unittest.TestCase):
    def test_round_trip_and_one_way_equivalent(self) -> None:
        total, one_way = convert("20")
        # Independent scale check using 10 microseconds of propagation in SI units.
        direct = Decimal(299_792_458) * Decimal("0.000010") / 1000
        self.assertEqual(one_way, direct)
        self.assertEqual(total, Decimal("5.99584916"))
        self.assertEqual(total, 2 * one_way)

    def test_asymmetric_legs_have_same_total(self) -> None:
        total, one_way = convert("20")
        outbound = Decimal("2.398339664")  # 8 microseconds
        inbound = Decimal("3.597509496")  # 12 microseconds
        self.assertEqual(total, outbound + inbound)
        self.assertNotIn(one_way, (outbound, inbound))

    def test_zero_and_signed_fractional_residual(self) -> None:
        self.assertEqual(convert("0"), (0, 0))
        self.assertEqual(convert("-0.5"), (Decimal("-0.149896229"), Decimal("-0.0749481145")))

    def test_long_decimal_keeps_all_digits(self) -> None:
        value = "0.12345678901234567890123456789"
        total, one_way = convert(value)
        expected = Fraction(value) * Fraction(299_792_458, 10**9)
        self.assertEqual(total, expected)
        self.assertEqual(one_way, expected / 2)

    def test_invalid_or_unrepresentable_input_has_no_result(self) -> None:
        for value in ("bad", "NaN", "Infinity", "-Infinity", "1e99999999", "1e-99999999"):
            with self.subTest(value=value):
                result = run_converter(value)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
