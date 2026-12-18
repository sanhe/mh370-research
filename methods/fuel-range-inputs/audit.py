"""Audit the inputs of two invented cruise scenarios before any fuel range comparison."""

import re
from collections.abc import Iterable, Mapping
from decimal import Decimal
from fractions import Fraction
from typing import NamedTuple

REQUIRED = (
    "initial_mass",
    "usable_fuel",
    "altitude",
    "speed_schedule",
    "winds",
    "burn_model",
    "duration",
)
OPTIONAL = ("fuel_density", "temperature")
STATUSES = ("supplied", "assumed")
LB = Fraction("0.45359237")  # kg, exact by definition
USGAL = Fraction("3.785411784")  # L, exact by definition
KT = Fraction(1852, 3600)  # m/s, exact by definition

# unit: (kind, factor to the kind's base unit, offset)
UNITS: dict[str, dict[str, tuple[str, Fraction, Fraction]]] = {
    "initial_mass": {"kg": ("mass", Fraction(1), Fraction(0)), "lb": ("mass", LB, Fraction(0)),
                     "t": ("mass", Fraction(1000), Fraction(0))},
    "usable_fuel": {"kg": ("mass", Fraction(1), Fraction(0)), "lb": ("mass", LB, Fraction(0)),
                    "t": ("mass", Fraction(1000), Fraction(0)), "L": ("volume", Fraction(1), Fraction(0)),
                    "USgal": ("volume", USGAL, Fraction(0))},
    "fuel_density": {"kg/L": ("density", Fraction(1), Fraction(0)),
                     "lb/USgal": ("density", LB / USGAL, Fraction(0))},
    # "ft" and "m" are geometric heights; "ft PA" and "FL" are pressure altitudes in feet.
    "altitude": {"ft": ("height", Fraction("0.3048"), Fraction(0)), "m": ("height", Fraction(1), Fraction(0)),
                 "ft PA": ("pressure altitude", Fraction(1), Fraction(0)),
                 "FL": ("pressure altitude", Fraction(100), Fraction(0))},
    "speed_schedule": {"kt TAS": ("true airspeed", KT, Fraction(0)),
                       "km/h TAS": ("true airspeed", Fraction(1000, 3600), Fraction(0)),
                       "m/s TAS": ("true airspeed", Fraction(1), Fraction(0)),
                       "Mach": ("Mach number", Fraction(1), Fraction(0)),
                       "kt CAS": ("calibrated airspeed", Fraction(1), Fraction(0))},
    "winds": {"kt": ("along-track wind", KT, Fraction(0)),
              "km/h": ("along-track wind", Fraction(1000, 3600), Fraction(0)),
              "m/s": ("along-track wind", Fraction(1), Fraction(0))},
    "burn_model": {"kg/h": ("fuel flow", Fraction(1), Fraction(0)), "lb/h": ("fuel flow", LB, Fraction(0)),
                   "model": ("named model", Fraction(1), Fraction(0))},
    "duration": {"s": ("time", Fraction(1), Fraction(0)), "min": ("time", Fraction(60), Fraction(0)),
                 "h": ("time", Fraction(3600), Fraction(0))},
    "temperature": {"K": ("temperature", Fraction(1), Fraction(0)),
                    "degC": ("temperature", Fraction(1), Fraction("273.15")),
                    "ISA+K": ("ISA deviation", Fraction(1), Fraction(0))},
}
SIGNED = {"winds", "temperature"}
BRIDGES = {
    frozenset({"mass", "volume"}): "a fuel density",
    frozenset({"height", "pressure altitude"}): "a pressure setting and a temperature profile",
    frozenset({"true airspeed", "Mach number"}): "a static air temperature",
    frozenset({"true airspeed", "calibrated airspeed"}): "a pressure altitude and a temperature",
    frozenset({"Mach number", "calibrated airspeed"}): "a pressure altitude",
    frozenset({"temperature", "ISA deviation"}): "the standard atmosphere at a stated pressure altitude",
    frozenset({"fuel flow", "named model"}): "the named model's equations",
}
DECIMAL = re.compile(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d{1,4})?", re.ASCII)
MAX_EXPONENT = 9999  # larger exponents make exact arithmetic needlessly slow


class Input(NamedTuple):
    """One input. `basis` cites the source when supplied, or gives the reason when assumed."""

    value: int | str | Decimal | Fraction
    unit: str
    status: str
    basis: str


