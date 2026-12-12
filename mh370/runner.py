"""Pinned local calculations. Remote strings never become executable input."""

from __future__ import annotations

import hashlib
import json
import os
import platform
import signal
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from types import FrameType
from uuid import uuid4

from .client import (
    ACCEPTED_STATUSES,
    MAX_REQUEST,
    Client,
    Document,
    ResearchError,
    document,
    identifier,
    json_equal,
)

ROOT = Path(__file__).resolve().parents[1]
OUTBOX = ROOT / "working" / "outbox"
BENCHMARK = "atsb-bto-v1"
FILES = {"code_sha256": "benchmarks/baseline.py", "dataset_sha256": "datasets/atsb-bto-2014.csv"}
JACKKNIFE_TASK = "timing-jackknife"
JACKKNIFE_FILES = {**FILES, "code_sha256": "benchmarks/jackknife.py"}
# This optional adapter submits for review outside the v1 automatic release list.
JACKKNIFE_REQUIREMENTS: Document = {
    "adapter": "atsb-bto-jackknife-v1",
    "code_sha256": "1bbcd14b176d4b2f5484085e4ed7112012a8898eee115908c435fe161ab7e900",
    "dataset_sha256": "f850dd940334d913205d10c123288e5e1d86ae012c7c28906c3c27226f705062",
    "datasets": ["atsb-bto-2014"],
    "method": (
        "Omit one row at a time in printed order. Recompute mean bias in microseconds on "
        "the other 16 messages, keeping repeated timestamps distinct."
    ),
}

# No shell, user site, installed third-party packages, network requests or provider credentials.
# Only this constant bootstrap and the reviewed code/data pair are executed.
_BOOTSTRAP = """
import resource, runpy, sys
cpu, mib = map(int, sys.argv[1:3])
resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu))
resource.setrlimit(resource.RLIMIT_FSIZE, (65536, 65536))
if mib:
    resource.setrlimit(resource.RLIMIT_AS, (mib * 1048576, mib * 1048576))
runpy.run_path(sys.argv[3], run_name="__main__")
"""


@dataclass(frozen=True)
class Budget:
    seconds: int = 60
    max_tasks: int = 1
    cpu_seconds: int = 5
    memory_mib: int | None = None

    def __post_init__(self) -> None:
        if not (
            1 <= self.seconds <= 3600 and 1 <= self.max_tasks <= 100 and 1 <= self.cpu_seconds <= 60
        ):
            raise ResearchError("Use 1–3600 wall seconds, 1–100 tasks and 1–60 CPU seconds per run")
        if self.memory_mib is not None and (
            not sys.platform.startswith("linux") or not 1 <= self.memory_mib <= 4096
        ):
            raise ResearchError("A requested memory limit needs Linux and 1–4096 MiB")


class _DeadlineExpired(ResearchError):
    pass


@contextmanager
def _deadline(seconds: int) -> Iterator[None]:
    def stop(signum: int, frame: FrameType | None) -> None:
        raise _DeadlineExpired("Wall-clock budget exhausted. Check outstanding leases before retrying.")

    if not hasattr(signal, "setitimer") or signal.getitimer(signal.ITIMER_REAL)[0] > 0:
        raise ResearchError("A free POSIX wall-clock timer is required")
    old_handler = signal.signal(signal.SIGALRM, stop)
    try:
        signal.setitimer(signal.ITIMER_REAL, seconds)
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, old_handler)


def local_protocol() -> Document:
    return document((ROOT / "protocols/v1.json").read_bytes())


def _checked_inputs(*, jackknife: bool = False) -> dict[str, bytes]:
    pins = JACKKNIFE_REQUIREMENTS if jackknife else local_protocol()["automatic_benchmarks"][BENCHMARK]
    inputs = {}
    for key, path in (JACKKNIFE_FILES if jackknife else FILES).items():
        data = (ROOT / path).read_bytes()
        if hashlib.sha256(data).hexdigest() != pins[key]:
            raise ResearchError(f"{path} differs from the reviewed local hash")
        inputs[path] = data
    return inputs


