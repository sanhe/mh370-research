"""Finite-difference slopes of burst frequency offset (BFO) from invented perturbation tables."""

import re
from collections.abc import Iterable, Mapping
from decimal import Decimal
from fractions import Fraction
from typing import NamedTuple

TRACK = "track_deg"
LATITUDE = "latitude_deg"
VARIABLES = (TRACK, LATITUDE)

Number = int | str | Decimal | Fraction
Key = tuple[tuple[str, Fraction], ...]
DECIMAL = re.compile(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d{1,4})?", re.ASCII)
MAX_EXPONENT = 9999  # larger exponents make exact arithmetic needlessly slow


class TableError(ValueError):
    """The table cannot support the requested slope."""


class Row(NamedTuple):
    """One invented row: named inputs and the reported frequency offset in Hz."""

    inputs: Mapping[str, Number]
    bfo_hz: Number


class Table(NamedTuple):
    """Rows reported to the nearest multiple of `resolution_hz`. Zero means unrounded."""

    rows: tuple[Row, ...]
    resolution_hz: Number


class Slope(NamedTuple):
    """A signed slope in Hz per degree, or the reason it is unavailable."""

    variable: str
    kind: str
    hz_per_deg: Fraction | None
    rounding_bound: Fraction | None
    steps_deg: tuple[Fraction, ...]
    sign: str
    rejected: tuple[str, ...]

    def __str__(self) -> str:
        if self.hz_per_deg is None or self.rounding_bound is None:
            return f"{self.variable}: {self.kind}"
        steps = ", ".join(f"{_show(h, True)}" for h in self.steps_deg)
        return (
            f"{self.variable}: {_show(self.hz_per_deg, True)} Hz/deg ± {_show(self.rounding_bound)} "
            f"from rounding ({self.kind}; steps {steps} deg; sign {self.sign})"
        )


def _show(value: Fraction, signed: bool = False) -> str:
    try:
        text = f"{float(value):{'+' if signed else ''}.6g}"
    except OverflowError:
        return str(value)
    return text if Fraction(text) == value else f"{text}…"


def exact(value: object, name: str) -> Fraction:
    """Read an int, Decimal, Fraction or plain decimal string exactly. Binary floats are refused."""
    if isinstance(value, bool) or not isinstance(value, int | str | Decimal | Fraction):
        raise ValueError(f"{name}: give an int or a decimal string, not {type(value).__name__}.")
    if isinstance(value, str) and not DECIMAL.fullmatch(value):
        raise ValueError(f"{name}: {value!r} is not a plain decimal number.")
    if isinstance(value, Decimal) and value.is_finite():
        exponent = value.as_tuple().exponent
        if isinstance(exponent, int) and abs(exponent) > MAX_EXPONENT:
            raise ValueError(f"{name}: the exponent of {value!r} is too large.")
    try:
        return Fraction(value)
    except (ValueError, OverflowError, ZeroDivisionError):
        raise ValueError(f"{name}: {value!r} is not a finite number.") from None


def step(variable: str, start: Number, end: Number) -> Fraction:
    """Signed change in degrees. Track wraps, so 359° to 1° is +2°."""
    first, last = exact(start, variable), exact(end, variable)
    if variable == LATITUDE and not (-90 <= first <= 90 and -90 <= last <= 90):
        raise ValueError(f"{LATITUDE} must lie between -90 and 90.")
    change = last - first
    if variable == TRACK:
        change = (change + 180) % 360 - 180
        if change == -180:
            raise TableError("A half-turn track step has no defined direction.")
    if change == 0:
        raise TableError(f"Both rows have the same {variable}; the step is zero.")
    return change


def _names(inputs: object) -> frozenset[str]:
    if not isinstance(inputs, Mapping) or not all(isinstance(n, str) for n in inputs):
        raise ValueError("Row inputs must map input names to numbers.")
    return frozenset(inputs)