class Audit(NamedTuple):
    """Problems block a reproducible comparison. Notes do not. No range is ever estimated."""

    complete: bool
    problems: tuple[str, ...]
    notes: tuple[str, ...]
    supplied: dict[str, dict[str, str]]
    assumed: dict[str, dict[str, str]]


Scenario = Mapping[str, Input]


def _number(value: object) -> Fraction | None:
    if isinstance(value, bool) or not isinstance(value, int | str | Decimal | Fraction):
        return None
    if isinstance(value, str) and not DECIMAL.fullmatch(value):
        return None
    if isinstance(value, Decimal) and value.is_finite():
        exponent = value.as_tuple().exponent
        if isinstance(exponent, int) and abs(exponent) > MAX_EXPONENT:
            return None
    try:
        return Fraction(value)
    except (ValueError, OverflowError, ZeroDivisionError):
        return None


def _check(name: str, item: Input, problems: list[str], where: str) -> Fraction | str | None:
    """Validate one input. Return its value in base units, a model name, or None if unusable."""
    if not isinstance(item, Input):
        raise TypeError(f"{where}: {name} must be an Input.")
    if item.status not in STATUSES or not isinstance(item.basis, str) or not item.basis.strip():
        problems.append(f"{where}: {name} does not say whether it is supplied (with a source) "
                        "or assumed (with a reason)")
    if not isinstance(item.unit, str) or item.unit not in UNITS[name]:
        problems.append(f"{where}: {name} has unit {item.unit!r}; expected one of "
                        f"{', '.join(UNITS[name])}")
        return None
    kind, factor, offset = UNITS[name][item.unit]
    if kind == "named model":
        if isinstance(item.value, str) and item.value.strip():
            return item.value.strip()
        problems.append(f"{where}: {name} names no model")
        return None
    number = _number(item.value)
    if number is None:
        problems.append(f"{where}: {name} value {item.value!r} is not an exact number")
        return None
    base = number * factor + offset
    if kind == "temperature" and base <= 0:
        problems.append(f"{where}: {name} must be above absolute zero")
        return None
    if name not in SIGNED and number <= 0:
        problems.append(f"{where}: {name} must be positive in {item.unit}")
        return None
    return base


def _kind(name: str, item: Input) -> str | None:
    if not isinstance(item.unit, str) or item.unit not in UNITS.get(name, {}):
        return None
    return UNITS[name][item.unit][0]


def _scenario(where: str, inputs: Scenario, problems: list[str]) -> dict[str, tuple[str, Fraction | str]]:
    """Check one scenario and return comparable values keyed by input name."""
    if not isinstance(inputs, Mapping) or not all(isinstance(v, Input) for v in inputs.values()):
        raise TypeError(f"{where} must map input names to Input values.")
    for name in inputs:
        if name not in REQUIRED and name not in OPTIONAL:
            problems.append(f"{where}: unexpected input {name!r}; check its name")
    for name in REQUIRED:
        if name not in inputs:
            problems.append(f"{where}: {name} missing; report it, do not estimate it")
    values: dict[str, tuple[str, Fraction | str]] = {}
    for name in (*REQUIRED, *OPTIONAL):
        if name in inputs:
            value = _check(name, inputs[name], problems, where)
            kind = _kind(name, inputs[name])
            if value is not None and kind is not None:
                values[name] = (kind, value)
    kinds = {name: _kind(name, item) for name, item in inputs.items() if name in UNITS}
    needs = []
    if kinds.get("usable_fuel") == "volume":
        needs.append(("fuel_density", "usable fuel is a volume"))
    if kinds.get("speed_schedule") in {"Mach number", "calibrated airspeed"}:
        needs.append(("temperature", "the speed is not a true airspeed"))
    for name, reason in needs:
        if name not in inputs:
            problems.append(f"{where}: {name} missing; needed because {reason}")
    pressure = []
    if kinds.get("speed_schedule") == "calibrated airspeed":
        pressure.append("calibrated airspeed")
    if kinds.get("temperature") == "ISA deviation":
        pressure.append("an ISA deviation")
    if pressure and kinds.get("altitude") == "height":
        problems.append(
            f"{where}: altitude must be a pressure altitude (FL or ft PA) to interpret "
            f"{' and '.join(pressure)}"
        )
    fuel, density = values.get("usable_fuel"), values.get("fuel_density")
    if fuel and density and fuel[0] == "volume":
        assert isinstance(fuel[1], Fraction) and isinstance(density[1], Fraction)
        values["usable_fuel"] = ("mass", fuel[1] * density[1])
    mass, fuel = values.get("initial_mass"), values.get("usable_fuel")
    if mass and fuel and fuel[0] == "mass":
        assert isinstance(mass[1], Fraction) and isinstance(fuel[1], Fraction)
        if fuel[1] >= mass[1]:
            problems.append(f"{where}: usable fuel is not less than initial mass; check the units")
    return values


