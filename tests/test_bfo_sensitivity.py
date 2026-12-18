"""Invented BFO tables. No row describes a real flight, position or measurement."""

import unittest
from collections.abc import Callable
from decimal import Decimal
from fractions import Fraction
from importlib import import_module
from itertools import product

bfo = import_module("methods.bfo-sensitivity.sensitivity")
Row = bfo.Row
Table = bfo.Table
TableError = bfo.TableError
TRACK = bfo.TRACK
LAT = bfo.LATITUDE

F = Fraction


def table(
    response: Callable[[Fraction, Fraction], Fraction],
    points: list[tuple[int, int]],
    resolution: int | str = 0,
) -> object:
    """Tabulate an invented response, rounded to the nearest multiple of the resolution."""
    q = F(resolution)
    rows = []
    for track, lat in points:
        value = response(F(track) % 360, F(lat))  # direction is periodic
        if q:
            value = round(value / q) * q
        rows.append(Row({TRACK: track, LAT: lat, "alt_ft": 30000}, value))
    return Table(tuple(rows), resolution)


def at(track: int, lat: int) -> dict[str, int]:
    return {TRACK: track, LAT: lat, "alt_ft": 30000}


def linear(a: Fraction, b: Fraction, c: Fraction | int = 200) -> Callable[[Fraction, Fraction], Fraction]:
    return lambda t, p: c + a * (t - 20) + b * (p - 5)


CROSS = [(20, 5), (21, 5), (19, 5), (20, 6), (20, 4)]


class AnalyticChecks(unittest.TestCase):
    def test_linear_response_is_recovered_exactly(self) -> None:
        response = linear(F(12, 5), F(-33, 5))
        result = bfo.slopes(table(response, CROSS), at(20, 5))
        self.assertEqual(result[TRACK].hz_per_deg, F(12, 5))
        self.assertEqual(result[LAT].hz_per_deg, F(-33, 5))
        self.assertEqual({r.kind for r in result.values()}, {"central"})
        self.assertEqual({r.rounding_bound for r in result.values()}, {0})
        # Every stencil is exact on a linear response, whatever the steps.
        sparse = table(response, [(20, 5), (23, 5), (18, 5), (20, 7)])
        self.assertEqual(bfo.slope(sparse, at(20, 5), TRACK).hz_per_deg, F(12, 5))
        self.assertEqual(bfo.slope(sparse, at(20, 5), TRACK).kind, "two-sided, unequal steps")
        self.assertEqual(bfo.slope(sparse, at(20, 5), LAT).hz_per_deg, F(-33, 5))

    def test_quadratic_shows_truncation_that_rounding_bound_omits(self) -> None:
        # f = t²/20 has f′(40) = 4 and f″ = 1/10.
        def response(t: Fraction, p: Fraction) -> Fraction:
            return t * t / 20

        full = table(response, [(40, 0), (41, 0), (39, 0)])
        self.assertEqual(bfo.slope(full, at(40, 0), TRACK).hz_per_deg, 4)
        one_sided = bfo.slope(table(response, [(40, 0), (41, 0)]), at(40, 0), TRACK)
        self.assertEqual(one_sided.kind, "one-sided forward")
        # Error h·f″/2 = 1/20 although the rounding bound is zero.
        self.assertEqual(one_sided.hz_per_deg - 4, F(1, 20))
        self.assertEqual(one_sided.rounding_bound, 0)
        # The unequal-step stencil is second order, so it is exact on a quadratic.
        uneven = bfo.slope(table(response, [(40, 0), (41, 0), (38, 0)]), at(40, 0), TRACK)
        self.assertEqual(uneven.hz_per_deg, 4)


def perturbed(rows: object, signs: tuple[int, ...], q: Fraction) -> object:
    """Move every exact value by ±q/2, the worst a nearest rounding can do."""
    moved = tuple(Row(r.inputs, F(r.bfo_hz) + sign * q / 2) for r, sign in zip(rows.rows, signs, strict=True))
    return Table(moved, 0)


