"""Invented cruise scenarios. No value is aircraft performance data or a real range input."""

import time
import unittest
from decimal import Decimal
from fractions import Fraction
from importlib import import_module

fuel = import_module("methods.fuel-range-inputs.audit")
Input = fuel.Input
audit = fuel.audit
A, B = fuel.SCENARIOS["A"], fuel.SCENARIOS["B"]
VARIED = fuel.VARIED


def pair(a_changes: dict | None = None, b_changes: dict | None = None, drop: str = "") -> dict:
    first = A | (a_changes or {})
    second = {k: v for k, v in (B | (b_changes or {})).items() if k != drop}
    return {"A": first, "B": second}


def given(value: object, unit: str) -> object:
    return Input(value, unit, "supplied", "Invented brief")


class CompletePair(unittest.TestCase):
    def test_complete_pair(self) -> None:
        result = audit(fuel.SCENARIOS, VARIED)
        self.assertTrue(result.complete)
        self.assertEqual(result.problems, ())
        self.assertEqual(result.notes, ("duration: A uses h, B uses min",))
        self.assertEqual(set(result.assumed["A"]), {"winds", "burn_model"})
        self.assertEqual(set(result.supplied["B"]),
                         {"initial_mass", "usable_fuel", "altitude", "speed_schedule", "duration"})
        self.assertEqual(result.assumed["B"]["burn_model"],
                         "1800 kg/h (Invented constant fuel flow, not performance data)")

    def test_report_holds_no_estimate(self) -> None:
        self.assertEqual(fuel.Audit._fields, ("complete", "problems", "notes", "supplied", "assumed"))
        text = repr(audit(fuel.SCENARIOS, VARIED)).lower()
        self.assertNotIn("range", text)
        self.assertNotIn("endurance", text)


class Missing(unittest.TestCase):
    def test_missing_burn_model_is_reported_not_filled(self) -> None:
        result = audit(pair(drop="burn_model"), VARIED)
        self.assertFalse(result.complete)
        self.assertEqual(result.problems, ("B: burn_model missing; report it, do not estimate it",))
        self.assertNotIn("burn_model", result.assumed["B"])
        self.assertNotIn("burn_model", result.supplied["B"])

    def test_misspelt_input_is_both_unexpected_and_missing(self) -> None:
        scenarios = pair(drop="burn_model")
        scenarios["B"]["burn_modle"] = B["burn_model"]
        result = audit(scenarios, VARIED)
        self.assertNotIn("burn_modle", result.assumed["B"])
        problems = result.problems
        self.assertIn("B: unexpected input 'burn_modle'; check its name", problems)
        self.assertIn("B: burn_model missing; report it, do not estimate it", problems)

    def test_still_air_must_be_stated(self) -> None:
        result = audit(pair(drop="winds"), VARIED)
        self.assertIn("B: winds missing; report it, do not estimate it", result.problems)
        self.assertNotIn("winds", result.assumed["B"])

    def test_conversion_dependencies(self) -> None:
        mach = {"speed_schedule": given("0.62", "Mach")}
        result = audit(pair(b_changes=mach), VARIED)
        self.assertEqual(
            result.problems, ("B: temperature missing; needed because the speed is not a true airspeed",)
        )
        with_temperature = mach | {"temperature": Input(-40, "degC", "assumed", "Invented cold day")}
        self.assertEqual(audit(pair(b_changes=with_temperature), VARIED).problems, ())
        volume = {"usable_fuel": given(12500, "L")}
        problems = audit(pair(b_changes=volume), VARIED).problems
        self.assertIn("B: fuel_density missing; needed because usable fuel is a volume", problems)
        self.assertIn("usable_fuel: mass and volume cannot be compared without a fuel density", problems)
        dense = volume | {"fuel_density": given("0.8", "kg/L")}
        self.assertEqual(audit(pair(b_changes=dense), VARIED).problems, ())


