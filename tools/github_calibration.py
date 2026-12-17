"""Compute the public calibration. Only --submit may open a GitHub pull request."""

import argparse
import base64
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import uuid
from pathlib import Path
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = "sanhe/mh370-research"
API = f"repos/{UPSTREAM}"
DIRECTORY = "contributions/atsb-bto-v1"
RUN_ID = r"[0-9a-f]{32}"
BASELINE = "benchmarks/baseline.py"
VALIDATOR = "validators/validate.py"
PINS = {
    BASELINE: "0a18803b7277d878f637e71cb5c9fa8931836fcdf2607cc5a7711ba926400b36",
    VALIDATOR: "6e05ab6f9f98396724e25d709ae57699aeb1c11f85e6a6fba1de636695ac5b80",
    "datasets/atsb-bto-2014.csv": "f850dd940334d913205d10c123288e5e1d86ae012c7c28906c3c27226f705062",
}


def calculate():
    for name, digest in PINS.items():
        path = ROOT / name
        if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Unapproved {name}. Use the reviewed release.")

    def run(name, data=b""):
        return subprocess.run(
            [sys.executable, "-I", "-S", name],
            cwd=ROOT,
            env={},
            input=data,
            check=True,
            capture_output=True,
            timeout=15,
        ).stdout

    raw = run(BASELINE)
    if json.loads(run(VALIDATOR, raw))["valid"] is not True:
        raise ValueError("Calibration rejected. Nothing was submitted.")
    return json.loads(raw)


def record(login, user_id, result, run_id=None):
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9-]{0,38}", login) or not re.fullmatch(
        r"[1-9][0-9]{0,19}", str(user_id)
    ):
        raise ValueError("Expected a GitHub user account.")
    row = {
        "github_id": int(user_id),
        "github_login": login,
        "code_sha256": PINS[BASELINE],
        "task": "timing-calibration",
        "result": result,
    }
    suffix = f"-{run_id}" if run_id is not None else ""
    path = f"{DIRECTORY}/{user_id}{suffix}.json"
    return path, (json.dumps(row, indent=2, sort_keys=True) + "\n").encode()


def github(path, method="GET", **fields):
    cmd = ["gh", "api", "--hostname", "github.com", "--method", method, path]
    if fields:
        cmd.extend(["--input", "-"])
    proc = subprocess.run(
        cmd,
        cwd=ROOT,
        input=json.dumps(fields).encode() if fields else b"",
        capture_output=True,
        timeout=30,
        env={**os.environ, "GH_PROMPT_DISABLED": "1"},
    )
    if proc.returncode:
        if path == "user":
            raise ValueError("Check GitHub access with gh auth status --hostname github.com.")
        raise ValueError(f"GitHub could not complete {method} {path.split('?')[0]}.")
    return json.loads(proc.stdout)


def require_open_calibration():
    issue = github(f"{API}/issues/25")
    marker = (
        "<!-- mh370-task:v1:timing-calibration -->\n"
        "**Open for contributions** · `timing-calibration`\n"
    )
    if not (
        isinstance(issue, dict)
        and issue.get("number") == 25
        and "pull_request" not in issue
        and issue.get("state") == "open"
        and issue.get("locked") is False
        and (issue.get("user") or {}).get("id") == 6287052
        and (issue.get("user") or {}).get("login") == "sanhe"
        and (issue.get("body") or "").replace("\r\n", "\n").startswith(marker)
    ):
        raise ValueError("Public calibration is paused or unavailable. Check issue #25.")


def submit(run_id=None):
    if run_id is None:
        run_id = uuid.uuid4().hex
    if not re.fullmatch(RUN_ID, run_id):
        raise ValueError("Expected 32 lowercase hexadecimal characters for --run-id.")
    print(f"Calibration run ID: {run_id}", file=sys.stderr, flush=True)

    user = github("user")
    login, user_id = user["login"], user["id"]
    path, content = record(login, user_id, calculate(), run_id)
    branch = f"calibration/atsb-bto-v1-{user_id}-{run_id}"
    head = f"{login}:{branch}"
    query = urlencode({"head": head, "base": "main", "state": "open"})
    pending = github(f"{API}/pulls?{query}")
    if pending:
        return {"status": "already open", "url": pending[0]["html_url"]}

    base = github(f"{API}/commits/main")["sha"]
    tree = github(f"{API}/git/trees/{base}?recursive=1")
    if tree["truncated"]:
        raise ValueError("Could not verify previous contributions.")
    if any(item["path"] == path for item in tree["tree"]):
        return {"status": "already credited", "url": f"https://github.com/{UPSTREAM}/blob/main/{path}"}

    target = API
    if login.lower() != UPSTREAM.split("/")[0]:
        require_open_calibration()
        fork = github(f"{API}/forks", "POST", default_branch_only=True)
        if fork["owner"]["id"] != user_id or not fork["fork"]:
            raise ValueError("Unexpected fork owner or repository.")
        target = "repos/" + fork["full_name"]
        for attempt in range(6):
            try:
                github(f"{target}/git/commits/{base}")
                break
            except ValueError:
                if attempt == 5:
                    raise
                time.sleep(2)

    # Never reset an existing branch. Resume only if the generated file is identical.
    refs = github(f"{target}/git/matching-refs/heads/{branch}")
    ref = next((r for r in refs if r["ref"] == f"refs/heads/{branch}"), None)
    if ref is None:
        require_open_calibration()
        github(f"{target}/git/refs", "POST", ref=f"refs/heads/{branch}", sha=base)
    if ref is not None and ref["object"]["sha"] != base:
        diff = github(f"{target}/compare/{base}...{ref['object']['sha']}")
        files = diff.get("files", [])
        if len(files) != 1 or files[0]["filename"] != path or files[0]["status"] != "added":
            raise ValueError("The contribution branch has unrelated changes.")
        existing = github(f"{target}/contents/{path}?ref={branch}")
        if base64.b64decode(existing["content"]) != content:
            raise ValueError("Existing calibration differs. No change was made.")
    else:
        identity = {"name": login, "email": f"{user_id}+{login}@users.noreply.github.com"}
        require_open_calibration()
        github(
            f"{target}/contents/{path}",
            "PUT",
            branch=branch,
            author=identity,
            committer=identity,
            message=f"Check the public ATSB timing calibration for {login}",
            content=base64.b64encode(content).decode("ascii"),
        )
    require_open_calibration()
    pr = github(
        f"{API}/pulls",
        "POST",
        head=head,
        base="main",
        title=f"Check the public ATSB timing calibration for {login}",
        body="I ran the 17-row ATSB timing calibration and its validator. "
        "Only the public numerical result and GitHub attribution are included. "
        "This checks arithmetic and does not establish a location or independent reproduction.",
    )
    return {"status": "opened", "url": pr["html_url"], "result": json.loads(content)["result"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--submit", action="store_true", help="publish a public calibration PR")
    parser.add_argument("--run-id", help="retry a submission using its original 32-character run ID")
    args = parser.parse_args()
    if args.run_id is not None and not args.submit:
        parser.error("--run-id requires --submit")
    try:
        print(json.dumps(submit(args.run_id) if args.submit else calculate(), sort_keys=True))
    except (ValueError, KeyError, OSError, subprocess.SubprocessError) as error:
        sys.exit(f"Calibration stopped. {error}")