class RoundingChecks(unittest.TestCase):
    CASES = {
        "central": ([(20, 5), (21, 5), (19, 5)], F(1, 2)),
        "two-sided, unequal steps": ([(20, 5), (21, 5), (18, 5)], F(2, 3)),
        "one-sided forward": ([(20, 5), (21, 5)], F(1)),
        "one-sided backward": ([(20, 5), (19, 5)], F(1)),
    }

    def test_bounds_match_black_box_worst_case(self) -> None:
        # Independent of the stencil formulas: perturb an exact table at every corner
        # of the rounding box and rerun the method itself.
        q = F(1)
        exact_line = linear(F(7, 3), F(0))
        for kind, (points, expected) in self.CASES.items():
            with self.subTest(kind=kind):
                rounded = bfo.slope(table(exact_line, points, 1), at(20, 5), TRACK)
                self.assertEqual((rounded.kind, rounded.rounding_bound), (kind, expected))
                exact_table = table(exact_line, points)
                worst = max(
                    abs(bfo.slope(perturbed(exact_table, signs, q), at(20, 5), TRACK).hz_per_deg - F(7, 3))
                    for signs in product((-1, 1), repeat=len(points))
                )
                self.assertEqual(worst, expected)
        pair = table(exact_line, [(20, 5), (24, 5)])
        worst = max(
            abs(bfo.secant(perturbed(pair, signs, q), at(20, 5), at(24, 5), TRACK).hz_per_deg - F(7, 3))
            for signs in product((-1, 1), repeat=2)
        )
        self.assertEqual(worst, F(1, 4))
        self.assertEqual(bfo.secant(table(exact_line, [(20, 5), (24, 5)], 1), at(20, 5), at(24, 5),
                                    TRACK).rounding_bound, F(1, 4))

    def test_bound_holds_and_is_nearly_attained(self) -> None:
        worst = dict.fromkeys(self.CASES, F(0))
        for slope_tenths, offset_tenths in product(range(-60, 61, 7), range(10)):
            truth = F(slope_tenths, 10) + F(1, 100)
            response = linear(truth, F(0), F(offset_tenths, 10))
            for points, _ in self.CASES.values():
                result = bfo.slope(table(response, points, 1), at(20, 5), TRACK)
                error = abs(result.hz_per_deg - truth)
                self.assertLessEqual(error, result.rounding_bound)
                worst[result.kind] = max(worst[result.kind], error / result.rounding_bound)
        for kind in ("central", "one-sided forward", "one-sided backward"):
            self.assertGreater(worst[kind], F(9, 10), kind)
        self.assertGreater(worst["two-sided, unequal steps"], F(1, 2))

    def test_slope_equal_to_bound_has_no_sign(self) -> None:
        edge = bfo.slope(Table((Row(at(20, 5), 100), Row(at(21, 5), 101)), 1), at(20, 5), TRACK)
        self.assertEqual((edge.hz_per_deg, edge.rounding_bound, edge.sign), (1, 1, "undetermined"))
        clear = bfo.slope(Table((Row(at(20, 5), 100), Row(at(21, 5), 102)), 1), at(20, 5), TRACK)
        self.assertEqual(clear.sign, "positive")

    def test_coarser_rounding_and_sign(self) -> None:
        # 0.3 Hz/deg rounded to 1 Hz with 1° steps cannot fix the sign.
        weak = bfo.slope(table(linear(F(3, 10), F(0)), CROSS, 1), at(20, 5), TRACK)
        self.assertEqual(weak.sign, "undetermined")
        # A 5° step shrinks the bound to 0.1 Hz/deg.
        wide = bfo.slope(table(linear(F(3, 10), F(0)), [(20, 5), (25, 5), (15, 5)], 1), at(20, 5), TRACK)
        self.assertEqual(wide.rounding_bound, F(1, 10))
        self.assertEqual(wide.sign, "positive")
        decimal = bfo.slope(table(linear(F(3, 10), F(0)), CROSS, "0.1"), at(20, 5), TRACK)
        self.assertEqual(decimal.hz_per_deg, F(3, 10))
        self.assertEqual(decimal.rounding_bound, F(1, 20))


