"""Validate one bounded JSON result against trusted ATSB inputs, with no contributed code."""

import csv
import hashlib
import io
import json
import sys
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "datasets" / "atsb-bto-2014.csv"
SHA256 = "f850dd940334d913205d10c123288e5e1d86ae012c7c28906c3c27226f705062"
MAX_BYTES = 4096
FIELDS = {"benchmark_id", "dataset_sha256", "sample_count", "bias_us", "mean_bias_us", "peak_error_km"}


def unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate key")
    return result


def number(value: object) -> Fraction | None:
    if type(value) not in (int, float, Decimal):
        return None
    # Match the JSON spelling of floats when check() is called directly.
    decimal = value if isinstance(value, Decimal) else Decimal(str(value))
    # Bound powers of ten before constructing a rational from a short exponent token.
    if not decimal.is_finite() or abs(decimal.adjusted()) > MAX_BYTES:
        return None
    return Fraction(decimal)


def check(payload: object) -> str | None:
    if not isinstance(payload, dict) or set(payload) != FIELDS:
        return "Send exactly the six fields in the atsb-bto-v1 example result."
    if payload["benchmark_id"] != "atsb-bto-v1" or payload["dataset_sha256"] != SHA256:
        return "Use atsb-bto-v1 and the pinned dataset SHA-256."
    if number(payload["sample_count"]) != 17:
        return "Include all 17 measurements. Keep messages that share a UTC second."
    values = payload["bias_us"]
    if not isinstance(values, list) or len(values) != 17:
        return "bias_us must contain 17 signed integers in published row order."

    raw = DATA.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SHA256:
        raise RuntimeError("Unexpected trusted dataset")
    rows = csv.reader(io.StringIO(raw.decode("ascii")))
    next(rows)
    biases = []
    for index, (value, (_, offset, delay)) in enumerate(zip(values, rows, strict=True), start=1):
        bias = int(offset) - int(delay)
        if number(value) != bias:
            return f"Check bias_us row {index}: subtract transmission delay from BTO."
        biases.append(bias)

    # Independent arithmetic: exact rational mean, then both endpoints of the bias interval.
    center = Fraction(sum(biases), len(biases))
    peak = max(center - min(biases), max(biases) - center) * Fraction(299792458, 10**9)
    for name, calculated in (("mean_bias_us", center), ("peak_error_km", peak)):
        value = number(payload[name])
        if value is None:
            return f"{name} must be a finite JSON number."
        if abs(value - calculated) > Fraction(1, 1_000_000):
            return f"Recompute {name} without rounding. Use round-trip km and microseconds."

    if abs(center + 495679) > 1 or abs(peak - Fraction("17.7")) > Fraction("0.35"):
        return "Metrics disagree with the published reference. Preserve this discrepancy for review."
    return None


def main() -> None:
    data = sys.stdin.buffer.read(MAX_BYTES + 1)
    reason: str | None
    if len(data) > MAX_BYTES:
        reason = "Limit the result to 4096 UTF-8 bytes."
    else:
        try:
            payload = json.loads(
                data.decode("utf-8"), parse_float=Decimal, object_pairs_hook=unique_object
            )
            reason = check(payload)
        except (InvalidOperation, ValueError, RecursionError, OverflowError):
            reason = "Send one valid UTF-8 JSON object with unique keys and finite numbers."
        except (OSError, RuntimeError):
            reason = "Trusted dataset unavailable or changed. Ask the maintainer to verify its hash."
    print(
        json.dumps({"valid": reason is None, "feedback": reason or "ATSB calibration checks passed."})
    )


if __name__ == "__main__":
    main()
