"""No external services. Exercise real measurements and HTTP framing separately."""

import io
import json
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from uuid import UUID, uuid4

from mh370 import Client, ResearchError, runner
from mh370.__main__ import main
from mh370.client import MAX_REQUEST, MAX_RESPONSE, document
from mh370.runner import BENCHMARK, ROOT, Budget, local_protocol, measure, run


class ClientTests(unittest.TestCase):
    def setUp(self):
        transport = patch("mh370.client.http.client.HTTPSConnection", autospec=True)
        self.addCleanup(transport.stop)
        self.connection = transport.start().return_value
        self.response = self.connection.getresponse.return_value
        self.response.status = 200
        self.response.read.return_value = b'{"ok":true}'
        self.client = Client("https://research.example", "test-token")

    def test_refuse_downgrade_credentials_navigation_and_control_chars(self):
        for origin in (
            "file:///example",
            "http://research.example",
            "https://a@b",
            "https://127.0.0.1/x",
            "https://localhost?port=123",
            "http://localhost.evil",
            "https://localhost\n",
        ):
            with self.subTest(origin=origin), self.assertRaises(ResearchError):
                Client(origin)
        for task_id in ("../admin", "x/y", "x?cmd=go", "a#frag", "a\x00b", "a%2fb"):
            with self.subTest(task=task_id), self.assertRaises(ResearchError):
                self.client.task(task_id)
        self.connection.request.assert_not_called()

    def test_public_read_omits_authentication(self):
        self.client.records(kind="evidence", q="ocean & drift")
        call = self.connection.request.call_args
        self.assertEqual(call.args, ("GET", "/api/v1/records?kind=evidence&q=ocean+%26+drift"))
        self.assertNotIn("Authorization", call.kwargs["headers"])
        self.assertIsNone(call.kwargs["body"])
        self.connection.close.assert_called_once()

    def test_exact_record_lookup_and_related_pages(self):
        for value in ("", "a/b", "one&offset=2"):
            with self.subTest(value=value), self.assertRaises(ResearchError):
                self.client.records(record_id=value)
        self.connection.request.assert_not_called()
        page = {"items": [{"id": "sample-1", "details": {"note": "x" * 8300}}], "next_offset": None}
        self.response.read.return_value = json.dumps(page).encode()
        self.assertEqual(self.client.records(record_id="sample-1"), page)
        self.assertEqual(self.connection.request.call_args.args, ("GET", "/api/v1/records?id=sample-1"))
        for args, path in (
            (["records", "--id", "sample-1"], "/api/v1/records?id=sample-1"),
            (["records", "--kind", "task", "--offset", "6"], "/api/v1/records?kind=task&offset=6"),
            (["task", "sample", "--related-offset", "20"], "/api/v1/tasks/sample?related_offset=20"),
        ):
            with (
                self.subTest(args=args),
                patch("sys.argv", ["mh370", *args]),
                patch("mh370.__main__.Client", return_value=self.client),
                patch("sys.stdout", new_callable=io.StringIO) as out,
            ):
                self.assertEqual(main(), 0)
                self.assertEqual(json.loads(out.getvalue()), page)
                call = self.connection.request.call_args
                self.assertEqual(call.args, ("GET", path))
                self.assertNotIn("Authorization", call.kwargs["headers"])

    def test_claim_and_retry(self):
        self.response.status = 201
        self.client.claim("task", "reproduction", "other")
        call = self.connection.request.call_args
        self.assertEqual(call.args, ("POST", "/api/v1/tasks/task/claim"))
        self.assertEqual(
            json.loads(call.kwargs["body"]), {"purpose": "reproduction", "reproduces": "other"}
        )
        self.assertEqual(call.kwargs["headers"]["Authorization"], "Bearer test-token")
        self.response.read.return_value = b'{"id":"attempt","status":"pending","feedback":"ok"}'
        key = str(uuid4())
        self.client.submit({"lease_id": "test"}, key=key)
        self.client.submit({"lease_id": "test"}, key=key)
        self.assertEqual(
            self.connection.request.call_args_list[-1], self.connection.request.call_args_list[-2]
        )
        self.assertEqual(self.connection.request.call_args.kwargs["headers"]["Idempotency-Key"], key)

    def test_manual_submit_requires_a_complete_receipt(self):
        self.response.status = 201
        valid = {"id": "sample", "status": "published", "feedback": "ok"}
        argv = ["mh370", "submit", str(ROOT / "examples/submission.json"), "--key", str(uuid4())]
        for body, expected in (
            ({}, 1),
            ({"status": "published"}, 1),
            ({**valid, "id": "../sample"}, 1),
            ({**valid, "id": 1}, 1),
            ({**valid, "feedback": False}, 1),
            ({**valid, "status": []}, 1),
            ({**valid, "status": "unexpected"}, 1),
            ({**valid, "status": "invalid"}, 2),
            ({**valid, "status": "corrections"}, 2),
            ({**valid, "status": "rejected"}, 2),
            ({**valid, "status": "appealed"}, 2),
            ({**valid, "status": "escalated"}, 2),
            ({**valid, "status": "withdrawn"}, 2),
            ({**valid, "status": "pending"}, 0),
            (valid, 0),
        ):
            self.response.read.return_value = json.dumps(body).encode()
            with (
                self.subTest(body=body),
                patch("sys.argv", argv),
                patch("mh370.__main__.Client", return_value=self.client),
                patch("sys.stderr", new_callable=io.StringIO) as errors,
                patch("sys.stdout", new_callable=io.StringIO) as output,
            ):
                self.assertEqual(main(), expected)
                if expected == 1:
                    self.assertIn("error", json.loads(errors.getvalue()))
                    self.assertEqual(output.getvalue(), "")
                else:
                    self.assertEqual(json.loads(output.getvalue()), body)

    def test_sdk_path_mapping(self):
        for method, args, suffix in (
            ("protocol", (), "protocol"),
            ("task", ("a",), "tasks/a"),
            ("tasks", (), "tasks"),
            ("renew", ("a",), "leases/a/renew"),
            ("release", ("a",), "leases/a/release"),
            ("submission", ("a",), "submissions/a"),
            ("request_reproduction", ("a",), "submissions/a/reproduce"),
            ("appeal", ("a", "transcription error"), "submissions/a/appeal"),
            ("propose", ({},), "proposals"),
        ):
            with self.subTest(method=method):
                getattr(self.client, method)(*args)
                self.assertEqual(self.connection.request.call_args.args[1], "/api/v1/" + suffix)

    def test_no_credentials_or_excessive_body(self):
        with self.assertRaises(ResearchError):
            Client("http://127.0.0.1:8080").claim("id")
        with self.assertRaises(ResearchError):
            self.client.propose({"title": "x" * MAX_REQUEST})
        with self.assertRaises(ResearchError):
            self.client.claim("task", "reproduction")
        self.connection.request.assert_not_called()

    def test_oversize_malformed_and_non_finite(self):
        for payload in (
            b"{}",
            b"[]",
            b'{"x":1e9999}',
            b'{"x":NaN}',
            b"\xe9",
            b"x" * (MAX_RESPONSE + 1),
        ):
            self.response.read.return_value = payload
            if payload == b"{}":
                self.assertEqual(self.client.protocol(), {})
            else:
                with self.assertRaises(ResearchError):
                    self.client.protocol()

    def test_search_claim_and_json_guards(self):
        for purpose, target in (("independent", None), ("research", "original")):
            with self.assertRaises(ResearchError):
                self.client.claim("task", purpose, target)
        with self.assertRaises(ResearchError):
            self.client.tasks(offset=-1)
        with self.assertRaises(ResearchError):
            document(b'{"x":1,"x":2}')
        self.connection.request.assert_not_called()
        self.client.tasks(category="data", offset=25)
        self.assertEqual(
            self.connection.request.call_args.args[1], "/api/v1/tasks?category=data&offset=25"
        )

    def test_no_redirect_or_token_echo(self):
        self.response.status = 307
        self.response.read.return_value = b'{"error":"test-token"}'
        with self.assertRaisesRegex(ResearchError, "HTTP 307") as error:
            self.client.release("a")
        self.assertNotIn("test-token", str(error.exception))
        self.connection.request.assert_called_once()


class RunnerTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.outbox = Path(temp.name) / "out"
        target = patch.object(runner, "OUTBOX", self.outbox)
        target.start()
        self.addCleanup(target.stop)
        self.client = Mock(spec=Client)
        self.client.protocol.return_value = local_protocol()
        self.client.task.side_effect = lambda id: self.task(id)
        self.client.claim.side_effect = self.lease
        self.client.submit.return_value = {"id": "attempt", "status": "published", "feedback": "ok"}

    @staticmethod
    def lease(id, purpose, reproduces=None):
        return {
            "task_id": id,
            "id": "lease-" + id,
            "purpose": purpose,
            "expires_at": "2999-01-01 01:00:00.123456+01",
        }

    @staticmethod
    def task(id):
        return {
            "id": id,
            "title": "Synthetic calibration task",
            "category": "satellite-data",
            "description": "Check the arithmetic.",
            "benchmark": BENCHMARK,
            "requirements": {
                "code_sha256": local_protocol()["automatic_benchmarks"][BENCHMARK]["code_sha256"],
                "datasets": ["atsb-bto-2014"],
                "method": document((ROOT / "benchmarks/atsb-bto-v1.json").read_bytes()),
            },
            "status": "available",
            "context": {
                "datasets": ["atsb-bto-2014"],
                "script": "Do not run this",
                "url": "https://untrusted.example/code",
            },
        }

    def test_auto_rejects_malformed_rows_before_claiming(self):
        row = self.task("test")
        del row["context"]
        missing = [{k: v for k, v in row.items() if k != field} for field in row]
        malformed = [None, {"id": "test"}, row | {"benchmark": 1}, row | {"id": ""}, *missing]
        for rows, code in (
            ([], 0),
            ([row | {"benchmark": None}], 0),
            ([row | {"status": "blocked"}], 0),
            *(([row, bad], 1) for bad in malformed),
        ):
            self.client.tasks.return_value = {"items": rows}
            with (
                self.subTest(rows=rows),
                patch("sys.argv", ["mh370", "auto", "--seconds", "3", "--max-tasks", "1"]),
                patch("mh370.__main__.Client", return_value=self.client),
                patch("sys.stderr", new_callable=io.StringIO) as errors,
                patch("sys.stdout", new_callable=io.StringIO) as out,
            ):
                self.assertEqual(main(), code)
                if code:
                    self.assertIn("error", json.loads(errors.getvalue()))
                    self.assertEqual(out.getvalue(), "")
                else:
                    self.assertEqual(json.loads(out.getvalue())["attempts"], 0)
        self.client.task.assert_not_called()
        self.client.claim.assert_not_called()

    def test_missing_or_changed_detail_dataset_blocks_direct_and_auto_claims(self):
        row = self.task("test")
        del row["context"]
        self.client.tasks.return_value = {"items": [row]}
        self.client.task.side_effect = None
        for context in (None, {}, {"datasets": ["other"]}, {"datasets": "atsb-bto-2014"}):
            self.client.task.return_value = row | {"context": context} if context is not None else row
            for target in ("test", None):
                with self.subTest(target=target, context=context), self.assertRaises(ResearchError):
                    list(run(self.client, Budget(), task_id=target))
        self.client.claim.assert_not_called()
        self.client.task.return_value = self.task("test")
        self.assertEqual(len(list(run(self.client, Budget()))), 1)

    def test_json_booleans_cannot_replace_numbers_during_run(self):
        for field, value in (("model_calls", False), ("holdout", 0)):
            protocol = local_protocol()
            protocol["automatic_benchmarks"][BENCHMARK][field] = value
            self.client.protocol.return_value = protocol
            with self.subTest(field=field), self.assertRaises(ResearchError):
                list(run(self.client, Budget(), task_id="test"))
        self.client.protocol.return_value = local_protocol()
        self.client.task.side_effect = None
        self.client.task.return_value = self.task("test")
        tolerance = self.client.task.return_value["requirements"]["method"]["absolute_tolerance"]
        tolerance["mean_bias_us"] = True
        with self.assertRaises(ResearchError):
            list(run(self.client, Budget(), task_id="test"))
        self.client.claim.assert_not_called()
        tolerance["mean_bias_us"] = 1
        self.assertEqual(len(list(run(self.client, Budget(), task_id="test"))), 1)

    def test_automatic_selection_budget_no_duplicates_and_retry_file(self):
        self.client.tasks.return_value = {
            "items": [
                {**self.task("unknown"), "benchmark": None},
                {**self.task("claimed"), "status": "leased"},
                self.task("one"),
                self.task("one"),
                self.task("two"),
                self.task("three"),
            ]
        }
        events = list(run(self.client, Budget(max_tasks=2)))
        self.assertEqual([e["task_id"] for e in events], ["one", "two"])
        self.assertEqual(self.client.claim.call_count, 2)
        for event, call in zip(events, self.client.submit.call_args_list, strict=True):
            key = event["key"]
            self.assertEqual(UUID(key).version, 4)
            self.assertEqual(call.kwargs["key"], key)
            path = self.outbox / (key + ".json")
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            attempt = document(path.read_bytes())
            self.assertEqual(attempt, call.args[0])
            self.assertEqual(attempt["result"]["benchmark_id"], BENCHMARK)
            self.assertTrue(attempt["environment"]["clean"])
            self.assertNotIn("script", path.read_text())

    def test_reproduction_and_correction(self):
        self.client.task.side_effect = None
        self.client.task.return_value = {**self.task("test"), "status": "leased"}
        list(run(self.client, Budget(), task_id="test", reproduce="prior", supersedes="rejected"))
        self.client.claim.assert_called_once_with("test", "reproduction", "prior")
        self.assertEqual(self.client.submit.call_args.args[0]["supersedes"], "rejected")

    def test_invalid_leases_stop_before_computation(self):
        self.client.claim.side_effect = None
        lease = self.lease("test", "reproduction")
        for change in (
            {"purpose": "research"},
            {"purpose": None},
            {"expires_at": "2000-01-01T00:00:00Z"},
            {"expires_at": "2999-01-01T00:00:00"},
            {"expires_at": "bad date"},
            {"expires_at": 123},
            {"expires_at": None},
        ):
            self.client.claim.return_value = {
                k: v for k, v in (lease | change).items() if v is not None
            }
            with (
                self.subTest(change=change),
                patch.object(runner, "measure", return_value={}) as compute,
                self.assertRaises(ResearchError),
            ):
                list(run(self.client, Budget(), task_id="test", reproduce="prior"))
            compute.assert_not_called()
            self.client.submit.assert_not_called()
            self.assertFalse(self.outbox.exists())
            if change.get("purpose") == "research":
                self.client.release.assert_called_once_with("lease-test")
            self.client.release.reset_mock()

    def test_incomplete_receipt_stops_run_and_batch_with_exact_retry(self):
        self.client.tasks.return_value = {"items": [self.task("a"), self.task("b")]}
        transport = Client("https://research.example", "test-token")
        self.client.submit.side_effect = transport.submit
        for args in (["run", "a"], ["auto", "--max-tasks", "2", "--seconds", "60"]):
            self.client.reset_mock()
            with (
                self.subTest(args=args),
                patch("sys.argv", ["mh370", *args]),
                patch("mh370.__main__.Client", return_value=self.client),
                patch.object(transport, "_request", return_value={"status": "published"}),
                patch("sys.stderr", new_callable=io.StringIO) as errors,
                patch("sys.stdout", new_callable=io.StringIO) as output,
            ):
                self.assertEqual(main(), 1)
                self.assertEqual(output.getvalue(), "")
                self.client.claim.assert_called_once()
                self.client.submit.assert_called_once()
                self.client.release.assert_not_called()
                call = self.client.submit.call_args
                filename = call.kwargs["key"] + ".json"
                self.assertIn(filename, json.loads(errors.getvalue())["error"])
                self.assertEqual(document((self.outbox / filename).read_bytes()), call.args[0])

    def test_auto_finds_approved_work_after_a_short_page(self):
        manual = self.task("manual") | {"benchmark": None}
        self.client.tasks.side_effect = [
            {"items": [manual], "next_offset": 1},
            {"items": [self.task("supported")], "next_offset": None},
        ]
        self.assertEqual([x["task_id"] for x in run(self.client, Budget())], ["supported"])
        self.assertEqual(self.client.tasks.call_args.kwargs["offset"], 1)
        self.client.tasks.side_effect = [{"items": [manual], "next_offset": True}]
        with self.assertRaises(ResearchError):
            list(run(self.client, Budget()))

    def test_empty_and_mismatched_tasks(self):
        self.client.tasks.return_value = {"items": []}
        self.assertEqual(list(run(self.client, Budget())), [])
        self.client.task.side_effect = None
        self.client.task.return_value = {**self.task("test"), "benchmark": "../../code"}
        with self.assertRaisesRegex(ResearchError, "approved"):
            list(run(self.client, Budget(), task_id="test"))
        self.client.claim.assert_not_called()

    def test_changed_task_requirements_never_claimed(self):
        self.client.task.side_effect = None
        for key, bad in (("code_sha256", "f" * 64), ("datasets", ["other"]), ("method", {})):
            task = self.task("test")
            task["requirements"][key] = bad
            self.client.task.return_value = task
            with self.assertRaisesRegex(ResearchError, "approved"):
                list(run(self.client, Budget(), task_id="test"))
        self.client.claim.assert_not_called()

    def test_mismatch_and_tampering_abort_before_claim(self):
        self.client.protocol.return_value = {"version": "0"}
        with self.assertRaisesRegex(ResearchError, "protocol"):
            list(run(self.client, Budget(), task_id="test"))
        forged = local_protocol()
        forged["automatic_benchmarks"][BENCHMARK]["code_sha256"] = "0" * 64
        self.client.protocol.return_value = forged
        with (
            patch.object(runner, "local_protocol", return_value=forged),
            self.assertRaisesRegex(ResearchError, "differs"),
        ):
            list(run(self.client, Budget(), task_id="test"))
        self.client.claim.assert_not_called()

    def test_local_failure_releases_but_ambiguous_submission_keeps_exact_request(self):
        with (
            patch.object(runner, "measure", side_effect=ResearchError("failed")),
            self.assertRaises(ResearchError),
        ):
            list(run(self.client, Budget(), task_id="test"))
        self.client.release.assert_called_once_with("lease-test")
        self.client.submit.side_effect = ResearchError("network interrupted")
        with self.assertRaisesRegex(ResearchError, "outbox"):
            list(run(self.client, Budget(), task_id="next"))
        self.client.release.assert_called_once()
        self.assertEqual(len(list(self.outbox.glob("*.json"))), 1)

    def test_invalid_stops_the_loop(self):
        self.client.tasks.return_value = {"items": [self.task("a"), self.task("b")]}
        self.client.submit.return_value = {"id": "attempt", "status": "invalid", "feedback": "bad"}
        self.assertEqual(len(list(run(self.client, Budget(max_tasks=2)))), 1)
        self.assertEqual(self.client.claim.call_count, 1)

    def test_outbox_drops_partial_writes_and_never_replaces_existing_attempts(self):
        def partial(body, file, **kwargs):
            file.write(json.dumps(body)[:11])
            self.assertFalse(list(self.outbox.glob("*.json")))
            raise OSError("write failed")

        with patch.object(runner.json, "dump", side_effect=partial), self.assertRaises(OSError):
            list(run(self.client, Budget(), task_id="test"))
        self.client.release.assert_called_once_with("lease-test")
        self.client.submit.assert_not_called()
        self.assertEqual(list(self.outbox.iterdir()), [])
        key = uuid4()
        with patch.object(runner, "uuid4", return_value=key):
            runner._save_attempt({"original": True})
            with self.assertRaises(FileExistsError):
                runner._save_attempt({"replacement": True})
        (path,) = self.outbox.iterdir()
        self.assertEqual(document(path.read_bytes()), {"original": True})

    def test_deadline_recovery_depends_on_whether_submission_started(self):
        def wait(*args, **kwargs):
            time.sleep(2)

        with (
            patch.object(runner, "measure", side_effect=wait),
            self.assertRaisesRegex(ResearchError, "python3 -m mh370 release lease-test"),
        ):
            list(run(self.client, Budget(seconds=1), task_id="test"))
        self.client.submit.assert_not_called()
        self.assertFalse(self.outbox.exists())
        self.client.submit.side_effect = wait
        with self.assertRaisesRegex(ResearchError, "outbox") as error:
            list(run(self.client, Budget(seconds=1), task_id="next"))
        self.client.release.assert_not_called()
        self.assertNotIn("release", str(error.exception))
        call = self.client.submit.call_args
        retry = self.outbox / (call.kwargs["key"] + ".json")
        self.assertIn(retry.name, str(error.exception))
        self.assertEqual(
            retry.read_bytes(),
            json.dumps(call.args[0], separators=(",", ":"), ensure_ascii=False).encode(),
        )

    def test_resource_limits(self):
        for options in ({"max_tasks": 0}, {"seconds": 0}, {"cpu_seconds": 0}, {"memory_mib": -1}):
            with self.assertRaises(ResearchError):
                Budget(**options)
        with patch.object(sys, "platform", "darwin"), self.assertRaisesRegex(ResearchError, "Linux"):
            Budget(memory_mib=512)
        self.client.protocol.side_effect = lambda: time.sleep(5)
        with self.assertRaisesRegex(ResearchError, "budget"):
            list(run(self.client, Budget(seconds=1)))
        self.client.claim.assert_not_called()

    def test_cli_measures_offline_using_only_standard_library(self):
        data = subprocess.check_output(
            [sys.executable, "-S", "-m", "mh370", "measure", "offline-lease"],
            cwd=ROOT,
            env={"MH370_TOKEN": "do-not-include", "PYTHONIOENCODING": "utf-8"},
        )
        self.assertNotIn(b"do-not-include", data)
        example = document((ROOT / "examples/submission.json").read_bytes())
        self.assertEqual(document(data)["result"], example["result"])
        self.assertEqual(measure("offline-lease", Budget()), document(data))
        self.assertFalse(self.outbox.exists())
