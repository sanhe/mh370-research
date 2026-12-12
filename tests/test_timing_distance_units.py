"""Offline synthetic checks for the timing-distance-units method."""

import importlib.util
import json
import math
import re
import subprocess
import sys
import unittest
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "methods/timing-distance-units/units.py"
spec = importlib.util.spec_from_file_location("timing_distance_units", SCRIPT)
assert spec is not None and spec.loader is not None
units = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = units
spec.loader.exec_module(units)


def distance(a: tuple[float, ...], b: tuple[float, ...]) -> float:
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b, strict=True)))


class ConversionTests(unittest.TestCase):
    def test_constant_matches_the_benchmark_definition(self) -> None:
        self.assertEqual(units.KM_PER_US, Fraction("0.299792458"))
        definition = json.loads((ROOT / "benchmarks/atsb-bto-v1.json").read_text())
        stated = re.search(r"multiplied by ([0-9.]+) km per microsecond", definition["peak_error_km"])
        assert stated is not None
        self.assertEqual(units.KM_PER_US, Fraction(stated.group(1)))

    def test_synthetic_round_trip_and_one_way_equivalent(self) -> None:
        # Invented flat-frame geometry with an exact 25 000 km terminal-satellite range.
        terminal = (9000, 12000, 0)
        satellite = (0, 0, 20000)
        one_way = sum((a - b) ** 2 for a, b in zip(terminal, satellite, strict=True))
        self.assertEqual(one_way, 25000**2)

        delay = units.round_trip_us(25000)
        self.assertEqual(delay, Fraction(2 * 25000 * 10**9, 299792458))
        self.assertEqual(units.one_way_km(delay), 25000)
        self.assertEqual(units.path_km(delay), 50000)
        self.assertEqual(units.path_km(delay) / units.one_way_km(delay), 2)

    def test_synthetic_residual(self) -> None:
        self.assertEqual(units.path_km(100), Fraction("29.9792458"))
        self.assertEqual(units.one_way_km(100), Fraction("14.9896229"))
        self.assertEqual(units.path_km(-10), Fraction("-2.99792458"))
        self.assertEqual(units.one_way_km("-10"), Fraction("-1.49896229"))

    def test_inverse_conversions(self) -> None:
        for value in (0, 1, -7, "58.705882", Decimal("0.5"), Fraction(1, 3), 2.5):
            with self.subTest(value=value):
                self.assertEqual(units.path_us(units.path_km(value)), units.exact(value))
                self.assertEqual(units.round_trip_us(units.one_way_km(value)), units.exact(value))

    def test_input_is_exact_and_finite(self) -> None:
        self.assertEqual(units.exact(0.1), Fraction(1, 10))
        self.assertEqual(units.exact("1e3"), 1000)
        for bad in (True, None, [1]):
            with self.subTest(bad=bad), self.assertRaises(TypeError):
                units.exact(bad)  # type: ignore[arg-type]
        for bad in ("nan", "inf", float("nan"), float("-inf"), "12 us", ""):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                units.exact(bad)

    def test_decimal_text(self) -> None:
        self.assertEqual(units.decimal_text(units.path_km(100)), "29.9792458")
        self.assertEqual(units.decimal_text(Fraction(-50000)), "-50000")
        self.assertEqual(units.decimal_text(Fraction(1, 3), places=4), "0.3333")
        self.assertEqual(units.decimal_text(Fraction(1, 2**40)), format(Decimal(2) ** -40, "f"))


class HorizontalGeometryTests(unittest.TestCase):
    def test_same_range_change_maps_to_different_ground_offsets(self) -> None:
        self.assertEqual(units.horizontal_offset_km(1.0, 0.0), 1.0)
        self.assertAlmostEqual(units.horizontal_offset_km(1.0, 60.0), 2.0, places=12)
        self.assertAlmostEqual(units.horizontal_offset_km(1.0, 0.0, 60.0), 2.0, places=12)
        self.assertAlmostEqual(units.horizontal_offset_km(-1.0, 60.0, 60.0), -4.0, places=12)

    def test_linear_approximation_against_exact_synthetic_geometry(self) -> None:
        # Flat local frame: x points away from the sub-satellite point, z is up. Invented range.
        rng = 36000.0
        step = 1.0
        for elevation in (0.0, 30.0, 60.0, 80.0):
            for azimuth in (0.0, 45.0, -45.0):
                with self.subTest(elevation=elevation, azimuth=azimuth):
                    e, a = math.radians(elevation), math.radians(azimuth)
                    satellite = (-rng * math.cos(e), 0.0, rng * math.sin(e))
                    moved = (step * math.cos(a), step * math.sin(a), 0.0)
                    change = distance(satellite, moved) - rng
                    estimate = units.horizontal_offset_km(change, elevation, azimuth)
                    self.assertAlmostEqual(estimate, step, delta=1e-3)

    def test_altitude_changes_range_at_nonzero_elevation(self) -> None:
        # Why the altitude must be assumed: a vertical move also changes the range.
        rng, elevation = 36000.0, math.radians(40.0)
        satellite = (-rng * math.cos(elevation), 0.0, rng * math.sin(elevation))
        change = distance(satellite, (0.0, 0.0, 1.0)) - rng
        self.assertAlmostEqual(change, -math.sin(elevation), delta=1e-4)

    def test_rejects_insensitive_or_invalid_geometry(self) -> None:
        for args in (
            (1.0, 90.0),
            (1.0, -1.0),
            (1.0, 10.0, 90.0),
            (1.0, 10.0, -90.0),
            (1.0, 89.9999999999),
            (math.nan, 10.0),
            (1.0, math.inf),
        ):
            with self.subTest(args=args), self.assertRaises(ValueError):
                units.horizontal_offset_km(*args)


class CommandTests(unittest.TestCase):
    def run_tool(self, *args: str) -> subprocess.CompletedProcess[bytes]:
        return subprocess.run(
            [sys.executable, "-I", "-S", str(SCRIPT), *args],
            capture_output=True,
            cwd=ROOT,
            env={},
            timeout=10,
            check=False,
        )

    def test_round_trip_microseconds(self) -> None:
        done = self.run_tool("100")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(
            json.loads(done.stdout),
            {
                "round_trip_us": "100",
                "path_km": "29.9792458",
                "one_way_km": "14.9896229",
                "km_per_us": "0.299792458",
            },
        )

    def test_negative_microseconds_and_one_way_input(self) -> None:
        done = self.run_tool("-10")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(json.loads(done.stdout)["one_way_km"], "-1.49896229")
        done = self.run_tool("--one-way-km", "25000")
        self.assertEqual(done.returncode, 0, done.stderr)
        report = json.loads(done.stdout)
        self.assertEqual(report["path_km"], "50000")
        self.assertEqual(report["round_trip_us"], "166782.047599076025")

    def test_rejects_bad_input(self) -> None:
        done = self.run_tool("ten")
        self.assertEqual(done.returncode, 2)
        self.assertIn(b"Conversion stopped", done.stderr)
        self.assertNotEqual(self.run_tool().returncode, 0)


if __name__ == "__main__":
    unittest.main()
