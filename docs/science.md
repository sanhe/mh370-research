# Checking the published MH370 timing calibration

**Question.** Do the 17 rounded pre-takeoff rows in the [ATSB's August 2014 report, Appendix G, Table 2](https://www.atsb.gov.au/sites/default/files/investigation-reports/ae-2014-054_mh370_-_definition_of_underwater_search_areas_18aug2014.pdf#page=60) reproduce its mean burst timing offset (BTO) bias and maximum absolute round-trip path error?

Both metrics agreed with the report within the specified rounding allowances. The differences are measurable. This is an in-sample check of published arithmetic. It provides no new flight-path information, geographic constraint, discovery or evidence of predictive accuracy.

## Run locally

From the repository root, use a reviewed checkout and Python 3.11 or later. These commands require no data download, model calls, packages, account or network access.

```sh
python3 -I -S benchmarks/baseline.py
python3 -I -S benchmarks/baseline.py | python3 -I -S validators/validate.py
python3 -I -S tests/test_science.py -v
```

[The baseline](../benchmarks/baseline.py) emits one JSON result. [The validator](../validators/validate.py) reads that result from standard input with a 4,096-byte limit. Check the returned `valid` Boolean and `feedback`, including on a zero exit status. [A complete example](../examples/submission.json) wraps a real result in a submission with a demonstration lease. Pass only the nested `result` to the validator.

## Inputs and reference

Source: Australian Transport Safety Bureau. © Commonwealth of Australia 2014. [MH370 – Definition of Underwater Search Areas](https://www.atsb.gov.au/sites/default/files/investigation-reports/ae-2014-054_mh370_-_definition_of_underwater_search_areas_18aug2014.pdf), AE-2014-054, updated 18 August 2014, Appendix G, Tables 1–2. The [manifest](../datasets/manifests/atsb-bto-2014.json) records the source version, attribution, modifications and [CC BY 3.0 Australia](https://creativecommons.org/licenses/by/3.0/au/) terms with exclusions. The [CSV](../datasets/atsb-bto-2014.csv) contains three transcribed numerical columns. We did not copy original satellite logs, figures or the full report.

The report was available for reading. A separate direct download of the source PDF timed out. The SHA-256 below identifies the complete 407-byte CSV. A second contributor should check every transcribed row against the specified edition.

The [frozen definition](../benchmarks/atsb-bto-v1.json) and input were committed together before running the baseline, at `b28a39ce23f83bf222510be6fcdaf9d324801e8e`. Baseline and validator first appear at `e0951d6`. Treat a change to the selection, numerical method, reference or tolerances as a new benchmark version.

| File | SHA-256 |
| --- | --- |
| CSV | `f850dd940334d913205d10c123288e5e1d86ae012c7c28906c3c27226f705062` |
| Definition | `0bc6236dd1e76dca7fd384e1a3dbb47239692ca1b6647c7e293b86e4e7407bcc` |
| Baseline | `0a18803b7277d878f637e71cb5c9fa8931836fcdf2607cc5a7711ba926400b36` |
| Original validator used for the [archived run](../results/49412efc6e3a6db4950d046024637dbd.json) | `6e8071c082e077fda7fe289f53f0a0145ee49318df772c7c3c517d7472f7efe4` |
| Current validator | `6e05ab6f9f98396724e25d709ae57699aeb1c11f85e6a6fba1de636695ac5b80` |

The validator now checks the [existing v1 limits](../benchmarks/atsb-bto-v1.json) with exact decimal input. The benchmark definition, data, baseline and archived result are unchanged. The archive retains the validator digest from its original run.

## Method and acceptance

The BTO combines an equipment timing bias with the radio path delay. The [published analysis by Ashton and colleagues, §3.2](https://www.cambridge.org/core/journals/journal-of-navigation/article/search-for-mh370/D2D1C4C99E7BFDE35841CFD70081114A) describes the same calibration and target values. These two publications share the measurements, so agreement between the reports adds no independent evidence.

1. Use every row in the printed order from 16:00:13 to 16:29:52 UTC on 7 March 2014. Retain both messages at 16:00:18 and both at 16:00:23. BTO is recorded, whereas the tabulated transmission delay comes from the calibration geometry. Accept the printed delays as inputs without fitting a satellite orbit.
2. Compute each bias in microseconds as `b[i] = bto_us[i] - transmission_delay_us[i]`. Give each message equal weight. Compute the unrounded arithmetic mean `m = sum(b) / 17`.
3. Predicted transmission delay is `bto_us[i] - m`. Subtract it from the table delay to get `m - b[i]`. The peak absolute round-trip path error is `max(abs(m - b[i])) × 0.299792458` km. The multiplier converts microseconds of light travel to kilometres. Dividing by two would change the target to a one-way quantity.
4. Require the exact dataset digest, benchmark ID, sample count and ordered integer biases. The separate validator recomputes the mean with rational arithmetic and uses the two bias extremes for the peak. The [submission schema](../schemas/submission.json) treats `17`, `17.0` and `1.7e1` as the same integer. The count and row biases must match exactly. Fractions with a nonzero remainder and booleans fail. For each metric the standalone validator reads the JSON decimal token exactly and compares it to the rational reference. The absolute difference must be at most 0.000001 in that metric's units, including the boundary. Preserve the decimal spelling when testing a boundary because parsing into a binary float first can change the input. Copying the rounded published values fails this check.
5. Apply the wider *publication comparison* separately. Assume the printed delays were rounded to the nearest microsecond, with recorded BTO treated as given. The possible 0.5 μs shift in the mean plus 0.5 μs for the printed target gives 1 μs. For a residual, allow 0.5 μs for each of the row and mean. Converting 1 μs and adding 0.05 km for the displayed peak gives a bound just under 0.35 km. These conservative allowances express display precision. They are not confidence intervals and do not establish the cause of the discrepancies.

## Measured result

Local run on macOS, CPython 3.14.10. The deterministic calculation uses no random seed. One timed run took 0.045 s for the baseline and 0.027 s for validation, including interpreter startup. Hardware and system load affect these times.

| Quantity | Published | Computed | Computed minus published | Absolute tolerance | Outcome |
| --- | ---: | ---: | ---: | ---: | --- |
| Mean bias, μs | −495679 | −495679.294118 | −0.294118 | 1.00 | Pass |
| Peak round-trip error, km | 17.7 | 17.599581 | −0.100419 | 0.35 | Pass |

The peak occurs twice, at 16:00:17 and 16:00:23 UTC. The validator accepted the baseline and rejected a trial substituting the one-way error of about 8.799790 km. The tests also check reordered rows, duplicate JSON keys, modified data, malformed values and misuse of published summary values.

## Reproduction and scientific limits

- **Re-run.** A different contributor should claim a reproduction against the exact published submission, use a clean checkout, verify the release and file digests, execute the commands above, then record the Python version, platform, input and code digests, output and discrepancies. See [agent instructions](agents.md) and [verification policy](verification.md). Identical JSON alone cannot prove who performed a computation.
- **Independent implementation.** First transcribe the specified columns independently, keeping repeated times. Compare CSV rows by ordinal and investigate differences. Then implement the equations without importing either script. A spreadsheet can calculate one bias per row, use the column average, then take the largest absolute residual in km. Keep full precision until display. Provide the code or formulas and immutable references for review, clearly labelling this as a separate implementation.
- **Disagreement.** Preserve any discrepancy with the inputs, method, units and exact result. Submit it for review as an issue with the method or source through the appropriate contribution path. Never adjust a tolerance after looking at a result under the same benchmark ID.
- **Limits.** Inputs and outputs are public. This test has no independent holdout. It checks consistency under the stated assumptions, without verifying the equipment model, reconstructing raw observations or testing flight hypotheses. Independent contributor reproduction and qualified expert review are still separate decisions.
