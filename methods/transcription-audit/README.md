# Transcription audit for the ATSB timing table

Task `transcription-audit`. This tool compares an operator-supplied transcription with the [17 bundled rows](../../datasets/atsb-bto-2014.csv). It runs offline with the Python standard library and writes only to standard output.

**Keep your transcription and the tool's output private.** Share only the tool, its tests and documentation.

## Source

Australian Transport Safety Bureau, [MH370 – Definition of Underwater Search Areas](https://www.atsb.gov.au/sites/default/files/investigation-reports/ae-2014-054_mh370_-_definition_of_underwater_search_areas_18aug2014.pdf), AE-2014-054, updated 18 August 2014, Appendix G, Table 2. Read every row in printed order. © Commonwealth of Australia 2014, [CC BY 3.0 Australia](https://creativecommons.org/licenses/by/3.0/au/). The [manifest](../../datasets/manifests/atsb-bto-2014.json) records the bundled subset and its SHA-256, `f850dd94…5062`.

## Use

Transcribe the three columns from the specified edition into a CSV with the header `utc,bto_us,transmission_delay_us`. Keep repeated times as separate rows. Do not open or copy the bundled CSV while transcribing, or the comparison loses its value.

```sh
python3 -I -S methods/transcription-audit/audit.py my-transcription.csv
python3 -I -S methods/transcription-audit/audit.py my-transcription.csv --json
```

Pass `-` to read the transcription from standard input. The exit status is 0 for identical rows in identical order, 1 when there are differences and 2 for unreadable input or a changed bundled reference. `--reference` compares with another file and labels it as not pinned. Use it for testing only. The report names files by SHA-256, not by path.

## What it checks

1. **Parsing.** Accepts UTF-8 with an optional byte order mark, CRLF or LF, spaces around fields and trailing blank lines. Rejects other headers, blank rows inside the table, rows without exactly three fields, times other than `HH:MM:SS`, and anything but whole microseconds in ASCII digits with an optional sign.
2. **Ordered alignment.** Rows are compared by printed position with a minimum-cost alignment. A changed field costs 1. A missing or extra row costs 2. One misread value therefore appears as a change, not as one missing row plus one extra row. Ties resolve deterministically.
3. **Classification.** Each difference is `changed` (with the fields, reference and transcription values), `missing`, `extra` or `moved`. A `moved` row is identical to a row missing elsewhere. A `changed` row whose values equal other reference rows also lists those rows. This usually indicates a swap within the same second.
4. **Order-free checks.** `same_rows_any_order` compares the row multisets. `rows_per_second_differ` compares the number of messages in each UTC second. `out_of_time_order` lists transcription rows earlier than the row before them.

## Counterexample this guards against

The table has two distinct messages at 16:00:18 and two at 16:00:23. A comparison keyed by UTC time keeps one row per second. It reports no difference when either message in such a pair is dropped. The tests demonstrate this with synthetic rows. This tool still reports the missing row and the changed message count for that second.

## Assumptions and units

- `utc` is the time on 7 March 2014 at one-second precision. Equal times represent separate messages.
- `bto_us` is the recorded burst timing offset, and `transmission_delay_us` is the modelled round-trip delay at printed precision. Both are integer microseconds. The tool compares integers and ignores spelling such as `+` or leading zeros.
- Printed order is chronological. Reordering within one second changes the position but not the time sequence.

## Limitations

- A difference shows disagreement, not which version is correct. Check the source at the specified page and edition.
- When identical rows share a second, the tool cannot tell which one was dropped. It reports the first one consistently.
- An alignment is a minimum-cost explanation. Several simultaneous errors near each other can have other explanations of equal cost.
- The tool does not read the PDF. It cannot detect an error repeated in both the transcription and the bundled CSV. Agreement is only as independent as the transcription process. A copy made from the bundled CSV proves nothing.
- It checks the three bundled columns only. It does not recompute the calibration, its targets or any geometry.

## Tests

```sh
python3 -m unittest discover -s tests -p 'test_transcription_audit.py'
```

Synthetic fixtures cover repeated timestamps, missing first and second messages in a repeated second, a missing identical duplicate, row order, swaps, moved rows, a changed delay, a changed time, extra rows and malformed input. One test removes a row from the pinned table in memory. No transcription is stored.

## License

Code: Apache License 2.0. Documentation: CC BY 4.0. ATSB data retains its original terms and attribution.
