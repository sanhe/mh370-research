"""Only invented vectors in an arbitrary local frame."""

import unittest
from importlib import import_module
from math import inf, nan

drift = import_module("methods.reverse-drift-control.drift")
TOLERANCE_M = 1e-8


class ReverseDriftTests(unittest.TestCase):
    def test_paired_trials_at_three_wind_speeds(self) -> None:
        # 12 x 900 s. Unit direction (-3/5, 4/5). Response of 0.01.
        for speed, metres in ((1, 108), (3, 324), (7, 756)):
            for response in (0.0, 0.01):
                with self.subTest(speed=speed, response=response):
                    trial = drift.simulate(
                        start_m=(80, -70),
                        current_m_s=(0.2, -0.1),
                        wind_m_s=(-0.6 * speed, 0.8 * speed),
                        response=response,
                        step_s=900,
                        steps=12,
                    )
                    expected = metres if response else 0
                    dx, dy = -0.6 * expected, 0.8 * expected
                    self.assertAlmostEqual(trial.endpoint_m[0], 2240 + dx, delta=TOLERANCE_M)
                    self.assertAlmostEqual(trial.endpoint_m[1], -1150 + dy, delta=TOLERANCE_M)
                    self.assertAlmostEqual(trial.recovered_m[0], 80 + dx, delta=TOLERANCE_M)
                    self.assertAlmostEqual(trial.recovered_m[1], -70 + dy, delta=TOLERANCE_M)
                    self.assertAlmostEqual(trial.distance_m, expected, delta=TOLERANCE_M)

    def test_shift_and_step_partition_do_not_change_error(self) -> None:
        # A reversal that added rather than subtracted current would fail.
        for start, current, n in (((0, 0), (0, 0), 1), ((20, -40), (-0.3, 0.5), 10)):
            trial = drift.simulate(
                start_m=start,
                current_m_s=current,
                wind_m_s=(4, -3),
                response=0.005,
                step_s=1000 / n,
                steps=n,
            )
            self.assertAlmostEqual(trial.error_m[0], 20, delta=TOLERANCE_M)
            self.assertAlmostEqual(trial.error_m[1], -15, delta=TOLERANCE_M)

    def test_zero_wind_retraces_current(self) -> None:
        trial = drift.simulate(
            start_m=(-80, 55),
            current_m_s=(-0.1, 0.2),
            wind_m_s=(0, 0),
            response=0.5,
            step_s=45,
            steps=100,
        )
        self.assertLessEqual(trial.distance_m, TOLERANCE_M)

    def test_invalid_steps_units_and_vectors(self) -> None:
        options = dict(
            start_m=(0, 0), current_m_s=(0, 1), wind_m_s=(-1, 2), response=0.05, step_s=2, steps=3
        )
        for key, value in (
            ("steps", 0),
            ("steps", True),
            ("steps", 101),
            ("step_s", -1),
            ("step_s", nan),
            ("response", True),
            ("response", 1.01),
            ("response", -0.1),
            ("start_m", (0,)),
            ("current_m_s", (inf, 0)),
            ("wind_m_s", (1, nan)),
            ("step_s", 10**400),
            ("current_m_s", (1e308, 1)),
        ):
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                drift.simulate(**{**options, key: value})
