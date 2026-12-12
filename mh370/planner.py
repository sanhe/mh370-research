"""Generate one reviewable follow-up from the public timing calibration."""

from __future__ import annotations

from .client import Client, Document, ResearchError, document, identifier, json_equal
from .runner import ROOT, Budget, _deadline, compatible_task, local_protocol, measure, task_pages

TASK = "timing-calibration"
TITLE = "Can rounding account for both published timing calibration residuals?"


def _existing_task(client: Client) -> str | None:
    """Search all categories. Older servers return 100 rows per full page without a cursor."""
    for rows in task_pages(client, query=TITLE):
        for item in rows:
            if item["title"] == TITLE:
                return identifier(item["id"])
    return None


def _references(client: Client, context: Document, result: Document) -> list[str]:
    """Cite only recently published calculations matching the local result, never remote prose."""
    recent = {r["id"] for r in context.get("previous_experiments", [])[:10]}
    if not recent:
        return []
    references = []
    rows = client.records(kind="experiment", q=TASK).get("items")
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise ResearchError("Expected a list of research records")
    for row in rows[:100]:
        details = row.get("details")
        if (
            row.get("status") == "published"
            and identifier(row.get("id")) in recent
            and isinstance(details, dict)
            and details.get("task") == TASK
            and json_equal(details.get("result"), result)
        ):
            references.append(row["id"])
    return sorted(set(references))[:3]


def plan(client: Client, task_id: str, budget: Budget, *, submit: bool = False) -> Document:
    """Preview a single plan by default. Never claim a lease or upload a measurement."""
    with _deadline(budget.seconds):
        if task_id != TASK or not json_equal(client.protocol(), local_protocol()):
            raise ResearchError("Unsupported task or changed protocol")
        task = client.task(TASK)
        if task.get("id") != TASK or not compatible_task(task):
            raise ResearchError("Task and local benchmark do not match")
        existing = _existing_task(client)
        if existing:
            return {"status": "skipped", "existing_task": existing}

        spec = document((ROOT / "benchmarks/atsb-bto-v1.json").read_bytes())
        attempt = measure("local-plan", budget)
        result = attempt["result"]
        metrics = ("mean_bias_us", "peak_error_km")
        gaps = {key: result[key] - spec["published"][key] for key in metrics}
        if not any(abs(gap) > 1e-6 for gap in gaps.values()):
            return {"status": "skipped", "reason": "No numerical gap to investigate"}
        if any(abs(gaps[key]) > spec["absolute_tolerance"][key] for key in metrics):
            raise ResearchError(
                "Calibration outside the frozen tolerances. Investigate before planning."
            )
        proposal = {
            "kind": "plan",
            "parent_id": TASK,
            "category": "satellite-data",
            "title": TITLE,
            "description": (
                f"Computed minus published values in ATSB Appendix G, Table 2 are "
                f"{gaps['mean_bias_us']:+.6f} µs for mean bias and "
                f"{gaps['peak_error_km']:+.6f} km for peak round-trip error. "
                "Both pass separate tolerances. Can a single set of unrounded delays explain both?"
            ),
            "details": {
                "datasets": [spec["dataset_id"]],
                "experiments": _references(client, task["context"], result),
                "benchmark_id": spec["benchmark_id"],
                "code_sha256": attempt["code_sha256"],
                "dataset_sha256": result["dataset_sha256"],
                "published": spec["published"],
                "computed": {key: result[key] for key in metrics},
                "motivation": "Separate error bounds do not establish joint feasibility.",
                "method": (
                    "Hold observed BTO fixed. Vary each of 17 delays by at most 0.5 µs. "
                    "Bound the mean within 0.5 µs of the printed mean and the maximum absolute "
                    "residual times 0.299792458 km/µs within 0.05 km of the printed peak. "
                    "Enumerate each extremal row and sign as a linear feasibility problem."
                ),
                "compute": "34 small linear constraint systems, one CPU, no model calls.",
                "subtasks": [
                    "Verify all 17 delay intervals and the two reporting intervals against the printed table.",
                    "Solve all 34 signed extremum cases, preserving repeated timestamps and full precision.",
                    "Independently verify one feasible witness or all infeasibility certificates.",
                ],
                "acceptance": (
                    "Report one delay vector matching both intervals or certificates excluding every "
                    "case. Mark unresolved numerical boundaries inconclusive. Feasibility alone "
                    "cannot identify the cause of the residuals."
                ),
            },
        }
        return client.propose(proposal) if submit else proposal
