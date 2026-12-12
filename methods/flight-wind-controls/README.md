# Wind on a fixed-heading leg

How far does a constant wind move an aircraft during a short, level leg?
The [FAA Pilot’s Handbook of Aeronautical Knowledge, chapter 16](https://www.faa.gov/sites/faa.gov/files/18_phak_ch16.pdf#page=13)
describes the wind triangle on pages 16-13 to 16-14 and the distinction
between heading and track on pages 16-8 to 16-10.

In `wind.py`, `fly` takes true airspeed (kt), heading (°), wind speed (kt),
wind **from** direction (°) and duration (minutes). Bearings increase
clockwise from true north. Assume zero sideslip, so heading is the direction
of travel through the air. In local (east, north) axes the unit vector for
bearing b is u(b) = (sin b, cos b), with angles converted to radians.

- Ground velocity = airspeed × u(heading) − wind speed × u(wind from).
- Displacement (nautical miles) = ground velocity (kt) × minutes / 60.
- Ground speed is the length of the velocity vector. Ground track is its
  bearing, atan2(east, north) in degrees modulo 360, undefined at zero speed.

For an invented half hour at 80 kt heading north, a 20 kt wind from the
east gives 10 NM west and 40 NM north. A calculation that simply adds
speeds misses the entire sideways displacement. Equally strong winds
from north and south instead give 30 and 50 NM north respectively.

Run the synthetic checks from the repository root with Python 3.11 or later.

```sh
python3 -m unittest discover -s tests -p 'test_flight_wind_controls.py'
```

These checks allow floating-point roundoff. Both velocities and the local
axes stay fixed. The model omits steering corrections, turns, changing winds
and Earth curvature. It cannot reconstruct an actual flight.

Original code and tests are Apache-2.0. Original documentation is CC BY 4.0.
The handbook is cited only.
