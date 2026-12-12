# Audit an ordered transcription of ATSB Table 2

Can a transcription lose one message while retaining every timestamp? A table
keyed by whole UTC seconds can hide that loss. This offline comparison keeps
each printed row, including messages that share a second.

## Prepare a private CSV

Use the [ATSB report AE-2014-054, updated 18 August 2014, Appendix G, Table 2](https://www.atsb.gov.au/sites/default/files/investigation-reports/ae-2014-054_mh370_-_definition_of_underwater_search_areas_18aug2014.pdf#page=60)
on printed page 55. Transcribe the 17 data rows in order, omitting the average.
Use columns 1, 2 and 4 for UTC on 7 March 2014, observed burst timing offset
and modelled round-trip transmission delay. Both timings are whole microseconds.
For a blind check, finish entering the rows before opening the repository CSV.

Save an ASCII CSV outside the checkout with this header. These two example
records are synthetic.

```csv
utc,bto_us,transmission_delay_us
12:01:00,220,1000
12:01:00,221,1000
```

From the repository root with Python 3.11 or later, run the comparison and
the separate offline tests. Keep the transcription and the output private.

```sh
python3 -I -S methods/transcription-audit/audit.py ../private/table2.csv
python3 -m unittest discover -s tests -p 'test_transcription_audit.py' -v
```

## Interpret the comparison

The tool checks the bundled CSV against the SHA-256 in the
[v1 source manifest](../../datasets/manifests/atsb-bto-2014.json). It expects
24-hour `HH:MM:SS` times and unsigned decimal integers. It compares field
values, so line endings and leading zeroes on integers do not affect a match.

| Exit | Meaning |
| --- | --- |
| 0 | All three fields match at every position. |
| 1 | Rows differ. Positions start at 1 after the header. |
| 2 | Check input format, file access or the reference digest. |

With equal counts, the tool identifies a pure permutation by counting complete
rows, then reports displaced positions or changed fields. With unequal counts
it aligns exact row sequences and lists unmatched records on each side.
Multiple edits can admit several alignments. Check the original table before
attributing a cause. Exchanging two identical records is undetectable.

Agreement cannot rule out a shared transcription error, establish unrounded
delays or validate the calibration geometry. See the [method](../../docs/science.md)
and [benchmark selection](../../benchmarks/atsb-bto-v1.json).
The reference is a selection of three relabelled columns from the Australian
Transport Safety Bureau, © Commonwealth of Australia 2014, under
[CC BY 3.0 Australia](https://creativecommons.org/licenses/by/3.0/au/).
The manifest records the exclusions.
