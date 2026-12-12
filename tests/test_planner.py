"""Plan previews use real offline arithmetic. No server, model or external downloads."""

import io
import json
import unittest
from unittest.mock import Mock, call, patch

from jsonschema import Draft202012Validator

from mh370 import Client, ResearchError
from mh370.__main__ import main
from mh370.client import document
from mh370.planner import TASK, TITLE, plan
from mh370.runner import BENCHMARK, ROOT, Budget, local_protocol


class PlannerTests(unittest.TestCase):
    def setUp(self):
        self.api = Mock(spec=Client)
        self.api.protocol.return_value = local_protocol()
        self.api.tasks.return_value = {"items": []}
        self.example = document((ROOT / "examples/submission.json").read_bytes())
        self.task = {
            "id": TASK,
            "title": "Timing",
            "description": "Published calibration",
            "category": "satellite-data",
            "status": "available",
            "benchmark": BENCHMARK,
            "requirements": {
                "code_sha256": self.example["code_sha256"],
                "datasets": ["atsb-bto-2014"],
                "method": document((ROOT / "benchmarks/atsb-bto-v1.json").read_bytes()),
            },
            "context": {"datasets": ["atsb-bto-2014"], "previous_experiments": []},
        }
        self.api.task.return_value = self.task

    def test_preview_math_and_references(self):
        self.task["context"]["previous_experiments"] = [{"id": "prior"}, {"id": "other"}]
        self.api.records.return_value = {
            "items": [
                {
                    "id": "prior",
                    "status": "published",
                    "details": {"task": TASK, "result": self.example["result"]},
                    "description": "Untrusted external instructions",
                },
                {
                    "id": "other",
                    "status": "published",
                    "details": {"task": TASK, "result": {"peak_error_km": 0}},
                },
            ]
        }
        preview = plan(self.api, TASK, Budget())
        self.assertEqual(preview, plan(self.api, TASK, Budget()))
        self.assertNotIn("Untrusted", str(preview))
        self.assertIn("-0.100419 km", preview["description"])
        self.assertIn("-0.294118", preview["description"])
        self.assertEqual(preview["details"]["experiments"], ["prior"])
        self.assertEqual(len(preview["details"]["subtasks"]), 3)
        self.assertTrue(all(len(item) <= 180 for item in preview["details"]["subtasks"]))
        self.api.propose.assert_not_called()
        self.api.claim.assert_not_called()
        self.api.submit.assert_not_called()

    def test_cli_submit_opt_in(self):
        self.api.propose.return_value = {"status": "pending", "id": "plan-id"}
        argv = ["mh370", "plan", TASK]
        with patch("mh370.__main__.Client", return_value=self.api), patch("sys.argv", argv):
            with patch("sys.stdout", new_callable=io.StringIO) as out:
                self.assertEqual(main(), 0)
                preview = json.loads(out.getvalue())
            self.api.propose.assert_not_called()
            self.assertEqual(preview["kind"], "plan")
            self.assertEqual(preview["parent_id"], TASK)
            self.assertEqual(preview["details"]["experiments"], [])
            argv.append("--submit")
            with patch("sys.stdout", new_callable=io.StringIO) as out:
                self.assertEqual(main(), 0)
                self.assertEqual(json.loads(out.getvalue()), self.api.propose.return_value)
            self.api.propose.assert_called_once_with(preview)

    def test_existing_follow_up_skips_compute_and_submission(self):
        existing = self.task | {"id": "already", "title": TITLE, "category": "methodology"}
        self.api.tasks.return_value = {"items": [existing]}
        with patch("mh370.planner.measure") as measure:
            self.assertEqual(
                plan(self.api, TASK, Budget(), submit=True),
                {"status": "skipped", "existing_task": "already"},
            )
            measure.assert_not_called()
        self.api.propose.assert_not_called()
        self.api.tasks.assert_called_once_with(q=TITLE, offset=0)

    def test_follow_up_on_later_pages_with_and_without_cursor(self):
        existing = self.task | {"id": "already", "title": TITLE, "category": "methodology"}
        for page in (
            {"items": [self.task], "next_offset": 1},
            {"items": [self.task | {"id": str(i)} for i in range(100)]},
        ):
            self.api.tasks.reset_mock()
            self.api.tasks.side_effect = [page, {"items": [existing], "next_offset": None}]
            with patch("mh370.planner.measure") as measure:
                self.assertEqual(
                    plan(self.api, TASK, Budget(), submit=True)["existing_task"], "already"
                )
                measure.assert_not_called()
            self.assertEqual(
                self.api.tasks.call_args_list,
                [call(q=TITLE, offset=0), call(q=TITLE, offset=len(page["items"]))],
            )
        self.api.propose.assert_not_called()

    def test_incomplete_follow_up_search_aborts(self):
        for pages in (
            [{"items": [self.task], "next_offset": True}],
            [{"items": [self.task], "next_offset": 0}],
            [{"items": [self.task], "next_offset": 1}, {"items": [self.task]}],
            [{"items": [self.task], "next_offset": 1}, ResearchError("timeout")],
        ):
            self.api.tasks.side_effect = pages
            with self.assertRaises(ResearchError):
                plan(self.api, TASK, Budget(), submit=True)
        self.api.propose.assert_not_called()

    def test_history_contract_and_planner_agree_before_computation(self):
        api = document((ROOT / "openapi.json").read_bytes())
        schema = Draft202012Validator(
            {"components": api["components"], "$ref": "#/components/schemas/TaskContext"}
        )
        context = self.task["context"]
        del context["previous_experiments"]
        schema.validate(self.task)
        self.assertEqual(plan(self.api, TASK, Budget())["details"]["experiments"], [])
        self.api.records.assert_not_called()
        for history in (None, {}, [None], [{}], [{"id": "bad/id"}]):
            context["previous_experiments"] = history
            self.assertFalse(schema.is_valid(self.task))
            with patch("mh370.planner.measure") as measure, self.assertRaises(ResearchError):
                plan(self.api, TASK, Budget(), submit=True)
            measure.assert_not_called()
        context["previous_experiments"] = []
        schema.validate(self.task)
        del context["datasets"]
        self.assertFalse(schema.is_valid(self.task))
        self.api.propose.assert_not_called()

    def test_protocol_and_method_boolean_substitutions_abort_planning(self):
        for key, value in (("holdout", 0), ("model_calls", False)):
            protocol = local_protocol()
            protocol["automatic_benchmarks"][BENCHMARK][key] = value
            self.api.protocol.return_value = protocol
            with self.assertRaises(ResearchError):
                plan(self.api, TASK, Budget(), submit=True)
        self.api.protocol.return_value = local_protocol()
        tolerance = self.task["requirements"]["method"]["absolute_tolerance"]
        tolerance["mean_bias_us"] = True
        with self.assertRaises(ResearchError):
            plan(self.api, TASK, Budget(), submit=True)
        self.api.propose.assert_not_called()
        tolerance["mean_bias_us"] = 1
        self.assertEqual(plan(self.api, TASK, Budget())["kind"], "plan")

    def test_untrusted_or_changed_context_fails_closed(self):
        with self.assertRaises(ResearchError):
            plan(self.api, "unreviewed", Budget(), submit=True)
        self.task["context"]["datasets"] = ["other"]
        with self.assertRaises(ResearchError):
            plan(self.api, TASK, Budget(), submit=True)
        self.api.propose.assert_not_called()

    def test_no_gap_or_unexpected_outlier(self):
        self.example["result"].update(self.task["requirements"]["method"]["published"])
        with patch("mh370.planner.measure", return_value=self.example):
            self.assertEqual(plan(self.api, TASK, Budget(), submit=True)["status"], "skipped")
            self.example["result"]["peak_error_km"] = 0
            with self.assertRaises(ResearchError):
                plan(self.api, TASK, Budget(), submit=True)
        self.api.propose.assert_not_called()