class Units(unittest.TestCase):
    def test_wrong_dimension(self) -> None:
        problems = audit(pair(b_changes={"altitude": given(300, "kg")}), VARIED).problems
        self.assertEqual(problems, ("B: altitude has unit 'kg'; expected one of ft, m, ft PA, FL",))
        self.assertIn("B: altitude has unit ['FL']; expected one of ft, m, ft PA, FL",
                      audit(pair(b_changes={"altitude": given(300, ["FL"])}), VARIED).problems)

    def test_exact_conversions_agree(self) -> None:
        # 50 t = 50000 kg, 100 kt = 185.2 km/h, 4 h = 14400 s exactly.
        same = {
            "initial_mass": given(50, "t"),
            "speed_schedule": given("185.2", "km/h TAS"),
            "duration": given(14400, "s"),
        }
        result = audit({"A": A | {"speed_schedule": given(100, "kt TAS")}, "B": A | same}, ())
        self.assertEqual(result.problems, ())
        self.assertEqual(len(result.notes), 3)
        self.assertEqual(fuel.LB * 2204, Fraction("999.71758348"))
        self.assertEqual(fuel.UNITS["usable_fuel"]["USgal"][1], Fraction("3.785411784"))

    def test_pound_kilogram_mixups(self) -> None:
        message = "B: usable fuel is not less than initial mass; check the units"
        heavy = {"initial_mass": given(20000, "kg"), "usable_fuel": given(30000, "kg")}
        self.assertIn(message, audit(pair(b_changes=heavy), VARIED).problems)
        light = heavy | {"usable_fuel": given(30000, "lb")}  # 13 607.7711 kg
        self.assertNotIn(message, audit(pair(b_changes=light), VARIED).problems)
        equal = {"initial_mass": given(10000, "kg")}  # no empty mass left
        self.assertIn(message, audit(pair(b_changes=equal), VARIED).problems)
        # 110231 lb is 49 999.94053747 kg, so the masses differ although they look the same.
        self.assertEqual(110231 * fuel.LB, Fraction("49999.94053747"))
        nearly = {"initial_mass": given(110231, "lb")}
        self.assertEqual(
            audit(pair(b_changes=nearly), VARIED).problems,
            ("initial_mass: differs between A and B but is not declared varied",),
        )

    def test_incomparable_kinds(self) -> None:
        problems = audit(pair(b_changes={"altitude": given(30000, "ft")}), VARIED).problems
        self.assertEqual(problems, ("altitude: pressure altitude and height cannot be compared without "
                                    "a pressure setting and a temperature profile",))
        self.assertTrue(audit(pair(b_changes={"altitude": given(30000, "ft PA")}), VARIED).complete)
        bridges = {
            ("speed_schedule", given("0.6", "Mach")): "true airspeed and Mach number cannot be compared "
            "without a static air temperature",
            ("speed_schedule", given(250, "kt CAS")): "true airspeed and calibrated airspeed cannot be "
            "compared without a pressure altitude and a temperature",
            ("temperature", given(-5, "ISA+K")): "temperature and ISA deviation cannot be compared without "
            "the standard atmosphere at a stated pressure altitude",
        }
        cold = {"temperature": given(230, "K")}
        for (name, item), text in bridges.items():
            with self.subTest(name=name, unit=item.unit):
                scenarios = {"A": A | cold | {"speed_schedule": given(400, "kt TAS")}, "B": A | cold | {name: item}}
                self.assertIn(f"{name}: {text}", audit(scenarios, ()).problems)
        varied = audit(pair(b_changes={"altitude": given(30000, "ft")}), (*VARIED, "altitude"))
        self.assertTrue(varied.complete)
        model = {"burn_model": Input("invented-linear-1", "model", "assumed", "Invented model card")}
        self.assertTrue(audit(pair(b_changes=model), VARIED).complete)
        self.assertIn(
            "burn_model: fuel flow and named model cannot be compared without the named model's equations",
            audit(pair(b_changes=model), ("speed_schedule",)).problems,
        )