def _canonical(inputs: Mapping[str, Number], names: frozenset[str]) -> Key:
    if _names(inputs) != names:
        raise ValueError("Every row must give the same inputs.")
    values = {name: exact(value, name) for name, value in inputs.items()}
    values[TRACK] %= 360
    if not -90 <= values[LATITUDE] <= 90:
        raise ValueError(f"{LATITUDE} must lie between -90 and 90.")
    return tuple(sorted(values.items()))


def _index(table: Table) -> tuple[dict[Key, Fraction], Fraction, frozenset[str]]:
    rows = list(table.rows)
    if not rows:
        raise ValueError("The table is empty.")
    names = _names(rows[0].inputs)
    if not set(VARIABLES) <= names:
        raise ValueError(f"Rows must give {TRACK} and {LATITUDE}.")
    q = exact(table.resolution_hz, "resolution_hz")
    if q < 0:
        raise ValueError("resolution_hz cannot be negative.")
    index: dict[Key, Fraction] = {}
    for row in rows:
        key = _canonical(row.inputs, names)
        bfo = exact(row.bfo_hz, "bfo_hz")
        if q and (bfo / q).denominator != 1:
            raise ValueError(f"{_show(bfo)} Hz is not a multiple of the stated resolution.")
        if key in index and index[key] != bfo:
            raise TableError(
                f"Repeated inputs {_label(key)} report {_show(index[key])} and {_show(bfo)} Hz. "
                "An input missing from the table changes the frequency, or a row is wrong."
            )
        index[key] = bfo
    return index, q, names


def _label(key: Key, only: Iterable[str] | None = None) -> str:
    chosen = set(only) if only is not None else None
    return ", ".join(f"{n}={_show(v)}" for n, v in key if chosen is None or n in chosen)


def _lookup(index: Mapping[Key, Fraction], inputs: Mapping[str, Number], names: frozenset[str]) -> Key:
    key = _canonical(inputs, names)
    if key not in index:
        raise TableError("The requested point is not a row of the table.")
    return key


def _changed(a: Key, b: Key) -> list[str]:
    return [name for (name, x), (_, y) in zip(a, b, strict=True) if x != y]


def _bound(coefficients: Iterable[Fraction], q: Fraction) -> Fraction:
    """Worst case of Σ cᵢeᵢ when every |eᵢ| ≤ q/2. Attained when eᵢ = sign(cᵢ)·q/2."""
    return q / 2 * sum((abs(c) for c in coefficients), Fraction(0))


def _sign(slope: Fraction, bound: Fraction) -> str:
    if slope - bound > 0:
        return "positive"
    if slope + bound < 0:
        return "negative"
    return "undetermined"


def secant(table: Table, first: Mapping[str, Number], second: Mapping[str, Number], variable: str) -> Slope:
    """Slope between two named rows. Refuses a pair that changes any other input."""
    if variable not in VARIABLES:
        raise ValueError(f"Choose {TRACK} or {LATITUDE}.")
    index, q, names = _index(table)
    a, b = _lookup(index, first, names), _lookup(index, second, names)
    changed = _changed(a, b)
    if not changed:
        raise TableError("Both rows have the same inputs; the step is zero.")
    if variable not in changed:
        raise TableError(f"The pair does not change {variable}.")
    if changed != [variable]:
        others = ", ".join(n for n in changed if n != variable)
        raise TableError(f"Confounded pair: it changes {others} besides {variable}.")
    h = step(variable, dict(a)[variable], dict(b)[variable])
    slope = (index[b] - index[a]) / h
    bound = _bound((1 / h, -1 / h), q)
    return Slope(variable, "secant", slope, bound, (h,), _sign(slope, bound), ())


