"""Offline checks for scientific integrity and the validator's JSON boundary."""

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
BASELINE = ROOT / "benchmarks/baseline.py"
VALIDATOR = ROOT / "validators/validate.py"


def run_script(script: Path, data: bytes = b"") -> dict[str, Any]:
    process = subprocess.run(
        [sys.executable, "-I", "-S", str(script)],
        input=data,
        capture_output=True,
        cwd=script.parent,
        check=True,
        timeout=5,
    )
    result = json.loads(process.stdout)
    assert isinstance(result, dict)
    return result


class ScienceTests(unittest.TestCase):
    def test_exact_inputs_and_frozen_targets(self) -> None:
        spec = (ROOT / "benchmarks/atsb-bto-v1.json").read_bytes()
        self.assertEqual(
            hashlib.sha256(spec).hexdigest(),
            "0bc6236dd1e76dca7fd384e1a3dbb47239692ca1b6647c7e293b86e4e7407bcc",
        )
        expected = json.loads(spec)
        actual = run_script(BASELINE)
        self.assertEqual(actual, run_script(BASELINE))
        self.assertEqual(actual["sample_count"], expected["sample_count"])
        self.assertEqual(actual["benchmark_id"], expected["benchmark_id"])
        self.assertEqual(actual["bias_us"][2:6], [-495698, -495658, -495738, -495658])
        for name, reference in expected["published"].items():
            self.assertAlmostEqual(actual[name], reference, delta=expected["absolute_tolerance"][name])
        self.assertAlmostEqual(actual["mean_bias_us"], -495679.29411764705, delta=1e-6)
        self.assertAlmostEqual(actual["peak_error_km"], 17.59958076965, delta=1e-6)
        self.assertTrue(run_script(VALIDATOR, json.dumps(actual).encode())["valid"])

    def test_exact_decimal_tolerance(self) -> None:
        result = run_script(BASELINE)
        for field, inside, outside in (
            ("mean_bias_us", "-495679.29411864704", "-495679.29411864706"),
            ("mean_bias_us", "-495679.29411664706", "-495679.29411664705"),
            ("peak_error_km", "17.599579769647059", "17.599579769647058"),
            ("peak_error_km", "17.599581769647058", "17.599581769647059"),
        ):
            template = json.dumps({**result, field: "decimal"})
            for value, expected in ((inside, True), (outside, False)):
                with self.subTest(field=field, decimal=value):
                    raw = template.replace('"decimal"', value).encode()
                    self.assertIs(run_script(VALIDATOR, raw)["valid"], expected)

    def test_numeric_extremes(self) -> None:
        template = json.dumps({**run_script(BASELINE), "peak_error_km": "decimal"})
        for value in ("1e999999999", "1e-999999999", "1e999999999999999999999999"):
            raw = template.replace('"decimal"', value).encode()
            self.assertIs(run_script(VALIDATOR, raw)["valid"], False)

    def test_plausible_but_wrong_results(self) -> None:
        result = run_script(BASELINE)
        changes = {
            "one-way distance": {"peak_error_km": result["peak_error_km"] / 2},
            "rounded article values": {"peak_error_km": 17.7, "mean_bias_us": -495679},
            "mixed row order": {"bias_us": list(reversed(result["bias_us"]))},
            "duplicate removal": {"sample_count": 15},
            "other protocol": {"benchmark_id": "atsb-bto-v2"},
            "different data": {"dataset_sha256": "0" * 64},
            "non-finite": {"mean_bias_us": float("nan")},
            "overflow": {"peak_error_km": 10**400},
            "boolean": {"sample_count": True},
            "extra field": {"file": "ignored"},
        }
        for case, delta in changes.items():
            with self.subTest(case=case):
                outcome = run_script(VALIDATOR, json.dumps({**result, **delta}).encode())
                self.assertIs(outcome["valid"], False)
                self.assertTrue(outcome["feedback"])

    def test_malformed_or_ambiguous_envelopes(self) -> None:
        valid = json.dumps(run_script(BASELINE)).encode()
        for data in (
            b"[]",
            b"{}",
            b"\xff",
            b'{"sample_count":17,' + valid[1:],
            b" " * 4096 + valid,
            b"[" * 1500 + b"]" * 1500,
        ):
            with self.subTest(size=len(data)):
                self.assertIs(run_script(VALIDATOR, data)["valid"], False)

    def test_validator_fails_closed_when_trusted_data_changes(self) -> None:
        with tempfile.TemporaryDirectory() as work:
            copied = Path(work) / "validators/validate.py"
            copied.parent.mkdir()
            shutil.copyfile(VALIDATOR, copied)
            result = json.dumps(run_script(BASELINE)).encode()
            self.assertIs(run_script(copied, result)["valid"], False)
            data = Path(work) / "datasets/atsb-bto-2014.csv"
            data.parent.mkdir()
            data.write_bytes((ROOT / "datasets/atsb-bto-2014.csv").read_bytes() + b"\n")
            self.assertIs(run_script(copied, result)["valid"], False)

    def test_registry_and_provenance(self) -> None:
        registry = json.loads((ROOT / "datasets/registry.json").read_text())
        for dataset_id, path in registry["bundled"].items():
            manifest = json.loads((ROOT / path).read_text())
            self.assertEqual(manifest["id"], dataset_id)
            self.assertTrue(manifest["license"])
            self.assertTrue(manifest["attribution"])
            self.assertTrue(manifest["source_locator"])
            self.assertTrue(manifest["limitations"])
            data = (ROOT / manifest["path"]).read_bytes()
            self.assertEqual(len(data), manifest["size_bytes"])
            self.assertEqual(hashlib.sha256(data).hexdigest(), manifest["sha256"])
        self.assertFalse(set(registry["leads"]) & set(registry["bundled"]))

    def test_historical_map(self) -> None:
        features = json.loads((ROOT / "datasets/map.geojson").read_text())["features"]
        self.assertEqual(len({f["id"] for f in features}), len(features))
        self.assertEqual(
            {f["properties"]["kind"] for f in features}, {"estimate", "observation", "hypothesis"}
        )
        for feature in features:
            fields = feature["properties"]
            self.assertTrue(fields["source_url"].startswith("https://www.atsb.gov.au/"))
            self.assertTrue(fields["uncertainty"] and fields["license"] and fields["version"])
            geometry = feature["geometry"]
            if geometry["type"] == "Polygon":
                points = geometry["coordinates"][0]
                self.assertEqual(feature["id"], "jit-2014-planning")
                self.assertEqual(len(points), 9)
                self.assertEqual(points[0], points[-1])
                self.assertAlmostEqual(points[0][0], 104 + 17 / 60 + 4.86 / 3600, delta=5e-6)
                self.assertAlmostEqual(points[0][1], -(20 + 16 / 60 + 2.71 / 3600), delta=5e-6)
                self.assertIn("Superseded", fields["uncertainty"])
            else:
                self.assertEqual(geometry["type"], "Point")
                points = [geometry["coordinates"]]
            for lon, lat in points:
                self.assertTrue(100 < lon < 117 and -32 < lat < 6)


if __name__ == "__main__":
    unittest.main()