def _describe(item: Input) -> str:
    basis = item.basis.strip() if isinstance(item.basis, str) else ""
    return f"{item.value} {item.unit} ({basis or 'no basis given'})"


def _listed(scenarios: Mapping[str, Scenario], status: str) -> dict[str, dict[str, str]]:
    return {
        where: {
            name: _describe(item)
            for name, item in inputs.items()
            if item.status == status and (name in REQUIRED or name in OPTIONAL)
        }
        for where, inputs in scenarios.items()
    }


def audit(scenarios: Mapping[str, Scenario], varied: Iterable[str]) -> Audit:
    """Audit two scenarios. `varied` names the inputs the comparison is meant to change."""
    if not isinstance(scenarios, Mapping):
        raise TypeError("Give the scenarios as a mapping from name to inputs.")
    if len(scenarios) != 2:
        raise ValueError("Give exactly two scenarios.")
    changed = set(varied)
    if not changed <= set(REQUIRED) | set(OPTIONAL):
        raise ValueError("Every varied input must be a known input name.")
    problems: list[str] = []
    notes: list[str] = []
    values = {where: _scenario(where, inputs, problems) for where, inputs in scenarios.items()}
    (first, a), (second, b) = scenarios.items()
    for name in (*REQUIRED, *OPTIONAL):
        if name in OPTIONAL and (name in a) != (name in b):
            notes.append(f"{name}: given only in {first if name in a else second}")
        if name not in a or name not in b:
            continue
        units = (a[name].unit, b[name].unit)
        if units[0] != units[1]:
            notes.append(f"{name}: {first} uses {units[0]}, {second} uses {units[1]}")
        if name not in values[first] or name not in values[second]:
            continue
        (kind_a, value_a), (kind_b, value_b) = values[first][name], values[second][name]
        if kind_a != kind_b:
            if name not in changed:
                bridge = BRIDGES.get(frozenset({kind_a, kind_b}), "information not given")
                problems.append(f"{name}: {kind_a} and {kind_b} cannot be compared without {bridge}")
        elif value_a != value_b and name not in changed:
            problems.append(f"{name}: differs between {first} and {second} but is not declared varied")
        elif value_a == value_b and name in changed:
            notes.append(f"{name}: declared varied but identical")
    supplied, assumed = _listed(scenarios, "supplied"), _listed(scenarios, "assumed")
    return Audit(not problems, tuple(problems), tuple(notes), supplied, assumed)


def _invented(**changes: Input) -> dict[str, Input]:
    base = {
        "initial_mass": Input(50000, "kg", "supplied", "Invented brief, table 1"),
        "usable_fuel": Input(10000, "kg", "supplied", "Invented brief, table 1"),
        "altitude": Input(300, "FL", "supplied", "Invented brief, table 2"),
        "speed_schedule": Input(400, "kt TAS", "supplied", "Invented brief, table 2"),
        "winds": Input(0, "kt", "assumed", "Still air in both scenarios, to isolate speed"),
        "burn_model": Input(2000, "kg/h", "assumed", "Invented constant fuel flow, not performance data"),
        "duration": Input(4, "h", "supplied", "Invented brief, table 3"),
    }
    return base | changes


# Scenario B flies slower with an invented lower fuel flow; nothing else changes.
SCENARIOS = {
    "A": _invented(),
    "B": _invented(
        speed_schedule=Input(360, "kt TAS", "supplied", "Invented brief, table 2"),
        burn_model=Input(1800, "kg/h", "assumed", "Invented constant fuel flow, not performance data"),
        duration=Input(240, "min", "supplied", "Invented brief, table 3"),
    ),
}
VARIED = ("speed_schedule", "burn_model")


if __name__ == "__main__":
    result = audit(SCENARIOS, VARIED)
    print("complete" if result.complete else "incomplete")
    for line in (*result.problems, *result.notes):
        print(" -", line)
    for where, inputs in result.assumed.items():
        for name, text in inputs.items():
            print(f" assumed {where}.{name}: {text}")
