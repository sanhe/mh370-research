# Constant ground speed or constant airspeed?

Two simple models extend a flight beyond its last observation. One holds
ground speed constant. The other holds airspeed constant and adds a known
along-track wind. This test compares them on invented flights, with the
forecast horizon, error metric, selection rule and reserved flight fixed
before any model is fitted.

## Units and assumptions

Distances are km along a fixed track, times are hours and speeds are km/h.
Each flight is a list of one-hour legs with a true airspeed and an
along-track wind component, positive for a tailwind. Ground speed equals
airspeed plus that component. This holds only without crosswind. A
crosswind c would reduce the along-track speed to √(a² − c²) + w, as in the
wind triangle of the
[FAA Pilot’s Handbook of Aeronautical Knowledge, chapter 16](https://www.faa.gov/sites/faa.gov/files/18_phak_ch16.pdf#page=13),
pages 16-13 to 16-14. Altitude changes, turns, Mach effects and fuel are
ignored. Every flight, speed and wind is invented.

## Frozen plan

`PLAN` in `models.py` holds these choices and `PLAN_SHA256` records its
digest, `c4f6bc4b4b8f52ee89af330d7a001149521c97d4192c8c4e795d731bc86b129e`.
Changing any choice changes the digest and fails the tests.

- Fit window: the first 2 h. The models see the distance flown in that
  window and its winds. **Ground** speed is that distance over 2 h.
  **Air** speed is the same distance less the wind contribution, over 2 h.
- Horizon: 1 h after the window. The airspeed model also receives the
  horizon wind, as a forecast. Neither model sees later airspeeds.
- Metric: absolute along-track distance error in km at the end of the
  horizon.
- Rule: choose the model with the lower mean error over development
  flights. Equal means are a tie.
- Reserved flight: F4, scored once with the chosen model.

## Hand calculations

| Flight | Legs (airspeed, wind) in km/h | Truth at 3 h | Ground forecast | Air forecast | Ground error | Air error |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| F1 | (800, 0) × 3 | 2400 | 2400 | 2400 | 0 | 0 |
| F2 | (800, 50) × 2, (800, −30) | 2470 | 2550 | 2470 | 80 | 0 |
| F3 | (800, 0) × 2, (760, 40) | 2400 | 2400 | 2440 | 0 | 40 |
| F4, reserved | (820, 20) × 2, (810, 60) | 2550 | 2520 | 2560 | 30 | 10 |

In F2 the window covers 1700 km, so the ground model carries 850 km/h
forward. The air model recovers 800 km/h and adds the −30 km/h headwind.
In still air the two forecasts are identical, whatever the truth. A still
air flight that slows from 800 to 700 km/h gives both models a 100 km error.
F3 is contrary evidence. Its airspeed and wind change cancel, so ground
speed stays constant and only the airspeed model misses.

Development means are 80/3 ≈ 26.7 km for ground speed and 40/3 ≈ 13.3 km
for airspeed, so the rule chooses airspeed. On the reserved F4 it misses
by 10 km, against 30 km for ground speed. If the horizon wind in F2 were
forecast as −10 km/h instead of −30 km/h, the airspeed model would miss by
20 km. Its advantage depends on the wind forecast.

## Leakage checks

- Changing every value of F4 leaves the development scores and choice
  unchanged.
- A development flight cannot copy F4's fit and forecast hours under
  another name. Extra legs after the forecast do not affect this check.
  Duplicate names are also rejected.
- Changing the airspeed after the window changes the truth but not the
  model inputs.

## Run

From the repository root with Python 3.11 or later:

```sh
python3 -I -S methods/speed-model-test/models.py
python3 -m unittest discover -s tests -p 'test_speed_model_test.py' -v
```

## Limits

Three development flights and one reserved flight show how the comparison
works. They do not show which model is better in practice. A real test
needs many independent flights, observed rather than invented winds, and a
horizon chosen for the application. This makes no claim about any real
route or flight.

Original code and tests are Apache-2.0. Original documentation is CC BY 4.0.
The handbook is cited only.
