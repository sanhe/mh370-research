"""Convert light-travel time in microseconds to path length and one-way range, and back.

The speed of light is exact: c = 299 792 458 m/s (SI Brochure, 9th edition, section 2.2,
Table 1). One microsecond of light travel is therefore exactly 0.299792458 km. Conversions use
rational arithmetic, keep signs and never round. Horizontal distance needs more geometry: see
horizontal_offset_km and README.md.

Usage: python3 -I -S methods/timing-distance-units/units.py MICROSECONDS [--one-way-km KM]
"""

import argparse
import json
import math
import sys
from decimal import Decimal, InvalidOperation
from fractions import Fraction

C_M_PER_S = 299_792_458
# 299 792 458 m/s x 10^-6 s/us x 10^-3 km/m
KM_PER_US = Fraction(C_M_PER_S, 10**9)

Number = int | float | Decimal | Fraction | str


def exact(value: Number) -> Fraction:
    """Read a finite number exactly. A float is read from its shortest decimal spelling."""
    if isinstance(value, bool) or not isinstance(value, int | float | Decimal | Fraction | str):
        raise TypeError("Expected a number or a decimal string")
    if isinstance(value, int | Fraction):
        return Fraction(value)
    try:
        decimal = Decimal(repr(value) if isinstance(value, float) else value)
    except InvalidOperation as error:
        raise ValueError(f"Not a decimal number: {value!r}") from error
    if not decimal.is_finite():
        raise ValueError("Expected a finite number")
    return Fraction(decimal)


def path_km(delay_us: Number) -> Fraction:
    """Total distance light travels during the delay. For a round trip this is out plus back."""
    return exact(delay_us) * KM_PER_US


def path_us(distance_km: Number) -> Fraction:
    """Light-travel time over a total path length."""
    return exact(distance_km) / KM_PER_US


def one_way_km(round_trip_us: Number) -> Fraction:
    """One-way range equivalent to a round-trip delay when both traversals have equal length."""
    return path_km(round_trip_us) / 2


def round_trip_us(range_km: Number) -> Fraction:
    """Round-trip delay for a one-way range traversed out and back."""
    return 2 * path_us(range_km)


def horizontal_offset_km(
    range_change_km: float, elevation_deg: float, azimuth_offset_deg: float = 0.0
) -> float:
    """Horizontal displacement that changes the aircraft-satellite range by range_change_km.

    A local linear approximation for illustration only: flat local horizon, fixed altitude, fixed
    satellite, and a change much smaller than the range. elevation_deg is the satellite's angle
    above the aircraft's horizon. azimuth_offset_deg is the angle between the displacement and
    the direction pointing straight away from the sub-satellite point. The result is the
    smallest such displacement when azimuth_offset_deg is 0. Range does not change for motion at
    90 degrees, so no horizontal distance follows from range alone.
    """
    values = (range_change_km, elevation_deg, azimuth_offset_deg)
    if any(isinstance(v, bool) or not math.isfinite(v) for v in values):
        raise ValueError("Expected finite numbers")
    if not 0 <= elevation_deg < 90:
        raise ValueError("Elevation must be at least 0 and below 90 degrees")
    if not -90 < azimuth_offset_deg < 90:
        raise ValueError("Range is insensitive to motion at 90 degrees or more from the radial")
    scale = math.cos(math.radians(elevation_deg)) * math.cos(math.radians(azimuth_offset_deg))
    if scale < 1e-9:
        raise ValueError("Range is insensitive to horizontal motion in this geometry")
    return range_change_km / scale


def decimal_text(value: Fraction, places: int = 12) -> str:
    """Exact decimal text when the value terminates, otherwise rounded to the given places."""
    rest, powers = value.denominator, {2: 0, 5: 0}
    for factor in powers:
        while rest % factor == 0:
            rest //= factor
            powers[factor] += 1
    if rest == 1:
        digits = max(powers.values())
        scaled = Decimal(value.numerator * (10**digits // value.denominator)).scaleb(-digits)
        text = format(scaled, "f")
        return text.rstrip("0").rstrip(".") if "." in text else text
    quantum = Decimal(1).scaleb(-places)
    return str((Decimal(value.numerator) / Decimal(value.denominator)).quantize(quantum))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Convert microseconds of light travel to km")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("round_trip_us", nargs="?", help="round-trip delay in microseconds")
    group.add_argument("--one-way-km", help="one-way range in km")
    args = parser.parse_args(argv)
    try:
        delay = round_trip_us(args.one_way_km) if args.one_way_km else exact(args.round_trip_us)
    except (TypeError, ValueError) as error:
        print(f"Conversion stopped. {error}", file=sys.stderr)
        return 2
    out = {
        "round_trip_us": decimal_text(delay),
        "path_km": decimal_text(path_km(delay)),
        "one_way_km": decimal_text(one_way_km(delay)),
        "km_per_us": decimal_text(KM_PER_US),
    }
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
