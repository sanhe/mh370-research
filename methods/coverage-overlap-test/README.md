# How much ground do two passes cover?

[Geoscience Australia’s FAQ](https://www.ga.gov.au/scientific-topics/marine-and-coastal/showcase/mh370-data-release/faqs)
(28 June 2018, “How is bathymetry data collected?”) describes overlapping
survey lines. This test uses invented strips on a flat local grid. Each integer
cell represents one square metre. Top and right edges are excluded.

Remove each pass's mask before counting valid observations per cell.
The union counts cells with at least one observation. Repeated area counts
cells with at least two observations once each. Unknown area counts cells
inside the combined footprint with no valid observation.

## Hand calculations

Both passes span y from 0 to 4 m. The first spans x from 0 to 10 m.
The nominal sum is always 80 m². All area columns below are in m².

| Second x interval (m) | Mask on first pass | Valid sum | Union | Repeated | Unknown |
| --- | --- | ---: | ---: | ---: | ---: |
| [10, 20) | none | 80 | 80 | 0 | 0 |
| [6, 16) | none | 80 | 64 | 16 | 0 |
| [0, 10) | none | 80 | 40 | 40 | 0 |
| [6, 16) | x in [6, 8), full height | 72 | 64 | 8 | 0 |

In the last row, the first pass loses 2 × 4 m². The second covers that
whole patch. Their remaining intersection is 8 m², so the valid union is
32 + 40 − 8 = 64 m². Adding another identical pass can increase the sum
and repeated area while preserving the union and unknown area.

Run from the repository root with Python 3.11 or later.

```sh
python3 -I -S methods/coverage-overlap-test/overlap.py
python3 -m unittest discover -s tests -p 'test_coverage_overlap_test.py' -v
```

This small-grid control assumes exact alignment. Fractional cells, terrain,
position uncertainty and detection quality need separate treatment. It
provides no measurement of real survey coverage.
