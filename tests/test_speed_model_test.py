"""Invented hourly legs. Distances in km, speeds in km/h, times in hours."""

import unittest
from dataclasses import FrozenInstanceError, replace
from importlib import import_module

models = import_module("methods.speed-model-test.models")
Flight = models.Flight
Hour = models.Hour
PLAN = models.PLAN
error_km = models.error_km
forecast = models.forecast
hours = models.hours
inputs = models.inputs
select = models.select
split = models.split

F1, F2, F3, F4 = models.FLIGHTS


class SpeedModelTest(unittest.TestCase):
    def test_plan_is_frozen_before_fitting(self) -> None:
        self.assertEqual(PLAN.digest(), models.PLAN_SHA256)
        self.assertEqual((PLAN.fit_h, PLAN.horizon_h, PLAN.holdout), (2, 1, "F4"))
        with self.assertRaises(FrozenInstanceError):
            PLAN.horizon_h = 2  # type: ignore[misc]
        self.assertNotEqual(replace(PLAN, horizon_h=2).digest(), models.PLAN_SHA256)

    def test_still_air_models_agree(self) -> None:
        slowing = Flight("S", hours((800, 0), (800, 0), (700, 0)))
        for flight in (F1, slowing):
            with self.subTest(flight=flight.name):
                seen = inputs(flight, PLAN)
                self.assertEqual(forecast(seen, PLAN, "ground"), forecast(seen, PLAN, "air"))
        self.assertEqual(error_km(F1, PLAN, "ground"), 0)
        self.assertEqual(error_km(slowing, PLAN, "air"), 100)  # Both miss an airspeed change.

    def test_wind_change_hand_calculation(self) -> None:
        # Fit: 2 h at 800 + 50 = 1700 km. Horizon: 1 h at 800 - 30, so truth is 2470 km.
        seen = inputs(F2, PLAN)
        self.assertEqual(seen, (1700, (50, 50), (-30,)))
        self.assertEqual(forecast(seen, PLAN, "ground"), 2550)  # 1700 + 850
        self.assertEqual(forecast(seen, PLAN, "air"), 2470)  # 1700 + 800 - 30
        # A wind forecast 20 km/h too weak moves the airspeed model by 20 km.
        self.assertEqual(error_km(F2, PLAN, "air", seen._replace(horizon_winds_kmh=(-10,))), 20)

    def test_offsetting_changes_favour_ground_speed(self) -> None:
        self.assertEqual(error_km(F3, PLAN, "ground"), 0)
        self.assertEqual(error_km(F3, PLAN, "air"), 40)

    def test_selection_and_reserved_flight(self) -> None:
        scores, chosen = select(PLAN, models.FLIGHTS)
        self.assertEqual(scores, {"ground": models.Fraction(80, 3), "air": models.Fraction(40, 3)})
        self.assertEqual(chosen, "air")
        _, reserved = split(PLAN, models.FLIGHTS)
        self.assertEqual(reserved, F4)
        self.assertEqual(error_km(F4, PLAN, "air"), 10)
        self.assertEqual(error_km(F4, PLAN, "ground"), 30)
        self.assertEqual(select(PLAN, [F1, F4]), ({"ground": 0, "air": 0}, "tie"))

    def test_reserved_flight_cannot_leak(self) -> None:
        baseline = select(PLAN, models.FLIGHTS)
        altered = Flight("F4", hours((500, -90), (900, 90), (300, 0)))
        self.assertEqual(select(PLAN, [F1, F2, F3, altered]), baseline)
        for copy in (replace(F4, name="F5"), replace(F4, name="F1")):
            with self.subTest(copy=copy.name), self.assertRaises(ValueError):
                select(PLAN, [F1, F2, F3, F4, copy])

    def test_later_airspeed_cannot_leak_into_a_forecast(self) -> None:
        changed = replace(F2, hours=(*F2.hours[:2], Hour(500, -30)))
        self.assertEqual(inputs(changed, PLAN), inputs(F2, PLAN))
        self.assertEqual(error_km(changed, PLAN, "air"), 300)

    def test_reserved_window_cannot_be_copied_with_a_different_tail(self) -> None:
        # A fourth hour is never scored. It cannot make the first three independent.
        longer = replace(F4, hours=(*F4.hours, Hour(800, 0)))
        another = replace(F4, hours=(*F4.hours, Hour(900, 0)))
        for held, other in ((F4, longer), (longer, F4), (longer, another)):
            with self.subTest(held=held, other=other), self.assertRaisesRegex(ValueError, "copies"):
                select(PLAN, [F1, held, replace(other, name="copy")])
        distinct = replace(F4, name="other", hours=(*F4.hours[:2], Hour(810, 0)))
        self.assertEqual(split(PLAN, [distinct, F4]), ([distinct], F4))

    def test_invalid_inputs(self) -> None:
        with self.assertRaises(ValueError):
            inputs(Flight("short", F1.hours[:2]), PLAN)
        with self.assertRaises(ValueError):
            forecast(inputs(F1, PLAN), PLAN, "mach")
        for flights in ([F1, F2], [F4], [F1, F1, F4]):
            with self.subTest(flights=[f.name for f in flights]), self.assertRaises(ValueError):
                split(PLAN, flights)