def measure(
    lease_id: str, budget: Budget, supersedes: str | None = None, *, jackknife: bool = False
) -> Document:
    """Construct a complete submission. The lease ID never enters the benchmark process."""
    identifier(lease_id)
    inputs = _checked_inputs(jackknife=jackknife)
    script = (JACKKNIFE_FILES if jackknife else FILES)["code_sha256"]
    memory = budget.memory_mib or (256 if sys.platform.startswith("linux") else 0)
    with tempfile.TemporaryDirectory(prefix="mh370-") as directory:
        root = Path(directory)
        for path, data in inputs.items():
            dest = root / path
            dest.parent.mkdir(exist_ok=True)
            dest.write_bytes(data)
        with tempfile.TemporaryFile(dir=root) as output:
            try:
                subprocess.run(
                    [
                        sys.executable,
                        "-I",
                        "-S",
                        "-c",
                        _BOOTSTRAP,
                        str(budget.cpu_seconds),
                        str(memory),
                        script,
                    ],
                    cwd=root,
                    env={},
                    stdin=subprocess.DEVNULL,
                    stdout=output,
                    stderr=subprocess.DEVNULL,
                    check=True,
                    timeout=budget.seconds,
                )
            except subprocess.SubprocessError as exc:
                raise ResearchError("Pinned benchmark failed or exceeded its local limits") from exc
            output.seek(0)
            result = document(output.read(MAX_REQUEST))
    expected = JACKKNIFE_REQUIREMENTS["adapter"] if jackknife else BENCHMARK
    if result.get("benchmark_id") != expected:
        raise ResearchError("Unexpected local result")
    body: Document = {
        "lease_id": lease_id,
        "code_sha256": hashlib.sha256(inputs[script]).hexdigest(),
        "result": result,
        "environment": {
            "python": platform.python_version(),
            "platform": platform.system(),
            "clean": True,
        },
    }
    if supersedes is not None:
        body["supersedes"] = identifier(supersedes)
    return body


def _save_attempt(body: Document) -> str:
    """Save only the exact request, never credentials. File stem is its idempotency key."""
    OUTBOX.mkdir(mode=0o700, parents=True, exist_ok=True)
    key = str(uuid4())
    path = OUTBOX / (key + ".json")
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=OUTBOX) as file:
        json.dump(body, file, allow_nan=False, separators=(",", ":"), ensure_ascii=False)
        file.flush()
        os.fsync(file.fileno())
        # A hard link publishes the complete private file atomically and never replaces an old key.
        os.link(file.name, path)
    return key


def task_rows(response: Document) -> list[Document]:
    """Validate the entire discovery page before selecting any task."""
    rows = response.get("items")
    if not isinstance(rows, list) or len(rows) > 100:
        raise ResearchError("Malformed task list")
    for row in rows:
        if (
            not isinstance(row, dict)
            or not all(
                isinstance(row.get(k), str) for k in ("title", "category", "description", "status")
            )
            or not isinstance(row.get("requirements"), dict)
            or "benchmark" not in row
            or not isinstance(row["benchmark"], str | None)
        ):
            raise ResearchError("Malformed task list entry")
        identifier(row.get("id"))
    return rows


def task_pages(client: Client, *, query: str = "") -> Iterator[list[Document]]:
    """Follow explicit continuations within the caller's wall-clock budget."""
    offset = 0
    seen: set[str] = set()
    while True:
        page = client.tasks(q=query, offset=offset)
        rows = task_rows(page)
        ids = {row["id"] for row in rows}
        if seen.intersection(ids):
            raise ResearchError("Repeated task across search pages")
        seen.update(ids)
        legacy = offset + len(rows) if query and len(rows) == 100 else None
        following = page.get("next_offset", legacy)
        if following is not None and (
            type(following) is not int or not rows or following != offset + len(rows)
        ):
            raise ResearchError("Incomplete task search")
        yield rows
        if following is None:
            return
        offset = following


def compatible_task(task: Document) -> bool:
    pins = local_protocol()["automatic_benchmarks"][BENCHMARK]
    requirements = task.get("requirements")
    context = task.get("context")
    if not isinstance(context, dict) or context.get("datasets") != [pins["dataset_id"]]:
        return False
    history = context.get("previous_experiments", [])
    if not isinstance(history, list):
        return False
    for entry in history:
        if not isinstance(entry, dict):
            return False
        identifier(entry.get("id"))
    return (
        task.get("benchmark") == BENCHMARK
        and isinstance(requirements, dict)
        and requirements.get("code_sha256") == pins["code_sha256"]
        and requirements.get("datasets") == [pins["dataset_id"]]
        and json_equal(requirements.get("method"), document((ROOT / pins["definition"]).read_bytes()))
    )


