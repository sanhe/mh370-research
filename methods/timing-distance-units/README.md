# From timing residuals to path and range errors

How far does a 20 µs round-trip timing error move the inferred range? Run this
synthetic example from the repository root with Python 3.11 or later.

```sh
python3 -I -S methods/timing-distance-units/convert.py 20
python3 -m unittest discover -s tests -p 'test_timing_distance_units.py' -v
```

| Quantity | Synthetic result |
| --- | ---: |
| Total path error | 5.99584916 km |
| One-way equivalent under symmetry | 2.99792458 km |

## What the factor of two assumes

Use the signed round-trip residual `Δt` in µs. In the [benchmark method](../../docs/science.md#method-and-acceptance),
this is the tabulated delay minus the delay predicted from the bias-corrected
burst timing offset (BTO). A raw BTO still includes an equipment bias.

1. Convert light speed to km/µs by dividing 299,792,458 m/s by 1,000 m/km
   and 1,000,000 µs/s. The total path error is `ΔL = 0.299792458 × Δt` km.
   The [v1 benchmark](../../benchmarks/atsb-bto-v1.json) takes the largest
   absolute **total** path error. The converter keeps the sign of each input.
2. With equal outward and return paths, write `L = 2(G + R)`, where `G` is
   ground station to satellite range and `R` is satellite to aircraft range.
   Then `ΔR = ΔL/2 − ΔG`. If the ground link is known exactly and the residual
   comes entirely from the aircraft link, `ΔR = ΔL/2`. A 10 µs one-way timing
   error already represents that half and needs just one multiplication by light speed.

For a counterexample, 8 µs outbound and 12 µs inbound produce the same 20 µs
total. Neither leg contributes 10 µs. Equipment drift can also produce a timing
residual with no physical range change. Exact decimal arithmetic preserves the
input precision but cannot recover precision lost when delays were rounded.

## Why horizontal distance remains unknown

Slant range measures a straight line. With a spherical Earth and fixed aircraft
altitude, all points on a ring can share the same range. Motion along that ring
can change ground position without changing range. A ground-distance estimate
needs the satellite position at measurement time, Earth model, aircraft altitude,
reference geometry and a direction of displacement. The utility infers no position.

## Sources

- [ATSB AE-2014-054, updated 18 August 2014, Appendix G, equation (1) and Tables 1–2](https://www.atsb.gov.au/sites/default/files/investigation-reports/ae-2014-054_mh370_-_definition_of_underwater_search_areas_18aug2014.pdf#page=59).
  The [manifest](../../datasets/manifests/atsb-bto-2014.json) records the source version and rounding limits.
- [Ashton et al., *The Search for MH370*, §3.2, equation (1) and Table 3](https://www.cambridge.org/core/journals/journal-of-navigation/article/search-for-mh370/D2D1C4C99E7BFDE35841CFD70081114A).
  The two publications use the same calibration observations.
