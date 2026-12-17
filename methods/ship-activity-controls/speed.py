"""Bin invented vessel reports by mean speed over ground between scheduled fixes."""

from collections.abc import Mapping, Sequence
from fractions import Fraction
from typing import NamedTuple

METRES_PER_NM = 1852  # 1 kn is one international nautical mile, 1852 m, per hour.
STEP_MIN = 15  # Synthetic reports arrive every 15 minutes.
KN = METRES_PER_NM * STEP_MIN // 60  # 463 m travelled in one step at 1 kn.

Position = tuple[int, int]  # Integer metres east and north in a flat local frame.


class Hours(NamedTuple):
    above: Fraction
    at_or_below: Fraction
    unknown: Fraction


def above(start: Position, end: Position, minutes: int, threshold_kn: int | Fraction) -> bool:
    """Compare the mean speed with the threshold exactly. Equal speed is not above."""
    squared = (end[0] - start[0]) ** 2 + (end[1] - start[1]) ** 2
    # speed in kn = 60 × distance / (1852 × minutes). Both sides are nonnegative, so square them.
    return 3600 * squared > (threshold_kn * METRES_PER_NM * minutes) ** 2


def bin_hours(
    reports: Mapping[int, Position], *, end: int, every: int, threshold_kn: int | Fraction
) -> Hours:
    """Classify each interval [t, t + every) from minute 0 to ``end`` using only its two fixes.

    An interval lacking either scheduled fix stays unknown. Fixes between the
    schedule are ignored, and no gap is bridged or interpolated.
    """
    if type(every) is not int or type(end) is not int or every <= 0 or end <= 0 or end % every:
        raise ValueError("The sampling interval must divide the elapsed whole minutes.")
    if type(threshold_kn) not in (int, Fraction) or threshold_kn < 0:
        raise ValueError("The threshold must be a nonnegative integer or fraction of a knot.")
    if any(type(n) is not int for fix in reports.values() for n in fix):
        raise ValueError("Positions must be integer metres.")
    minutes = {"above": 0, "at_or_below": 0, "unknown": 0}
    for t in range(0, end, every):
        start, stop = reports.get(t), reports.get(t + every)
        if start is None or stop is None:
            minutes["unknown"] += every
        elif above(start, stop, every, threshold_kn):
            minutes["above"] += every
        else:
            minutes["at_or_below"] += every
    return Hours(*(Fraction(minutes[key], 60) for key in Hours._fields))


def track(
    legs: Sequence[Position], *, hours: int = 6, missing: Sequence[int] = ()
) -> dict[int, Position]:
    """Repeat displacement legs, in metres per 15-minute step, from the origin at minute 0."""
    east = north = 0
    reports = {0: (0, 0)}
    for step in range(hours * 60 // STEP_MIN):
        d_east, d_north = legs[step % len(legs)]
        east, north = east + d_east, north + d_north
        reports[(step + 1) * STEP_MIN] = (east, north)
    for minute in missing:
        del reports[minute]
    return reports


SHUTTLE = [(0, KN), (0, KN), (0, -KN), (0, -KN)]  # 1 kn north for 30 min, then back south.
CASES = {
    "transit": track([(10 * KN, 0)]),
    "slow travel": track([(2 * KN, 0)]),
    "repeated turns": track([(4 * KN, 0), (0, 4 * KN), (-4 * KN, 0), (0, -4 * KN)]),
    "waiting": track(SHUTTLE),
    "survey support": track(SHUTTLE),
    "reporting gap": track([(10 * KN, 0)], missing=[105, 120, 135]),
}
SETTINGS = [(every, limit) for every in (15, 60) for limit in (3, 4)]


if __name__ == "__main__":
    print("case, sampling (min), threshold (kn), hours above, at or below, unknown")
    for case, reports in CASES.items():
        for every, limit in SETTINGS:
            hours = bin_hours(reports, end=360, every=every, threshold_kn=limit)
            print(case, every, limit, *(str(h) for h in hours), sep=", ")
