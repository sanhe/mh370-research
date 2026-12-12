"""Recompute the ATSB pre-takeoff burst timing offset calibration, 7 March 2014 UTC."""

import csv
import hashlib
import io
import json
from pathlib import Path
from statistics import mean

DATA = Path(__file__).resolve().parents[1] / "datasets" / "atsb-bto-2014.csv"
SHA256 = "f850dd940334d913205d10c123288e5e1d86ae012c7c28906c3c27226f705062"
LIGHT_KM_PER_US = 0.299792458


def baseline() -> dict[str, object]:
    raw = DATA.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != SHA256:
        raise ValueError("Unexpected ATSB input. Restore the exact CSV from the reviewed release.")
    rows = csv.DictReader(io.StringIO(raw.decode("ascii")))
    # Each row represents a distinct message, including repeated UTC seconds.
    biases = [int(row["bto_us"]) - int(row["transmission_delay_us"]) for row in rows]
    center = mean(biases)
    peak = max(abs(value - center) for value in biases) * LIGHT_KM_PER_US
    return {
        "benchmark_id": "atsb-bto-v1",
        "dataset_sha256": digest,
        "sample_count": len(biases),
        "bias_us": biases,
        "mean_bias_us": center,
        "peak_error_km": peak,
    }


if __name__ == "__main__":
    print(json.dumps(baseline(), allow_nan=False, sort_keys=True))
