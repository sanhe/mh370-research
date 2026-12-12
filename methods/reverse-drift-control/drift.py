"""Constant flow in an arbitrary local plane. All inputs are synthetic."""

from dataclasses import dataclass
from math import hypot, isfinite

Vector = tuple[float, float]


@dataclass(frozen=True)
class Trial:
    endpoint_m: Vector
    recovered_m: Vector
    error_m: Vector

    @property
    def distance_m(self) -> float:
        return hypot(*self.error_m)


def _finite(value: float) -> bool:
    if type(value) not in (float, int):
        return False
    try:
        return isfinite(value)
    except OverflowError:
        return False


def simulate(
    *,
    start_m: Vector,
    current_m_s: Vector,
    wind_m_s: Vector,
    response: float,
    step_s: float,
    steps: int,
) -> Trial:
    """Apply current plus response times wind forward and only current backward."""
    if type(steps) is not int or not 1 <= steps <= 100:
        raise ValueError("Choose 1 to 100 whole steps per direction")
    if not _finite(step_s) or step_s <= 0 or not _finite(response) or not 0 <= response <= 1:
        raise ValueError("Require positive seconds and a response fraction in [0, 1]")
    for pair in (start_m, current_m_s, wind_m_s):
        if not isinstance(pair, tuple) or len(pair) != 2 or not all(_finite(value) for value in pair):
            raise ValueError("Use finite two-dimensional vectors")

    x, y = map(float, start_m)
    u, v = map(float, current_m_s)
    wx, wy = wind_m_s
    for _ in range(steps):
        x += (u + response * wx) * step_s
        y += (v + response * wy) * step_s
    endpoint = x, y
    for _ in range(steps):
        x -= u * step_s
        y -= v * step_s
    error = x - start_m[0], y - start_m[1]
    if not all(map(isfinite, (*endpoint, x, y, hypot(*error)))):
        raise ValueError("Motion outside the finite range")
    return Trial(endpoint, (x, y), error)
