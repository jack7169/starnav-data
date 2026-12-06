"""Station loading, pass reduction against an orbit, and orbit-geometry helpers."""
import json
import math
from datetime import datetime
from pathlib import Path

import numpy as np
from sgp4.api import Satrec, jday
from skyfield.api import EarthSatellite, load, wgs84

from pipeline.config import (GRID_RAAN0_DEG, GRID_REF, GRID_U0_DEG, N_PLANES, N_SLOTS,
                             PASS_MAX_POSITIONS, PHASE_STEP_DEG, PLANE_SPACING_DEG,
                             REDUCE_STEP_S, REDUCE_WINDOW_S, SEC_PER_DEG, SLOT_SPACING_DEG)
from pipeline.model import ElementSet, Pass, Reduction, Station

_TS = load.timescale(builtin=True)


def load_stations(path: Path) -> dict[str, Station]:
    raw = json.loads(Path(path).read_text())
    return {code: Station(code, float(v["lat_deg"]), float(v["lon_deg"]), float(v["height_m"]))
            for code, v in raw.items()}


def _unit(ra_deg, dec_deg):
    ra, dec = np.radians(ra_deg), np.radians(dec_deg)
    return np.stack([np.cos(dec) * np.cos(ra), np.cos(dec) * np.sin(ra), np.sin(dec)], axis=-1)


def _evenly(items: tuple, k: int) -> list:
    if len(items) <= k:
        return list(items)
    return [items[round(i * (len(items) - 1) / (k - 1))] for i in range(k)]


def _mad_sigma(values: list[float]) -> float:
    med = float(np.median(values))
    return 1.4826 * float(np.median([abs(v - med) for v in values]))


def reduce_pass(p: Pass, es: ElementSet, station: Station) -> Reduction | None:
    sat = EarthSatellite.from_satrec(es.satrec(), _TS)
    rel = sat - wgs84.latlon(station.lat_deg, station.lon_deg, elevation_m=station.height_m)
    grid = np.arange(-REDUCE_WINDOW_S, REDUCE_WINDOW_S + REDUCE_STEP_S / 2, REDUCE_STEP_S)
    taus, xts, ranges = [], [], []
    for s in _evenly(p.sightings, PASS_MAX_POSITIONS):
        t = s.obs_time
        sec = t.second + t.microsecond / 1e6
        u_obs = _unit(s.ra_deg, s.dec_deg)
        ra, dec, _ = rel.at(_TS.utc(t.year, t.month, t.day, t.hour, t.minute, sec + grid)).radec()
        sep = np.arccos(np.clip(_unit(ra.hours * 15.0, dec.degrees) @ u_obs, -1.0, 1.0))
        i = int(np.argmin(sep))
        if i == 0 or i == len(grid) - 1:
            return None
        y0, y1, y2 = (sep[i - 1] ** 2, sep[i] ** 2, sep[i + 1] ** 2)
        den = y0 - 2 * y1 + y2
        tau = grid[i] + (0.5 * (y0 - y2) / den * REDUCE_STEP_S if den > 0 else 0.0)
        tt = _TS.utc(t.year, t.month, t.day, t.hour, t.minute, sec + tau)
        ra, dec, dist = rel.at(tt).radec()
        u_pred = _unit(ra.hours * 15.0, dec.degrees)
        geo = sat.at(tt)
        h = np.cross(geo.position.km, geo.velocity.km_per_s)
        h /= np.linalg.norm(h)
        ang = math.acos(min(1.0, max(-1.0, float(u_pred @ u_obs))))
        sign = 1.0 if float((u_obs - u_pred) @ h) >= 0 else -1.0
        taus.append(float(tau))
        xts.append(sign * ang * float(dist.km))
        ranges.append(float(dist.km))
    return Reduction(dt_s=round(float(np.median(taus)), 3), xt_km=round(float(np.median(xts)), 3),
                     range_km=round(float(np.median(ranges)), 1),
                     scatter_s=round(_mad_sigma(taus), 3), n=len(taus))


class PropagationError(ValueError):
    """SGP4 cannot propagate an element set to the time asked."""


def _state(sat: Satrec, at: datetime):
    jd, fr = jday(at.year, at.month, at.day, at.hour, at.minute, at.second + at.microsecond / 1e6)
    err, r, v = sat.sgp4(jd, fr)
    if err:
        raise PropagationError(f"sgp4 error {err} at {at:%Y-%m-%d %H:%M}")
    return np.array(r), np.array(v)


def orbit_angles(sat: Satrec, at: datetime) -> tuple[float, float]:
    """(RAAN, argument of latitude) in degrees, from the TEME state."""
    r, v = _state(sat, at)
    h = np.cross(r, v)
    h /= np.linalg.norm(h)
    n = np.cross([0.0, 0.0, 1.0], h)
    raan = math.degrees(math.atan2(n[1], n[0])) % 360.0
    u = math.degrees(math.atan2(float(np.cross(n, r) @ h), float(n @ r))) % 360.0
    return raan, u


def plane_slot(sat: Satrec) -> tuple[int, int]:
    raan, u = orbit_angles(sat, GRID_REF)
    plane = round(((raan - GRID_RAAN0_DEG) % 360.0) / PLANE_SPACING_DEG) % N_PLANES
    slot = round(((u - PHASE_STEP_DEG * plane - GRID_U0_DEG) % 360.0) / SLOT_SPACING_DEG) % N_SLOTS
    return plane, slot


def angle_separation(a: tuple[float, float], b: tuple[float, float]) -> tuple[float, float]:
    """(RAAN difference deg, along-orbit separation s) of a minus b, from (RAAN, argument of
    latitude) pairs in degrees."""
    dr = (a[0] - b[0] + 180.0) % 360.0 - 180.0
    du = (a[1] - b[1]) % 360.0
    if du > 180.0:
        du -= 360.0
    return dr, du * SEC_PER_DEG


def separation(a: Satrec, b: Satrec, at: datetime) -> tuple[float, float]:
    """(RAAN difference deg, along-orbit separation s) of a minus b."""
    return angle_separation(orbit_angles(a, at), orbit_angles(b, at))
