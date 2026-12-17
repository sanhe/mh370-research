"""Invented sidescan pings: four pings of 64 one-metre slant-range samples."""

import math
import unittest
from importlib import import_module

label = import_module("methods.sonar-shadow-controls.label")
Crest = label.Crest
Geometry = label.Geometry
classify = label.classify
dark_patch = label.dark_patch
shadow_ranges = label.shadow_ranges

PINGS, SAMPLES = 4, 64
CREST = (Crest(21, 11.25),)


def cells(pings: range, samples: range) -> frozenset[tuple[int, int]]:
    return frozenset((p, s) for p in pings for s in samples)


class SonarShadowControls(unittest.TestCase):
    def setUp(self) -> None:
        self.geometry = Geometry(
            1.0, 45.0, dict.fromkeys(range(PINGS), 20.0), {0: (), 1: CREST, 2: CREST, 3: ()}
        )
        self.valid = [[True] * SAMPLES for _ in range(PINGS)]
        # Background 120, with the water column and near-nadir samples dark on every ping.
        self.display = [[10 if s < 28 else 120 for s in range(SAMPLES)] for _ in range(PINGS)]
        self.shadow = cells(range(1, 3), range(30, 51))
        for ping, sample in self.shadow:
            self.display[ping][sample] = 0

    def flags(self, missing: frozenset[tuple[int, int]]) -> list[list[bool]]:
        return [[(p, s) not in missing for s in range(SAMPLES)] for p in range(PINGS)]

    def test_shadow_geometry_matches_hand_calculation(self) -> None:
        # Hidden ground runs from 21 m to 21 × 20 / 8.75 = 48 m, slant 29 m to 52 m.
        self.assertEqual(shadow_ranges(20, CREST), [(29.0, 52.0)])
        length = 48 - 21
        self.assertAlmostEqual(length * 20 / (length + 21), 11.25)

    def test_three_labels(self) -> None:
        nadir = cells(range(PINGS), range(22, 28))
        self.assertEqual(classify(nadir, self.valid, self.geometry), "nadir")
        self.assertEqual(classify(self.shadow, self.valid, self.geometry), "shadow")
        dropout = cells(range(3, 4), range(40, 50))
        self.assertEqual(classify(dropout, self.flags(dropout), self.geometry), "gap")

    def test_identical_dark_patches_with_different_masks(self) -> None:
        # A shadow sample and a missing sample filled with zero look the same.
        dark = dark_patch(self.display, 64) - cells(range(PINGS), range(28))
        self.assertEqual(dark, self.shadow)
        self.assertEqual(classify(dark, self.valid, self.geometry), "shadow")
        self.assertEqual(classify(dark, self.flags(dark), self.geometry), "gap")
        self.assertEqual(classify(dark, None, self.geometry), "unknown")

    def test_unknown_when_metadata_cannot_resolve(self) -> None:
        unresolved = {
            "flat seabed beyond nadir": (cells(range(1), range(30, 51)), self.geometry),
            "relief unknown": (self.shadow, self.geometry._replace(relief={})),
            "altitude unknown": (self.shadow, self.geometry._replace(altitude_m={1: 20.0})),
            "spans nadir and shadow": (cells(range(1, 2), range(26, 33)), self.geometry),
        }
        for case, (patch, geometry) in unresolved.items():
            with self.subTest(case=case):
                self.assertEqual(classify(patch, self.valid, geometry), "unknown")
        partly_missing = cells(range(1, 2), range(30, 35))
        self.assertEqual(classify(self.shadow, self.flags(partly_missing), self.geometry), "unknown")

    def test_shadow_must_move_with_altitude(self) -> None:
        # At 30 m the crest hides slant 36.6 m to 45.0 m, overlapping nadir below 42.4 m.
        higher = self.geometry._replace(altitude_m=dict.fromkeys(range(PINGS), 30.0))
        start, end = shadow_ranges(30, CREST)[0]
        self.assertAlmostEqual(start, math.hypot(21, 30))
        self.assertAlmostEqual(end, math.hypot(33.6, 30))
        self.assertEqual(classify(self.shadow, self.valid, higher), "unknown")
        self.assertEqual(classify(cells(range(1, 3), range(43, 46)), self.valid, higher), "shadow")

    def test_every_label_states_a_falsifier(self) -> None:
        self.assertEqual(set(label.FALSIFIERS), set(label.LABELS) - {"unknown"})
        self.assertEqual(
            label.demo(),
            {
                "weak nadir return": "nadir",
                "terrain shadow": "shadow",
                "same dark cells, flagged missing": "gap",
                "same dark cells, no flags": "unknown",
            },
        )

    def test_invalid_inputs(self) -> None:
        bad = {
            "empty patch": (frozenset(), self.geometry),
            "negative index": (frozenset({(-1, 30)}), self.geometry),
            "zero spacing": (self.shadow, self.geometry._replace(spacing_m=0.0)),
            "vertical nadir angle": (self.shadow, self.geometry._replace(nadir_deg=90.0)),
            "crest above sensor": (self.shadow, self.geometry._replace(relief={1: (Crest(21, 20),)})),
        }
        for case, (patch, geometry) in bad.items():
            with self.subTest(case=case), self.assertRaises(ValueError):
                classify(patch, self.valid, geometry)
        with self.assertRaises(ValueError):
            classify(self.shadow, [[1] * SAMPLES for _ in range(PINGS)], self.geometry)