class NeighbourChecks(unittest.TestCase):
    def test_missing_neighbour_is_labelled(self) -> None:
        response = linear(F(2), F(-5))
        backward = bfo.slope(table(response, [(20, 5), (19, 5), (20, 6)], 1), at(20, 5), TRACK)
        self.assertEqual((backward.kind, backward.steps_deg), ("one-sided backward", (F(-1),)))
        self.assertEqual(backward.rounding_bound, 1)
        self.assertEqual(backward.hz_per_deg, 2)
        none = bfo.slope(table(response, [(20, 5), (20, 6)], 1), at(20, 5), TRACK)
        self.assertIsNone(none.hz_per_deg)
        self.assertEqual(none.sign, "unavailable")
        self.assertIn("no neighbour", none.kind)

    def test_nearest_neighbour_wins(self) -> None:
        response = lambda t, p: t * t  # noqa: E731
        result = bfo.slope(table(response, [(20, 5), (17, 5), (22, 5), (19, 5), (21, 5)]), at(20, 5), TRACK)
        self.assertEqual(result.steps_deg, (F(-1), F(1)))
        self.assertEqual(result.hz_per_deg, 40)

    def test_track_wraps_through_north(self) -> None:
        def response(t: Fraction, p: Fraction) -> Fraction:
            signed = (t + 180) % 360 - 180  # invented response linear in the signed angle
            return 50 + 3 * signed

        result = bfo.slope(table(response, [(0, 5), (359, 5), (1, 5)]), at(0, 5), TRACK)
        self.assertEqual((result.kind, result.hz_per_deg), ("central", 3))
        self.assertEqual(result.steps_deg, (F(-1), F(1)))
        # A naive difference would divide by 358°.
        self.assertEqual(bfo.step(TRACK, F(359), F(1)), 2)
        self.assertEqual(bfo.step(TRACK, F(1), F(359)), -2)
        self.assertEqual(bfo.step(LAT, F(-1), F(1)), 2)
        self.assertEqual(bfo.step(TRACK, "359.5", -340), F(41, 2))
        with self.assertRaises(ValueError):
            bfo.step(TRACK, 359.0, 1)
        with self.assertRaises(ValueError):
            bfo.step(LAT, 89, 91)

    def test_distant_neighbours_can_be_refused(self) -> None:
        points = [(20, 5), (21, 5), (10, 5)]
        loose = bfo.slope(table(linear(F(2), F(0)), points, 1), at(20, 5), TRACK)
        self.assertEqual(loose.kind, "two-sided, unequal steps")
        local = bfo.slope(table(linear(F(2), F(0)), points, 1), at(20, 5), TRACK, max_step_deg=5)
        self.assertEqual((local.kind, local.hz_per_deg), ("one-sided forward", 2))
        self.assertEqual(local.rejected, ("track_deg=10: step -10 deg exceeds max_step_deg",))
        with self.assertRaises(ValueError):
            bfo.slope(table(linear(F(2), F(0)), points, 1), at(20, 5), TRACK, max_step_deg=0)

    def test_half_turn_is_rejected(self) -> None:
        with self.assertRaisesRegex(TableError, "half-turn"):
            bfo.step(TRACK, F(10), F(190))
        result = bfo.slope(table(linear(F(1), F(0)), [(20, 5), (200, 5)]), at(20, 5), TRACK)
        self.assertIsNone(result.hz_per_deg)
        self.assertTrue(any("half-turn" in r for r in result.rejected))


class RepeatChecks(unittest.TestCase):
    def test_identical_repeats_merge(self) -> None:
        response = linear(F(2), F(0))
        points = [(20, 5), (21, 5), (19, 5), (380, 5), (21, 5)]
        result = bfo.slope(table(response, points, 1), at(20, 5), TRACK)
        self.assertEqual((result.kind, result.hz_per_deg), ("central", 2))
        self.assertEqual(bfo.slope(table(response, points, 1), at(-340, 5), TRACK), result)

    def test_contradictory_repeat_is_refused(self) -> None:
        rows = (Row(at(20, 5), 100), Row(at(21, 5), 101), Row(at(380, 5), 102))
        with self.assertRaisesRegex(TableError, "Repeated inputs"):
            bfo.slope(Table(rows, 1), at(20, 5), TRACK)

    def test_zero_step_is_refused(self) -> None:
        rows = (Row(at(20, 5), 100), Row(at(380, 5), 100), Row(at(20, 6), 90))
        with self.assertRaisesRegex(TableError, "zero"):
            bfo.secant(Table(rows, 1), at(20, 5), at(380, 5), TRACK)


class ConfoundingChecks(unittest.TestCase):
    def test_pairs_changing_two_inputs_are_refused(self) -> None:
        rows = (
            Row(at(20, 5), 100),
            Row(at(21, 6), 95),
            Row({TRACK: 19, LAT: 5, "alt_ft": 31000}, 99),
        )
        result = bfo.slope(Table(rows, 1), at(20, 5), TRACK)
        self.assertIsNone(result.hz_per_deg)
        self.assertEqual(len(result.rejected), 2)
        self.assertTrue(all("confounded" in r for r in result.rejected))
        with self.assertRaisesRegex(TableError, "Confounded pair: it changes latitude_deg"):
            bfo.secant(Table(rows, 1), at(20, 5), at(21, 6), TRACK)
        with self.assertRaisesRegex(TableError, "does not change latitude_deg"):
            bfo.secant(Table(rows, 1), at(20, 5), {TRACK: 19, LAT: 5, "alt_ft": 31000}, LAT)
        with self.assertRaisesRegex(TableError, "changes alt_ft, track_deg besides latitude_deg"):
            bfo.secant(Table(rows, 1), {TRACK: 19, LAT: 5, "alt_ft": 31000}, at(21, 6), LAT)

    def test_slopes_stay_separate(self) -> None:
        response = linear(F(2), F(-5))
        points = [(20, 5), (21, 5), (20, 6), (21, 6), (19, 4)]
        result = bfo.slopes(table(response, points), at(20, 5))
        self.assertEqual((result[TRACK].kind, result[TRACK].hz_per_deg), ("one-sided forward", 2))
        self.assertEqual((result[LAT].kind, result[LAT].hz_per_deg), ("one-sided forward", -5))
        self.assertEqual(len(result[TRACK].rejected), 2)

    def test_explicit_pair(self) -> None:
        rows = table(linear(F(2), F(-5)), CROSS, 1)
        pair = bfo.secant(rows, at(20, 5), at(20, 4), LAT)
        self.assertEqual((pair.hz_per_deg, pair.rounding_bound, pair.steps_deg), (-5, 1, (F(-1),)))


