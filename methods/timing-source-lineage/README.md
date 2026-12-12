# Do two timing tables provide independent evidence?

Use this worksheet to trace each quantity to the observation or model
that produced it. Keep a separate copy of the worksheet for each source
and record an exact page, section or table for every entry.

## Source locators

- A. Australian Transport Safety Bureau, AE-2014-054, updated 18 August 2014,
  [Appendix G, “BTO Analysis” and “BTO Example”, printed pp. 54–55, Tables 1 and 2](https://www.atsb.gov.au/sites/default/files/investigation-reports/ae-2014-054_mh370_-_definition_of_underwater_search_areas_18aug2014.pdf#page=59).
- B. Ashton et al., *The Search for MH370*, Journal of Navigation 68 (2015),
  [§3.2, equation (1), Tables 2 and 3, pp. 5–6](https://doi.org/10.1017/S037346331400068X).
- C. The [repository manifest](../../datasets/manifests/atsb-bto-2014.json)
  documents a three-column adaptation of A. A checksum of that CSV
  identifies the adaptation only.

## Worksheet

| Field | What to record for A and B |
| --- | --- |
| Identity | Author, edition, stable URL or DOI, page, table number, corrections and retrieval date |
| Event | Date, UTC window including endpoint convention, channel, ground station and aircraft terminal |
| Observations | Recorded BTO in µs, clock precision, selection rule and any message identifiers |
| Ordering | Original one-based row numbers, ties at a displayed second, repeated values and any omissions |
| Geometry | Satellite state, station and aircraft positions, reference frame, epochs and interpolation |
| Derived input | Round-trip transmission delay in µs, calculation method and displayed precision |
| Output | Mean bias in µs and peak absolute round-trip path error in km, sign, rounding and conversion constant |
| Evidence of reuse | Explicit attribution to a source record, stable observation keys, raw extract digest or missing evidence |
| Rights | Applicable terms for each source and permitted use of extracts |

Compare observed values and modelled inputs separately. Crosswalk A Table 1
with B Table 2 for geometry, and A Table 2 with B Table 3 for calibration.
Compare all 17 rows in printed order. Do not join on seconds alone. Document
any normalization, such as changing the decimal separator. Preserve the
original precision and log a discrepancy before applying any rounding rule.

For each field, state whether reuse is documented, the values match with
lineage unresolved, or the records disagree. Note any partial overlap.
A discrepancy can reflect editing or different processing of a shared record.
Require separate acquisition evidence before calling observations independent.
Recalculation by a different group can check arithmetic while retaining all
the same measurement errors.

## Synthetic controls

Suppose two fictional reports explicitly cite the same acquisition log
and the same four immutable message IDs in the same order. Their raw inputs
are shared even if one report recomputes delays. If one report only prints
the same average and peak, the overlap is unknown. For example, bias lists
`[-6, -1, 1, 6]` and `[-6, -3, 3, 6]` in µs have the same count, mean and
maximum absolute residual. The middle values differ.

Run the invented examples from the repository root.

```sh
python3 -m unittest discover -s tests -p 'test_timing_source_lineage.py'
```

These tests check the logic of the examples. They cannot authenticate a
source record. Keep completed worksheets and new transcriptions private.
