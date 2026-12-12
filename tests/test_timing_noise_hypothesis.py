"""Invented summaries in microseconds, with no external data dependencies."""

import unittest
from importlib import import_module
from math import erf, inf, nan, sqrt

method = import_module("methods.timing-noise-hypothesis.percentiles")


class TimingNoiseTests(unittest.TestCase):
    def test_invert_with_the_forward_cdf(self) -> None:
        out = method.check(7, 20, 26, definition="magnitude", tolerance_us=0.5)
        for q, p in ((7, 0.5), (out.predicted_p95_us, 0.95), (out.predicted_p99_us, 0.99)):
            self.assertAlmostEqual(erf(q / (sqrt(2) * out.sigma_us)), p, places=13)
        self.assertTrue(out.jointly_compatible)

    def test_tail_mismatch_cannot_change_predictions(self) -> None:
        ok = method.check(7, 20, 26, definition="magnitude", tolerance_us=0.5)
        bad = method.check(7, 20, 36, definition="magnitude", tolerance_us=0.5)
        self.assertEqual(ok.sigma_us, bad.sigma_us)
        self.assertEqual(ok.predicted_p95_us, bad.predicted_p95_us)
        self.assertEqual(ok.predicted_p99_us, bad.predicted_p99_us)
        self.assertTrue(bad.p95_compatible)
        self.assertFalse(bad.p99_compatible)
        self.assertFalse(bad.jointly_compatible)

    def test_separate_intersections_can_require_incompatible_scales(self) -> None:
        out = method.check(7, 19, 27, definition="magnitude", tolerance_us=0.5)
        self.assertTrue(out.p95_compatible)
        self.assertTrue(out.p99_compatible)
        self.assertFalse(out.jointly_compatible)

    def test_tolerance_is_half_width_and_includes_contact(self) -> None:
        # The median interval ends at scale 10 and the p95 interval starts there.
        median = 10 * 0.6744897501960817 - 0.5
        p95 = 10 * 1.959963984540054 + 0.5
        check = method.check
        self.assertTrue(
            check(median, p95, 26, definition="magnitude", tolerance_us=0.5).jointly_compatible
        )
        self.assertFalse(
            check(median, p95, 26, definition="magnitude", tolerance_us=0.49).jointly_compatible
        )

    def test_unknown_or_signed_definition_has_no_magnitude_fit(self) -> None:
        for kind in ("unspecified", "signed", ""):
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                method.check(7, 20, 26, definition=kind, tolerance_us=0.5)

    def test_reject_invalid_summary(self) -> None:
        for med, p95, p99, tol in (
            (True, 20, 26, 0.5),
            (0, 20, 26, 0.5),
            (7, 6, 26, 0.5),
            (7, 26, 20, 0.5),
            (7, 20, inf, 0.5),
            (7, nan, 26, 0.5),
            (7, 20, 26, -0.5),
            (7, 20, 26, False),
        ):
            with self.subTest(inputs=(med, p95, p99, tol)), self.assertRaises(ValueError):
                method.check(med, p95, p99, definition="magnitude", tolerance_us=tol)
