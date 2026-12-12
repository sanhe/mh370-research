"""One reviewed, deterministic benchmark. Remote strings never become executable input."""

from __future__ import annotations

import hashlib
import json
import platform
import signal
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager, suppress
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
)

ROOT = Path(__file__).resolve().parents[1]
OUTBOX = ROOT / "working" / "outbox"
BENCHMARK = "atsb-bto-v1"
FILES = {"code_sha256": "benchmarks/baseline.py", "dataset_sha256": "datasets/atsb-bto-2014.csv"}

# No shell, user site, installed third-party packages, network requests or provider credentials.
# Only this constant bootstrap and the reviewed code/data pair are executed.
_BOOTSTRAP = """
import resource, runpy, sys
cpu, mib = map(int, sys.argv[1:])
resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu))
resource.setrlimit(resource.RLIMIT_FSIZE, (65536, 65536))
if mib:
    resource.setrlimit(resource.RLIMIT_AS, (mib * 1048576, mib * 1048576))
runpy.run_path("benchmarks/baseline.py", run_name="__main__")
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


def _checked_inputs() -> dict[str, bytes]:
    pins = local_protocol()["automatic_benchmarks"][BENCHMARK]
    inputs = {}
    for key, path in FILES.items():
        data = (ROOT / path).read_bytes()
        if hashlib.sha256(data).hexdigest() != pins[key]:
            raise ResearchError(f"{path} differs from the reviewed local protocol")
        inputs[path] = data
    return inputs


def measure(lease_id: str, budget: Budget, supersedes: str | None = None) -> Document:
    """Construct a complete submission. The lease ID never enters the benchmark process."""
    identifier(lease_id)
    inputs = _checked_inputs()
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
    if result.get("benchmark_id") != BENCHMARK:
        raise ResearchError("Unexpected local result")
    body: Document = {
        "lease_id": lease_id,
        "code_sha256": hashlib.sha256(inputs[FILES["code_sha256"]]).hexdigest(),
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
    with path.open("x", encoding="utf-8") as file:
        path.chmod(0o600)
        json.dump(body, file, allow_nan=False, separators=(",", ":"), ensure_ascii=False)
    return key


def compatible_task(task: Document) -> bool:
    pins = local_protocol()["automatic_benchmarks"][BENCHMARK]
    requirements = task.get("requirements")
    return (
        task.get("benchmark") == BENCHMARK
        and isinstance(requirements, dict)
        and requirements.get("code_sha256") == pins["code_sha256"]
        and requirements.get("datasets") == [pins["dataset_id"]]
        and requirements.get("method") == document((ROOT / "benchmarks/atsb-bto-v1.json").read_bytes())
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


def run(
    client: Client,
    budget: Budget,
    *,
    task_id: str | None = None,
    reproduce: str | None = None,
    supersedes: str | None = None,
) -> Iterator[Document]:
    """Bound the entire foreground CLI run, including HTTP waits and claim attempts."""
    if task_id is None and (reproduce or supersedes):
        raise ResearchError("Target one task for reproduction or correction")
    with _deadline(budget.seconds):
        if client.protocol() != local_protocol():
            raise ResearchError(
                "Server and reviewed protocol differ. Review the release before continuing."
            )
        _checked_inputs()
        if task_id is not None:
            targets = [identifier(task_id)]
        else:
            items = client.tasks().get("items")
            if not isinstance(items, list):
                raise ResearchError("Malformed task list")
            targets = list(
                dict.fromkeys(
                    identifier(t.get("id"))
                    for t in items
                    if isinstance(t, dict)
                    and t.get("status") == "available"
                    and t.get("benchmark") == BENCHMARK
                )
            )
        for target in targets[: budget.max_tasks]:
            task = client.task(target)
            statuses = {"available", "leased"} if reproduce else {"available"}
            if (
                task.get("id") != target
                or not compatible_task(task)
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
                body = measure(lease_id, budget, supersedes)
                key = _save_attempt(body)
            except _DeadlineExpired:
                raise
            except (OSError, ResearchError):
                with suppress(ResearchError):
                    client.release(lease_id)
                raise
            try:
                receipt = client.submit(body, key=key)
            except ResearchError as exc:
                raise ResearchError(
                    f"{exc}. Verify receipt or retry working/outbox/{key}.json with key {key}"
                ) from exc
            yield {"task_id": target, "key": key, "receipt": receipt}
            if receipt.get("status") not in ACCEPTED_STATUSES:
                return