class Equivalences(unittest.TestCase):
    """Independent check of each conversion: pairs that are equal by the unit definitions."""

    def test_equal_pairs_pass_and_near_pairs_fail(self) -> None:
        pairs = {
            "altitude": (given(1000, "ft"), given("304.8", "m")),
            "winds": (given(36, "kt"), given("18.52", "m/s")),
            "burn_model": (given("45359.237", "kg/h"), given(100000, "lb/h")),
            "temperature": (given("273.15", "K"), given(0, "degC")),
            "duration": (given(2, "h"), given(7200, "s")),
            "initial_mass": (given(50, "t"), given(50000, "kg")),
        }
        for name, (left, right) in pairs.items():
            with self.subTest(name=name):
                result = audit({"A": A | {name: left}, "B": A | {name: right}}, ())
                self.assertEqual(result.problems, ())
                nudged = right._replace(value=Fraction(str(right.value)) + Fraction(1, 1000))
                differs = audit({"A": A | {name: left}, "B": A | {name: nudged}}, ()).problems
                self.assertEqual(differs, (f"{name}: differs between A and B but is not declared varied",))

    def test_density_units(self) -> None:
        # 1000 US gal at 6.7 lb/US gal is exactly 6700 lb.
        gallons = {"usable_fuel": given(1000, "USgal"), "fuel_density": given("6.7", "lb/USgal")}
        pounds = {"usable_fuel": given(6700, "lb")}
        self.assertEqual(audit({"A": A | gallons, "B": A | pounds}, ()).problems, ())
        litres = {"usable_fuel": given(1000, "L"), "fuel_density": given("0.8", "kg/L")}
        self.assertEqual(audit({"A": A | litres, "B": A | {"usable_fuel": given(800, "kg")}}, ()).problems, ())


class PressureAltitude(unittest.TestCase):
    def test_calibrated_airspeed_needs_pressure_altitude_and_temperature(self) -> None:
        cas = {"speed_schedule": given(280, "kt CAS")}
        problems = audit(pair(b_changes=cas), VARIED).problems
        self.assertEqual(problems, ("B: temperature missing; needed because the speed is not a true airspeed",))
        geometric = cas | {"altitude": given(30000, "ft"), "temperature": given(-40, "degC")}
        problems = audit(pair(b_changes=geometric), (*VARIED, "altitude")).problems
        self.assertEqual(problems, ("B: altitude must be a pressure altitude (FL or ft PA) to interpret "
                                    "calibrated airspeed",))
        fixed = geometric | {"altitude": given(30000, "ft PA")}
        self.assertTrue(audit(pair(b_changes=fixed), (*VARIED, "altitude")).complete)

    def test_isa_deviation_needs_pressure_altitude(self) -> None:
        mach = {"speed_schedule": given("0.8", "Mach"), "temperature": given(5, "ISA+K"),
                "altitude": given(9000, "m")}
        problems = audit(pair(b_changes=mach), (*VARIED, "altitude")).problems
        self.assertEqual(problems, ("B: altitude must be a pressure altitude (FL or ft PA) to interpret "
                                    "an ISA deviation",))
        self.assertTrue(audit(pair(b_changes=mach | {"altitude": given(300, "FL")}), VARIED).complete)


class Comparison(unittest.TestCase):
    def test_undeclared_difference(self) -> None:
        headwind = {"winds": Input(-20, "kt", "assumed", "Invented headwind")}
        self.assertEqual(
            audit(pair(b_changes=headwind), VARIED).problems,
            ("winds: differs between A and B but is not declared varied",),
        )
        self.assertTrue(audit(pair(b_changes=headwind), (*VARIED, "winds")).complete)

    def test_optional_input_in_one_scenario(self) -> None:
        result = audit(pair(a_changes={"temperature": given(-40, "degC")}), VARIED)
        self.assertTrue(result.complete)
        self.assertIn("temperature: given only in A", result.notes)

    def test_model_names_compare_after_trimming(self) -> None:
        a = {"burn_model": Input("invented-1", "model", "assumed", "Invented model card")}
        b = {"burn_model": Input(" invented-1 ", "model", "assumed", "Invented model card")}
        self.assertTrue(audit({"A": A | a, "B": A | b}, ()).complete)
        other = {"burn_model": Input("invented-2", "model", "assumed", "Invented model card")}
        self.assertFalse(audit({"A": A | a, "B": A | other}, ()).complete)

    def test_declared_but_identical(self) -> None:
        result = audit(fuel.SCENARIOS, (*VARIED, "altitude"))
        self.assertTrue(result.complete)
        self.assertIn("altitude: declared varied but identical", result.notes)


