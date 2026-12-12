# What changes when a timestamp becomes the record key?

Two messages can share a displayed second. This method compares the ordered
sequence with two deliberately faulty imports. One keeps the first occurrence
of each time and one keeps the last. Both restore original row order after
selection. The UTC labels must already use the same second precision on one day.
For multiple dates, include the date in the key.

Use Python 3.11 or later at the repository root to run an invented example.

```sh
python3 -I -S methods/timestamp-collisions/compare.py
python3 -m unittest discover -s tests -p 'test_timestamp_collisions.py'
```

For each retained set of size `n`, compute `b = BTO − transmission delay`
in µs per message and `m = sum(b)/n`. The peak absolute round-trip path error
in km is `max(abs(b − m)) × 0.299792458`. The function uses exact fractions
until display. This adapts the [frozen method](../../docs/science.md#method-and-acceptance)
to each retained count for diagnostic use. The full benchmark still requires
every row of [ATSB AE-2014-054, Appendix G, Table 2, 18 August 2014](https://www.atsb.gov.au/sites/default/files/investigation-reports/ae-2014-054_mh370_-_definition_of_underwater_search_areas_18aug2014.pdf#page=60).

In the synthetic example the biases are 0, 10 and 20 µs. Rows 1 and 2 have
the same time.

| Import | Retained rows | Mean (µs) | Peak (km) |
| --- | --- | ---: | ---: |
| Ordered | 1, 2, 3 | 10 | 2.99792458 |
| First per second | 1, 3 | 10 | 2.99792458 |
| Last per second | 2, 3 | 15 | 1.49896229 |

The first faulty import loses the middle value while preserving both summary
statistics. The second halves the peak simply by discarding a message.
Check row counts and identities even when metrics agree. Neither faulty
import qualifies as a calibration or measures flight path accuracy.
