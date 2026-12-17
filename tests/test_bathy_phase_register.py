"""Invented product metadata and transects. No survey file or imagery is used."""

import unittest
from importlib import import_module

register = import_module("methods.bathy-phase-register.register")
PRODUCTS = register.PRODUCTS
classify = register.classify

DEPTH, BACKSCATTER, SIDESCAN = (PRODUCTS[k] for k in ("depth", "backscatter", "sidescan"))


class BathyPhaseRegister(unittest.TestCase):
    def test_three_products(self) -> None:
        for name, product in PRODUCTS.items():
            with self.subTest(name=name):
                verdict = classify(product)
                self.assertEqual(
                    (verdict.label, verdict.candidates, verdict.reasons), (name, {name}, ())
                )

    def test_identical_pixel_sizes_carry_no_information(self) -> None:
        self.assertEqual({p.pixel_m for p in PRODUCTS.values()}, {5.0})
        for product in PRODUCTS.values():
            for pixel in (0.05, 30.0, 150.0):
                with self.subTest(product=product.quantity, pixel=pixel):
                    self.assertEqual(classify(product._replace(pixel_m=pixel)), classify(product))

    def test_misleading_filenames(self) -> None:
        self.assertEqual(len({p.filename for p in PRODUCTS.values()}), 1)
        renamed = {
            "depth": DEPTH._replace(filename="sss_mosaic_backscatter_dB.tif"),
            "sidescan": SIDESCAN._replace(filename="bathymetry_depth_m.tif"),
            "backscatter": BACKSCATTER._replace(filename="sidescan_counts.tif"),
        }
        for name, product in renamed.items():
            with self.subTest(name=name):
                self.assertEqual(classify(product).label, name)

    def test_conflicting_metadata(self) -> None:
        conflicts = {
            "depth in decibels": DEPTH._replace(units="dB"),
            "multibeam counts": BACKSCATTER._replace(units="counts"),
            "echo strength reduced to a datum": SIDESCAN._replace(
                processing=(*SIDESCAN.processing, "vertical datum reduction")
            ),
            "angular correction of raw counts": SIDESCAN._replace(
                processing=("angular response correction",)
            ),
        }
        for case, product in conflicts.items():
            with self.subTest(case=case):
                verdict = classify(product)
                self.assertEqual(verdict.label, "unknown")
                self.assertEqual(verdict.candidates, frozenset())
                self.assertIn("fields conflict", verdict.reasons)

    def test_missing_or_unrecognised_fields(self) -> None:
        verdict = classify(SIDESCAN._replace(units=None))
        self.assertEqual(verdict.label, "unknown")
        self.assertEqual(verdict.candidates, {"backscatter", "sidescan"})
        self.assertEqual(verdict.reasons, ("units missing", "fields allow backscatter or sidescan"))
        for product in (
            DEPTH._replace(processing=()),
            DEPTH._replace(sensor="camera"),
            DEPTH._replace(processing=("vertical datum reduction", "unspecified filter")),
            DEPTH._replace(sensor="interferometric sidescan sonar", units="ft"),
        ):
            with self.subTest(product=product):
                self.assertEqual(classify(product).label, "unknown")
        calibrated = SIDESCAN._replace(
            units="dB", processing=("angular response correction", "mosaicking")
        )
        self.assertEqual(classify(calibrated).label, "backscatter")
        swath = DEPTH._replace(sensor="interferometric sidescan sonar")
        self.assertEqual(classify(swath).label, "depth")

    def test_intensity_alone_cannot_identify_the_sensor(self) -> None:
        # Evenly spaced depths, decibels and counts stretch to the same grey levels.
        shown = {name: register.display(values) for name, values in register.SAMPLES.items()}
        self.assertEqual(shown["depth"], [0, 64, 128, 191, 255])
        self.assertEqual(shown["depth"], shown["backscatter"])
        self.assertEqual(shown["backscatter"], shown["sidescan"])
        self.assertEqual(register.display([7.0, 7.0]), [0, 0])
