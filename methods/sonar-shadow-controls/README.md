# Is a dark sidescan patch a nadir return, a shadow or a gap?

[Geoscience Australia’s FAQ](https://www.ga.gov.au/scientific-topics/marine-and-coastal/showcase/mh370-data-release/faqs)
(page last updated 28 June 2018, “What is sidescan sonar data and how was
it used in the search during Phase 2?”) notes that sidescan data are poor
directly beneath the sonar. A weak nadir return, a shadow behind relief and
a run of missing samples can all display as the same dark pixels. This
control uses invented arrays and labels a patch from its validity flags and
sensor geometry. The intensity values only select the patch.

## Geometry

Each ping is a row of samples. Sample s lies at slant range s × spacing
from the transducer. The seabed is flat, the sensor is at altitude h above
it, and all lengths are in metres. Angles are in degrees from vertical.

- **Nadir:** a valid sample whose slant range r satisfies r cos θ < h,
  where θ is the half-angle of weak response below the sensor. This band
  includes the water column before the first bottom return.
- **Shadow:** a valid sample on flat seabed hidden behind a vertical crest
  of height H < h at ground range g. By similar triangles the ray over the
  crest meets the seabed at ground range g h / (h − H). Ground range x
  converts to slant range √(x² + h²). The hidden interval is half-open.
- **Gap:** a sample whose validity flag is false. Only the flag establishes
  that the sample is missing.

A patch takes one of these labels only when every cell supports it and no
cell supports another. Otherwise it is `unknown`. This happens without
validity flags, without altitude or relief for a ping, when a valid dark
cell lies outside both bands, when the bands overlap, and when the cells
disagree. An empty relief list asserts a flat seabed. A missing one means
the relief is unknown.

## Hand calculations

Use four pings of 64 samples at 1 m spacing, h = 20 m and θ = 45°.
Nadir covers r < 20 / cos 45° = 28.28 m, so samples 0 to 28. On pings 1
and 2 a crest stands at g = 21 m with H = 11.25 m. It hides ground from
21 m to 21 × 20 / 8.75 = 48 m, which is slant range 29 m to 52 m, so
samples 29 to 51. Inverting the same triangles gives height from shadow
length L as L h / (L + g). The 27 m shadow returns 27 × 20 / 48 = 11.25 m.

| Patch | Validity flags | Label |
| --- | --- | --- |
| All pings, samples 22–27 | valid | nadir |
| Pings 1–2, samples 30–50 | valid | shadow |
| Ping 3, samples 40–49 | missing | gap |
| Pings 1–2, samples 30–50, same display | missing | gap |
| Pings 1–2, samples 30–50, same display | none | unknown |
| Ping 0, samples 30–50 (flat seabed) | valid | unknown |
| Ping 1, samples 26–32 (spans both bands) | valid | unknown |
| Pings 1–2, samples 30–50 at h = 30 m | valid | unknown |

The fourth and fifth rows use the display from the second. A missing
sample filled with zero cannot be told apart from a shadow by intensity.
At h = 30 m the same crest hides slant range 36.6 m to 45.0 m, which
overlaps the nadir band below 42.4 m. The original dark patch no longer
fits either label. A real shadow must move with the geometry.

## What would falsify each label

- **Nadir:** synchronised altitude and slant range put the patch beyond
  the weak-response angle, or the patch keeps the same range when the
  altitude changes.
- **Shadow:** valid returns above the background inside the predicted
  occluded range, or a patch that keeps its length when the predicted
  length changes with altitude or look direction, for instance on an
  opposite pass.
- **Gap:** the original ping counters, timestamps and validity flags show
  that the samples were recorded.

`FALSIFIERS` in `label.py` holds the same statements.

## Run

From the repository root with Python 3.11 or later:

```sh
python3 -I -S methods/sonar-shadow-controls/label.py
python3 -m unittest discover -s tests -p 'test_sonar_shadow_controls.py' -v
```

## Limits

The control assumes a flat seabed, vertical crests, a fixed altitude per
ping, straight-line rays and an invented beam angle. It ignores refraction,
pitch, roll, layover, multipath, gain and beam pattern. A nadir or shadow
label means that samples were recorded, not that the seabed there was
observed. No label implies coverage. No survey imagery, navigation or
product data is used, and nothing here describes a real survey.

Original code and tests are Apache-2.0. Original documentation is CC BY 4.0.
The FAQ is cited only.
