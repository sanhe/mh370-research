"""Check invented survey area summaries before any of their areas are added together."""

from collections.abc import Iterable, Mapping
from functools import reduce
from itertools import combinations
from typing import NamedTuple

ACTIVITIES = ("planned", "mapped", "imaged")
SIGNS = ("=", ">", ">=", "<", "<=")
RELATIONS = ("disjoint", "same")


class ScopeError(ValueError):
    """The summaries cannot support the requested total."""


class Entry(NamedTuple):
    """One reported area. Months count from the start of an invented campaign, inclusive."""

    name: str
    activity: str
    first_month: int
    last_month: int
    sign: str
    km2: int


class Relation(NamedTuple):
    """Documented overlap evidence for a pair of entries."""

    kind: str
    source: str


class Bound(NamedTuple):
    """An interval of square kilometres. An upper value of None means no upper bound."""

    lower: int
    lower_strict: bool
    upper: int | None
    upper_strict: bool

    def __str__(self) -> str:
        low = ">" if self.lower_strict else ">="
        high = "<" if self.upper_strict else "<="
        if self.upper is None:
            return f"{low} {self.lower} km²"
        if self.lower == self.upper:
            return f"= {self.lower} km²"
        if self.lower == 0 and not self.lower_strict:
            return f"{high} {self.upper} km²"
        return f"{low} {self.lower} and {high} {self.upper} km²"


class Summary(NamedTuple):
    activity: str
    first_month: int
    last_month: int
    area: Bound


Evidence = Mapping[frozenset[str], Relation]


def bound(entry: Entry) -> Bound:
    """Translate the reported inequality sign without rounding it away."""
    k = entry.km2
    return {
        "=": Bound(k, False, k, False),
        ">": Bound(k, True, None, False),
        ">=": Bound(k, False, None, False),
        "<": Bound(0, False, k, True),
        "<=": Bound(0, False, k, False),
    }[entry.sign]


def add(a: Bound, b: Bound) -> Bound:
    """Add areas known to be disjoint. One strict side keeps the sum strict."""
    upper = None if a.upper is None or b.upper is None else a.upper + b.upper
    return Bound(
        a.lower + b.lower, a.lower_strict or b.lower_strict, upper, a.upper_strict or b.upper_strict
    )


def intersect(a: Bound, b: Bound) -> Bound:
    """Combine two statements about the same footprint."""
    if a.lower != b.lower:
        lower, lower_strict = max((a.lower, a.lower_strict), (b.lower, b.lower_strict))
    else:
        lower, lower_strict = a.lower, a.lower_strict or b.lower_strict
    uppers = [
        (u, s) for u, s in ((a.upper, a.upper_strict), (b.upper, b.upper_strict)) if u is not None
    ]
    upper, upper_strict = (None, False) if not uppers else min(uppers, key=lambda x: (x[0], not x[1]))
    if upper is not None and (lower > upper or (lower == upper and (lower_strict or upper_strict))):
        raise ScopeError("Statements about the same footprint contradict each other.")
    return Bound(lower, lower_strict, upper, upper_strict)


def _validate(entries: list[Entry], evidence: Evidence) -> None:
    if not entries:
        raise ScopeError("Nothing to add.")
    names = [e.name for e in entries]
    if len(set(names)) != len(names):
        raise ValueError("Entry names must be unique.")
    for e in entries:
        months = (e.first_month, e.last_month, e.km2)
        if e.activity not in ACTIVITIES or e.sign not in SIGNS:
            raise ValueError(f"{e.name}: unknown activity or sign.")
        if (
            any(type(n) is not int for n in months)
            or not 1 <= e.first_month <= e.last_month
            or e.km2 < 0
        ):
            raise ValueError(f"{e.name}: invalid period or area.")
        if e.sign == "<" and e.km2 == 0:
            raise ScopeError(f"{e.name}: no nonnegative area satisfies < 0 km².")
    for pair, (kind, source) in evidence.items():
        if len(pair) != 2 or kind not in RELATIONS or not source.strip():
            raise ValueError("Each relation joins two entries and cites its source.")


def _kind(evidence: Evidence, a: Entry, b: Entry) -> str | None:
    relation = evidence.get(frozenset((a.name, b.name)))
    return relation.kind if relation else None


def repeated_periods(entries: Iterable[Entry]) -> list[tuple[str, str]]:
    """Pairs of the same activity whose months overlap, which may restate the same work."""
    return [
        (a.name, b.name)
        for a, b in combinations(entries, 2)
        if a.activity == b.activity and a.first_month <= b.last_month and b.first_month <= a.last_month
    ]


def total(entries: Iterable[Entry], evidence: Evidence) -> Summary:
    """Add one activity's areas only when every footprint is documented as disjoint."""
    rows = list(entries)
    _validate(rows, evidence)
    activities = {e.activity for e in rows}
    if len(activities) != 1:
        raise ScopeError("Planned, mapped and imaged areas are separate quantities.")
    groups: list[list[Entry]] = []  # Entries documented as the same footprint.
    for entry in rows:
        joined = [g for g in groups if any(_kind(evidence, entry, o) == "same" for o in g)]
        groups = [g for g in groups if g not in joined] + [[entry, *(o for g in joined for o in g)]]
    for group in groups:
        if any(_kind(evidence, a, b) == "disjoint" for a, b in combinations(group, 2)):
            raise ScopeError("Evidence calls the same footprint disjoint from itself.")
    groups.sort(key=lambda g: min(e.name for e in g))
    repeated = {frozenset(pair) for pair in repeated_periods(rows)}
    unknown = []
    for first, second in combinations(groups, 2):
        if not any(_kind(evidence, a, b) == "disjoint" for a in first for b in second):
            label = " and ".join("=".join(sorted(e.name for e in g)) for g in (first, second))
            if any(frozenset((a.name, b.name)) in repeated for a in first for b in second):
                label += " (overlapping periods)"
            unknown.append(label)
    if unknown:
        raise ScopeError(f"Overlap unknown: {'; '.join(unknown)}. Refusing to add.")
    area = reduce(add, (reduce(intersect, map(bound, group)) for group in groups))
    first_month = min(e.first_month for e in rows)
    return Summary(activities.pop(), first_month, max(e.last_month for e in rows), area)


def audit(entries: Iterable[Entry], evidence: Evidence) -> dict[str, str]:
    """Report each activity separately, or the reason it cannot be totalled."""
    rows = list(entries)
    report = {}
    for activity in ACTIVITIES:
        chosen = [e for e in rows if e.activity == activity]
        if chosen:
            try:
                report[activity] = str(total(chosen, evidence).area)
            except ScopeError as reason:
                report[activity] = f"refused: {reason}"
    return report


ENTRIES = [
    Entry("A", "imaged", 1, 6, ">", 100),
    Entry("B", "imaged", 7, 12, "=", 50),
    Entry("C", "imaged", 7, 12, ">=", 40),
    Entry("D", "mapped", 1, 12, "=", 900),
    Entry("E", "planned", 1, 12, "<=", 300),
]
EVIDENCE = {frozenset("AB"): Relation("disjoint", "Invented report 2, footprint table")}


if __name__ == "__main__":
    for activity, result in audit(ENTRIES, EVIDENCE).items():
        print(activity, result)
