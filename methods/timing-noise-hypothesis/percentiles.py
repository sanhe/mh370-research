"""Check rounded absolute timing-error percentiles against one half-normal scale."""

from dataclasses import dataclass
from math import isfinite, ulp
from statistics import NormalDist

Z50, Z95, Z99 = (NormalDist().inv_cdf(p) for p in (0.75, 0.975, 0.995))


@dataclass(frozen=True)
class Comparison:
    sigma_us: float
    predicted_p95_us: float
    predicted_p99_us: float
    p95_compatible: bool
    p99_compatible: bool
    jointly_compatible: bool


def _overlap(*intervals: tuple[float, float]) -> bool:
    lo = max(a for a, _ in intervals)
    hi = min(b for _, b in intervals)
    # Include endpoints. Allow a few units of binary rounding in the scale.
    return lo <= hi + 8 * ulp(max(lo, hi))


def check(
    median_us: float,
    p95_us: float,
    p99_us: float,
    *,
    definition: str,
    tolerance_us: float,
) -> Comparison:
    """Use only the magnitude median for prediction. Tolerance is a half-width."""
    if definition == "signed":
        raise ValueError("A signed zero-centred Gaussian has median zero at every scale")
    if definition != "magnitude":
        raise ValueError("Specify magnitude explicitly before using the half-normal model")
    values = (median_us, p95_us, p99_us, tolerance_us)
    if any(type(x) not in (int, float) or not 0 <= x <= 1e12 or not isfinite(x) for x in values):
        raise ValueError("Use finite, nonnegative microseconds up to 1e12")
    if not 0 < median_us <= p95_us <= p99_us:
        raise ValueError("Require a positive median and ordered percentiles")

    def interval(q: float, z: float) -> tuple[float, float]:
        return max(0.0, q - tolerance_us) / z, (q + tolerance_us) / z

    sigma = median_us / Z50
    fit = interval(median_us, Z50)
    tail95 = interval(p95_us, Z95)
    tail99 = interval(p99_us, Z99)
    return Comparison(
        sigma,
        sigma * Z95,
        sigma * Z99,
        _overlap(fit, tail95),
        _overlap(fit, tail99),
        _overlap(fit, tail95, tail99),
    )
