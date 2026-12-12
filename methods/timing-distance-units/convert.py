"""Convert a signed round-trip residual in microseconds into path errors in km."""

import argparse
from decimal import Decimal, DecimalException, Inexact, localcontext

KM_PER_US = Decimal("0.299792458")


def distances(round_trip_us: Decimal) -> tuple[Decimal, Decimal]:
    """Return total path error and its symmetric one-way equivalent, both signed."""
    if not round_trip_us.is_finite():
        raise ValueError("A finite residual is required.")
    with localcontext() as context:
        # Nine digits in the multiplier and at most one more for division by two.
        context.prec = len(round_trip_us.as_tuple().digits) + 10
        context.traps[Inexact] = True
        total_km = round_trip_us * KM_PER_US
        return total_km, total_km / 2


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("round_trip_us", help="signed round-trip timing error in microseconds")
    args = parser.parse_args()
    try:
        total, one_way = distances(Decimal(args.round_trip_us))
    except (DecimalException, ValueError):
        parser.error("Expected a finite decimal within the supported arithmetic range.")
    print(f"total_path_km={total}")
    print(f"symmetric_one_way_km={one_way}")


if __name__ == "__main__":
    main()
