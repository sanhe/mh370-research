# Timing and distance units

Task `timing-distance-units`. This page explains how a light-travel time in microseconds becomes a total path length and a one-way range. It also explains why neither one is a horizontal distance. [`units.py`](units.py) implements the conversions with exact rational arithmetic and the Python standard library.

## Units

| Symbol | Meaning | Unit |
| --- | --- | --- |
| c | Speed of light in vacuum, exactly 299 792 458 m/s | m/s |
| Δt | Light-travel time, signed | μs |
| L | Total path length travelled in Δt | km |
| R | One-way range | km |

One microsecond of light travel is 299 792 458 m/s × 10⁻⁶ s = 299.792458 m. That is **0.299792458 km per μs**, exactly. This is the factor in the [`atsb-bto-v1` definition](../../benchmarks/atsb-bto-v1.json) of `peak_error_km`. The SI defines c exactly, so the factor carries no uncertainty.

## Derivation

1. **Total path.** L = c·Δt. For Δt in microseconds, L = 0.299792458 × Δt km.
2. **Round trip.** If a signal crosses the same leg out and back, and both crossings have length R, then Δt = 2R/c. Hence R = c·Δt/2.
3. **One-way equivalent.** The one-way equivalent of a round-trip time is half its total path: 0.149896229 km per μs of round trip.
4. **Inverses.** Δt = L/c is 3.335640952 μs per km of path. A one-way range needs 2R/c, which is 6.671281904 μs of round trip per km.

Signs are preserved, so a negative residual yields a negative length. Take the absolute value afterwards if you need a magnitude.

| Round-trip time | Total path | One-way equivalent |
| ---: | ---: | ---: |
| 1 μs | 0.299792458 km | 0.149896229 km |
| 100 μs | 29.9792458 km | 14.9896229 km |

## Where the factor of two applies to the timing calibration

Ashton and colleagues (2015), §2, describe the burst timing offset (BTO) as measuring twice the aircraft–satellite distance. Their §3.2, Eq. (1), gives the satellite-to-aircraft range as c·(BTO − bias)/2 minus the satellite-to-ground-station range. The round trip runs from the ground station to the aircraft and back through the satellite. The ground-station leg must be subtracted before the result is a satellite-to-aircraft range.

The [dataset manifest](../../datasets/manifests/atsb-bto-2014.json) describes the Table 2 transmission delay as a modelled round-trip delay. The benchmark's `peak_error_km` is therefore a round-trip path quantity: the largest absolute bias residual × 0.299792458 km/μs. [The method](../../docs/science.md) reports 17.599581 km. Its one-way equivalent is 8.7997905 km. Ashton and colleagues, §3.2, likewise give the peak as a ground-station-to-aircraft-and-back distance (17.7 km), equivalent to less than 9 km between satellite and aircraft. **Do not divide by two when reporting `peak_error_km`.** The validator rejects the one-way value under `atsb-bto-v1`.

## Why horizontal distance needs further geometry

A range is measured along the line of sight to the satellite. A ground distance is measured along the Earth's surface. Relating them needs at least the following.

1. **Where on the ring.** A one-way range places the aircraft on a sphere centred on the satellite. At an assumed altitude, that sphere meets the Earth in a ring of possible positions. Range alone says nothing about position along the ring.
2. **Elevation and direction.** For a small horizontal move δs at fixed altitude, the range changes by δR ≈ δs·cos ε·cos α. Here ε is the satellite's elevation above the aircraft's horizon. α is the angle between the move and the direction pointing straight away from the sub-satellite point. So δs ≈ δR / (cos ε·cos α). The same δR implies different ground distances in different geometries. Motion along the ring (α = 90°) does not change the range. Near the sub-satellite point (ε near 90°), range barely changes with horizontal motion. `horizontal_offset_km` implements this linear relation and rejects both insensitive cases.
3. **Altitude.** A vertical move δh changes the range by about −δh·sin ε. An altitude assumption is therefore part of any range-to-ground conversion.
4. **Positions and Earth model.** The satellite position at each transmission, the ground-station leg, the calibrated bias and an Earth model such as the WGS 84 ellipsoid are needed. Curvature matters once offsets are not small. The factor of two assumes both crossings of the aircraft–satellite leg have equal length. Satellite and aircraft motion during the round trip make them differ slightly.

