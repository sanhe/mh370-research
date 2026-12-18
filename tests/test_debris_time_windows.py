"""Fictional debris timelines. No item, site, date or person here is real."""

import random
import unittest
from importlib import import_module
from typing import NamedTuple

windows = import_module("methods.debris-time-windows.windows")
Event = windows.Event
TimelineError = windows.TimelineError
window = windows.window

INSPECT, SEEN, RECOVER, REPORT = "inspection", "observation", "recovery", "report"


def seen(day: int, site: str = "S1", kind: str = SEEN, placement: str = "in_situ", last: int | None = None):
    return Event(kind, day, day if last is None else last, site, placement=placement)


def empty(day: int, site: str = "S1", coverage: str = "full", result: str = "absent", last: int | None = None):
    return Event(INSPECT, day, day if last is None else last, site, result, coverage)


class Bounds(unittest.TestCase):
    def test_example_items_match_readme(self) -> None:
        self.assertEqual(
            windows.assess(windows.ITEMS),
            {
                "delayed report": "site S1: arrived on day 100 or later; found by day 130 (observation); "
                "first report 170 days after the first documented find",
                "no inspection": "site S2: lower bound unknown; found by day 210 (observation); "
                "first report 5 days after the first documented find",
                "silence only": "site S3: lower bound unknown; found by day 90 (observation)",
                "moved by people": "site S4: lower bound unknown; found by day 40 (observation)",
                "month only": "site S6: arrived on day 10 or later; found by day 75 (recovery)",
                "unrecorded find": "site S7: lower bound unknown; found by day 30 (report; find date unstated)",
                "seen after recovery": "refused: Contradictory records: observation of the item lying "
                "in place on day 25 after its recovery on day 20.",
            },
        )

    def test_delayed_report_does_not_move_the_upper_bound(self) -> None:
        result = window(windows.ITEMS["delayed report"])
        self.assertEqual((result.after_day, result.by_day, result.basis), (100, 130, "observation"))
        self.assertEqual(result.report_delay, (170, 170))
        report_only = window([Event(REPORT, 300, 300, "S1")])
        self.assertEqual((report_only.by_day, report_only.after_day), (300, None))
        self.assertTrue(report_only.basis.startswith("report"))
        uncertain = window([seen(130, last=140), Event(REPORT, 135, 150)])
        self.assertEqual((uncertain.by_day, uncertain.report_delay), (140, (0, 20)))
        self.assertIn("if the first report concerns this find", uncertain.notes[0])
        # Several reports: the earliest possible and latest possible days come from different records.
        spread = window([seen(2), Event(REPORT, 5, 50), Event(REPORT, 20, 20)])
        self.assertEqual(spread.report_delay, (3, 18))

    def test_basis_follows_the_latest_possible_day(self) -> None:
        result = window([seen(20, last=30), seen(15, kind=RECOVER, last=20)])
        self.assertEqual((result.by_day, result.basis), (20, "recovery"))

    def test_recovery_alone_bounds_arrival(self) -> None:
        result = window([seen(40, kind=RECOVER), empty(30)])
        self.assertEqual((result.after_day, result.by_day, result.basis), (30, 40, "recovery"))


class Silence(unittest.TestCase):
    def test_missing_inspection_leaves_lower_bound_unknown(self) -> None:
        base = [seen(90)]
        self.assertIsNone(window(base).after_day)
        for extra in (
            empty(50, result="not_recorded"),
            empty(60, coverage="partial"),
            empty(60, coverage="unknown"),
            empty(60, site="S2"),
        ):
            with self.subTest(extra=extra):
                result = window([*base, extra])
                self.assertIsNone(result.after_day)
                self.assertTrue(result.notes[-1].startswith("lower bound unknown"))
        self.assertIn("silence is not absence", window([*base, empty(50, result="not_recorded")]).notes[0])
        self.assertEqual(window([*base, empty(60)]).after_day, 60)

    def test_latest_qualifying_inspection_wins(self) -> None:
        result = window([seen(100), empty(50), empty(80), empty(70, last=95)])
        self.assertEqual(result.after_day, 80)
        result = window([seen(100), empty(85, last=95)])
        self.assertEqual(result.after_day, 85)

    def test_same_day_or_overlapping_inspection_is_not_used(self) -> None:
        same_day = window([seen(90), empty(90)])
        self.assertIsNone(same_day.after_day)
        self.assertTrue(any("order unknown" in n for n in same_day.notes))
        month = window(windows.ITEMS["month only"] + [empty(50, site="S6", last=65)])
        self.assertEqual(month.after_day, 10)
        self.assertTrue(any("order unknown" in n for n in month.notes))

    def test_every_possible_first_record_must_be_in_place(self) -> None:
        # The ranged sighting may come after the carried-in sighting on day 12.
        result = window([empty(5), seen(10, last=50), seen(12, placement="moved_by_people")])
        self.assertIsNone(result.after_day)
        self.assertEqual(result.by_day, 12)
        # A record that surely follows the first one does not matter.
        later = window([empty(5), seen(10), seen(30, placement="moved_by_people")])
        self.assertEqual(later.after_day, 5)

    def test_not_in_place_means_no_lower_bound(self) -> None:
        for placement in ("moved_by_people", "unknown"):
            with self.subTest(placement=placement):
                result = window([empty(10), seen(30, kind=RECOVER, placement=placement)])
                self.assertIsNone(result.after_day)
                self.assertIn("not documented lying in place", result.notes[-1])
        self.assertEqual(window([empty(10), seen(30, kind=RECOVER)]).after_day, 10)


