# Is this seabed product depth, backscatter or sidescan imagery?

Seabed raster products can share a pixel size, a file format and even a
filename pattern while measuring different things.
[Geoscience Australia’s FAQ](https://www.ga.gov.au/scientific-topics/marine-and-coastal/showcase/mh370-data-release/faqs)
(page last updated 28 June 2018) gives public definitions:

- “How is bathymetry data collected?” Depth comes from the travel time of
  multibeam echosounder pings, processed into a depth and terrain map.
- “What is backscatter data and how was it used in the search during
  Phase 1?” Backscatter is the strength of the returned echo, recorded by
  the same multibeam sonar and used to infer seabed hardness.
- “What is sidescan sonar data and how was it used in the search during
  Phase 2?” Sidescan is a detailed seabed image from a towed body with
  transducers on each side, not a depth measurement.

This register classifies invented product metadata from four fields:
measured quantity, units, sensor and processing history. The filename and
pixel size never enter the rules. No imagery or survey file is used.

## Rules

Each recognised value allows a set of classes. The verdict is the
intersection over all fields and every processing step. These assignments
are proposed rules for this control. The FAQ does not specify units.

| Field | Value | Allows |
| --- | --- | --- |
| quantity | depth | depth |
| quantity | echo strength | backscatter, sidescan |
| units | m | depth |
| units | dB (calibrated level) | backscatter |
| units | counts (uncalibrated level) | sidescan |
| sensor | multibeam echosounder | depth, backscatter |
| sensor | sidescan sonar | backscatter, sidescan |
| sensor | interferometric sidescan sonar | depth, backscatter, sidescan |
| processing | vertical datum reduction | depth |
| processing | angular response correction | backscatter |
| processing | time varying gain, slant range correction, mosaicking | backscatter, sidescan |
| processing | gridding | depth, backscatter, sidescan |

The label is one class only when exactly one remains and every field is
present and recognised. Otherwise the result is `unknown`, with reasons:
a missing field, an unrecognised value, conflicting fields (nothing
remains) or an ambiguous set (more than one remains). Calibrated sidescan
data in dB with angular correction counts as backscatter. A sidescan
sensor can measure backscatter.

## Cases

The three products share the filename `survey_area_5m.tif` and a 5 m
pixel. They differ only in their metadata.

| Product | Quantity | Units | Sensor | Processing | Label |
| --- | --- | --- | --- | --- | --- |
| Depth | depth | m | multibeam echosounder | datum reduction, gridding | depth |
| Backscatter | echo strength | dB | multibeam echosounder | angular correction, gridding | backscatter |
| Sidescan | echo strength | counts | sidescan sonar | gain, slant range, mosaicking | sidescan |

The tests also check these points.

- Changing the pixel size to 0.05, 30 or 150 m changes no verdict.
- Renaming the depth product `sss_mosaic_backscatter_dB.tif`, or the
  sidescan product `bathymetry_depth_m.tif`, changes no verdict.
- Depth in dB, multibeam data in counts, echo strength reduced to a
  vertical datum, and raw counts with angular correction all conflict and
  return `unknown`.
- Sidescan metadata without units leaves backscatter or sidescan, so it
  returns `unknown`.

## Intensity alone

Each product has an invented five-sample transect in its own units:
depths from −4012 to −3996 m, levels from −38 to −26 dB and counts from
410 to 850. A viewer that stretches each linearly onto 0–255 grey levels
shows all three as 0, 64, 128, 191 and 255. The displayed values carry no
trace of the sensor, quantity or units. Only the metadata separates them.

## Run

From the repository root with Python 3.11 or later:

```sh
python3 -I -S methods/bathy-phase-register/register.py
python3 -m unittest discover -s tests -p 'test_bathy_phase_register.py' -v
```

## Limits

The vocabulary is small and exact. Real metadata uses many spellings,
standards and partial histories. These would need mapping to these terms
by hand before classification. Interferometric and synthetic aperture
systems can produce several product types from one survey. The register
assigns a product type only. It cannot check that a raster's values match
its metadata, and it says nothing about data quality or coverage.

Original code and tests are Apache-2.0. Original documentation is CC BY 4.0.
The FAQ is cited only and no text or imagery is copied.
