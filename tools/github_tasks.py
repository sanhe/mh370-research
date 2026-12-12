"""Find public method candidates. Read GitHub metadata without credentials or writes."""

import json
import re
import sys
from collections import Counter, defaultdict
from http.client import HTTPException, HTTPSConnection
from pathlib import Path

GUIDE = Path(__file__).resolve().parents[1] / "docs/github-tasks.md"
CALIBRATION = "timing-calibration"
OWNER_ID = 6287052
MAX_BYTES = 8 * 1024 * 1024


class QueueError(ValueError):
    """A fixed diagnostic safe to show without printing a remote response."""


def get(path):
    connection = HTTPSConnection("api.github.com", timeout=10)
    try:
        connection.request(
            "GET",
            "/repos/sanhe/mh370-research/" + path,
            headers={"Accept": "application/vnd.github+json", "User-Agent": "Open-Search-MH370/1"},
        )
        response = connection.getresponse()
        if response.status != 200:
            raise QueueError(f"GitHub HTTP {response.status}")
        raw = response.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise QueueError("Oversized GitHub response")
        return json.loads(raw)
    finally:
        connection.close()


def pages(path):
    separator = "&" if "?" in path else "?"
    # A full final page can hide files beyond GitHub's PR file limit.
    for page in range(1, 31):
        rows = get(f"{path}{separator}per_page=100&page={page}")
        if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
            raise QueueError("Invalid GitHub list")
        yield from rows
        if len(rows) < 100:
            return
    raise QueueError("Incomplete pagination")


def method(path):
    parts = path.split("/", 2)
    return parts[1] if len(parts) >= 2 and parts[0] == "methods" else None


def classify(item, approved):
    body = (item.get("body") or "").splitlines()
    marker = re.fullmatch(r"<!-- mh370-task:v1:([a-z0-9-]+) -->", body[0]) if body else None
    task = marker[1] if marker else None
    if task == CALIBRATION:
        return task, "optional"
    if task not in approved:
        return None, "unrecognized"
    if item["assignees"] != [] or item["locked"] is not False:
        return task, "assigned_or_locked"
    if (
        len(body) < 2
        or body[1] != f"**Open for contributions** · `{task}`"
        or any(label["name"].lower() in {"blocked", "paused"} for label in item["labels"])
    ):
        return task, "not_open_for_contributions"
    return task, None


def queue():
    guide = GUIDE.read_text(encoding="utf-8")
    approved = set(re.findall(r"^\| `([a-z0-9-]+)` \|", guide, re.M)) - {CALIBRATION}
    if not approved:
        raise QueueError("Missing method catalogue")

    # The issues endpoint includes open PRs, even drafts without an issue reference.
    issues = {}
    pulls = set()
    for item in pages("issues?state=open"):
        number = item["number"]
        if type(number) is not int or number < 1 or number in issues or number in pulls:
            raise QueueError("Invalid or repeated issue number")
        if item["state"] != "open":
            continue
        if "pull_request" in item:
            pulls.add(number)
            continue
        user = item.get("user") or {}
        if (
            user.get("login") != "sanhe"
            or user.get("id") != OWNER_ID
            or not item["title"].startswith("[Research] ")
        ):
            continue
        issues[number] = classify(item, approved)

    overlaps = defaultdict(set)
    on_main = set()
    if any(reason is None for _, reason in issues.values()):
        for number in pulls:
            for file in pages(f"pulls/{number}/files"):
                overlaps[method(file["filename"])].add(number)
                if "previous_filename" in file:
                    overlaps[method(file["previous_filename"])].add(number)
        tree = get("git/trees/main?recursive=1")
        if tree["truncated"] is not False or not isinstance(tree["tree"], list):
            raise QueueError("Incomplete main tree")
        on_main = {method(entry["path"]) for entry in tree["tree"]}

    counts = Counter(task for task, _ in issues.values())
    result = {"candidates": [], "skipped": []}
    for number, (task, reason) in sorted(issues.items()):
        row = {"issue": number, "task": task}
        if task and task in overlaps:
            row["pulls"] = sorted(overlaps[task])
        if reason is None:
            if counts[task] > 1:
                reason = "duplicate_issue"
            elif task in on_main:
                reason = "on_main"
            elif task in overlaps:
                reason = "open_pr"
        if reason:
            row["reason"] = reason
            result["skipped"].append(row)
        else:
            result["candidates"].append(row)
    return result


def main():
    try:
        result = queue()
    except QueueError as exc:
        print(f"Queue unavailable. {exc}.", file=sys.stderr)
        return 1
    except (HTTPException, OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError):
        print("Queue unavailable. Check GitHub access and the task guide.", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
