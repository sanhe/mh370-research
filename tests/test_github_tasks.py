"""Public task discovery uses simulated GitHub responses and no credentials."""

import io
import json
import unittest
from unittest.mock import patch

from tools import github_tasks as tasks

AUDIT = "transcription-audit"
UNITS = "timing-distance-units"


def issue(number, task, **changes):
    return {
        "number": number,
        "state": "open",
        "title": "[Research] Example",
        "user": {"login": "sanhe", "id": 6287052},
        "body": f"<!-- mh370-task:v1:{task} -->\n**Open for contributions** · `{task}`\n\nExample.",
        "assignees": [],
        "locked": False,
        "labels": [],
        **changes,
    }


def pull(number, draft=False):
    return {"number": number, "state": "open", "pull_request": {}, "draft": draft}


class PublicQueueTests(unittest.TestCase):
    def setUp(self):
        self.items = [issue(25, "timing-calibration"), issue(26, AUDIT), issue(27, UNITS)]
        self.tree = {"truncated": False, "tree": []}
        self.files = {}
        self.api = patch.object(tasks, "get", side_effect=self.get).start()
        self.addCleanup(patch.stopall)

    def get(self, path):
        if path == "git/trees/main?recursive=1":
            return self.tree
        if path == "issues?state=open&per_page=100&page=1":
            return self.items
        return self.files[path]

    def test_from_open_to_draft_to_merged(self):
        self.assertEqual([x["issue"] for x in tasks.queue()["candidates"]], [26, 27])
        self.items.append(pull(33, draft=True))
        path = f"methods/{AUDIT}/audit.py"
        self.files["pulls/33/files?per_page=100&page=1"] = [{"filename": path}]
        result = tasks.queue()
        self.assertEqual([x["issue"] for x in result["candidates"]], [27])
        self.assertEqual(result["skipped"][1]["pulls"], [33])
        self.items.pop()
        self.tree["tree"].append({"path": path})
        self.assertEqual(tasks.queue()["skipped"][1]["reason"], "on_main")

    def test_competing_changes_and_optional_calibration(self):
        for number, task in ((33, AUDIT), (34, UNITS), (35, AUDIT), (36, UNITS)):
            self.items.append(pull(number))
            self.files[f"pulls/{number}/files?per_page=100&page=1"] = [
                {"filename": f"methods/{task}/README.md"}
            ]
        result = tasks.queue()
        self.assertEqual(result["candidates"], [])
        self.assertEqual(result["skipped"][0]["reason"], "optional")
        self.assertEqual([x["pulls"] for x in result["skipped"][1:]], [[33, 35], [34, 36]])
        self.items.remove(pull(33))
        self.tree["tree"].append({"path": f"methods/{AUDIT}"})
        merged = tasks.queue()["skipped"][1]
        self.assertEqual(merged["reason"], "on_main")
        self.assertEqual(merged["pulls"], [35])

    def test_duplicates_and_renamed_methods(self):
        self.items.extend([issue(28, AUDIT), pull(30)])
        self.files["pulls/30/files?per_page=100&page=1"] = [
            {"filename": "other", "previous_filename": f"methods/{UNITS}/units.py"}
        ]
        result = tasks.queue()
        self.assertFalse(result["candidates"])
        self.assertEqual(
            [x["reason"] for x in result["skipped"]],
            ["optional", "duplicate_issue", "open_pr", "duplicate_issue"],
        )

    def test_exclude_ineligible_issues_and_never_repeat_remote_text(self):
        self.items = [
            issue(1, AUDIT, user={"login": "someone", "id": 2}),
            issue(2, AUDIT, title="unrelated"),
            issue(3, AUDIT, state="closed"),
            issue(4, AUDIT, assignees=[{}]),
            issue(5, UNITS, locked=True),
            issue(6, "timestamp-collisions", labels=[{"name": "Blocked"}]),
            issue(7, "bto-quantisation", body="<!-- mh370-task:v1:bto-quantisation -->\n**Paused**"),
            issue(8, "fake-task"),
            issue(9, "reverse-drift-control", body="**Open for contributions**"),
        ]
        result = tasks.queue()
        self.assertFalse(result["candidates"])
        self.assertNotIn("fake-task", json.dumps(result))
        self.assertNotIn("Example", json.dumps(result))

    def test_pagination_for_issues_and_files(self):
        self.items += [issue(i, AUDIT, title="other") for i in range(100, 197)]
        self.files["issues?state=open&per_page=100&page=2"] = [pull(42)]
        self.files["pulls/42/files?per_page=100&page=1"] = [{"filename": "other"}] * 100
        self.files["pulls/42/files?per_page=100&page=2"] = [{"filename": f"methods/{UNITS}/a.py"}]
        self.assertEqual([x["issue"] for x in tasks.queue()["candidates"]], [26])

    def test_incomplete_or_failed_reads_never_look_like_empty_queues(self):
        self.tree["truncated"] = True
        with self.assertRaises(ValueError):
            tasks.queue()
        self.api.side_effect = OSError("private diagnostic")
        with (
            patch("sys.stdout", new_callable=io.StringIO) as out,
            patch("sys.stderr", new_callable=io.StringIO) as err,
        ):
            self.assertEqual(tasks.main(), 1)
        self.assertEqual(out.getvalue(), "")
        self.assertNotIn("private diagnostic", err.getvalue())
        self.assertIn("unavailable", err.getvalue())

    def test_a_partial_pr_file_list_cannot_clear_a_candidate(self):
        self.items.append(pull(30))
        self.files["pulls/30/files?per_page=100&page=1"] = {"message": "unexpected"}
        with self.assertRaises(tasks.QueueError):
            tasks.queue()


class PublicAccessTests(unittest.TestCase):
    def test_one_anonymous_get_and_no_redirects(self):
        with patch.object(tasks, "HTTPSConnection") as transport:
            connection = transport.return_value
            connection.getresponse.return_value.status = 302
            with self.assertRaises(tasks.QueueError):
                tasks.get("issues")
        transport.assert_called_once_with("api.github.com", timeout=10)
        connection.request.assert_called_once()
        request = connection.request.call_args
        self.assertEqual(request.args, ("GET", "/repos/sanhe/mh370-research/issues"))
        self.assertEqual(set(request.kwargs["headers"]), {"Accept", "User-Agent"})
        connection.close.assert_called_once()
