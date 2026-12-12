# Check burst timing offsets against a grid

Does every message land on the specified microsecond grid? Use the recorded
burst timing offset (BTO) before any delay subtraction. The
[ATSB fact sheet of 23 December 2014, “The ‘jitter’”, item 4](https://www.atsb.gov.au/publications/educational-fact-sheet/2022/aviation/mh370-burst-timing-offset-bto-characteristics)
describes the ground station's 20 µs measurement resolution. Specify the
origin separately. A step size alone does not determine it.

From the repository root, try this invented example.

```sh
printf 'utc,bto_us\n12:00:00,23\n12:00:00,14\n' | python3 -I -S methods/bto-quantisation/grid.py --origin-us 3 --step-us 20
python3 -m unittest discover -s tests -p 'test_bto_quantisation.py'
```

The input needs a time label in `utc` and an integer `bto_us` in microseconds.
Other columns are ignored. Each data row gets a one-based ordinal. Keep
the output local when checking private inputs.

The remainder is `(bto_us - origin_us) % step_us`, from zero up to but
excluding the positive step. The example yields 0 and 11 µs. A value of
2 µs gives 19 µs on this grid, even though it lies just 1 µs below a grid
point. The remainder measures position in a grid interval. Distance
to the nearest grid point is the smaller gap to either edge. A zero remainder means alignment. It cannot
identify the distribution of noise before quantisation. Many different
continuous inputs can be recorded at the same grid point.
