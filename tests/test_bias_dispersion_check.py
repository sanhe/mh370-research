"""Exact sample variances for invented timing biases in microseconds."""

import unittest
from fractions import Fraction
from importlib import import_module

compare = import_module("methods.bias-dispersion-check.dispersion").compare


class BiasDispersionTests(unittest.TestCase):
    def test_constant_messages_still_form_pairs(self) -> None:
        result = compare([7] * 17)
        self.assertEqual(result.pair_count, 136)
        self.assertEqual(result.direct_us2, 0)
        self.assertEqual(result.pairwise_us2, 0)

    def test_two_messages_use_the_sample_denominator(self) -> None:
        self.assertEqual(compare([-2, 1]), (Fraction(9, 2), Fraction(9, 2), 1))

    def test_repeated_values_keep_their_weight(self) -> None:
        # The three squared differences are 0, 4 and 4.
        result = compare([-1, -1, 1])
        self.assertEqual(result.pair_count, 3)
        self.assertEqual(result.direct_us2, Fraction(4, 3))
        self.assertEqual(result.pairwise_us2, Fraction(4, 3))

    def test_permutation_and_common_offset_preserve_variance(self) -> None:
        expected = (Fraction(49, 4), Fraction(49, 4), 6)
        self.assertEqual(compare([-3, -1, 2, 5]), expected)
        self.assertEqual(compare(10**20 + x for x in [5, 2, -3, -1]), expected)

    def test_too_few_messages(self) -> None:
        for values in ([], [4]):
            with self.subTest(values=values), self.assertRaises(ValueError):
                compare(values)

    def test_reject_inexact_or_boolean_inputs(self) -> None:
        for value in (1.0, False, "2"):
            with self.subTest(value=value), self.assertRaises(TypeError):
                compare([1, value])
