# Can one Gaussian scale explain three rounded timing percentiles?

Use this offline check with synthetic absolute errors in microseconds.
The [ATSB fact sheet on burst timing offsets, “The ‘jitter’”, Figure 3 and the following table](https://www.atsb.gov.au/publications/educational-fact-sheet/2022/aviation/mh370-burst-timing-offset-bto-characteristics)
motivates the question. A percentile label alone does not specify whether a
summary describes signed errors or their magnitudes. Require that definition
before applying the check. The [17-row timing calibration](../../docs/science.md)
is a separate calculation.

## Model and test

For signed error E with a zero-mean normal distribution and standard deviation
σ, the median is zero for every σ. For magnitudes and x ≥ 0,

    P(|E| ≤ x) = 2 Φ(x / σ) − 1
    z(p) = Φ⁻¹((1 + p) / 2)
    predicted magnitude percentile = σ z(p)

Here Φ is the standard normal CDF. Estimate σ from the magnitude median
alone by dividing it by z(0.50). Freeze the predictions for p95 and p99.
A signed or unspecified summary cannot supply this estimate.

Specify a common absolute rounding tolerance t in microseconds before
testing. For nearest-unit display use t = 0.5 µs. A displayed value q at
fraction p allows a scale from max(0, q − t) / z(p) to (q + t) / z(p).
Count contact at either endpoint and allow eight units in the last place
of the larger compared bound for floating-point arithmetic. Each tail
check compares its interval with the median interval. The joint check
requires a common intersection of all three. No tail changes the fitted
scale or either prediction.

## Synthetic example

From the repository root, run the following commands.

```sh
python3 - <<'PY'
from importlib import import_module

model = import_module("methods.timing-noise-hypothesis.percentiles")
print(model.check(7, 19, 27, definition="magnitude", tolerance_us=0.5))
PY
python3 -m unittest discover -s tests -p 'test_timing_noise_hypothesis.py' -v
```

In this invented example each tail is compatible separately. The p95
requires σ below 10 µs and the p99 requires σ above 10 µs. They cannot
both arise from the same population scale within the stated rounding.

Use ordered percentiles, a positive median and finite inputs between zero
and 10¹² µs. The upper limit is a numerical guard. This check treats
the three inputs as rounded population summaries. It does not account
for sampling variation, quantile estimators, serial dependence, transmitter
bias or measurement quantisation. Neither outcome supplies a significance
level, establishes the true error distribution or locates an aircraft.
