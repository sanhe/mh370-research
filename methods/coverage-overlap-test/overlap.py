"""Count distinct square metres in small synthetic passes on a common metre grid."""

from collections import Counter
from collections.abc import Iterable
from typing import NamedTuple

Cells = frozenset[tuple[int, int]]


def rectangle(left: int, bottom: int, right: int, top: int) -> Cells:
    """Return one square metre per cell, excluding the top and right edges."""
    if right <= left or top <= bottom:
        raise ValueError("Both dimensions must be positive.")
    return frozenset((x, y) for x in range(left, right) for y in range(bottom, top))


class Pass(NamedTuple):
    footprint: Cells
    masked: Cells = frozenset()


class Areas(NamedTuple):
    nominal_sum_m2: int
    valid_sum_m2: int
    union_m2: int
    repeated_m2: int
    unknown_m2: int


def measure(passes: Iterable[Pass]) -> Areas:
    """Count repeated ground once, even when three or more passes cover it."""
    footprint: set[tuple[int, int]] = set()
    hits: Counter[tuple[int, int]] = Counter()
    nominal = 0
    for strip, masked in passes:
        if not masked <= strip:
            raise ValueError("Mask extends beyond its pass.")
        nominal += len(strip)
        footprint.update(strip)
        hits.update(strip - masked)
    return Areas(
        nominal, hits.total(), len(hits), sum(n >= 2 for n in hits.values()), len(footprint) - len(hits)
    )


if __name__ == "__main__":
    first = Pass(rectangle(0, 0, 10, 4))
    second = Pass(rectangle(6, 0, 16, 4))
    masked = Pass(first.footprint, rectangle(6, 0, 8, 4))
    for label, pair in {
        "disjoint": (first, Pass(rectangle(10, 0, 20, 4))),
        "partial": (first, second),
        "coincident": (first, first),
        "covered gap": (masked, second),
    }.items():
        print(label, measure(pair))
