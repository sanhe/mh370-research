"""Invented messages for the timing grid method."""

import io
import unittest
from contextlib import redirect_stdout
from importlib import import_module
from unittest.mock import patch

grid = import_module("methods.bto-quantisation.grid")


class GridTests(unittest.TestCase):
    def test_nonzero_origin_preserves_repeated_times_and_identical_rows(self) -> None:
        messages = [("12:00:00", 23), ("12:00:00", 14), ("12:00:00", 23)]
        checks = grid.check_grid(messages, origin_us=3, step_us=20)
        self.assertEqual(checks, [(1, "12:00:00", 0), (2, "12:00:00", 11), (3, "12:00:00", 0)])

    def test_below_origin_and_one_microsecond_grid(self) -> None:
        messages = [("a", -17), ("b", 2), ("c", 3)]
        for step, expected in ((20, [0, 19, 0]), (1, [0, 0, 0])):
            checks = grid.check_grid(messages, origin_us=3, step_us=step)
            self.assertEqual([c.remainder_us for c in checks], expected)

    def test_reject_invalid_units_and_step(self) -> None:
        for origin, step, bto in ((3, 0, 23), (3, -1, 23), (3, True, 23), (3.5, 2, 1), (3, 20, 2.5)):
            with self.subTest(step=step, bto=bto), self.assertRaises(ValueError):
                grid.check_grid([("a", bto)], origin_us=origin, step_us=step)

    def test_bad_csv_is_not_silently_truncated(self) -> None:
        for contents in (
            "utc,bto_us\n",
            "utc,bto_us,bto_us\nx,3,4\n",
            "utc,bto_us\nx,8.5\n",
            "utc,bto_us\nx,2\n\n",
        ):
            with self.subTest(contents=contents), self.assertRaises(ValueError):
                grid.read_messages(io.StringIO(contents))

    def test_command_reports_each_row_only(self) -> None:
        source = io.StringIO("bto_us,extra,utc\n23,77,a\n24,99,a\n")
        output = io.StringIO()
        with (
            patch("sys.stdin", source),
            patch("sys.argv", ["grid.py", "--step-us", "20", "--origin-us", "3"]),
            redirect_stdout(output),
        ):
            grid.main()
        self.assertEqual(output.getvalue(), "row,remainder_us\n1,0\n2,1\n")
