# When can survey area summaries be added?

Public summaries of a seabed search mix several quantities. An area can be
planned, mapped for depth or imaged for objects, and it is often reported
as “more than” some figure.
[Geoscience Australia’s FAQ](https://www.ga.gov.au/scientific-topics/marine-and-coastal/showcase/mh370-data-release/faqs)
(page last updated 28 June 2018, “What is the difference between the Phase
One and Phase Two data?”) separates ship-based bathymetric mapping from the
detailed underwater search. This checker refuses any total that the
summaries cannot support. Every figure here is invented, and nothing here
is a coverage claim.

## Fields

Each entry records:

- a name, used to cite overlap evidence,
- an activity: `planned`, `mapped` or `imaged`,
- a period as first and last month of an invented campaign, inclusive,
- an inequality sign `=`, `>`, `>=`, `<` or `<=`,
- an area in whole square kilometres.

Overlap evidence is a relation between two named entries with a cited
source. `disjoint` means their footprints share no area. `same` means
both describe one footprint. An entry pair with no relation has unknown
overlap.

## Rules

1. Only one activity is totalled at a time. A planned area is not evidence
   of a mapped area, and neither is evidence of an imaged one.
2. Each sign becomes an interval. `> 100` is (100, ∞), and `<= 300` is
   [0, 300]. Strictness is kept exactly, so `> 100` never becomes `= 100`.
   Areas are nonnegative. The checker rejects `< 0` before combining entries
   and treats `<= 0` as exactly zero.
3. Statements about the same footprint are intersected. `= 50` with `>= 40`
   gives `= 50`. Contradictory statements are rejected.
4. Separate footprints are added only when a cited `disjoint` relation
   links them. The sum of `> 100` and `= 50` is `> 150`. One strict bound
   keeps the sum strict.
5. If any pair has unknown overlap, the total is refused. The message names
   each unresolved pair and marks those whose periods overlap, which may
   restate the same work.

A cumulative progress figure and a later final figure for the same campaign
are neither disjoint nor the same. Without documented nesting, they stay
unresolved.

## Hand calculations

| Entry | Activity | Months | Reported |
| --- | --- | --- | --- |
| A | imaged | 1–6 | > 100 km² |
| B | imaged | 7–12 | = 50 km² |
| C | imaged | 7–12 | >= 40 km² |
| D | mapped | 1–12 | = 900 km² |
| E | planned | 1–12 | <= 300 km² |

| Evidence | Imaged result |
| --- | --- |
| A and B disjoint | A + B is > 150 km² |
| A and B disjoint, nothing on C | refused: A and C, B and C (overlapping periods) |
| also A and C disjoint, B and C the same | B and C give = 50 km², so A + B + C is > 150 km² |

Mapped and planned areas are reported separately as = 900 km² and
<= 300 km². Adding A and D is refused even with a `disjoint` relation,
because imaged and mapped areas are different quantities.

## Run

From the repository root with Python 3.11 or later:

```sh
python3 -I -S methods/coverage-scope-audit/scope.py
python3 -m unittest discover -s tests -p 'test_coverage_scope_audit.py' -v
```

## Limits

The checker trusts the cited relations and does not test footprints
geometrically. It does not handle partial overlap with a known shared area,
approximate figures, unit conversion or rounding in the source. Its output
is only as good as the summaries and evidence supplied. It makes no
statement about any real survey area.

Original code and tests are Apache-2.0. Original documentation is CC BY 4.0.
The FAQ is cited only.