class InputChecks(unittest.TestCase):
    def test_example_matches_readme(self) -> None:
        result = bfo.slopes(bfo.EXAMPLE, bfo.BASE)
        self.assertEqual(
            str(result[TRACK]),
            "track_deg: +2 Hz/deg ± 0.5 from rounding (central; steps -1, +1 deg; sign positive)",
        )
        self.assertEqual(
            str(result[LAT]),
            "latitude_deg: -7 Hz/deg ± 1 from rounding (one-sided forward; steps +1 deg; sign negative)",
        )
        truth = {TRACK: F(12, 5), LAT: F(-33, 5)}
        for variable, estimate in result.items():
            self.assertLessEqual(abs(estimate.hz_per_deg - truth[variable]), estimate.rounding_bound)

    def test_invalid_tables(self) -> None:
        good = Row(at(20, 5), 100)
        odd = {TRACK: 20, LAT: 5, "alt_ft": "1e400"}
        cases = {
            "float": ((Row(at(20, 5), 100.0),), at(20, 5), "not float"),
            "bool": ((Row({TRACK: True, LAT: 5, "alt_ft": 1}, 100),), {TRACK: True, LAT: 5, "alt_ft": 1},
                     "not bool"),
            "nan": ((Row(at(20, 5), "nan"),), at(20, 5), "plain decimal"),
            "infinite": ((Row(at(20, 5), Decimal("Infinity")),), at(20, 5), "not a finite number"),
            "ratio string": ((Row(at(20, 5), "1/3"),), at(20, 5), "plain decimal"),
            "underscore": ((Row(at(20, 5), "1_000"),), at(20, 5), "plain decimal"),
            "spaces": ((Row(at(20, 5), " 5"),), at(20, 5), "plain decimal"),
            "unicode digit": ((Row(at(20, 5), "\u0663"),), at(20, 5), "plain decimal"),
            "huge exponent": ((Row(at(20, 5), "1e99999"),), at(20, 5), "plain decimal"),
            "huge Decimal": ((Row(at(20, 5), Decimal("1e-999999999")),), at(20, 5), "too large"),
            "latitude": ((Row(at(20, 91), 100),), at(20, 91), "between -90 and 90"),
            "off grid": ((Row(at(20, 5), "100.5"),), at(20, 5), "not a multiple"),
            "missing input": ((good, Row({TRACK: 21, LAT: 5}, 101)), at(20, 5), "same inputs"),
            "no latitude": ((Row({TRACK: 21, "alt_ft": 1}, 101),), at(20, 5), "must give"),
            "name type": ((Row({TRACK: 20, LAT: 5, 7: 1}, 100),), at(20, 5), "map input names"),
            "no mapping": ((Row(None, 100),), at(20, 5), "map input names"),
            "empty": ((), at(20, 5), "empty"),
        }
        for name, (rows, base, message) in cases.items():
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, message):
                bfo.slope(Table(rows, 1), base, TRACK)
        with self.assertRaisesRegex(ValueError, "negative"):
            bfo.slope(Table((good,), -1), at(20, 5), TRACK)
        with self.assertRaisesRegex(TableError, "not a row"):
            bfo.slope(Table((good,), 1), at(20, 6), TRACK)
        with self.assertRaisesRegex(ValueError, "Choose"):
            bfo.slope(Table((good,), 1), at(20, 5), "altitude")
        # Huge but exact values are reported without overflow.
        huge = bfo.slope(Table((good, Row(odd | {TRACK: 21}, 101)), 1), at(20, 5), TRACK)
        self.assertIn("confounded", huge.rejected[0])
        with self.assertRaisesRegex(TableError, "Repeated inputs"):
            bfo.slope(Table((Row(odd, "1e400"), Row(odd, "2e400")), 1), odd, TRACK)

if __name__ == "__main__":
    unittest.main()