class Labels(unittest.TestCase):
    def test_provenance_must_be_stated(self) -> None:
        cases = {
            "no status": Input(4, "h", "", "Invented brief"),
            "unknown status": Input(4, "h", "estimated", "Invented brief"),
            "assumed without reason": Input(4, "h", "assumed", " "),
            "basis not text": Input(4, "h", "supplied", None),
        }
        for name, item in cases.items():
            with self.subTest(name=name):
                result = audit(pair(b_changes={"duration": item}), VARIED)
                self.assertFalse(result.complete)
                self.assertIn("B: duration does not say whether it is supplied", result.problems[0])

    def test_invalid_values(self) -> None:
        cases = {
            "float": ({"duration": given(4.0, "h")}, "not an exact number"),
            "text": ({"duration": given("four", "h")}, "not an exact number"),
            "zero": ({"duration": given(0, "h")}, "must be positive"),
            "negative mass": ({"initial_mass": given(-1, "kg")}, "must be positive"),
            "below absolute zero": ({"temperature": given(-300, "degC")}, "above absolute zero"),
            "bool": ({"duration": given(True, "h")}, "not an exact number"),
            "infinite": ({"duration": given(Decimal("Infinity"), "h")}, "not an exact number"),
            "ratio": ({"duration": given("8/2", "h")}, "not an exact number"),
            "zero density": ({"usable_fuel": given(12500, "L"), "fuel_density": given(0, "kg/L")},
                             "must be positive"),
            "empty model": ({"burn_model": given(" ", "model")}, "names no model"),
        }
        for name, (changes, message) in cases.items():
            with self.subTest(name=name):
                problems = audit(pair(b_changes=changes), VARIED).problems
                self.assertTrue(any(message in p for p in problems), problems)
        self.assertTrue(audit(pair(b_changes={"temperature": given(-5, "ISA+K")}), VARIED).complete)

    def test_huge_exponents_are_refused_quickly(self) -> None:
        started = time.monotonic()
        for value in ("1e99999", "1e-99999", Decimal("1e999999999"), Decimal("1e-999999999")):
            with self.subTest(value=value):
                problems = audit(pair(b_changes={"winds": given(value, "kt")}), VARIED).problems
                self.assertIn(f"B: winds value {value!r} is not an exact number", problems)
        self.assertLess(time.monotonic() - started, 2)
        self.assertTrue(audit(pair(b_changes={"duration": given("1.44e4", "s")}), VARIED).complete)

    def test_structure(self) -> None:
        with self.assertRaisesRegex(ValueError, "exactly two"):
            audit({"A": A}, VARIED)
        with self.assertRaisesRegex(ValueError, "exactly two"):
            audit({"A": A, "B": B, "C": B}, VARIED)
        with self.assertRaises(TypeError):
            audit([("A", A), ("B", B)], VARIED)
        with self.assertRaises(TypeError):
            audit({"A": A, "B": B | {"burn_modle": (2000, "kg/h")}}, VARIED)
        with self.assertRaises(ValueError):
            audit(fuel.SCENARIOS, ("range",))
        with self.assertRaises(TypeError):
            audit({"A": A, "B": A | {"duration": (4, "h")}}, VARIED)
        with self.assertRaises(TypeError):
            audit({"A": A, "B": [("duration", 4)]}, VARIED)


if __name__ == "__main__":
    unittest.main()
