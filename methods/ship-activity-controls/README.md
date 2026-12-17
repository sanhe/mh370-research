# What can slow ship motion tell us about survey activity?

A vessel that moves slowly may be waiting, drifting, towing or supporting
underwater work. This control uses invented six-hour tracks to show what a
speed threshold can and cannot establish. It uses no vessel identifiers, AIS
messages or real tracks.

## Units and rules

- Time is in whole minutes from an arbitrary minute 0. Positions are whole
  metres east and north in a flat local frame.
- One knot is one international nautical mile, 1852 m, per hour. At 1 kn
  a vessel covers 463 m in 15 minutes.
- Fixes are scheduled every Δ minutes from minute 0, with Δ = 15 or 60.
  Each interval [t, t + Δ) uses only the fixes at t and t + Δ. Its mean
  speed over ground is the straight-line distance between them over Δ.
- An interval is **above** the threshold only if its mean speed is strictly
  greater. A speed equal to the threshold counts as **at or below**. The
  comparison is exact on integers and fractions, with no rounding.
- If either fix is missing the interval is **unknown**. Fixes between
  scheduled times are ignored. Gaps are never bridged or interpolated.

The result is hours above, at or below and unknown, summing to the elapsed
time. These are motion classes only. None of them is an activity.

## Synthetic cases

Every track starts at the origin with a fix every 15 minutes.

| Case | Motion in each 15-minute step |
| --- | --- |
| Transit | 10 kn east |
| Slow travel | 2 kn east |
| Repeated turns | 4 kn east, north, west, south, repeating |
| Waiting | 1 kn north, north, south, south, repeating |
| Survey support | identical to waiting |
| Reporting gap | 10 kn east, fixes at minutes 105, 120 and 135 missing |

## Hand calculations

Hours above / at or below / unknown, for sampling Δ and threshold v:

| Case | Δ = 15, v = 3 | Δ = 15, v = 4 | Δ = 60, v = 3 | Δ = 60, v = 4 |
| --- | --- | --- | --- | --- |
| Transit | 6 / 0 / 0 | 6 / 0 / 0 | 6 / 0 / 0 | 6 / 0 / 0 |
| Slow travel | 0 / 6 / 0 | 0 / 6 / 0 | 0 / 6 / 0 | 0 / 6 / 0 |
| Repeated turns | 6 / 0 / 0 | 0 / 6 / 0 | 0 / 6 / 0 | 0 / 6 / 0 |
| Waiting | 0 / 6 / 0 | 0 / 6 / 0 | 0 / 6 / 0 | 0 / 6 / 0 |
| Survey support | 0 / 6 / 0 | 0 / 6 / 0 | 0 / 6 / 0 | 0 / 6 / 0 |
| Reporting gap | 5 / 0 / 1 | 5 / 0 / 1 | 4 / 0 / 2 | 4 / 0 / 2 |

- **Repeated turns** move at exactly 4 kn in each step. At Δ = 15 the
  result depends on the equality rule: above at 3 kn, at or below at 4 kn.
  Each hour closes a square, so at Δ = 60 the fixes coincide and the vessel
  looks stationary at either threshold.
- **Reporting gap** loses three fixes. At Δ = 15 the four intervals from
  minute 90 to 150 are unknown, which is 1 h. At Δ = 60 only the minute 120
  fix is scheduled and missing, so the intervals from 60 to 180 are unknown,
  which is 2 h. A straight bridge would report 10 kn, but the gap stays
  unknown.
- **Waiting** and **survey support** have identical fixes. Any rule that
  reads only these fixes gives both the same answer, whatever its
  thresholds or sampling. It can be right about at most one of them. Speed,
  heading or loitering patterns cannot establish survey activity without
  independent evidence, such as an operator's log of deployed equipment.

## Run

From the repository root with Python 3.11 or later:

```sh
python3 -I -S methods/ship-activity-controls/speed.py
python3 -m unittest discover -s tests -p 'test_ship_activity_controls.py' -v
```

## Limits

Straight-line speed between fixes understates the distance along a curved
path. The tracks are flat and noise-free, with no position error,
duplicate reports or clock drift. The thresholds and cases are invented.
Nothing here describes any vessel, operation or search area.

Original code and tests are Apache-2.0. Original documentation is CC BY 4.0.
