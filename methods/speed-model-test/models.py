"""Compare constant ground speed with constant airspeed plus along-track wind on invented flights."""

import hashlib
import json
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from fractions import Fraction
from typing import NamedTuple

MODELS = ("ground", "air")


@dataclass(frozen=True)
class Hour:
    """One hour of level flight along a fixed track. Speeds are km/h."""

    airspeed_kmh: int
    wind_kmh: int  # Along-track component, positive for a tailwind.


@dataclass(frozen=True)
class Flight:
    name: str
    hours: tuple[Hour, ...]


@dataclass(frozen=True)
class Plan:
    """Frozen before any model is fitted. The digest below records it."""

    fit_h: int
    horizon_h: int
    holdout: str
    metric: str = "absolute along-track distance error in km at fit_h + horizon_h"
    rule: str = "lower mean error over development flights; equal means is a tie"

    def digest(self) -> str:
        text = json.dumps(asdict(self), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(text.encode()).hexdigest()


PLAN = Plan(fit_h=2, horizon_h=1, holdout="F4")
PLAN_SHA256 = "c4f6bc4b4b8f52ee89af330d7a001149521c97d4192c8c4e795d731bc86b129e"


class Inputs(NamedTuple):
    """Everything a model may see: fitted-window distance and winds, and forecast winds."""

    distance_km: int
    fit_winds_kmh: tuple[int, ...]
    horizon_winds_kmh: tuple[int, ...]


def _check_plan(plan: Plan, flight: Flight) -> None:
    if min(plan.fit_h, plan.horizon_h) < 1 or len(flight.hours) < plan.fit_h + plan.horizon_h:
        raise ValueError("The flight must cover the whole fit window and horizon.")


def inputs(flight: Flight, plan: Plan) -> Inputs:
    """Read the fit window and the horizon winds only. Later airspeeds stay hidden."""
    _check_plan(plan, flight)
    fit = flight.hours[: plan.fit_h]
    ahead = flight.hours[plan.fit_h : plan.fit_h + plan.horizon_h]
    distance = sum(h.airspeed_kmh + h.wind_kmh for h in fit)
    return Inputs(distance, tuple(h.wind_kmh for h in fit), tuple(h.wind_kmh for h in ahead))


def truth(flight: Flight, plan: Plan) -> int:
    """Along-track distance flown from the start to the end of the horizon, in km."""
    _check_plan(plan, flight)
    return sum(h.airspeed_kmh + h.wind_kmh for h in flight.hours[: plan.fit_h + plan.horizon_h])


def forecast(seen: Inputs, plan: Plan, model: str) -> Fraction:
    """Fit one speed to the window, then extend it over the horizon."""
    distance, fit_winds, horizon_winds = seen
    if len(fit_winds) != plan.fit_h or len(horizon_winds) != plan.horizon_h:
        raise ValueError("Inputs do not match the plan.")
    if model == "ground":
        return distance + Fraction(distance, plan.fit_h) * plan.horizon_h
    if model == "air":
        airspeed = Fraction(distance - sum(fit_winds), plan.fit_h)
        return distance + airspeed * plan.horizon_h + sum(horizon_winds)
    raise ValueError(f"Unknown model {model!r}.")


def error_km(flight: Flight, plan: Plan, model: str, seen: Inputs | None = None) -> Fraction:
    """Absolute forecast error. Pass ``seen`` to substitute a different wind forecast."""
    return abs(forecast(seen or inputs(flight, plan), plan, model) - truth(flight, plan))


def split(plan: Plan, flights: Sequence[Flight]) -> tuple[list[Flight], Flight]:
    """Return development flights and the reserved one, rejecting any route for leakage."""
    names = [f.name for f in flights]
    if len(set(names)) != len(names):
        raise ValueError("Flight names must be unique.")
    reserved = [f for f in flights if f.name == plan.holdout]
    development = [f for f in flights if f.name != plan.holdout]
    if len(reserved) != 1 or not development:
        raise ValueError("Reserve exactly one flight and keep at least one for development.")
    stop = plan.fit_h + plan.horizon_h
    held_out = reserved[0].hours[:stop]
    if any(f.hours[:stop] == held_out for f in development):
        raise ValueError("A development flight copies the reserved flight.")
    return development, reserved[0]


def select(plan: Plan, flights: Sequence[Flight]) -> tuple[dict[str, Fraction], str]:
    """Score both models on development flights only and apply the frozen rule."""
    development, _ = split(plan, flights)
    scores = {m: sum(error_km(f, plan, m) for f in development) / len(development) for m in MODELS}
    best = [m for m in MODELS if scores[m] == min(scores.values())]
    return scores, best[0] if len(best) == 1 else "tie"


def hours(*rows: tuple[int, int]) -> tuple[Hour, ...]:
    return tuple(Hour(*row) for row in rows)


FLIGHTS = (
    Flight("F1", hours((800, 0), (800, 0), (800, 0))),  # still air
    Flight("F2", hours((800, 50), (800, 50), (800, -30))),  # tailwind turns to headwind
    Flight("F3", hours((800, 0), (800, 0), (760, 40))),  # airspeed and wind changes offset
    Flight("F4", hours((820, 20), (820, 20), (810, 60))),  # reserved
)


if __name__ == "__main__":
    scores, chosen = select(PLAN, FLIGHTS)
    _, reserved = split(PLAN, FLIGHTS)
    print("plan", PLAN.digest())
    for flight in FLIGHTS:
        print(flight.name, *(f"{m} {error_km(flight, PLAN, m)} km" for m in MODELS))
    print("development means", {m: str(s) for m, s in scores.items()}, "chosen", chosen)
    print("reserved", reserved.name, f"{chosen} {error_km(reserved, PLAN, chosen)} km")
