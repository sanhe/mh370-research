"""Cross-check sample variance of integer timing biases in microseconds."""

from collections.abc import Iterable
from fractions import Fraction
from itertools import combinations
from typing import NamedTuple


class Dispersion(NamedTuple):
    direct_us2: Fraction
    pairwise_us2: Fraction
    pair_count: int


def compare(biases_us: Iterable[int]) -> Dispersion:
    """Give each message equal weight, including repeated readings."""
    values = tuple(biases_us)
    n = len(values)
    if n < 2:
        raise ValueError("Sample variance requires at least two messages")
    if any(type(x) is not int for x in values):
        raise TypeError("Expected integer microseconds")

    mean = Fraction(sum(values), n)
    deviations = (x - mean for x in values)
    direct = sum((d * d for d in deviations), Fraction()) / (n - 1)

    squared_differences = 0
    pair_count = 0
    for a, b in combinations(values, 2):
        squared_differences += (a - b) ** 2
        pair_count += 1
    pairwise = Fraction(squared_differences, n * (n - 1))
    return Dispersion(direct, pairwise, pair_count)
