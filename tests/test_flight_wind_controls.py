"""Synthetic fixed-heading controls in a local east/north frame."""

import math
import unittest
from importlib import import_module

fly = import_module("methods.flight-wind-controls.wind").fly


class FlightWindControls(unittest.TestCase):
    def test_calm_oblique(self) -> None:
        leg = fly(80, 135, 0, 0, 30)
        self.assertAlmostEqual(leg.east_nm, 40 / math.sqrt(2))
        self.assertAlmostEqual(leg.north_nm, -40 / math.sqrt(2))
        self.assertAlmostEqual(leg.ground_speed_kt, 80)
        self.assertAlmostEqual(leg.track_deg, 135)

    def test_equal_headwind_and_tailwind(self) -> None:
        for wind_from, speed, distance in [(0, 60, 30), (180, 100, 50)]:
            with self.subTest(wind_from=wind_from):
                leg = fly(80, 0, 20, wind_from, 30)
                self.assertAlmostEqual(leg.east_nm, 0)
                self.assertAlmostEqual(leg.north_nm, distance)
                self.assertAlmostEqual(leg.ground_speed_kt, speed)
                self.assertAlmostEqual(leg.track_deg, 0)

    def test_wind_from_east_pushes_west(self) -> None:
        leg = fly(80, 0, 20, 90, 30)
        self.assertAlmostEqual(leg.east_nm, -10)
        self.assertAlmostEqual(leg.north_nm, 40)
        self.assertAlmostEqual(leg.ground_speed_kt, math.sqrt(6800))
        self.assertAlmostEqual(leg.track_deg, 360 - math.degrees(math.atan(1 / 4)))

    def test_velocity_cancellation_leaves_track_undefined(self) -> None:
        leg = fly(80, 45, 80, 405, 30)
        self.assertEqual(leg.ground_speed_kt, 0)
        self.assertIsNone(leg.track_deg)

    def test_zero_duration_preserves_ground_velocity(self) -> None:
        leg = fly(80, 0, 20, 0, 0)
        self.assertEqual((leg.east_nm, leg.north_nm), (0, 0))
        self.assertEqual(leg.ground_speed_kt, 60)

    def test_invalid_inputs(self) -> None:
        for args in [(80, 0, -20, 0, 30), (80, 0, 0, 0, -1), (80, math.nan, 0, 0, 30)]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                fly(*args)
