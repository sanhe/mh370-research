"""Audit a proposed flight split and illustrate its R1200 decision rule."""

from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class Flight:
    flight: str
    terminal: str
    family: str
    inputs: frozenset[str]


def check_split(fit: Sequence[Flight], test: Sequence[Flight], *, calibration: frozenset[str]) -> None:
    """Require canonical fleet and input IDs. Never print private identifiers."""
    if not fit or not test:
        raise ValueError("Both partitions must be populated.")
    excluded = calibration | {"atsb-bto-2014"}
    for row in (*fit, *test):
        ids = (row.flight, row.terminal, row.family, *row.inputs)
        if not row.inputs or any(not name or name.strip() != name for name in ids):
            raise ValueError("Incomplete or noncanonical lineage.")
        if row.inputs & excluded:
            raise ValueError("Calibration input is in the split.")
    for field in ("flight", "terminal", "family"):
        used = {getattr(row, field) for row in fit}
        if any(getattr(row, field) in used for row in test):
            raise ValueError(f"Shared {field} across partitions.")
    sources = {key for row in fit for key in row.inputs}
    if any(row.inputs & sources for row in test):
        raise ValueError("Shared input across partitions.")
    if len({row.family for row in test}) < 2:
        raise ValueError("Insufficient test families.")


def screen(flights: Sequence[tuple[int, int, int]]) -> str:
    """Take one (definite misses, uncertain bursts, total bursts) triple per flight."""
    if not flights:
        raise ValueError("Empty evaluation.")
    lower = upper = Fraction()
    for misses, uncertain, total in flights:
        if any(type(n) is not int or n < 0 for n in (misses, uncertain, total)):
            raise ValueError("Counts must be nonnegative integers.")
        if total == 0 or misses + uncertain > total:
            raise ValueError("Inconsistent flight counts.")
        lower += Fraction(misses, total)
        upper += Fraction(misses + uncertain, total)
    budget = len(flights) * Fraction(1, 20)
    if lower > budget:
        return "reject"
    return "inconclusive" if upper > budget else "within budget"
