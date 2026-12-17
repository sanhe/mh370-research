"""Label a dark synthetic sidescan patch from validity flags and geometry, never from intensity."""

import math
from collections.abc import Iterable, Mapping, Sequence
from typing import NamedTuple

Cell = tuple[int, int]  # (ping, sample)
LABELS = ("nadir", "shadow", "gap", "unknown")


class Crest(NamedTuple):
    """A vertical step standing on a flat seabed, to one side of the track."""

    ground_m: float
    height_m: float


class Geometry(NamedTuple):
    """Sample s of every ping lies at slant range s × spacing_m from the transducer.

    A ping missing from ``altitude_m`` or ``relief`` has unknown geometry.
    An empty relief tuple asserts a flat seabed with nothing to cast a shadow.
    """

    spacing_m: float
    nadir_deg: float
    altitude_m: Mapping[int, float]
    relief: Mapping[int, tuple[Crest, ...]]


# The observation that would overturn each label.
FALSIFIERS = {
    "nadir": (
        "Synchronised altitude and slant range put the patch beyond the weak-response angle, "
        "or the patch keeps the same range when the altitude changes."
    ),
    "shadow": (
        "Valid returns above the background inside the predicted occluded range, or a patch "
        "that keeps its length when the predicted length changes with altitude or look direction."
    ),
    "gap": "Original ping counters, timestamps and validity flags show the samples were recorded.",
}


def dark_patch(intensity: Sequence[Sequence[float]], below: float) -> frozenset[Cell]:
    """Return cells displayed darker than the threshold. Their display alone cannot label them."""
    return frozenset(
        (ping, sample)
        for ping, row in enumerate(intensity)
        for sample, value in enumerate(row)
        if value < below
    )


def shadow_ranges(altitude_m: float, crests: Iterable[Crest]) -> list[tuple[float, float]]:
    """Return the slant-range interval [start, end) of flat seabed hidden behind each crest."""
    ranges = []
    for ground, height in crests:
        if not (math.isfinite(ground) and ground > 0 and 0 < height < altitude_m):
            raise ValueError("Each crest needs a positive range and a height below the sensor.")
        # Similar triangles: the ray over the crest top meets the seabed at this ground range.
        far = ground * altitude_m / (altitude_m - height)
        ranges.append((math.hypot(ground, altitude_m), math.hypot(far, altitude_m)))
    return ranges


def _check(geometry: Geometry) -> None:
    spacing, nadir, altitudes, _ = geometry
    if not (math.isfinite(spacing) and spacing > 0 and 0 < nadir < 90):
        raise ValueError("Spacing must be positive and the nadir angle between 0 and 90 degrees.")
    if not all(math.isfinite(h) and h > 0 for h in altitudes.values()):
        raise ValueError("Altitudes must be positive.")


def cell_label(cell: Cell, valid: bool | None, geometry: Geometry) -> str:
    """Label one cell. Use None for a cell without a validity flag."""
    if valid is None:
        return "unknown"
    if not valid:
        return "gap"
    ping, sample = cell
    altitude = geometry.altitude_m.get(ping)
    crests = geometry.relief.get(ping)
    if altitude is None or crests is None:
        return "unknown"
    slant = sample * geometry.spacing_m
    nadir = slant * math.cos(math.radians(geometry.nadir_deg)) < altitude
    shadow = any(start <= slant < end for start, end in shadow_ranges(altitude, crests))
    if nadir == shadow:  # Geometry explains neither, or could explain both.
        return "unknown"
    return "nadir" if nadir else "shadow"


def classify(patch: Iterable[Cell], mask: Sequence[Sequence[bool]] | None, geometry: Geometry) -> str:
    """Return nadir, shadow or gap only when every cell supports that one label."""
    cells = frozenset(patch)
    if not cells:
        raise ValueError("Empty patch.")
    if any(type(n) is not int or n < 0 for cell in cells for n in cell):
        raise ValueError("Cells need nonnegative integer indices.")
    _check(geometry)
    labels = set()
    for ping, sample in cells:
        valid = None if mask is None else mask[ping][sample]
        if valid is not None and type(valid) is not bool:
            raise ValueError("Validity flags must be booleans.")
        labels.add(cell_label((ping, sample), valid, geometry))
    return labels.pop() if len(labels) == 1 else "unknown"


def demo() -> dict[str, str]:
    """Four invented pings of 64 one-metre samples at 20 m altitude."""
    crest = (Crest(21, 11.25),)
    geometry = Geometry(1.0, 45.0, dict.fromkeys(range(4), 20.0), {0: (), 1: crest, 2: crest, 3: ()})
    flags = [[True] * 64 for _ in range(4)]
    dropped = [row[:] for row in flags]
    for ping in (1, 2):
        dropped[ping][30:51] = [False] * 21
    dark = frozenset((ping, sample) for ping in (1, 2) for sample in range(30, 51))
    return {
        "weak nadir return": classify(
            ((p, s) for p in range(4) for s in range(22, 28)), flags, geometry
        ),
        "terrain shadow": classify(dark, flags, geometry),
        "same dark cells, flagged missing": classify(dark, dropped, geometry),
        "same dark cells, no flags": classify(dark, None, geometry),
    }


if __name__ == "__main__":
    for case, label in demo().items():
        print(f"{case}: {label}")
