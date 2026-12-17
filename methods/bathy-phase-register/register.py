"""Classify invented seabed product metadata as depth, backscatter, sidescan imagery or unknown."""

from collections.abc import Sequence
from typing import NamedTuple

CLASSES = frozenset({"depth", "backscatter", "sidescan"})
ECHO = frozenset({"backscatter", "sidescan"})

# Each recognised value allows only these classes. Proposed rules, documented in README.md.
RULES: dict[str, dict[str, frozenset[str]]] = {
    "quantity": {
        "depth": frozenset({"depth"}),
        "echo strength": ECHO,
    },
    "units": {
        "m": frozenset({"depth"}),
        "dB": frozenset({"backscatter"}),
        "counts": frozenset({"sidescan"}),
    },
    "sensor": {
        "multibeam echosounder": frozenset({"depth", "backscatter"}),
        "sidescan sonar": ECHO,
        "interferometric sidescan sonar": CLASSES,
    },
    "processing": {
        "vertical datum reduction": frozenset({"depth"}),
        "angular response correction": frozenset({"backscatter"}),
        "time varying gain": ECHO,
        "slant range correction": ECHO,
        "mosaicking": ECHO,
        "gridding": CLASSES,
    },
}


class Product(NamedTuple):
    """Metadata only. Neither the filename nor the pixel size enters the rules."""

    filename: str
    quantity: str | None
    units: str | None
    sensor: str | None
    processing: tuple[str, ...]
    pixel_m: float


class Verdict(NamedTuple):
    label: str
    candidates: frozenset[str]
    reasons: tuple[str, ...]


def classify(product: Product) -> Verdict:
    """Intersect what each field allows. Missing, unrecognised or conflicting evidence is unknown."""
    candidates = CLASSES
    reasons = []
    for field in ("quantity", "units", "sensor"):
        value = getattr(product, field)
        if value is None:
            reasons.append(f"{field} missing")
        elif value not in RULES[field]:
            reasons.append(f"{field} {value!r} unrecognised")
        else:
            candidates &= RULES[field][value]
    if not product.processing:
        reasons.append("processing history missing")
    for step in product.processing:
        if step not in RULES["processing"]:
            reasons.append(f"processing step {step!r} unrecognised")
        else:
            candidates &= RULES["processing"][step]
    if not candidates:
        reasons.append("fields conflict")
    elif len(candidates) > 1:
        reasons.append("fields allow " + " or ".join(sorted(candidates)))
    if reasons:
        return Verdict("unknown", candidates, tuple(reasons))
    return Verdict(next(iter(candidates)), candidates, ())


def display(values: Sequence[float]) -> list[int]:
    """Stretch values linearly onto 0 to 255 grey levels, as a viewer might."""
    low, high = min(values), max(values)
    if high == low:
        return [0] * len(values)
    return [round(255 * (v - low) / (high - low)) for v in values]


PRODUCTS = {
    "depth": Product(
        "survey_area_5m.tif",
        "depth",
        "m",
        "multibeam echosounder",
        ("vertical datum reduction", "gridding"),
        5.0,
    ),
    "backscatter": Product(
        "survey_area_5m.tif",
        "echo strength",
        "dB",
        "multibeam echosounder",
        ("angular response correction", "gridding"),
        5.0,
    ),
    "sidescan": Product(
        "survey_area_5m.tif",
        "echo strength",
        "counts",
        "sidescan sonar",
        ("time varying gain", "slant range correction", "mosaicking"),
        5.0,
    ),
}
# One invented transect for each product, in its own units.
SAMPLES = {
    "depth": [-4012.0, -4008.0, -4004.0, -4000.0, -3996.0],
    "backscatter": [-38.0, -35.0, -32.0, -29.0, -26.0],
    "sidescan": [410.0, 520.0, 630.0, 740.0, 850.0],
}


if __name__ == "__main__":
    for name, product in PRODUCTS.items():
        print(name, classify(product).label, display(SAMPLES[name]))
