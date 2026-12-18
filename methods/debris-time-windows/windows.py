"""Bound when a fictional debris item arrived, using only events that support each bound."""

from collections.abc import Iterable, Mapping
from typing import NamedTuple

KINDS = ("inspection", "observation", "recovery", "report")
PRESENCE = ("observation", "recovery")
RESULTS = ("absent", "not_recorded")
COVERAGE = ("full", "partial", "unknown")
PLACEMENT = ("in_situ", "moved_by_people", "unknown")


class TimelineError(ValueError):
    """The dates contradict each other, so no window is given."""


class Event(NamedTuple):
    """One dated record about a single fictional item.

    Days count from an invented reference day. A record known only to a range of days gives
    the first and last possible day; a record known to the day gives the same day twice.
    """

    kind: str
    first_day: int
    last_day: int
    site: str | None = None
    result: str = ""  # inspection: "absent" if the record says the item was not there
    coverage: str = ""  # inspection: "full" only if the search covered the find spot
    placement: str = ""  # observation or recovery: "in_situ" if lying where it came ashore


class Window(NamedTuple):
    """Arrival at `site` happened on or after `after_day`, if known, and by `by_day`."""

    site: str | None
    after_day: int | None
    by_day: int
    basis: str
    report_delay: tuple[int, int] | None
    notes: tuple[str, ...]

    def __str__(self) -> str:
        lower = "lower bound unknown" if self.after_day is None else f"arrived on day {self.after_day} or later"
        text = f"site {self.site or 'unknown'}: {lower}; found by day {self.by_day} ({self.basis})"
        if self.report_delay is not None:
            text += f"; first report {_span(*self.report_delay)} days after the first documented find"
        return text


def _span(low: int, high: int) -> str:
    return str(low) if low == high else f"{low}–{high}"


def _days(e: Event) -> str:
    return f"day {e.first_day}" if e.first_day == e.last_day else f"days {e.first_day}–{e.last_day}"


def _validate(rows: list[Event]) -> None:
    for e in rows:
        if e.kind not in KINDS:
            raise ValueError(f"Unknown event kind {e.kind!r}.")
        days = (e.first_day, e.last_day)
        if any(type(d) is not int for d in days) or e.first_day > e.last_day:
            raise ValueError(f"{e.kind} on {days}: days must be integers with first <= last.")
        has_site = isinstance(e.site, str) and bool(e.site.strip())
        if e.kind == "inspection":
            fields_ok = e.result in RESULTS and e.coverage in COVERAGE and not e.placement
        elif e.kind in PRESENCE:
            fields_ok = e.placement in PLACEMENT and not e.result and not e.coverage
        else:
            fields_ok = not (e.result or e.coverage or e.placement)
            has_site = has_site or e.site is None
        if not (fields_ok and has_site):
            raise ValueError(f"{e.kind} on {_days(e)}: missing site or invalid fields for this kind.")


def _contradictions(presence: list[Event]) -> list[str]:
    """A collected item cannot later be lying where it came ashore."""
    found = []
    for recovery in (e for e in presence if e.kind == "recovery"):
        for later in presence:
            if later.placement == "in_situ" and later.first_day > recovery.last_day:
                found.append(
                    f"{later.kind} of the item lying in place on {_days(later)} "
                    f"after its recovery on {_days(recovery)}"
                )
    return found


def _first_site(presence: list[Event]) -> tuple[str | None, list[str]]:
    """The site of the earliest documented presence, if the dates decide it."""
    sites = sorted({e.site for e in presence if e.site is not None})
    if len(sites) == 1:
        return sites[0], []
    path: list[tuple[str | None, list[str]]] = []
    for e in sorted(presence, key=lambda e: (e.first_day, e.last_day)):
        if path and path[-1][0] == e.site:
            path[-1][1].append(_days(e))
        else:
            path.append((e.site, [_days(e)]))
    order = " → ".join(f"{site} ({', '.join(days)})" for site, days in path)
    notes = [f"moved after arrival: records by earliest possible day {order}"]
    start = {s: min(e.first_day for e in presence if e.site == s) for s in sites}
    end = {s: min(e.last_day for e in presence if e.site == s) for s in sites}
    first = min(sites, key=lambda s: start[s])
    if all(end[first] < start[s] for s in sites if s != first):
        return first, notes
    return None, [*notes, "the first site cannot be decided from the dates"]


def window(events: Iterable[Event]) -> Window:
    """Give the arrival window supported by the events, or explain each missing bound."""
    rows = list(events)
    _validate(rows)
    presence = [e for e in rows if e.kind in PRESENCE]
    reports = [e for e in rows if e.kind == "report"]
    if not presence and not reports:
        raise TimelineError("No observation, recovery or report: nothing bounds arrival.")
    contradictions = _contradictions(presence)
    if contradictions:
        raise TimelineError("Contradictory records: " + "; ".join(contradictions) + ".")

    report_span = None
    if reports:
        report_span = (min(e.first_day for e in reports), min(e.last_day for e in reports))
        if not presence or report_span[1] < min(e.first_day for e in presence):
            return _report_window(reports, presence, report_span[1])

    notes: list[str] = []
    by_day = min(e.last_day for e in presence)
    basis = "observation" if any(
        e.kind == "observation" and e.last_day == by_day for e in presence
    ) else "recovery"
    site, site_notes = _first_site(presence)
    notes += site_notes

    delay = None
    if report_span is not None:
        first = (min(e.first_day for e in presence), by_day)
        delay = (max(0, report_span[0] - first[1]), report_span[1] - first[0])
        if delay[1] > 0:
            notes.append(
                "if the first report concerns this find, dating the find by the report "
                f"would be {_span(*delay)} days late"
            )
    after_day, lower_notes = _lower_bound(rows, presence, site)
    return Window(site, after_day, by_day, basis, delay, tuple(notes + lower_notes))


