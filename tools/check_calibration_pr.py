"""Verify the merge diff as data against the trusted base and GitHub event author."""

import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from github_calibration import RUN_ID, calculate, record  # noqa: E402


def git(*args):
    return subprocess.check_output(["git", *args], timeout=30)


def verify(base, merge, login, user_id):
    legacy_path, expected = record(login, user_id, calculate())
    prefix = re.escape(legacy_path.removesuffix(".json"))
    changes = git("diff", "--no-renames", "--name-status", "-z", base, merge).decode("ascii")
    match = re.fullmatch(rf"A\0({prefix}(?:-{RUN_ID})?\.json)\0", changes)
    if not match:
        raise ValueError("Add only the calibration file for the pull request author.")
    path = match[1]
    entry = git("ls-tree", merge, "--", path)
    if not entry.startswith(b"100644 blob "):
        raise ValueError("Expected a regular, non-executable file.")
    obj = f"{merge}:{path}"
    if int(git("cat-file", "-s", obj)) != len(expected) or git("cat-file", "blob", obj) != expected:
        raise ValueError("The submitted bytes do not match the approved calculation and author.")


if __name__ == "__main__":
    verify(os.environ["BASE"], os.environ["GITHUB_SHA"], os.environ["LOGIN"], os.environ["USER_ID"])
    print("Verified the public timing calibration for the GitHub pull request author.")
