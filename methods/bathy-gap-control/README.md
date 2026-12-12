# Can a gap in a smooth plane create a steep slope?

[Geoscience Australia’s FAQ](https://www.ga.gov.au/scientific-topics/marine-and-coastal/showcase/mh370-data-release/faqs)
(28 June 2018, “How is bathymetry data collected?”) describes depth
measurements on overlapping survey lines. This experiment uses an invented
9 × 9 depth grid to isolate the effect of replacing missing values with zero.

## Geometry and calculation

Use zero-based indices. Columns increase along x in steps of 10 m, rows
along y in steps of 20 m. Depth in metres is
`z = 2500 + 0.12 x + 0.16 y`. The plane has a constant slope angle of
`atan(sqrt(0.12² + 0.16²)) = atan(0.20)`, or 11.309932474°.

Skip the outside row and column on each side. At each remaining cell,
divide the right minus left depth by 20 m and the lower minus upper depth
by 40 m. Take the arctangent of the length of this gradient and convert
to degrees. Check absolute angular error against the unrounded analytic
angle with a tolerance of 10⁻¹⁰ degrees for the intact and masked cases.

Remove columns 3, 4 and 5 across all nine rows. The mask requires a valid
centre and all four axial neighbours. The comparison fills every missing
depth with 0 m before applying the same calculation.

| Treatment | Estimated cells | Maximum absolute error (degrees) |
| --- | ---: | ---: |
| Intact | 49 | < 10⁻¹⁰ |
| Masked | 14 | < 10⁻¹⁰ |
| Zero-filled | 49 | 78.2372894 |

The mask retains columns 1 and 7 across seven rows. Filling restores
35 estimates by introducing invented depths. It produces angles above
89° in columns 2, 3, 5 and 6 and a flat centre in column 4. The magnitude
depends on the depth offset and cell spacing. These numbers say nothing
about the quality of any actual survey.

Run from the repository root with Python 3.11 or later.

```sh
python3 -I -S methods/bathy-gap-control/slope.py
python3 -m unittest discover -s tests -p 'test_bathy_gap_control.py' -v
```