class Movement(unittest.TestCase):
    def test_absence_between_presences_refuses_lower_bound(self) -> None:
        result = window([empty(5), seen(15), empty(18), seen(30, kind=RECOVER)])
        self.assertIsNone(result.after_day)
        self.assertEqual(result.by_day, 15)
        self.assertTrue(any("between documented presences" in n for n in result.notes))

    def test_absence_after_recovery_is_later_movement(self) -> None:
        result = window([empty(5), seen(15), seen(20, kind=RECOVER), empty(25)])
        self.assertEqual(result.after_day, 5)
        self.assertTrue(any("after every documented presence" in n for n in result.notes))

    def test_documented_move_between_sites(self) -> None:
        result = window(windows.ITEMS["moved by people"])
        self.assertEqual(result.site, "S4")
        self.assertIn("moved after arrival", result.notes[0])
        undecided = window([seen(40, site="S4", last=60), seen(50, site="S5", kind=RECOVER)])
        self.assertIsNone(undecided.site)
        self.assertIsNone(undecided.after_day)
        self.assertEqual(undecided.by_day, 50)
        self.assertIn("cannot be decided", undecided.notes[-2])
        same_day = window([empty(1, site="S4"), seen(40, site="S4"), seen(40, site="S5")])
        self.assertEqual((same_day.site, same_day.after_day), (None, None))

    def test_absence_after_moving_away(self) -> None:
        # Absent from S4 on day 15, after it was carried to S5 but before S5 recorded it.
        events = [empty(5, site="S4"), seen(10, site="S4"), seen(20, site="S5", placement="moved_by_people"),
                  empty(15, site="S4")]
        result = window(events)
        self.assertEqual((result.site, result.after_day), ("S4", 5))
        self.assertEqual(result.notes[0], "moved after arrival: records by earliest possible day "
                                          "S4 (day 10) → S5 (day 20)")
        back = window([*events, seen(30, site="S4", kind=RECOVER)])
        self.assertIsNone(back.after_day)
        self.assertIn("S4 (day 10) → S5 (day 20) → S4 (day 30)", back.notes[0])

    def test_restranding_counterexample(self) -> None:
        # Truth: first ashore on day 5, washed off on day 8, ashore again on day 12.
        result = window([empty(10), seen(15)])
        self.assertEqual((result.after_day, result.by_day), (10, 15))
        self.assertLess(5, result.after_day)  # the first arrival lies outside the window
        self.assertIn("earlier stranding there or elsewhere", result.notes[-1])


class Contradictions(unittest.TestCase):
    def test_report_before_any_documented_find_is_not_refused(self) -> None:
        # Silence about the first find is not evidence that nobody found the item earlier.
        result = window(windows.ITEMS["unrecorded find"])
        self.assertEqual((result.site, result.after_day, result.by_day), ("S7", None, 30))
        self.assertIn("the first find is unrecorded", result.notes[0])
        # A report that may share the find day concerns the documented find.
        shared = window([Event(REPORT, 30, 46), seen(45, kind=RECOVER), empty(10)])
        self.assertEqual((shared.by_day, shared.after_day), (45, 10))
        same_day = window([Event(REPORT, 45, 45), seen(45, kind=RECOVER), empty(10)])
        self.assertEqual((same_day.by_day, same_day.after_day, same_day.report_delay), (45, 10, (0, 0)))
        earliest = window([seen(30), Event(REPORT, 5, 50), Event(REPORT, 20, 20)])
        self.assertEqual((earliest.by_day, earliest.after_day), (20, None))
        sites = window([Event(REPORT, 10, 10, "S1"), Event(REPORT, 5, 20, "S2")])
        self.assertEqual((sites.site, sites.by_day), (None, 10))

    def test_lying_in_place_after_recovery(self) -> None:
        for kind in (SEEN, RECOVER):
            with self.subTest(kind=kind), self.assertRaisesRegex(TimelineError, "after its recovery"):
                window([seen(20, kind=RECOVER), seen(25, kind=kind)])
        self.assertEqual(window([seen(20, kind=RECOVER), seen(25, placement="moved_by_people")]).by_day, 20)

    def test_invalid_events(self) -> None:
        bad = [
            Event("sighting", 1, 1, "S1"),
            Event(SEEN, 5, 4, "S1", placement="in_situ"),
            Event(SEEN, 1.0, 1, "S1", placement="in_situ"),
            Event(SEEN, True, 1, "S1", placement="in_situ"),
            Event(SEEN, 1, 1, None, placement="in_situ"),
            Event(SEEN, 1, 1, " ", placement="in_situ"),
            Event(SEEN, 1, 1, "S1"),
            Event(SEEN, 1, 1, "S1", result="absent", placement="in_situ"),
            Event(INSPECT, 1, 1, "S1", "absent"),
            Event(INSPECT, 1, 1, "S1", "missing", "full"),
            Event(INSPECT, 1, 1, None, "absent", "full"),
            Event(REPORT, 1, 1, "S1", coverage="full"),
        ]
        for event in bad:
            with self.subTest(event=event), self.assertRaises(ValueError):
                window([event, seen(10)])
        for events in ([], [empty(1)]):
            with self.assertRaisesRegex(TimelineError, "nothing bounds"):
                window(events)


