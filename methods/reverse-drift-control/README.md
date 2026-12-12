# Reverse a synthetic drift with a missing wind term

If two objects start together and experience the same current, can reversing
that current alone recover both origins? Use a flat, arbitrary x–y frame
with positions in metres and velocities in metres per second. Vectors point
in the direction of motion. All values here are invented.

## Prediction

Let **c** be a constant current, **w** a constant wind and a the fraction
of wind velocity transferred to the object. For n steps of Δt seconds each,
advance with **c** + a **w**, then reverse with **c** alone.

    endpoint = start + n Δt (c + a w)
    recovered = endpoint − n Δt c
    error = recovered − start = n Δt a w

The program steps through both legs. The tests use the closed form to
check the endpoint, the direction of the error and its length. With zero
wind or zero response, reversing the current should recover the start.

## Paired control

Run the offline examples from the repository root.

```sh
python3 -m unittest discover -s tests -p 'test_reverse_drift_control.py' -v
```

Each pair starts at (80, −70) m in current (0.2, −0.1) m/s. Apply wind
in direction (−0.6, 0.8), with response zero for the control and 0.01 for
its partner. Use 12 steps of 900 seconds each way. The absolute numerical
tolerance is 10⁻⁸ m for these small synthetic examples.

| Wind speed (m/s) | Control error (m) | Partner error (m) |
| ---: | ---: | ---: |
| 1 | 0 | 108 |
| 3 | 0 | 324 |
| 7 | 0 | 756 |

Changing the step size at fixed duration should leave the error unchanged
in constant flow, up to rounding. Changing the sign of a wind component
should reverse that component of the error.

## Scope

[David Griffin and colleagues, CSIRO, Part II, discussion of leeway on PDF page 13](https://www.atsb.gov.au/sites/default/files/2024-02/mh370_ocean_driftii_final.pdf#page=13)
describe direct wind and wave effects on drifting objects. This example
isolates one imposed velocity term. It omits changing currents, waves,
diffusion, rotation and beaching. The response is arbitrary. No observed
trajectory or measured response is used. Recovering a synthetic origin
cannot validate a real drift reconstruction.
