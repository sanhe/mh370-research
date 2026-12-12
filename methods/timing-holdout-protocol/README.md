# A held-out test of R1200 timing predictions

Can a frozen model predict burst timing offset (BTO) on flights from unseen
airborne terminal families? Use only ordinary 1,200 baud R-channel replies.
Exclude log-on sequences, other channels and static tests. This is a proposed
screen with synthetic tests. No flight observations or access rights accompany it.

## Before fitting

1. Obtain permission for the burst logs, independent ACARS position reports,
   clock records, terminal history, satellite ephemeris and ground station
   geometry. Record custodian, version, digest, time scale, units, retention
   rules and permitted linkage for each. Stop if authority, clock alignment or
   ancestry cannot be established. Keep operational data and the ID map private.
2. Inventory UTC burst epochs, measured BTO in µs, channel, message class,
   ground station, terminal and flight instance. Keep distinct messages even
   within one second. Record reference fix epochs, altitude datum, position
   uncertainty, clock offset bounds and trajectory interpolation error bounds.
3. Exclude every calibration record and its derivatives from both partitions,
   including the [public table](../../datasets/manifests/atsb-bto-2014.json).
   Resolve aliases before assigning IDs. Link flights that share a terminal,
   hardware lineage, timing correction ancestry or underlying observation.
   Take transitive connected components. Give each a stable family ID. Include
   all upstream observation IDs in each flight's input set, even after renaming.
   Fixed physical constants can be common.
4. Sort components by SHA-256 of their unique UTF-8 family ID. Reserve the
   first 20% (round up to a whole family) for testing. Keep flights intact. Record the
   split and eligible burst counts before inspecting residuals. Require both
   partitions and at least two test families. Otherwise report insufficient
   data. Fit offsets, select parameters and tune preprocessing only on the
   remaining flights. Freeze those choices. Never recenter on test data.

## Match each burst to a reference

Use the epoch of each position fix and track any delivery lag. Convert positions
and satellite states to the same Earth-centred, Earth-fixed frame in metres
and epochs to UTC. Use direct fixes or linear interpolation between bracketing
states no more than 60 s apart. Require coverage over the full clock uncertainty
interval. Do not extrapolate or infer missing positions from BTO.

Predict the round-trip propagation time plus the frozen equipment correction.
Form the signed residual in µs as predicted minus measured BTO. Bound possible
residuals by propagating the full allowed clock offsets, position and interpolation
errors through the geometry. A bound must cover interior extrema as well as
endpoints. Count a missing reference, excessive gap or unavailable bound as
uncertain. Preserve the burst in the denominator.

## Frozen decision

A definite miss has its entire residual interval outside [−50, +50] µs.
A definite hit lies entirely inside, including the endpoints. Every other
burst is uncertain. Per flight, bound the miss fraction between definite
misses divided by all eligible bursts and the same fraction with every
uncertain burst counted as a miss. Average each bound equally across flights.

Reject if the lower average exceeds 5%. If the upper average is at most 5%,
the sample is within budget. Otherwise the result is inconclusive. Report
family counts, missingness and both bounds. An incomplete burst inventory
invalidates the screen. These are engineering choices for this sample.
Correlated flights preclude treating all bursts as independent trials.

[ATSB, *MH370 BTO Characteristics*, 23 December 2014, “The ‘jitter’”](https://www.atsb.gov.au/publications/educational-fact-sheet/2022/aviation/mh370-burst-timing-offset-bto-characteristics)
motivates the time scale. It describes flight comparisons against ACARS and
a separate static experiment centred on its own mean. Neither supplies a
hidden evaluation set here. See [the in-sample calculation](../../docs/science.md)
and [verification requirements](../../docs/verification.md).

Run the offline examples from the repository root.

```sh
python3 -m unittest discover -s tests -p 'test_timing_holdout_protocol.py' -v
```

[holdout.py](holdout.py) checks declared splits and illustrates the rule on
per-flight counts. It does not assign groups, discover undeclared relationships,
enforce access rights or verify the source geometry.