def fuzz(rng: random.Random, event: Event) -> Event:
    """Widen a known day into a range that still contains it."""
    if rng.random() < 0.5:
        return event
    return event._replace(first_day=event.first_day - rng.randint(0, 10), last_day=event.last_day + rng.randint(0, 10))


class Truth(NamedTuple):
    first: int  # first arrival at S1
    latest: int  # latest arrival at S1 before the first documented presence
    delay: int | None  # report day minus first documented presence, when the find is documented
    events: list


def timeline(rng: random.Random, restrand: bool) -> Truth:
    """One invented item with a known history, recorded incompletely and imprecisely."""
    first = rng.randint(0, 200)
    stays = [(first, first + rng.randint(0, 40))]
    if restrand:
        gone = stays[0][1] + rng.randint(1, 20)
        stays = [(stays[0][0], gone - 1), (gone + rng.randint(1, 20), 0)]
    sighting = stays[-1][0] + rng.randint(0, 60)
    recovered = sighting + rng.randint(0, 30)
    stays[-1] = (stays[-1][0], recovered)
    reported = sighting + rng.choice([rng.randint(0, 3), rng.randint(0, 200)])
    finder_recorded = rng.random() < 0.75  # otherwise the first find is never written down
    events = [seen(recovered, kind=RECOVER), Event(REPORT, reported, reported)]
    if finder_recorded:
        events.append(seen(sighting, placement=rng.choice(["in_situ"] * 6 + ["unknown"])))
    if rng.random() < 0.3:  # later carried to another site
        events.append(seen(recovered + rng.randint(1, 30), site="S2", placement="moved_by_people"))
    for _ in range(rng.randint(0, 6)):
        day = rng.randint(first - 100, recovered + 20)
        present = any(a <= day <= b for a, b in stays)
        if any(day == a for a, _ in stays):
            present = rng.random() < 0.5  # arrival and inspection on the same day, order random
        events.append(seen(day) if present else empty(day))
    for _ in range(rng.randint(0, 4)):  # records that must never bound arrival
        day = rng.randint(first - 100, recovered + 20)
        events.append(rng.choice([empty(day, coverage="partial"), empty(day, result="not_recorded"),
                                  empty(day, site="S2")]))
    documented = min(e.first_day for e in events if e.kind in (SEEN, RECOVER) and e.site == "S1")
    latest = max(a for a, _ in stays if a <= documented)
    delay = reported - documented if finder_recorded else None
    return Truth(first, latest, delay, [fuzz(rng, e) for e in events])


class Simulation(unittest.TestCase):
    """Independent check against invented truths, including inspections that can miss the item."""

    def test_window_contains_true_arrival(self) -> None:
        rng = random.Random(75)
        counts = {"bounded": 0, "report only": 0, "delay": 0}
        for _ in range(4000):
            truth = timeline(rng, restrand=False)
            self.assertEqual(truth.first, truth.latest)
            result = window(truth.events)
            self.assertIn(result.site, {"S1", None})
            self.assertLessEqual(truth.first, result.by_day)
            if result.after_day is not None:
                counts["bounded"] += 1
                self.assertLessEqual(result.after_day, truth.first)
            if result.basis.startswith("report"):
                counts["report only"] += 1
            if result.report_delay is not None and truth.delay is not None:
                counts["delay"] += 1
                low, high = result.report_delay
                self.assertTrue(low <= truth.delay <= high)
        self.assertTrue(all(n > 100 for n in counts.values()), counts)

    def test_restranding_bounds_only_the_latest_arrival(self) -> None:
        rng = random.Random(370)
        excluded_first = 0
        for _ in range(4000):
            truth = timeline(rng, restrand=True)
            result = window(truth.events)
            self.assertLessEqual(truth.latest, result.by_day)
            if result.after_day is not None:
                self.assertLessEqual(result.after_day, truth.latest)
                excluded_first += result.after_day > truth.first
        self.assertGreater(excluded_first, 0)

if __name__ == "__main__":
    unittest.main()
