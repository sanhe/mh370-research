# Can a fuel range comparison be reproduced from its stated inputs?

A comparison of two cruise scenarios, for example a faster and a slower
speed schedule, can only be rerun if each scenario states every input it
used, in units that can be compared, and says which values came from a
source and which were assumed. This tool audits two invented scenarios
for that. It reports missing and inconsistent inputs. It never fills a
gap, never estimates fuel burn, endurance or range, and contains no
aircraft performance data. Every value here is invented.

## Inputs

Each scenario must give seven inputs. Two more are needed when a unit
depends on them.

| Input | Units | Notes |
| --- | --- | --- |
| `initial_mass` | kg, lb, t | positive |
| `usable_fuel` | kg, lb, t, L, USgal | a volume needs `fuel_density` |
| `altitude` | ft, m, ft PA, FL | ft and m are geometric heights; ft PA and FL (100 ft per level) are pressure altitudes |
| `speed_schedule` | kt TAS, km/h TAS, m/s TAS, Mach, kt CAS | Mach or calibrated airspeed needs `temperature`; calibrated airspeed also needs a pressure altitude |
| `winds` | kt, km/h, m/s | along-track component, positive for a tailwind; still air must be stated |
| `burn_model` | kg/h, lb/h, model | a constant fuel flow, or the name of a model cited in `basis` |
| `duration` | s, min, h | positive |
| `fuel_density` | kg/L, lb/USgal | only when fuel is a volume |
| `temperature` | K, degC, ISA+K | only for Mach or calibrated airspeed; an ISA deviation needs a pressure altitude |

Every input is `Input(value, unit, status, basis)`. `status` is
`supplied`, with `basis` citing the source, or `assumed`, with `basis`
giving the reason. Values are integers, `Decimal`, `Fraction` or plain
ASCII decimal strings with at most four exponent digits, so all
conversions are exact and fast. The report lists supplied and assumed
values separately, leaving out unexpected input names.

## Checks

For each scenario:

1. Every required input is present. A missing one is reported as missing,
   including still air and the burn model. A misspelt name is reported
   both as unexpected and as missing.
2. Each unit belongs to the input's dimension. Altitude in kg is refused.
3. Each value is an exact number, or a model name for `model`, and is
   positive where a negative or zero value has no meaning. A temperature
   must be above absolute zero.
4. Each input states its status and basis.
5. A volume of fuel needs a density, and Mach or calibrated airspeed needs
   a temperature. Converting calibrated to true airspeed needs static
   pressure, and turning an ISA deviation into a temperature needs the
   standard atmosphere at a pressure altitude, so in both cases a
   geometric altitude in ft or m is refused.
6. After exact conversion, usable fuel must be less than initial mass.
   This catches some gross unit mix-ups, such as a fuel figure in pounds
   labelled as kilograms when it then exceeds the mass. Smaller mix-ups
   pass unnoticed.

For the pair, `varied` names the inputs the comparison is meant to change.
Every other input must be equal after exact conversion
(1 lb = 0.45359237 kg, 1 US gal = 3.785411784 L, 1 kt = 1852/3600 m/s,
1 ft = 0.3048 m). An undeclared difference confounds the comparison and is
a problem. Quantities of different kinds, such as flight level and
geometric height, Mach number and true airspeed, or a mass and a volume
of fuel, are not compared. The audit names the extra information a
conversion would need. Different units for equal quantities, declared
variations that turn out identical and an optional input given in only
one scenario are notes only.

The audit is `complete` only when there are no problems. That means the
inputs pass these checks. It does not mean they are right, or that they
are enough for every burn model; see the limits.

## Hand calculations

The bundled pair uses an invented aircraft. Scenario A: 50 000 kg,
10 000 kg of fuel, FL300, 400 kt TAS, assumed still air, an assumed
constant 2 000 kg/h and 4 h. Scenario B changes the speed to 360 kt TAS and
the flow to 1 800 kg/h, both declared varied, and gives the duration as
240 min.

| Case | Result |
| --- | --- |
| bundled pair | complete; note that duration uses h and min (14 400 s both) |
| B without `burn_model` | `B: burn_model missing; report it, do not estimate it` |
| B altitude in kg | unit refused |
| B fuel 30 000 kg with mass 20 000 kg | fuel not less than mass; 30 000 lb (13 607.7711 kg) would pass |
| B mass 110 231 lb | 49 999.94053747 kg, so an undeclared difference |
| B altitude 30 000 ft | not comparable with FL300 without a pressure setting and temperatures; 30 000 ft PA is equal |
| B speed 280 kt CAS at 30 000 ft, −40 °C | refused: calibrated airspeed needs a pressure altitude |
| B fuel 12 500 L | needs a density; with 0.8 kg/L it equals 10 000 kg |
| B speed Mach 0.62 | needs a temperature |
| B wind −20 kt, not declared | undeclared difference |

## Run

From the repository root with Python 3.11 or later:

```sh
python3 -I -S methods/fuel-range-inputs/audit.py
python3 -m unittest discover -s tests -p 'test_fuel_range_inputs.py' -v
```

The tests also check each conversion with pairs that are equal by
definition (1000 ft and 304.8 m, 36 kt and 18.52 m/s, 45 359.237 kg/h and
100 000 lb/h, 273.15 K and 0 °C, 1000 US gal at 6.7 lb/US gal and
6700 lb), and that a difference of 0.001 in the second value is caught.

## Limits

Each scenario has one value per input. A speed schedule with several
segments, a wind profile or a burn model that depends on mass, altitude or
temperature needs per-segment inputs and durations that this audit does
not model. A named burn model may need inputs, such as temperature or
mass, that the audit does not ask for. Named models are compared by name
only. Winds are one along-track component. A crosswind also changes
ground speed, which is √(TAS² − crosswind²) + along-track wind, and is not
recorded. The tailwind-positive convention is documented but cannot be
checked. A source's "30 000 ft" is often a pressure altitude; it must be
entered as ft PA, because ft means geometric height here. The audit does not
check whether a value is plausible for any aircraft, whether a source says
what is cited, or whether an assumption is reasonable. It never estimates
a missing value or a range.

Original code and tests are Apache-2.0. Original documentation is CC BY 4.0.
