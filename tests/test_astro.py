from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pytest
from sgp4.api import Satrec
from skyfield.api import EarthSatellite, load, wgs84

from conftest import USA354
from pipeline.astro import load_stations, plane_slot, reduce_pass, separation
from pipeline.config import UTC
from pipeline.model import ElementSet, Pass, Sighting
from pipeline.tleformat import checksum, shifted_satrec

FIX = Path(__file__).parent / "fixtures" / "classfd_sample.tle"
STATIONS = load_stations(Path(__file__).parent.parent / "state" / "stations.json")
ST = STATIONS["9926"]
TS = load.timescale(builtin=True)
POSTED = datetime(2026, 11, 15, tzinfo=UTC)


def fixture_sets():
    lines = FIX.read_text().splitlines()
    return {lines[i + 1][2:7].strip(): (lines[i + 1], lines[i + 2]) for i in range(0, len(lines), 3)}


def es_of(l1, l2):
    return ElementSet("59814", "X", l1, l2, POSTED)


def with_raan(delta):
    l1, l2 = USA354
    body = l2[:17] + f"{float(l2[17:25]) + delta:8.4f}" + l2[25:68]
    return l1, body + str(checksum(body))


def first_visible():
    site = wgs84.latlon(ST.lat_deg, ST.lon_deg, elevation_m=ST.height_m)
    sat = EarthSatellite(*USA354, "U", TS)
    t = datetime(2026, 11, 14, tzinfo=UTC)
    while True:
        tt = TS.utc(t.year, t.month, t.day, t.hour, t.minute, t.second)
        alt, _, _ = (sat - site).at(tt).altaz()
        if alt.degrees > 30:
            return t
        t += timedelta(seconds=10)


def make_pass(lines, t0, offset, n=5):
    site = wgs84.latlon(ST.lat_deg, ST.lon_deg, elevation_m=ST.height_m)
    sat = EarthSatellite(*lines, "U", TS)
    out = []
    for k in range(n):
        t = t0 + timedelta(seconds=5 * k)
        tt = TS.utc(t.year, t.month, t.day, t.hour, t.minute, t.second + offset)
        ra, dec, _ = (sat - site).at(tt).radec()
        out.append(Sighting("59814", "9926", t, ra.hours * 15.0, dec.degrees, POSTED, ""))
    return Pass("p", "59814", "9926", out[0].obs_time, out[-1].obs_time, POSTED, tuple(out))


def test_plane_slot_values():
    assert plane_slot(Satrec.twoline2rv(*USA354)) == (16, 0)
    sets = fixture_sets()
    assert plane_slot(Satrec.twoline2rv(*sets["A0658"])) == (5, 13)
    assert plane_slot(Satrec.twoline2rv(*sets["99275"])) == (9, 8)


def test_reduce_recovers_timing_offset():
    t0 = first_visible()
    red = reduce_pass(make_pass(USA354, t0, 3.0), es_of(*USA354), ST)
    print("dt", red.dt_s, "xt", red.xt_km, red)
    assert red.n == 5
    assert red.dt_s == pytest.approx(3.0, abs=0.02)
    assert abs(red.xt_km) < 0.05


def test_reduce_sideways_sign():
    t0 = first_visible()
    plus = reduce_pass(make_pass(with_raan(0.02), t0, 0.0), es_of(*USA354), ST)
    minus = reduce_pass(make_pass(with_raan(-0.02), t0, 0.0), es_of(*USA354), ST)
    print("xt", plus.xt_km, minus.xt_km)
    assert abs(plus.xt_km) > 0.5 and abs(minus.xt_km) > 0.5
    assert np.sign(plus.xt_km) == -np.sign(minus.xt_km)


def test_reduce_outside_window_returns_none():
    t0 = first_visible()
    assert reduce_pass(make_pass(USA354, t0, 130.0), es_of(*USA354), ST) is None


def test_separation_same_orbit_shifted():
    a = Satrec.twoline2rv(*USA354)
    b = shifted_satrec(a, 5.0)
    dr, ds = separation(b, a, datetime(2026, 11, 14, 12, tzinfo=UTC))
    print("sep", dr, ds)
    assert dr == pytest.approx(0.0, abs=0.01)
    assert abs(ds) == pytest.approx(5.0, abs=0.05)


def test_angle_separation_matches_separation():
    from pipeline.astro import angle_separation, orbit_angles
    a = Satrec.twoline2rv(*USA354)
    b = shifted_satrec(a, 5.0)
    at = datetime(2026, 11, 14, 12, tzinfo=UTC)
    assert angle_separation(orbit_angles(b, at), orbit_angles(a, at)) == separation(b, a, at)
