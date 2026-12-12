"""Analytic and cell-level checks for the synthetic slope control."""

import unittest
from importlib import import_module

slope = import_module("methods.bathy-gap-control.slope")


class BathyGapControlTests(unittest.TestCase):
    def test_intact_interior_matches_plane(self) -> None:
        angles = slope.slopes(slope.plane())
        self.assertEqual(set(angles), {(r, c) for r in range(1, 8) for c in range(1, 8)})
        for angle in angles.values():
            self.assertAlmostEqual(angle, 11.309932474020215, delta=1e-10)

    def test_mask_excludes_strip_and_adjacent_columns(self) -> None:
        grid = slope.remove_strip(slope.plane())
        self.assertTrue(all(row[3:6] == [None] * 3 for row in grid))
        self.assertEqual(set(slope.slopes(grid)), {(r, c) for r in range(1, 8) for c in (1, 7)})
        count, error = slope.summarize(grid)
        self.assertEqual(count, 14)
        self.assertLessEqual(error, slope.TOLERANCE_DEG)

    def test_isolated_hole_invalidates_only_axial_cross(self) -> None:
        grid = slope.plane()
        before = set(slope.slopes(grid))
        grid[4][4] = None
        self.assertEqual(before - set(slope.slopes(grid)), {(4, 4), (3, 4), (5, 4), (4, 3), (4, 5)})

    def test_measured_zero_is_valid(self) -> None:
        grid = slope.plane(offset_m=-4.4)
        self.assertAlmostEqual(grid[1][1], 0.0, delta=1e-12)
        grid[1][1] = 0.0
        count, error = slope.summarize(grid)
        self.assertEqual(count, 49)
        self.assertLessEqual(error, slope.TOLERANCE_DEG)

    def test_zero_fill_creates_steep_edges_and_flat_centre(self) -> None:
        grid = slope.remove_strip(slope.plane())
        filled = slope.fill_zero(grid)
        angles = slope.slopes(filled)
        self.assertEqual(len(angles), 49)
        for row in range(1, 8):
            for col in (2, 3, 5, 6):
                self.assertGreater(angles[row, col], 89.0)
            self.assertEqual(angles[row, 4], 0.0)
        for cell, angle in slope.slopes(grid).items():
            self.assertEqual(angles[cell], angle)
        self.assertAlmostEqual(slope.summarize(filled)[1], 78.24, delta=0.01)
