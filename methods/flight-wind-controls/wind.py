"""One fixed-heading leg in a flat east/north frame. All bearings use true north."""

import math
from typing import NamedTuple


class Leg(NamedTuple):
    east_nm: float
    north_nm: float
    ground_speed_kt: float
    track_deg: float | None


def fly(
    airspeed_kt: float,
    heading_deg: float,
    wind_kt: float,
    wind_from_deg: float,
    minutes: float,
) -> Leg:
    """Hold the air vector and wind constant for the given number of minutes."""
    if not all(math.isfinite(x) for x in (airspeed_kt, heading_deg, wind_kt, wind_from_deg, minutes)):
        raise ValueError("all inputs must be finite")
    if min(airspeed_kt, wind_kt, minutes) < 0:
        raise ValueError("speeds and duration must be nonnegative")

    heading = math.radians(heading_deg % 360)
    source = math.radians(wind_from_deg % 360)
    # Wind blows away from its source bearing, hence the minus signs.
    east = airspeed_kt * math.sin(heading) - wind_kt * math.sin(source)
    north = airspeed_kt * math.cos(heading) - wind_kt * math.cos(source)
    speed = math.hypot(east, north)
    track = math.degrees(math.atan2(east, north)) % 360 if speed else None
    if track == 360:  # Negative roundoff at true north can wrap to exactly 360.
        track = 0.0
    hours = minutes / 60
    return Leg(east * hours, north * hours, speed, track)
