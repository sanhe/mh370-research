"""Only explicit, pinned leave-one-out calculations may enter the review queue."""

import csv
import json
import subprocess
import sys
import tempfile
import unittest
from io import StringIO
from pathlib import Path
from statistics import mean
from unittest.mock import Mock, patch

from jsonschema import Draft202012Validator

from mh370 import Client, ResearchError, runner
from mh370.__main__ import main
from mh370.client import document
from mh370.runner import (
    JACKKNIFE_FILES,
    JACKKNIFE_REQUIREMENTS,
    JACKKNIFE_TASK,
    ROOT,
    Budget,
    local_protocol,
    run,
)


def task():
    return {
        "id": JACKKNIFE_TASK,
        "title": "Timing sensitivity",
        "category": "satellite-data",
        "description": "Compare single omissions.",
        "requirements": dict(JACKKNIFE_REQUIREMENTS),
        "status": "available",
        "benchmark": None,
    }


class JackknifeTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.outbox = self.directory / "outbox"
        self.enterContext(patch.object(runner, "OUTBOX", self.outbox))
        self.client = Mock(spec=Client)
        self.client.protocol.return_value = local_protocol()
        self.client.task.return_value = task()
        self.client.claim.return_value = {"id": "test-lease", "task_id": JACKKNIFE_TASK, "purpose": "research", "expires_at": "2099-01-01T00:00:00Z"}
        self.client.submit.return_value = {"status": "pending", "id": "test-id"}

    def test_cli_offline_recomputes_each_subset_in_printed_order(self):
        raw = subprocess.check_output(
            [sys.executable, "-S", "-m", "mh370", "jackknife"],
            cwd=ROOT,
            env={"MH370_URL": "not-an-origin", "MH370_TOKEN": "do-not-include"},
        )
        self.assertNotIn(b"do-not-include", raw)
        body = document(raw)
        Draft202012Validator(document((ROOT / "schemas/submission.json").read_bytes())).validate(body)
        self.assertEqual(body["code_sha256"], JACKKNIFE_REQUIREMENTS["code_sha256"])
        result = body["result"]
        self.assertEqual(result["dataset_sha256"], JACKKNIFE_REQUIREMENTS["dataset_sha256"])
        self.assertEqual(result["benchmark_id"], JACKKNIFE_REQUIREMENTS["adapter"])
        self.assertNotIn(result["benchmark_id"], local_protocol()["automatic_benchmarks"])
        with (ROOT / JACKKNIFE_FILES["dataset_sha256"]).open() as source:
            biases = [
                int(r["bto_us"]) - int(r["transmission_delay_us"]) for r in csv.DictReader(source)
            ]
        # Recompute each subset directly, independently of the integer-sum shortcut.
        means = [mean(biases[:i] + biases[i + 1 :]) for i in range(17)]
        self.assertEqual(result["sample_count"], 17)
        self.assertEqual(result["mean_bias_us"], mean(biases))
        self.assertEqual(result["leave_one_out_means_us"], means)
        self.assertAlmostEqual(
            result["max_absolute_change_us"],
            max(abs(value - mean(biases)) for value in means),
            places=6,
        )
        self.assertEqual(result["most_influential_rows"], [2, 5])

    def test_cli_preview_never_constructs_client_or_persists_request(self):
        with (
            patch("sys.argv", ["mh370", "jackknife"]),
            patch("mh370.__main__.Client") as client,
            patch("sys.stdout", new_callable=StringIO),
        ):
            self.assertEqual(main(), 0)
        client.assert_not_called()
        self.assertFalse(self.outbox.exists())

    def test_submit_opt_in_and_exact_retry(self):
        with (
            patch("sys.argv", ["mh370", "jackknife", "--submit"]),
            patch("mh370.__main__.Client", return_value=self.client),
            patch("sys.stdout", new_callable=StringIO) as stdout,
        ):
            self.assertEqual(main(), 0)
        event = json.loads(stdout.getvalue())
        self.assertEqual(event["receipt"]["status"], "pending")
        self.client.claim.assert_called_once_with(JACKKNIFE_TASK, "research", None)
        path = self.outbox / (event["key"] + ".json")
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        body = document(path.read_bytes())
        self.assertEqual(body["lease_id"], "test-lease")
        self.assertEqual(body["result"]["benchmark_id"], JACKKNIFE_REQUIREMENTS["adapter"])
        self.client.submit.assert_called_once_with(body, key=event["key"])

    def test_batch_requires_opt_in_and_respects_budget(self):
        self.client.tasks.return_value = {
            "items": [
                task(),
                task(),
                {**task(), "id": "timing-calibration", "benchmark": runner.BENCHMARK},
            ]
        }
        with (
            patch(
                "sys.argv",
                ["mh370", "auto", "--seconds", "8", "--max-tasks", "1", "--include-jackknife"],
            ),
            patch("mh370.__main__.Client", return_value=self.client),
            patch("sys.stdout", new_callable=StringIO),
        ):
            self.assertEqual(main(), 0)
        self.client.claim.assert_called_once_with(JACKKNIFE_TASK, "research", None)
        self.client.tasks.return_value = {"items": [task()]}
        self.assertEqual(list(run(self.client, Budget())), [])
        for options in ({}, {"include_jackknife": True, "reproduce": "original"}):
            with self.assertRaises(ResearchError):
                list(run(self.client, Budget(), task_id=JACKKNIFE_TASK, **options))
        self.client.claim.assert_called_once()

    def test_summary_needs_detail_validation_before_claim(self):
        summary = {**task(), "summary": True, "requirements": {}}
        self.client.tasks.return_value = {"items": [summary]}
        self.client.task.return_value = summary
        with self.assertRaisesRegex(ResearchError, "approved"):
            list(run(self.client, Budget(), include_jackknife=True))
        self.client.claim.assert_not_called()
        self.client.task.return_value = task()
        events = list(run(self.client, Budget(), include_jackknife=True))
        self.assertEqual([event["task_id"] for event in events], [JACKKNIFE_TASK])
        self.client.claim.assert_called_once_with(JACKKNIFE_TASK, "research", None)

    def test_unexpected_publication_stops_batch(self):
        baseline = {**task(), "id": "timing-calibration", "benchmark": runner.BENCHMARK}
        self.client.tasks.return_value = {"items": [task(), baseline]}
        self.client.submit.return_value = {"status": "published"}
        with self.assertRaisesRegex(ResearchError, "Unexpected automatic publication"):
            list(run(self.client, Budget(max_tasks=2), include_jackknife=True))
        self.client.claim.assert_called_once_with(JACKKNIFE_TASK, "research", None)
        self.client.submit.assert_called_once()

    def test_changed_task_and_inputs_fail_before_claim(self):
        for key in JACKKNIFE_REQUIREMENTS:
            changed = task()
            changed["requirements"][key] = "unexpected"
            self.client.task.return_value = changed
            with self.subTest(key=key), self.assertRaisesRegex(ResearchError, "approved"):
                list(run(self.client, Budget(), task_id=JACKKNIFE_TASK, include_jackknife=True))
        self.client.task.return_value = task()
        for changed in JACKKNIFE_FILES.values():
            for path in JACKKNIFE_FILES.values():
                destination = self.directory / path
                destination.parent.mkdir(exist_ok=True)
                destination.write_bytes(b"edited" if path == changed else (ROOT / path).read_bytes())
            with (
                self.subTest(path=changed),
                patch.object(runner, "ROOT", self.directory),
                patch.object(runner, "local_protocol", return_value=self.client.protocol.return_value),
                self.assertRaisesRegex(ResearchError, "differs"),
            ):
                list(run(self.client, Budget(), task_id=JACKKNIFE_TASK, include_jackknife=True))
        self.client.claim.assert_not_called()
