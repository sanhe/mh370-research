"""Verify exact public snapshots without fetching or executing archived artifacts."""

import hashlib
import json
import unittest
from datetime import datetime
from decimal import Decimal

from mh370.client import document, identifier
from mh370.runner import BENCHMARK, ROOT, local_protocol
from validators.validate import check


class ArchiveTests(unittest.TestCase):
    def test_approved_snapshots(self):
        manifest = document((ROOT / "tests/archive-sha256.json").read_bytes())
        files = {path.name: path for path in (ROOT / "results").glob("*.json")}
        self.assertEqual(set(files), set(manifest), "Review archive additions and withdrawals")
        for name, path in files.items():
            with self.subTest(name=name):
                self.assertFalse(path.is_symlink())
                raw = path.read_bytes()
                self.assertEqual(hashlib.sha256(raw).hexdigest(), manifest[name])
                self.check_snapshot(path.stem, raw)

    def check_snapshot(self, record_id, raw):
        row = document(raw)
        self.assertEqual(identifier(row["id"]), record_id)
        text = {"title", "description", "category", "created_at"}
        self.assertEqual(set(row), text | {"id", "kind", "details"})
        self.assertTrue(all(isinstance(row[k], str) for k in text))
        self.assertTrue(row["title"].strip() and row["category"].strip())
        self.assertIsNotNone(datetime.fromisoformat(row["created_at"]).tzinfo)
        self.assertIn(row["kind"], {"experiment", "task", "hypothesis", "evidence"})
        details = row["details"]
        self.assertIsInstance(details, dict)
        if row["kind"] != "experiment":
            return
        task = identifier(details["task"])
        self.assertRegex(details["code_sha256"], r"^[0-9a-f]{64}$")
        self.assertIsInstance(details["result"], dict)
        self.assertTrue(details["result"])
        if task == "timing-calibration" or details["result"].get("benchmark_id") == BENCHMARK:
            self.assertRegex(details["validator_sha256"], r"^[0-9a-f]{64}$")
            if details["purpose"] != "independent":
                pins = local_protocol()["automatic_benchmarks"][BENCHMARK]
                self.assertEqual(details["code_sha256"], pins["code_sha256"])
            # Preserve the exact precision used by the standalone numerical validator.
            result = json.loads(raw, parse_float=Decimal)["details"]["result"]
            self.assertIsNone(check(result))

    def test_new_snapshots_require_matching_ids_and_correct_timing_values(self):
        example = document((ROOT / "examples/submission.json").read_bytes())
        row = {
            "id": "sample",
            "kind": "experiment",
            "title": "Synthetic calibration",
            "description": "Test fixture",
            "created_at": "2026-01-01T00:00:00Z",
            "category": "satellite-data",
            "details": {
                "task": "timing-calibration",
                "purpose": "research",
                "validator_sha256": "a" * 64,
                "code_sha256": example["code_sha256"],
                "result": example["result"],
            },
        }
        raw = json.dumps(row).encode()
        self.check_snapshot("sample", raw)
        with self.assertRaises(AssertionError):
            self.check_snapshot("different", raw)
        row["details"]["result"]["peak_error_km"] = 0
        with self.assertRaises(AssertionError):
            self.check_snapshot("sample", json.dumps(row).encode())
