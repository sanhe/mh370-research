"""Compare a local transcription of ATSB AE-2014-054, Appendix G, Table 2 with the bundled rows.

Rows are aligned by printed position, never keyed by time, so a dropped message that shares a
UTC second with another message is still reported. The tool reads files and writes only to
standard output. Keep a new transcription and its comparison output private.

Usage: python3 -I -S methods/transcription-audit/audit.py TRANSCRIPTION.csv [--json]
"""

import argparse
import csv
import hashlib
import io
import json
import re
import sys
from collections import Counter
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
REFERENCE = ROOT / "datasets" / "atsb-bto-2014.csv"
REFERENCE_SHA256 = "f850dd940334d913205d10c123288e5e1d86ae012c7c28906c3c27226f705062"
HEADER = ("utc", "bto_us", "transmission_delay_us")
FIELDS = HEADER
MAX_BYTES = 65536
TIME = re.compile(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]")
INTEGER = re.compile(r"[+-]?[0-9]+")
# One changed field costs 1. A missing or extra row costs 2, so a single changed value is
# reported as a change rather than as a missing row plus an extra row.
GAP = 2


class InputError(ValueError):
    """The file is not a readable three-column transcription."""


@dataclass(frozen=True)
class Row:
    """One message in printed order. Equal values at the same time remain separate rows."""

    utc: str
    bto_us: int
    transmission_delay_us: int

    def values(self) -> tuple[str, int, int]:
        return (self.utc, self.bto_us, self.transmission_delay_us)

    def as_dict(self) -> dict[str, Any]:
        return dict(zip(FIELDS, self.values(), strict=True))


def parse(data: bytes, name: str = "input") -> list[Row]:
    """Read the header and integer microsecond columns without reordering or merging rows."""
    if len(data) > MAX_BYTES:
        raise InputError(f"{name}: larger than {MAX_BYTES} bytes")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise InputError(f"{name}: not UTF-8 text") from error
    reader = csv.reader(io.StringIO(text, newline=""), strict=True)
    rows: list[Row] = []
    header = False
    blank = 0
    try:
        for record in reader:
            line = reader.line_num
            if not any(field.strip() for field in record):
                blank = blank or line
                continue
            if blank:
                raise InputError(f"{name} line {blank}: blank row inside the table")
            if not header:
                if tuple(field.strip() for field in record) != HEADER:
                    raise InputError(f"{name} line {line}: expected header {','.join(HEADER)}")
                header = True
                continue
            if len(record) != len(FIELDS):
                raise InputError(f"{name} line {line}: expected 3 fields, found {len(record)}")
            utc, bto, delay = (field.strip() for field in record)
            if not TIME.fullmatch(utc):
                raise InputError(f"{name} line {line}: utc must be HH:MM:SS")
            for label, value in (("bto_us", bto), ("transmission_delay_us", delay)):
                if not INTEGER.fullmatch(value):
                    raise InputError(f"{name} line {line}: {label} must be whole microseconds")
            rows.append(Row(utc, int(bto), int(delay)))
    except csv.Error as error:
        raise InputError(f"{name} line {reader.line_num}: {error}") from error
    if not header:
        raise InputError(f"{name}: missing header {','.join(HEADER)}")
    if not rows:
        raise InputError(f"{name}: no data rows")
    return rows


def changed_fields(left: Row, right: Row) -> list[str]:
    return [field for field, a, b in zip(FIELDS, left.values(), right.values(), strict=True) if a != b]


def align(reference: list[Row], candidate: list[Row]) -> list[tuple[int | None, int | None]]:
    """Return a minimum-cost ordered alignment of row indexes. None marks a missing partner."""
    n, m = len(reference), len(candidate)
    step = [[len(changed_fields(a, b)) for b in candidate] for a in reference]
    cost = [[(i + j) * GAP if i == 0 or j == 0 else 0 for j in range(m + 1)] for i in range(n + 1)]
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            cost[i][j] = min(
                cost[i - 1][j - 1] + step[i - 1][j - 1],
                cost[i - 1][j] + GAP,
                cost[i][j - 1] + GAP,
            )
    # Trace back deterministically: prefer a pairing, then a missing row, then an extra row.
    pairs: list[tuple[int | None, int | None]] = []
    i, j = n, m
    while i or j:
        if i and j and cost[i][j] == cost[i - 1][j - 1] + step[i - 1][j - 1]:
            pairs.append((i - 1, j - 1))
            i, j = i - 1, j - 1
        elif i and cost[i][j] == cost[i - 1][j] + GAP:
            pairs.append((i - 1, None))
            i -= 1
        else:
            pairs.append((None, j - 1))
            j -= 1
    pairs.reverse()
    return pairs


