"""Leave-one-message-out sensitivity of the ATSB Appendix G, Table 2 mean bias."""

import csv
import hashlib
import io
import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "datasets" / "atsb-bto-2014.csv"
SHA256 = "f850dd940334d913205d10c123288e5e1d86ae012c7c28906c3c27226f705062"


def jackknife() -> dict[str, object]:
    raw = DATA.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != SHA256:
        raise ValueError("Unexpected ATSB input. Restore the exact CSV from the reviewed release.")
    rows = csv.DictReader(io.StringIO(raw.decode("ascii")))
    biases = [int(row["bto_us"]) - int(row["transmission_delay_us"]) for row in rows]
    n = len(biases)
    if n != 17:
        raise ValueError("Expected 17 rows, including repeated timestamps.")
    total = sum(biases)
    # Compare exact integer numerators so all tied rows survive floating-point conversion.
    differences = [abs(total - n * bias) for bias in biases]
    largest = max(differences)
    return {
        "benchmark_id": "atsb-bto-jackknife-v1",
        "dataset_sha256": digest,
        "sample_count": n,
        "mean_bias_us": total / n,
        "leave_one_out_means_us": [(total - bias) / (n - 1) for bias in biases],
        "max_absolute_change_us": largest / (n * (n - 1)),
        "most_influential_rows": [i for i, d in enumerate(differences, 1) if d == largest],
    }


if __name__ == "__main__":
    print(json.dumps(jackknife(), allow_nan=False, sort_keys=True))
