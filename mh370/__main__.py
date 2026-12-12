"""Public command line interface. All normal output is JSON."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from .client import ACCEPTED_STATUSES, MAX_REQUEST, Client, Document, ResearchError, document
from .planner import plan
from .runner import JACKKNIFE_TASK, Budget, measure, run


def _load(path: Path) -> Document:
    with path.open("rb") as f:
        raw = f.read(MAX_REQUEST + 1)
    if len(raw) > MAX_REQUEST:
        raise ResearchError("Input file exceeds 64 KiB")
    return document(raw)


def _limits(parser: argparse.ArgumentParser, *, auto: bool = False) -> None:
    parser.add_argument("--seconds", type=int, required=auto, default=60, help="wall clock seconds")
    parser.add_argument("--cpu-seconds", type=int, default=5, help="per benchmark")
    parser.add_argument(
        "--memory-mib", type=int, help="Linux address space per benchmark, default 256 MiB"
    )


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="python3 -m mh370", description="Open Search MH370 contributor tools"
    )
    commands = p.add_subparsers(dest="command", required=True)
    commands.add_parser("protocol", help="read the server protocol")
    commands.add_parser("spec", help="read the OpenAPI definition")
    commands.add_parser("map", help="read public map features as GeoJSON")
    tasks = commands.add_parser("tasks", help="discover research tasks")
    records = commands.add_parser("records", help="search published records")
    records.add_argument("--id", dest="record_id", help="fetch the complete record with this exact ID")
    records.add_argument("--kind", default="")
    for search in (tasks, records):
        search.add_argument("--q", default="")
        search.add_argument("--category", default="")
        search.add_argument("--offset", type=int, default=0)
    task = commands.add_parser("task")
    task.add_argument("id")
    task.add_argument("--related-offset", type=int, default=0)
    for name in ("renew", "release", "submission", "request-reproduction"):
        commands.add_parser(name).add_argument("id")
    claim = commands.add_parser(
        "claim", help="claim an exclusive research or parallel replication lease"
    )
    claim.add_argument("id", help="task ID")
    claim.add_argument(
        "--purpose", default="research", choices=["research", "reproduction", "independent"]
    )
    claim.add_argument("--reproduces", help="published submission ID")
    make = commands.add_parser(
        "measure", help="emit a pinned benchmark submission locally without HTTP"
    )
    make.add_argument("id", help="lease ID")
    make.add_argument("--supersedes")
    _limits(make)
    jackknife = commands.add_parser(
        "jackknife", help="preview a leave-one-row-out timing check offline", allow_abbrev=False
    )
    jackknife.set_defaults(id=JACKKNIFE_TASK, include_jackknife=True)
    jackknife.add_argument("--submit", action="store_true", help="claim and submit for review")
    _limits(jackknife)
    submit = commands.add_parser("submit", help="submit or retry a structured result")
    submit.add_argument("file", type=Path)
    submit.add_argument("--key", required=True, help="unique UUID, reuse only with an unchanged body")
    commands.add_parser("propose", help="request review of a proposal").add_argument("file", type=Path)
    planning = commands.add_parser("plan", help="draft a follow-up from the pinned timing calculation")
    planning.add_argument("id", help="timing-calibration")
    planning.add_argument("--submit", action="store_true", help="send one proposal for review")
    _limits(planning)
    appeal = commands.add_parser("appeal")
    appeal.add_argument("id", help="submission ID")
    appeal.add_argument("reason")
    one = commands.add_parser("run", help="claim, compute and submit a single reviewed benchmark")
    one.add_argument("id", help="task ID")
    one.add_argument("--reproduce", help="published submission ID from another contributor")
    one.add_argument("--supersedes", help="prior attempt ID to correct")
    _limits(one)
    auto = commands.add_parser(
        "auto", help="process only pinned benchmarks within explicit limits", allow_abbrev=False
    )
    auto.add_argument("--max-tasks", type=int, required=True)
    auto.add_argument(
        "--include-jackknife", action="store_true", help="also allow timing-jackknife for review"
    )
    _limits(auto, auto=True)
    return p


def dispatch(client: Client, args: argparse.Namespace) -> Document:
    match args.command:
        case "protocol":
            return client.protocol()
        case "spec":
            return client.spec()
        case "map":
            return client.map()
        case "tasks":
            return client.tasks(q=args.q, category=args.category, offset=args.offset)
        case "task":
            return client.task(args.id, related_offset=args.related_offset)
        case "records":
            return client.records(
                kind=args.kind,
                q=args.q,
                category=args.category,
                offset=args.offset,
                record_id=args.record_id,
            )
        case "claim":
            return client.claim(args.id, args.purpose, args.reproduces)
        case "renew":
            return client.renew(args.id)
        case "release":
            return client.release(args.id)
        case "submit":
            return client.submit(_load(args.file), key=args.key)
        case "submission":
            return client.submission(args.id)
        case "request-reproduction":
            return client.request_reproduction(args.id)
        case "appeal":
            return client.appeal(args.id, args.reason)
        case "plan":
            budget = Budget(args.seconds, 1, args.cpu_seconds, args.memory_mib)
            return plan(client, args.id, budget, submit=args.submit)
        case "propose":
            return client.propose(_load(args.file))
        case _:
            raise ResearchError("Unknown command")


def emit(data: Document) -> None:
    print(json.dumps(data, allow_nan=False, sort_keys=True), flush=True)


def main() -> int:
    args = parser().parse_args()
    try:
        if args.command == "measure":
            emit(
                measure(
                    args.id, Budget(args.seconds, 1, args.cpu_seconds, args.memory_mib), args.supersedes
                )
            )
            return 0
        if args.command == "jackknife" and not args.submit:
            budget = Budget(args.seconds, 1, args.cpu_seconds, args.memory_mib)
            emit(measure("offline-jackknife", budget, jackknife=True))
            return 0
        client = Client(os.getenv("MH370_URL", ""), os.getenv("MH370_TOKEN"))
        if args.command in ("run", "auto", "jackknife"):
            budget = Budget(
                args.seconds, getattr(args, "max_tasks", 1), args.cpu_seconds, args.memory_mib
            )
            count = 0
            for event in run(
                client,
                budget,
                task_id=getattr(args, "id", None),
                reproduce=getattr(args, "reproduce", None),
                supersedes=getattr(args, "supersedes", None),
                include_jackknife=getattr(args, "include_jackknife", False),
            ):
                count += 1
                emit(event)
                if event["receipt"].get("status") not in ACCEPTED_STATUSES:
                    return 2
            if count == 0:
                emit({"attempts": 0, "reason": "No eligible reviewed benchmark tasks"})
            return 0
        result = dispatch(client, args)
        emit(result)
        return 2 if args.command == "submit" and result.get("status") not in ACCEPTED_STATUSES else 0
    except (OSError, ValueError, ResearchError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