def _check_lease(lease: Document, purpose: str) -> None:
    if lease.get("purpose") != purpose:
        raise ResearchError("Claimed lease purpose mismatch")
    expiry = lease.get("expires_at")
    if not isinstance(expiry, str):
        raise ResearchError("Missing or invalid lease expiry")
    try:
        deadline = datetime.fromisoformat(expiry)
    except ValueError as exc:
        raise ResearchError("Invalid lease expiry") from exc
    if deadline.tzinfo is None or deadline <= datetime.now(UTC):
        raise ResearchError("Lease expired or missing a time zone")


def _compatible_jackknife(task: Document) -> bool:
    requirements = task.get("requirements")
    return (
        task.get("id") == JACKKNIFE_TASK
        and task.get("benchmark") is None
        and isinstance(requirements, dict)
        and all(requirements.get(key) == value for key, value in JACKKNIFE_REQUIREMENTS.items())
    )


def run(
    client: Client,
    budget: Budget,
    *,
    task_id: str | None = None,
    reproduce: str | None = None,
    supersedes: str | None = None,
    include_jackknife: bool = False,
) -> Iterator[Document]:
    """Bound the entire foreground CLI run, including HTTP waits and claim attempts."""
    if task_id is None and (reproduce or supersedes):
        raise ResearchError("Target one task for reproduction or correction")
    if task_id == JACKKNIFE_TASK and (not include_jackknife or reproduce):
        raise ResearchError("Use jackknife --submit for the sensitivity check under review")
    with _deadline(budget.seconds):
        if not json_equal(client.protocol(), local_protocol()):
            raise ResearchError(
                "Server and reviewed protocol differ. Review the release before continuing."
            )
        if task_id != JACKKNIFE_TASK:
            _checked_inputs()
        if include_jackknife:
            _checked_inputs(jackknife=True)
        if task_id is not None:
            targets = [identifier(task_id)]
        else:
            targets = []
            for items in task_pages(client):
                targets.extend(
                    dict.fromkeys(
                        t["id"]
                        for t in items
                        if t["status"] == "available"
                        and (
                            include_jackknife and _compatible_jackknife(t)
                            if t["id"] == JACKKNIFE_TASK
                            else t["benchmark"] == BENCHMARK
                        )
                    )
                )
                if len(targets) >= budget.max_tasks:
                    break
        for target in targets[: budget.max_tasks]:
            task = client.task(target)
            jackknife = target == JACKKNIFE_TASK
            compatible = _compatible_jackknife(task) if jackknife else compatible_task(task)
            statuses = {"available", "leased"} if reproduce else {"available"}
            if (
                task.get("id") != target
                or not compatible
                or not isinstance(task.get("status"), str)
                or task.get("status") not in statuses
            ):
                raise ResearchError("Task is unavailable or not approved for local automation")
            purpose = "reproduction" if reproduce else "research"
            lease = client.claim(target, purpose, reproduce)
            lease_id = identifier(lease.get("id"))
            if lease.get("task_id") != target:
                raise ResearchError("Claimed task mismatch")
            try:
                _check_lease(lease, purpose)
                body = measure(lease_id, budget, supersedes, jackknife=jackknife)
                key = _save_attempt(body)
            except _DeadlineExpired as exc:
                raise ResearchError(
                    f"Wall-clock budget exhausted before submission. Run python3 -m mh370 release {lease_id}"
                ) from exc
            except (OSError, ResearchError):
                try:
                    client.release(lease_id)
                except ResearchError as exc:
                    raise ResearchError(
                        f"Lease release unconfirmed. Retry python3 -m mh370 release {lease_id}"
                    ) from exc
                raise
            try:
                receipt = client.submit(body, key=key)
            except ResearchError as exc:
                raise ResearchError(
                    f"{exc}. Verify receipt or retry working/outbox/{key}.json with key {key}"
                ) from exc
            if jackknife and receipt.get("status") == "published":
                raise ResearchError(
                    f"Unexpected automatic publication of {JACKKNIFE_TASK} for key {key}. "
                    "Stop and check the operator's review policy. Do not retry."
                )
            yield {"task_id": target, "key": key, "receipt": receipt}
            if receipt.get("status") not in ACCEPTED_STATUSES:
                return
