# What can debris discovery dates say about arrival time?

A washed-up item is usually dated by several records: someone sees it,
someone collects it, and someone reports it, sometimes much later. An
earlier search of the same place may or may not have looked for it. This
tool turns such records into an arrival window and states which bound,
if any, the records support. Every item, site and day here is fictional.
A window says when an invented item reached an invented place. It says
nothing about any real object, drift path or location.

## Records

Days count from an invented reference day. A record known only to a range
of days gives its first and last possible day; a record known to the day
gives the same day twice. All records describe one item.

| Kind | Meaning | Extra fields |
| --- | --- | --- |
| `inspection` | A visit to a site | `result`: `absent` only if the record says the item was looked for and not there, otherwise `not_recorded`; `coverage`: `full` only if the search covered the find spot, otherwise `partial` or `unknown` |
| `observation` | The item is seen at a site | `placement`: `in_situ` if lying where it came ashore, `moved_by_people` or `unknown` |
| `recovery` | The item is collected at a site | `placement`, as above |
| `report` | A find is reported | `site` optional; the find date is not stated |

## Bounds

Let S be the site of the first documented presence (observation or
recovery) and T its unknown day. Let A be the day of the latest arrival
at S before T. Presence record k lies in [oₖ, pₖ] and report j in
[r₁ⱼ, r₂ⱼ].

**Upper bound.** A ≤ T ≤ minₖ pₖ. A recovery bounds arrival as an
observation does. The output says "found by day minₖ pₖ".

**Reports.** A report shows that some find happened by min r₂ⱼ, but not
which find. If the first report surely precedes every documented presence
(min r₂ⱼ < minₖ oₖ), the first find was never recorded. Silence about it
is not evidence that it did not happen, so this is not a contradiction.
The window then only says the item was found by min r₂ⱼ, labelled
`report; find date unstated`, and the lower bound is unknown because no
inspection can be shown to precede an undated find. Otherwise the report
may concern the documented find and does not tighten the upper bound.
With reports only, the same report window is given.

**Lower bound.** An inspection lying in [i₁, i₂] supports A ≥ i₁ only if
all of the following hold:

1. it is at S,
2. its record states the item was absent (`absent`), because silence is
   not absence,
3. it covered the find spot (`full`),
4. it ended on a day before T could begin, i₂ < minₖ oₖ over records at S,
   so it surely preceded the first presence,
5. every record at S that could be the first one, oₖ ≤ minₖ pₖ, is
   documented `in_situ`, so the item was not brought there.

With several qualifying inspections the latest, max i₁, is used. Without
one the lower bound is **unknown**. An inspection on the same day as a
presence record, or with a range overlapping one, is not used because the
order within a day is unknown. Days are the unit, so the window
[i₁, minₖ pₖ] is inclusive; arrival may follow the inspection on day i₁.

**Reporting delay.** With the first presence T in [minₖ oₖ, minₖ pₖ] and
the first report R in [min r₁ⱼ, min r₂ⱼ], R − T lies in
[max(0, min r₁ⱼ − minₖ pₖ), min r₂ⱼ − minₖ oₖ], assuming the report
concerns this find so that R ≥ T. Dating the find by the report would be
that many days late.

## Movement and contradictions

- A bound concerns the latest arrival at S before T. An item can strand,
  wash off and strand again. A search between the two strandings then
  gives a correct bound for the second arrival but excludes the first.
  The test suite includes this counterexample.
- Presence at several sites is reported as movement, with the records
  ordered by earliest possible day. S is decided only if the earliest
  record at one site surely precedes every record at the others;
  otherwise the site is undecided and the lower bound unknown. An
  inspection elsewhere never bounds arrival at S.
- If a full inspection records the item absent surely between two
  documented presences at S, the item moved or the search missed it. The
  lower bound is then refused. Absence after every presence at S is later
  movement and does not affect the bound.
- A record of the item lying in place, whether an observation or a
  recovery, that surely follows a recovery makes the records
  contradictory. No window is given.

## Hand calculations

| Item | Records | Result |
| --- | --- | --- |
| delayed report | S1 absent (full) 100, seen 130, recovered 131, reported 300 | arrived on day 100 or later, found by 130; report 170 days later |
| no inspection | S2 seen 210, reported 215 | found by 210, lower bound unknown; report 5 days later |
| silence only | S3 visit 50 without a record of the item, partial search 60, seen 90 | found by 90, lower bound unknown |
| moved by people | S5 absent (full) 20, seen at S4 40, recovered at S5 70 after being carried | S4, found by 40, lower bound unknown; the S5 search is irrelevant |
| month only | S6 absent (full) days 10–40, seen days 60–89, recovered 75 | arrived on day 10 or later, found by 75 (recovery) |
| unrecorded find | S7 reported 30, absent (full) 35, recovered 45 | found by 30 (report), lower bound unknown |
| seen after recovery | S8 recovered 20, seen lying in place 25 | refused: contradictory records |

In the "unrecorded find" item the day-35 search does not give a bound:
the item was already found by day 30, so it was missed or had moved.

## Run

From the repository root with Python 3.11 or later:

```sh
python3 -I -S methods/debris-time-windows/windows.py
python3 -m unittest discover -s tests -p 'test_debris_time_windows.py' -v
```

Two seeded simulations generate 4000 invented timelines each with a known
history. They add widened date ranges, searches that can miss the item,
visits without a record, searches elsewhere, first finds that were never
written down, sightings of unknown placement and later moves to another
site. Without re-stranding, every window contains the true arrival and
every reported delay interval contains the true delay. With re-stranding,
every window contains the latest arrival before the first documented
presence, and some exclude the first arrival, as the movement caveat
warns. A mutation run on the method, kept out of the repository, checked
that the tests fail for each altered rule.

## Limits

The tool trusts each record's site, date range, coverage and placement. It
does not judge whether a search would have detected the item, estimate a
detection probability, or use drift, tides or biological growth. It does
not treat hours within a day, time zones or partially overlapping sites.
One item is assessed at a time and the tool cannot tell whether two
records describe the same object. Unknown placement is never upgraded to
in place, and a missing record is never read as absence.

Original code and tests are Apache-2.0. Original documentation is CC BY 4.0.