def _report_window(reports: list[Event], presence: list[Event], by_day: int) -> Window:
    """Without a documented find before the first report, only the report bounds arrival."""
    sites = {e.site for e in reports}
    site = sites.pop() if len(sites) == 1 else None
    if presence:
        note = (
            f"the first report, by day {by_day}, precedes every documented observation or recovery: "
            "the first find is unrecorded, so no inspection can be shown to precede it"
        )
    else:
        note = "lower bound unknown: a report alone does not show where or how the item lay"
    return Window(site, None, by_day, "report; find date unstated", None, (note,))


def _lower_bound(rows: list[Event], presence: list[Event], site: str | None) -> tuple[int | None, list[str]]:
    here = [e for e in presence if e.site == site] if site is not None else []
    if not here:
        return None, ["lower bound unknown: the first site is not established"]
    first_start = min(e.first_day for e in here)
    first_end = min(e.last_day for e in here)
    possibly_first = [e for e in here if e.first_day <= first_end]
    if any(e.placement != "in_situ" for e in possibly_first):
        return None, [f"lower bound unknown: the item is not documented lying in place at {site}"]

    notes = []
    usable = []
    refused = False
    for e in (r for r in rows if r.kind == "inspection"):
        where = f"{e.site} on {_days(e)}"
        if e.site != site:
            notes.append(f"inspection at {where} says nothing about arrival at {site}")
        elif e.result != "absent":
            notes.append(f"visit to {where} did not record the item; silence is not absence")
        elif e.coverage != "full":
            notes.append(f"inspection at {where} had {e.coverage} coverage of the find spot")
        elif e.last_day < first_start:
            usable.append(e)
        elif any(x.last_day < e.first_day for x in here) and any(x.first_day > e.last_day for x in here):
            refused = True
            notes.append(
                f"recorded absent at {where} between documented presences: "
                "the item moved or the inspection missed it"
            )
        elif all(x.last_day < e.first_day for x in here):
            notes.append(f"recorded absent at {where} after every documented presence there")
        else:
            notes.append(f"inspection at {where} may follow a documented presence; order unknown")
    if refused:
        return None, [*notes, "lower bound refused: inspections of this site are not reliable"]
    if not usable:
        return None, [
            *notes,
            f"lower bound unknown: no full inspection recorded {site} empty before the first presence",
        ]
    after = max(e.first_day for e in usable)
    caveat = (
        f"bounds the latest arrival at {site} before its first documented presence; "
        "an earlier stranding there or elsewhere followed by movement is not excluded"
    )
    return after, [*notes, caveat]


def assess(items: Mapping[str, Iterable[Event]]) -> dict[str, str]:
    """Report each item's window, or why none is given."""
    report = {}
    for name, events in items.items():
        try:
            report[name] = str(window(events))
        except TimelineError as reason:
            report[name] = f"refused: {reason}"
    return report


INSPECT, SEEN, RECOVER, REPORT = "inspection", "observation", "recovery", "report"
ITEMS = {
    "delayed report": [
        Event(INSPECT, 100, 100, "S1", "absent", "full"),
        Event(SEEN, 130, 130, "S1", placement="in_situ"),
        Event(RECOVER, 131, 131, "S1", placement="in_situ"),
        Event(REPORT, 300, 300),
    ],
    "no inspection": [Event(SEEN, 210, 210, "S2", placement="in_situ"), Event(REPORT, 215, 215, "S2")],
    "silence only": [
        Event(INSPECT, 50, 50, "S3", "not_recorded", "full"),
        Event(INSPECT, 60, 60, "S3", "absent", "partial"),
        Event(SEEN, 90, 90, "S3", placement="in_situ"),
    ],
    "moved by people": [
        Event(INSPECT, 20, 20, "S5", "absent", "full"),
        Event(SEEN, 40, 40, "S4", placement="in_situ"),
        Event(RECOVER, 70, 70, "S5", placement="moved_by_people"),
    ],
    "month only": [
        Event(INSPECT, 10, 40, "S6", "absent", "full"),
        Event(SEEN, 60, 89, "S6", placement="in_situ"),
        Event(RECOVER, 75, 75, "S6", placement="in_situ"),
    ],
    "unrecorded find": [
        Event(INSPECT, 35, 35, "S7", "absent", "full"),
        Event(REPORT, 30, 30, "S7"),
        Event(RECOVER, 45, 45, "S7", placement="in_situ"),
    ],
    "seen after recovery": [
        Event(RECOVER, 20, 20, "S8", placement="in_situ"),
        Event(SEEN, 25, 25, "S8", placement="in_situ"),
    ],
}


if __name__ == "__main__":
    for item, result in assess(ITEMS).items():
        print(f"{item}: {result}")
        if not result.startswith("refused"):
            for note in window(ITEMS[item]).notes:
                print("  -", note)
