# Check timing dispersion with pairwise differences

Can we recover the same sample variance without subtracting the mean?
The [timing protocol](../../docs/science.md#method-and-acceptance) defines a
bias as a burst timing offset minus a modelled transmission delay. The
[source manifest](../../datasets/manifests/atsb-bto-2014.json) identifies the
reference as ATSB AE-2014-054, Appendix G, Table 2. Here we use only invented
integer biases in microseconds (µs). Give each message equal weight. Two
messages can share a timestamp or a bias and still count separately.

## Why the denominators differ

For n ≥ 2 messages with mean m, the direct sample variance in µs² is

    s² = Σᵢ (xᵢ − m)² / (n − 1).

Expanding the squares for all unordered pairs gives

    Σᵢ<ⱼ (xᵢ − xⱼ)² = n Σᵢ xᵢ² − (Σᵢ xᵢ)² = n Σᵢ (xᵢ − m)².

Divide the pair sum by n(n − 1), twice the number of pairs. For example,
the three messages −1, −1, 1 give three squared differences of 0, 4 and 4.
Both calculations give 4/3 µs². Removing the duplicate would give 2 µs².

## Run the check

From the repository root with Python 3.11 or later, run

```sh
python3 -m unittest discover -s tests -p 'test_bias_dispersion_check.py' -v
```

The [implementation](dispersion.py) returns both exact fractions and the
number of pairs visited. Check for equality and n(n − 1)/2 visits, including
pairs with zero difference. A single message has undefined sample variance.
The explicit pair calculation takes quadratic time, so use small samples.

Both formulas share the same inputs. Agreement cannot detect an omitted
message in both inputs, establish independent observations, or quantify
uncertainty in the underlying delay model. This check leaves the published
calibration and its acceptance criteria unchanged.