def slope(
    table: Table, base: Mapping[str, Number], variable: str, max_step_deg: Number | None = None
) -> Slope:
    """Estimate the slope at `base` from its nearest neighbours that change only `variable`.

    Neighbours farther than `max_step_deg`, when given, are rejected as not local.
    """
    if variable not in VARIABLES:
        raise ValueError(f"Choose {TRACK} or {LATITUDE}.")
    limit = None if max_step_deg is None else exact(max_step_deg, "max_step_deg")
    if limit is not None and limit <= 0:
        raise ValueError("max_step_deg must be positive.")
    index, q, names = _index(table)
    centre = _lookup(index, base, names)
    origin = dict(centre)[variable]
    forward: tuple[Fraction, Key] | None = None
    backward: tuple[Fraction, Key] | None = None
    rejected = []
    for key in index:
        changed = _changed(centre, key)
        if variable not in changed:
            continue
        if changed != [variable]:
            others = ", ".join(n for n in changed if n != variable)
            rejected.append(f"{_label(key, changed)}: confounded, also changes {others}")
            continue
        try:
            h = step(variable, origin, dict(key)[variable])
        except TableError as reason:
            rejected.append(f"{_label(key, changed)}: {reason}")
            continue
        if limit is not None and abs(h) > limit:
            rejected.append(f"{_label(key, changed)}: step {_show(h, True)} deg exceeds max_step_deg")
            continue
        if h > 0 and (forward is None or h < forward[0]):
            forward = (h, key)
        if h < 0 and (backward is None or h > backward[0]):
            backward = (h, key)
    reasons = tuple(sorted(rejected))
    if forward is None and backward is None:
        kind = f"unavailable: no neighbour changes only {variable}"
        return Slope(variable, kind, None, None, (), "unavailable", reasons)
    f0 = index[centre]
    if forward is not None and backward is not None:
        hp, hm = forward[0], -backward[0]
        a = hm / (hp * (hp + hm))
        b = -hp / (hm * (hp + hm))
        c = -(a + b)
        estimate = a * index[forward[1]] + b * index[backward[1]] + c * f0
        coefficients: tuple[Fraction, ...] = (a, b, c)
        kind = "central" if hp == hm else "two-sided, unequal steps"
        steps: tuple[Fraction, ...] = (backward[0], forward[0])
    else:
        chosen = forward if forward is not None else backward
        assert chosen is not None
        h, key = chosen
        estimate = (index[key] - f0) / h
        coefficients = (1 / h, -1 / h)
        kind = "one-sided forward" if h > 0 else "one-sided backward"
        steps = (h,)
    bound = _bound(coefficients, q)
    return Slope(variable, kind, estimate, bound, steps, _sign(estimate, bound), reasons)


def slopes(
    table: Table, base: Mapping[str, Number], max_step_deg: Number | None = None
) -> dict[str, Slope]:
    """Separate track and latitude slopes at one base row."""
    return {variable: slope(table, base, variable, max_step_deg) for variable in VARIABLES}


# Invented response: 150 + 2.4 (track − 40) − 6.6 (latitude − 10) Hz, rounded to 1 Hz.
# The speed column is held at 400 except in one confounded row.
BASE = {TRACK: 40, LATITUDE: 10, "speed_kn": 400}
EXAMPLE = Table(
    (
        Row(BASE, 150),
        Row({TRACK: 41, LATITUDE: 10, "speed_kn": 400}, 152),
        Row({TRACK: 39, LATITUDE: 10, "speed_kn": 400}, 148),
        Row({TRACK: 40, LATITUDE: 11, "speed_kn": 400}, 143),
        Row({TRACK: 41, LATITUDE: 11, "speed_kn": 400}, 146),
        Row({TRACK: 42, LATITUDE: 10, "speed_kn": 410}, 155),
        Row({TRACK: 400, LATITUDE: 10, "speed_kn": 400}, 150),
    ),
    1,
)


if __name__ == "__main__":
    for result in slopes(EXAMPLE, BASE).values():
        print(result)
        for reason in result.rejected:
            print("  rejected", reason)