Synthetic illustration for a 1 km one-way range change, with α = 0:

| Elevation ε | Smallest horizontal move |
| ---: | ---: |
| 0° | 1.000 km |
| 30° | 1.155 km |
| 60° | 2.000 km |
| 80° | 5.759 km |

These rows use invented elevations. They describe no MH370 position.

## Use

```sh
python3 -I -S methods/timing-distance-units/units.py 100
python3 -I -S methods/timing-distance-units/units.py -- -58.705882
python3 -I -S methods/timing-distance-units/units.py --one-way-km 25000
```

The command prints JSON. Terminating decimals are exact. Other values are rounded to 12 decimal places. The folder name contains a hyphen, so load the module with `importlib` or copy it to reuse `path_km`, `one_way_km`, `path_us`, `round_trip_us` and `horizontal_offset_km`. Conversions accept integers, decimal strings, `Decimal` and `Fraction`. A float is read from its shortest decimal spelling. Booleans, NaN and infinities are rejected.

## Assumptions and limitations

- Vacuum light speed throughout. Atmospheric and ionospheric delays and equipment latency are outside this conversion. In the calibration they are absorbed into the bias or the modelled delay.
- The one-way equivalent assumes equal out and back crossings of the same leg.
- `horizontal_offset_km` is a first-order local approximation with a flat horizon, a fixed satellite and a change much smaller than the range. It illustrates sensitivity and is not a positioning method. Its tests compare it with exact distances in an invented flat frame, not with Earth geometry.
- The ATSB report could not be retrieved while this note was written (HTTP 403). The round-trip label for Table 2 comes from the dataset manifest and from Ashton and colleagues, §3.2. Check the report wording against Appendix G.
- Converting a calibration residual to km describes a timing error's size. It adds no flight-path information and cannot locate the aircraft.

## Sources

- Bureau International des Poids et Mesures, [The International System of Units (SI Brochure)](https://www.bipm.org/en/publications/si-brochure), 9th edition, §2.2 and Table 1. The speed of light is one of the seven defining constants, with no uncertainty.
- C. Ashton, A. Shuster Bruce, G. Colledge and M. Dickinson, [The Search for MH370](https://www.cambridge.org/core/journals/journal-of-navigation/article/search-for-mh370/D2D1C4C99E7BFDE35841CFD70081114A), Journal of Navigation 68(1), 1–22, 2015, doi:10.1017/S037346331400068X, §2 and §3.2, Eq. (1). Open access under CC BY.
- Australian Transport Safety Bureau, [MH370 – Definition of Underwater Search Areas](https://www.atsb.gov.au/sites/default/files/investigation-reports/ae-2014-054_mh370_-_definition_of_underwater_search_areas_18aug2014.pdf), AE-2014-054, updated 18 August 2014, Appendix G. This is the benchmark reference.
- [`benchmarks/atsb-bto-v1.json`](../../benchmarks/atsb-bto-v1.json) and [`docs/science.md`](../../docs/science.md) define and report the calibration quantities.

## Tests

```sh
python3 -m unittest discover -s tests -p 'test_timing_distance_units.py'
```

The tests check the constant against the benchmark text and an exact synthetic round trip of 25 000 km with its one-way equivalent. They cover signed residuals, inverse conversions, input validation, the linear horizontal relation against exact synthetic geometry, the altitude effect, insensitive geometries and the command line.

## License

Code: Apache License 2.0. Documentation: CC BY 4.0.
