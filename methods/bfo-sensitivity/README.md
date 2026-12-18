# How strongly does a tabulated frequency respond to track and latitude?

A burst frequency offset (BFO) model maps several inputs to one frequency
in Hz. This tool does not contain such a model. It reads an invented
table of model outputs at perturbed inputs and estimates two separate
local slopes, in Hz per degree, by finite differences:

- ∂F/∂θ, with track θ changed and latitude and every other input fixed,
- ∂F/∂φ, with latitude φ changed and track and every other input fixed.

Every table here is invented. A slope says how an invented response
changes near one invented point. It says nothing about a trajectory,
a position or any real measurement.

## Inputs

A table is a list of rows. Each row gives the same named inputs, which
must include `track_deg` and `latitude_deg`, and one reported value
`bfo_hz`. Numbers are integers, `Decimal`, `Fraction` or plain ASCII
decimal strings such as `"143.4"` or `"-1.5e2"`, with at most four
exponent digits; binary floats, ratios, underscores, spaces and non-ASCII
digits are refused, so every step and slope is exact and fast. The table states `resolution_hz`, the grid its frequencies were
rounded to (to the nearest multiple), or zero for unrounded values. A value
off that grid is rejected.

Track is a direction, so it is read modulo 360°. The signed step from
θ₀ to θ is the representative of θ − θ₀ in (−180°, 180°). A step from
359° to 1° is +2°, not −358°. An exact half-turn has no defined sign and
is rejected. Latitude must lie in [−90°, 90°] and does not wrap. At ±90°
track itself is undefined, so tables there need care.

## Stencils

Let h₊ > 0 and h₋ > 0 be the distances to the nearest row on each side
that changes only the chosen input, and f₊, f₀, f₋ the reported values.

| Neighbours | Label | Estimate | Leading truncation error, estimate − true |
| --- | --- | --- | --- |
| both, h₊ = h₋ = h | `central` | (f₊ − f₋) / 2h | +h² f‴/6 |
| both, h₊ ≠ h₋ | `two-sided, unequal steps` | a f₊ + b f₋ + c f₀ | +h₊h₋ f‴/6 |
| forward only | `one-sided forward` | (f₊ − f₀)/h₊ | +h₊ f″/2 |
| backward only | `one-sided backward` | (f₀ − f₋)/h₋ | −h₋ f″/2 |
| none | `unavailable` | none | — |

For unequal steps, a = h₋ / (h₊(h₊ + h₋)), b = −h₊ / (h₋(h₊ + h₋)) and
c = (h₊ − h₋)/(h₊h₋). These coefficients cancel the constant and the
second-order Taylor term, and reduce to the central difference when the
steps are equal. A one-sided estimate is only first order. Its label is
part of the result and must travel with the number.

`slope()` uses the nearest qualifying row on each side. A distant row is
still accepted, so a 1° step on one side and 170° on the other gives a
large h₊h₋ f‴/6 term. Pass `max_step_deg` to reject rows farther than a
chosen step; they are listed under `rejected`. `secant()` takes two named
rows instead and returns (f₂ − f₁)/h with the label `secant`. It is a
first-order estimate at either end, or a second-order one at the midpoint.

## Rounding bound

Every stencil is a weighted sum Σ cᵢ rᵢ of reported values rᵢ = fᵢ + eᵢ.
Rounding to the nearest multiple of q gives |eᵢ| ≤ q/2, so the rounding
part of the error is at most

  (q/2) Σ |cᵢ|.

The bound is attained when every eᵢ equals sign(cᵢ)·q/2. It is q/(2h) for
a central difference, q/h for a one-sided difference or a secant, and
(q/2)(|a| + |b| + |c|) for unequal steps. Smaller steps reduce truncation
error but magnify rounding. The sign of a slope is reported as `positive`
or `negative` only when the whole interval slope ± bound excludes zero,
otherwise as `undetermined`.

The bound covers rounding only. It does not cover truncation, which
depends on derivatives the table cannot reveal, nor errors in the model
that produced the table.

## Holding other inputs fixed

A neighbour qualifies only if every other input is identical to the base
row. A row that also changes another input is a confounded pair. It is
never used, and the result lists it under `rejected` with the inputs that
changed. `secant()` raises an error for such a pair. Two rows with
identical inputs, after track wrapping, are one point. Repeats with the
same frequency merge. Repeats with different frequencies reject the whole
table, because an input missing from the table, a wrong row, or a model
that is not periodic in track must then be changing the frequency. A
repeated angle can never become a zero step.

## Hand calculations

The bundled example rounds 150 + 2.4 (θ − 40) − 6.6 (φ − 10) Hz to whole
Hz at θ₀ = 40°, φ₀ = 10° and an invented speed of 400 kn.

| Row (track, latitude, speed) | Exact | Reported | Use for track | Use for latitude |
| --- | ---: | ---: | --- | --- |
| 40, 10, 400 (base) | 150.0 | 150 | f₀ | f₀ |
| 41, 10, 400 | 152.4 | 152 | f₊ | different track |
| 39, 10, 400 | 147.6 | 148 | f₋ | different track |
| 40, 11, 400 | 143.4 | 143 | different latitude | f₊ |
| 41, 11, 400 | 145.8 | 146 | rejected: also latitude | rejected: also track |
| 42, 10, 410 | 154.8 | 155 | rejected: also speed | not used |
| 400, 10, 400 | 150.0 | 150 | same point as the base | same point |

- Track: central, (152 − 148)/2 = +2 Hz/deg, bound 0.5/1 = ±0.5. The true
  2.4 lies inside [1.5, 2.5]. The sign is positive.
- Latitude: no row at 9°, so one-sided forward, (143 − 150)/1 = −7 Hz/deg,
  bound 1/1 = ±1. The true −6.6 lies inside [−8, −6].
- Steps of +1° and −2° give a = 2/3, b = −1/6, c = −1/2 and a bound of
  (2/3)q.
- For unrounded f = θ²/20 (q = 0) at 40°, the true slope is 4. The
  central and unequal-step estimates give exactly 4. A one-sided forward
  step of 1° gives 4.05, although the rounding bound is zero.
- A secant over 4° has coefficients ±1/4, so its bound is q/4, or ±0.25
  for q = 1.
- A 0.3 Hz/deg slope rounded to 1 Hz with 1° steps has an undetermined
  sign. With 5° steps its bound shrinks to ±0.1 and the sign is positive.

## Run

From the repository root with Python 3.11 or later:

```sh
python3 -I -S methods/bfo-sensitivity/sensitivity.py
python3 -m unittest discover -s tests -p 'test_bfo_sensitivity.py' -v
```

The tests check a linear response exactly. For the central, unequal-step,
forward, backward and secant cases they rerun the method on unrounded
tables moved to every corner of the ±q/2 box and compare the worst error
with the reported bound. A sweep of invented slopes and offsets shows the
bound always holds; it comes within 10% of the bound for the central and
one-sided cases. Other tests cover missing neighbours, distant neighbours,
track wrapping, half-turns, repeated and contradictory rows, confounded
pairs and invalid tables.

## Limits

The tool trusts the table. It cannot detect an input left out of the
table, except when repeated rows disagree. It assumes rounding to the
nearest multiple of one resolution and exact inputs; truncation toward
zero, input rounding or noise need a different bound. It does not bound
truncation error, interpolate between rows, combine more than three
points, or estimate cross-derivatives. A local slope in an invented table
does not describe any real BFO model and cannot locate anything.

Original code and tests are Apache-2.0. Original documentation is CC BY 4.0.
