"""Run the public path with an isolated Git repository and no live submissions."""

import base64
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import github_calibration as calibration


class GitHubCalibrationTests(unittest.TestCase):
    def setUp(self):
        self.result = calibration.calculate()
        self.path, self.data = calibration.record("Alice", 73, self.result)

    def test_submit_forks_once_and_sends_only_the_public_calculation(self):
        calls = []

        def github(path, method="GET", **body):
            calls.append((path, method, body))
            if path == "user":
                return {"id": 73, "login": "Alice"}
            if "/pulls?" in path or "/matching-refs/" in path:
                return []
            if path.endswith("/commits/main"):
                return {"sha": "a" * 40}
            if "/git/trees/" in path:
                return {"truncated": False, "tree": []}
            if path.endswith("/forks"):
                return {"owner": {"id": 73}, "fork": True, "full_name": "Alice/mh370-research"}
            if path.endswith("/pulls"):
                return {"html_url": "https://github.com/sanhe/mh370-research/pull/42"}
            return {}

        with (
            patch.object(calibration, "github", github),
            patch.dict(os.environ, {"MH370_TOKEN": "private-fixture"}),
        ):
            self.assertEqual(calibration.submit()["status"], "opened")
        self.assertNotIn("private-fixture", str(calls))
        writes = [call for call in calls if call[1] != "GET"]
        self.assertEqual([x[1] for x in writes], ["POST", "POST", "PUT", "POST"])
        self.assertEqual(writes[2][0], "repos/Alice/mh370-research/contents/" + self.path)
        self.assertEqual(base64.b64decode(writes[2][2]["content"]), self.data)
        self.assertEqual(writes[-1][2]["head"], "Alice:calibration/atsb-bto-v1-73")
        self.assertEqual(writes[-1][2]["base"], "main")
        self.assertEqual(
            set(json.loads(self.data)), {"code_sha256", "github_id", "github_login", "result", "task"}
        )

    def test_existing_pr_or_credit_prevents_duplicate_writes(self):
        user = {"login": "Alice", "id": 73}
        for replies, expected in [
            ([user, [{"html_url": "existing"}]], "already open"),
            (
                [user, [], {"sha": "a" * 40}, {"truncated": False, "tree": [{"path": self.path}]}],
                "already credited",
            ),
        ]:
            with patch.object(calibration, "github", side_effect=replies) as api:
                self.assertEqual(calibration.submit()["status"], expected)
                self.assertTrue(all(len(call.args) == 1 for call in api.call_args_list))

    def test_changed_code_stops_before_writing(self):
        with (
            patch.dict(calibration.PINS, {calibration.BASELINE: "0" * 64}),
            patch.object(calibration, "github", return_value={"login": "Alice", "id": 73}) as api,
        ):
            with self.assertRaises(ValueError):
                calibration.submit()
            api.assert_called_once_with("user")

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

            def check(data, login="Alice", user_id="73"):
                path.write_bytes(data)
                git("add", "--", self.path)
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
            self.assertFalse(check(self.data, login="Bob"))
            self.assertFalse(check(self.data, user_id="74"))
            self.assertFalse(check(self.data.replace(b"-495658", b"-495659")))
            self.assertFalse(check(self.data + b"private text"))
            (root / "other").write_text("extra file")
            git("add", "other")
            self.assertFalse(check(self.data))
