"""Run the public path with an isolated Git repository and no live submissions."""

import base64
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
from uuid import UUID

from tools import github_calibration as calibration


class GitHubCalibrationTests(unittest.TestCase):
    def setUp(self):
        self.result = calibration.calculate()
        self.run_id = "0123456789abcdef" * 2
        self.legacy_path, self.data = calibration.record("Alice", 73, self.result)
        self.path = f"contributions/atsb-bto-v1/73-{self.run_id}.json"
        self.branch = f"calibration/atsb-bto-v1-73-{self.run_id}"
        self.calls = []
        self.credits = set()
        self.pending = {}
        self.issue = {
            "number": 25,
            "state": "open",
            "locked": False,
            "user": {"id": 6287052, "login": "sanhe"},
            "body": "<!-- mh370-task:v1:timing-calibration -->\n"
            "**Open for contributions** · `timing-calibration`\n",
        }

    def github(self, path, method="GET", **body):
        self.calls.append((path, method, body))
        if path == "user":
            return {"id": 73, "login": "Alice"}
        if path == "repos/sanhe/mh370-research/issues/25":
            return self.issue
        if "/pulls?" in path:
            head = parse_qs(urlsplit(path).query)["head"][0]
            return [self.pending[head]] if head in self.pending else []
        if "/matching-refs/" in path:
            return []
        if path.endswith("/commits/main"):
            return {"sha": "a" * 40}
        if "/git/trees/" in path:
            return {"truncated": False, "tree": [{"path": p} for p in self.credits]}
        if path.endswith("/forks"):
            return {"owner": {"id": 73}, "fork": True, "full_name": "Alice/mh370-research"}
        if path.endswith("/pulls"):
            self.pending[body["head"]] = {
                "html_url": f"https://github.com/{calibration.UPSTREAM}/pull/42"
            }
            return self.pending[body["head"]]
        return {}

    def test_unavailable_calibration_never_writes(self):
        for change in (
            {"state": "closed"}, {"locked": True}, {"number": 26}, {"body": "Paused"},
            {"user": {"id": 73, "login": "Alice"}}, {"pull_request": {}},
        ):
            self.calls.clear()
            with (
                self.subTest(change=change),
                patch.dict(self.issue, change),
                patch.object(calibration, "github", self.github),
                patch("sys.stderr", new_callable=io.StringIO),
                self.assertRaisesRegex(ValueError, "#25"),
            ):
                calibration.submit(self.run_id)
            self.assertTrue(all(method == "GET" for _, method, _ in self.calls))

    def test_closure_during_submission_stops_the_next_write(self):
        def closing(path, method="GET", **body):
            result = self.github(path, method, **body)
            if method == "POST" and path.endswith("/git/refs"):
                self.issue["state"] = "closed"
            return result

        with (
            patch.object(calibration, "github", closing),
            patch("sys.stderr", new_callable=io.StringIO),
            self.assertRaisesRegex(ValueError, "#25"),
        ):
            calibration.submit(self.run_id)
        writes = [path for path, method, _ in self.calls if method != "GET"]
        self.assertEqual(writes, ["repos/sanhe/mh370-research/forks", "repos/Alice/mh370-research/git/refs"])

    def test_submit_forks_once_and_sends_only_the_public_calculation(self):
        with (
            patch.object(calibration, "github", self.github),
            patch.dict(os.environ, {"MH370_TOKEN": "private-fixture"}),
            patch.object(calibration.uuid, "uuid4", return_value=UUID(hex=self.run_id)),
            patch("sys.stderr", new_callable=io.StringIO) as log,
        ):
            self.assertEqual(calibration.submit()["status"], "opened")
            self.assertIn(self.run_id, log.getvalue())
        self.assertNotIn("private-fixture", str(self.calls))
        writes = [call for call in self.calls if call[1] != "GET"]
        self.assertEqual([x[1] for x in writes], ["POST", "POST", "PUT", "POST"])
        self.assertEqual(writes[2][0], "repos/Alice/mh370-research/contents/" + self.path)
        self.assertEqual(base64.b64decode(writes[2][2]["content"]), self.data)
        self.assertEqual(writes[1][2]["ref"], "refs/heads/" + self.branch)
        self.assertEqual(writes[2][2]["branch"], self.branch)
        self.assertEqual(writes[-1][2]["head"], "Alice:" + self.branch)
        self.assertEqual(writes[-1][2]["base"], "main")
        self.assertEqual(
            set(json.loads(self.data)), {"code_sha256", "github_id", "github_login", "result", "task"}
        )

    def test_new_runs_ignore_previous_credits_and_other_open_prs(self):
        self.credits.update({self.legacy_path, self.path})
        with (
            patch.object(calibration, "github", self.github),
            patch("sys.stderr", new_callable=io.StringIO),
        ):
            for _ in range(2):
                self.assertEqual(calibration.submit()["status"], "opened")
        writes = [(path, body) for path, method, body in self.calls if method == "PUT"]
        self.assertEqual(len(writes), 2)
        self.assertEqual(len(self.pending), 2)
        for path, body in writes:
            run_id = body["branch"].rsplit("-", 1)[1]
            self.assertEqual(UUID(hex=run_id).version, 4)
            self.assertTrue(path.endswith(f"/contents/contributions/atsb-bto-v1/73-{run_id}.json"))
            self.assertIn(f"Alice:calibration/atsb-bto-v1-73-{run_id}", self.pending)
            self.assertEqual(base64.b64decode(body["content"]), self.data)

    def test_retry_uses_the_same_pr_or_credit_without_writes(self):
        self.issue["state"] = "closed"
        self.pending["Alice:" + self.branch] = {"html_url": "existing"}
        with (
            patch.object(calibration, "github", self.github),
            patch("sys.stderr", new_callable=io.StringIO),
        ):
            receipt = calibration.submit(self.run_id)
            self.assertEqual(receipt, {"status": "already open", "url": "existing"})
            self.pending.clear()
            self.credits.update({self.legacy_path, self.path})
            receipt = calibration.submit(self.run_id)
            self.assertEqual(receipt["status"], "already credited")
            self.assertTrue(receipt["url"].endswith("/blob/main/" + self.path))
        self.assertTrue(all(method == "GET" for _, method, _ in self.calls))

    def test_run_id_must_be_exact_and_cannot_be_used_in_preview(self):
        with patch.object(calibration, "github") as api:
            for invalid in ("", "a" * 31, "a" * 33, "Z" * 32, "F" * 32, "../" + "0" * 29):
                with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                    calibration.submit(invalid)
            api.assert_not_called()
        helper = str(calibration.ROOT / "tools/github_calibration.py")
        preview = subprocess.run(
            [sys.executable, "-I", "-S", helper, "--run-id", self.run_id],
            capture_output=True,
            timeout=15,
        )
        self.assertEqual(preview.returncode, 2)
        self.assertIn(b"--submit", preview.stderr)

    def test_changed_code_stops_before_writing(self):
        with (
            patch.dict(calibration.PINS, {calibration.BASELINE: "0" * 64}),
            patch.object(calibration, "github", return_value={"login": "Alice", "id": 73}) as api,
            patch("sys.stderr", new_callable=io.StringIO) as log,
        ):
            with self.assertRaises(ValueError):
                calibration.submit(self.run_id)
            api.assert_called_once_with("user")
            self.assertIn(self.run_id, log.getvalue())

    def test_trusted_check_binds_the_diff_to_the_author_and_exact_bytes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            env = {**os.environ, "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull}
            for key in ("GIT_DIR", "GIT_INDEX_FILE", "GIT_WORK_TREE"):
                env.pop(key, None)

            def git(*args):
                return subprocess.check_output(["git", *args], cwd=root, env=env).decode().strip()

            git("init", "-q")
            empty = git("write-tree")
            path = root / self.path
            path.parent.mkdir(parents=True)

            def check(data, login="Alice", user_id="73", filename=self.path, extra=False):
                git("read-tree", "--empty")
                (root / filename).write_bytes(data)
                git("add", "--", filename)
                if extra:
                    git("add", "other")
                result = subprocess.run(
                    [
                        sys.executable,
                        "-I",
                        "-S",
                        str(calibration.ROOT / "tools/check_calibration_pr.py"),
                    ],
                    cwd=root,
                    capture_output=True,
                    timeout=15,
                    env=dict(
                        env, BASE=empty, GITHUB_SHA=git("write-tree"), LOGIN=login, USER_ID=user_id
                    ),
                )
                return result.returncode == 0

            self.assertTrue(check(self.data))
            self.assertTrue(check(self.data, filename=self.legacy_path))
            for bad_id in ("", "A" * 32, "a" * 31, "a" * 33, "g" * 32, self.run_id + ".json"):
                with self.subTest(bad_id=bad_id):
                    self.assertFalse(check(self.data, filename=self.path.replace(self.run_id, bad_id)))
            self.assertFalse(check(self.data, login="Bob"))
            self.assertFalse(check(self.data, user_id="74"))
            self.assertFalse(check(self.data.replace(b"-495658", b"-495659")))
            self.assertFalse(check(self.data + b"private text"))
            (root / "other").write_text("extra file")
            self.assertFalse(check(self.data, extra=True))
