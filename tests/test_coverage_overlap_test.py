"""All inputs are invented rectangles in local metres."""

import unittest
from importlib import import_module

overlap = import_module("methods.coverage-overlap-test.overlap")
rectangle = overlap.rectangle
Pass = overlap.Pass
measure = overlap.measure


class CoverageOverlapTests(unittest.TestCase):
    def setUp(self) -> None:
        self.first = Pass(rectangle(0, 0, 10, 4))
        self.second = Pass(rectangle(6, 0, 16, 4))

    def test_disjoint_and_shared_edge(self) -> None:
        for start in (10, 12):
            other = Pass(rectangle(start, 0, start + 10, 4))
            self.assertEqual(measure([self.first, other]), (80, 80, 80, 0, 0))

    def test_partial_and_coincident(self) -> None:
        # The intersection is 4 m by 4 m, so the union is 40 + 40 - 16.
        self.assertEqual(measure([self.first, self.second]), (80, 80, 64, 16, 0))
        self.assertEqual(measure([self.first] * 2), (80, 80, 40, 40, 0))
        self.assertEqual(measure([self.first] * 3), (120, 120, 40, 40, 0))

    def test_mask_is_local_to_a_pass(self) -> None:
        masked = Pass(self.first.footprint, rectangle(6, 0, 8, 4))
        self.assertEqual(measure([masked]), (40, 32, 32, 0, 8))
        self.assertEqual(measure([masked, self.second]), (80, 72, 64, 8, 0))
        wider = Pass(self.first.footprint, rectangle(4, 0, 8, 4))
        self.assertEqual(measure([wider, self.second]), (80, 64, 56, 8, 8))

    def test_order_and_repeat_invariance(self) -> None:
        masked = Pass(self.first.footprint, rectangle(4, 0, 8, 4))
        pair = [masked, self.second]
        expected = measure(pair)
        self.assertEqual(measure(reversed(pair)), expected)
        for repeated in pair:
            result = measure([*pair, repeated])
            self.assertEqual(result.union_m2, expected.union_m2)
            self.assertEqual(result.unknown_m2, expected.unknown_m2)

    def test_empty_and_invalid_inputs(self) -> None:
        self.assertEqual(measure([]), (0, 0, 0, 0, 0))
        with self.assertRaises(ValueError):
            rectangle(0, 2, 4, 2)
        with self.assertRaises(ValueError):
            measure([Pass(self.first.footprint, rectangle(-1, 0, 1, 1))])