def compare(reference: list[Row], candidate: list[Row]) -> dict[str, Any]:
    """Describe every positional difference. Row numbers count data rows from 1."""
    matches: dict[tuple[str, int, int], list[int]] = {}
    for number, row in enumerate(reference, start=1):
        matches.setdefault(row.values(), []).append(number)

    differences: list[dict[str, Any]] = []
    missing: list[dict[str, Any]] = []
    extra: list[dict[str, Any]] = []
    for i, j in align(reference, candidate):
        if i is not None and j is not None:
            fields = changed_fields(reference[i], candidate[j])
            if fields:
                differences.append(
                    {
                        "type": "changed",
                        "reference_row": i + 1,
                        "transcription_row": j + 1,
                        "fields": {
                            f: {
                                "reference": getattr(reference[i], f),
                                "transcription": getattr(candidate[j], f),
                            }
                            for f in fields
                        },
                        # Nonempty when the transcribed values belong to other reference rows,
                        # which usually signals a reordering rather than a misread value.
                        "same_values_as_reference_rows": matches.get(candidate[j].values(), []),
                    }
                )
        elif i is not None:
            missing.append({"type": "missing", "reference_row": i + 1, **reference[i].as_dict()})
        elif j is not None:
            extra.append({"type": "extra", "transcription_row": j + 1, **candidate[j].as_dict()})

    # An identical row that is missing in one place and extra in another has moved.
    for gone in list(missing):
        values = tuple(gone[f] for f in FIELDS)
        found = next((e for e in extra if tuple(e[f] for f in FIELDS) == values), None)
        if found is not None:
            missing.remove(gone)
            extra.remove(found)
            differences.append(
                {
                    "type": "moved",
                    "reference_row": gone["reference_row"],
                    "transcription_row": found["transcription_row"],
                    **{f: gone[f] for f in FIELDS},
                }
            )
    differences.extend(missing + extra)
    differences.sort(
        key=lambda d: (d.get("reference_row") or 0, d.get("transcription_row") or 0, d["type"])
    )

    per_second_ref = Counter(row.utc for row in reference)
    per_second_new = Counter(row.utc for row in candidate)
    counts = [
        {"utc": utc, "reference": per_second_ref[utc], "transcription": per_second_new[utc]}
        for utc in sorted(per_second_ref | per_second_new)
        if per_second_ref[utc] != per_second_new[utc]
    ]
    unordered = [
        number
        for number, (before, row) in enumerate(pairwise(candidate), start=2)
        if row.utc < before.utc
    ]
    same_order = [row.values() for row in reference] == [row.values() for row in candidate]
    same_rows = Counter(row.values() for row in reference) == Counter(row.values() for row in candidate)
    return {
        "identical": same_order,
        "same_rows_any_order": same_rows,
        "rows": {"reference": len(reference), "transcription": len(candidate)},
        "differences": differences,
        "rows_per_second_differ": counts,
        "out_of_time_order": unordered,
    }


def load_reference(path: Path | None) -> tuple[list[Row], dict[str, Any]]:
    """Use the pinned bundled table unless the caller names a different reference file."""
    raw = (path or REFERENCE).read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if path is None and digest != REFERENCE_SHA256:
        raise InputError("The bundled reference changed. Restore the reviewed CSV.")
    return parse(raw, "reference"), {"sha256": digest, "pinned": digest == REFERENCE_SHA256}


def describe(row: dict[str, Any]) -> str:
    return f"{row['utc']}, BTO {row['bto_us']} us, delay {row['transmission_delay_us']} us"


def text_report(report: dict[str, Any]) -> str:
    ref = report["reference"]
    lines = [
        f"Reference: {report['rows']['reference']} rows, SHA-256 {ref['sha256']}"
        + (" (pinned ATSB table)" if ref["pinned"] else " (not the pinned table)"),
        f"Transcription: {report['rows']['transcription']} rows, "
        f"SHA-256 {report['transcription']['sha256']}",
    ]
    if report["identical"]:
        lines.append("Result: identical rows in identical order.")
        return "\n".join(lines)
    total = len(report["differences"])
    lines.append(f"Result: {total} positional difference{'s' if total != 1 else ''}.")
    if report["same_rows_any_order"]:
        lines.append("The same rows occur in a different order.")
    for d in report["differences"]:
        if d["type"] == "missing":
            lines.append(f"- Missing reference row {d['reference_row']}: {describe(d)}")
        elif d["type"] == "extra":
            lines.append(f"- Extra transcription row {d['transcription_row']}: {describe(d)}")
        elif d["type"] == "moved":
            lines.append(
                f"- Reference row {d['reference_row']} appears as transcription row "
                f"{d['transcription_row']}: {describe(d)}"
            )
        else:
            parts = ", ".join(
                f"{field} {v['reference']} -> {v['transcription']}" for field, v in d["fields"].items()
            )
            note = ""
            if d["same_values_as_reference_rows"]:
                rows = ", ".join(map(str, d["same_values_as_reference_rows"]))
                note = f" (values match reference row {rows})"
            lines.append(
                f"- Reference row {d['reference_row']} / transcription row "
                f"{d['transcription_row']}: {parts}{note}"
            )
    if report["rows_per_second_differ"]:
        lines.append("Messages per UTC second differ:")
        for c in report["rows_per_second_differ"]:
            lines.append(
                f"- {c['utc']}: reference {c['reference']}, transcription {c['transcription']}"
            )
    if report["out_of_time_order"]:
        rows = ", ".join(map(str, report["out_of_time_order"]))
        lines.append(f"Transcription rows earlier than the row before them: {rows}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("transcription", help="CSV with utc,bto_us,transmission_delay_us or -")
    parser.add_argument("--reference", type=Path, help="compare with another table (testing)")
    parser.add_argument("--json", action="store_true", help="print a JSON report")
    args = parser.parse_args(argv)
    try:
        if args.transcription == "-":
            raw = sys.stdin.buffer.read(MAX_BYTES + 1)
        else:
            raw = Path(args.transcription).read_bytes()
        candidate = parse(raw, "transcription")
        reference, ref_info = load_reference(args.reference)
    except (InputError, OSError) as error:
        print(f"Transcription audit stopped. {error}", file=sys.stderr)
        return 2
    report = compare(reference, candidate)
    report["reference"] = ref_info
    report["transcription"] = {"sha256": hashlib.sha256(raw).hexdigest()}
    print(json.dumps(report, indent=2, sort_keys=True) if args.json else text_report(report))
    return 0 if report["identical"] else 1


if __name__ == "__main__":
    sys.exit(main())
