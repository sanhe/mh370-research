"""Invented area summaries. No figure describes a real survey."""

import unittest
from importlib import import_module

scope = import_module("methods.coverage-scope-audit.scope")
Bound = scope.Bound
Entry = scope.Entry
Relation = scope.Relation
ScopeError = scope.ScopeError
total = scope.total

A, B, C, D, E = scope.ENTRIES
DOCUMENTED = scope.EVIDENCE


def pair(a: str, b: str, kind: str, source: str = "Invented report 2, footprint table") -> dict:
    return {frozenset((a, b)): Relation(kind, source)}


class CoverageScopeAudit(unittest.TestCase):
    def test_strict_lower_bound_survives(self) -> None:
        self.assertEqual(str(total([A], {}).area), "> 100 km²")
        result = total([A, B], DOCUMENTED)
        self.assertEqual(result.area, Bound(150, True, None, False))
        self.assertEqual(str(result.area), "> 150 km²")
        self.assertEqual((result.first_month, result.last_month), (1, 12))
        same = total([A, Entry("A2", "imaged", 1, 6, ">=", 100)], pair("A", "A2", "same"))
        self.assertEqual(str(same.area), "> 100 km²")

    def test_two_documented_disjoint_footprints(self) -> None:
        with self.assertRaisesRegex(ScopeError, "unknown"):
            total([A, B], {})
        with self.assertRaises(ValueError):
            total([A, B], pair("A", "B", "disjoint", source=" "))
        self.assertEqual(total([B, A], DOCUMENTED), total([A, B], DOCUMENTED))

    def test_repeated_period(self) -> None:
        self.assertEqual(scope.repeated_periods([A, B, C, D]), [("B", "C")])
        evidence = DOCUMENTED | pair("A", "C", "disjoint")
        with self.assertRaisesRegex(ScopeError, r"unknown: B and C \(overlapping periods\)\."):
            total([A, B, C], evidence)
        # Documented as one footprint, the two statements narrow each other instead of adding.
        restated = evidence | pair("B", "C", "same")
        self.assertEqual(str(total([B, C], restated).area), "= 50 km²")
        self.assertEqual(str(total([A, B, C], restated).area), "> 150 km²")
        conflict = Entry("C", "imaged", 7, 12, ">", 60)
        with self.assertRaisesRegex(ScopeError, "contradict"):
            total([B, conflict], pair("B", "C", "same"))

    def test_scopes_stay_separate(self) -> None:
        with self.assertRaisesRegex(ScopeError, "separate"):
            total([A, D], pair("A", "D", "disjoint"))
        self.assertEqual(
            scope.audit(scope.ENTRIES, DOCUMENTED),
            {
                "planned": "<= 300 km²",
                "mapped": "= 900 km²",
                "imaged": "refused: Overlap unknown: A and C; B and C (overlapping periods). Refusing to add.",
            },
        )

    def test_upper_bounds_add(self) -> None:
        other = Entry("F", "planned", 1, 12, "<", 200)
        self.assertEqual(str(total([E, other], pair("E", "F", "disjoint")).area), "< 500 km²")
        mixed = Entry("G", "planned", 1, 12, ">", 20)
        self.assertEqual(str(total([E, mixed], pair("E", "G", "same")).area), "> 20 and <= 300 km²")

    def test_contradictory_relations(self) -> None:
        evidence = pair("B", "C", "same") | pair("C", "H", "same") | pair("B", "H", "disjoint")
        with self.assertRaisesRegex(ScopeError, "itself"):
            total([B, C, Entry("H", "imaged", 7, 12, "=", 50)], evidence)

    def test_invalid_entries(self) -> None:
        bad = [
            Entry("X", "searched", 1, 2, "=", 1),
            Entry("X", "imaged", 1, 2, "~", 1),
            Entry("X", "imaged", 3, 2, "=", 1),
            Entry("X", "imaged", 1, 2, "=", -1),
            Entry("X", "imaged", 1, 2, "=", 1.5),
        ]
        for entry in bad:
            with self.subTest(entry=entry), self.assertRaises(ValueError):
                total([entry], {})
        with self.assertRaises(ValueError):
            total([A, A], {})
        with self.assertRaises(ScopeError):
            total([], {})

    def test_strict_zero_upper_bound_is_impossible_even_before_aggregation(self) -> None:
        invalid = A._replace(sign="<", km2=0)
        for rows in ([invalid], [invalid, B], [B, invalid]):
            with self.subTest(rows=rows), self.assertRaises(ScopeError):
                total(rows, DOCUMENTED)
        self.assertIn("refused", scope.audit([invalid], {})["imaged"])
        zero = invalid._replace(sign="<=")
        self.assertEqual(str(total([zero], {}).area), "= 0 km²")
        self.assertEqual(str(total([zero, B], DOCUMENTED).area), "= 50 km²")
