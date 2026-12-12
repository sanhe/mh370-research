"""Compare full and intentionally lossy imports of a one-day message sequence."""

from collections.abc import Iterable
from fractions import Fraction
from typing import NamedTuple

KM_PER_US = Fraction(299_792_458, 1_000_000_000)


class Message(NamedTuple):
    utc: str
    bto_us: int
    transmission_delay_us: int


class Summary(NamedTuple):
    retained_rows: tuple[int, ...]
    mean_bias_us: Fraction
    peak_path_error_km: Fraction

    @property
    def sample_count(self) -> int:
        return len(self.retained_rows)


def compare(messages: Iterable[Message]) -> dict[str, Summary]:
    """Apply the same metric to each selection using its own sample size."""
    biases = {}
    first: dict[str, int] = {}
    last = {}
    for i, row in enumerate(messages, 1):
        if not row.utc.strip():
            raise ValueError(f"Missing UTC second in row {i}")
        if type(row.bto_us) is not int or type(row.transmission_delay_us) is not int:
            raise ValueError(f"Expected whole microseconds in row {i}")
        biases[i] = row.bto_us - row.transmission_delay_us
        first.setdefault(row.utc, i)
        last[row.utc] = i
    if not biases:
        raise ValueError("At least one message is required")

    def summarize(indices: Iterable[int]) -> Summary:
        selected = tuple(sorted(indices))
        center = Fraction(sum(biases[i] for i in selected), len(selected))
        peak = max(abs(biases[i] - center) for i in selected)
        return Summary(selected, center, peak * KM_PER_US)

    return {
        "ordered": summarize(biases),
        "first": summarize(first.values()),
        "last": summarize(last.values()),
    }


if __name__ == "__main__":
    example = [
        Message("05:10:00", 100, 100),
        Message("05:10:00", 110, 100),
        Message("05:10:01", 120, 100),
    ]
    for name, result in compare(example).items():
        print(
            name,
            result.retained_rows,
            f"{float(result.mean_bias_us):.6f} us",
            f"{float(result.peak_path_error_km):.9f} km",
        )
