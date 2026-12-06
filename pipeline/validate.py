"""Pre-write validation checks. A failure means nothing is written."""
import math
from datetime import datetime, timedelta

from sgp4.api import Satrec, jday

from pipeline import config
from pipeline.astro import angle_separation, orbit_angles
from pipeline.tleformat import checksum


class ValidationError(Exception):
    pass


def _parse(e: dict) -> Satrec:
    """The entry's lines, parsed. A wrong line length or checksum, or lines that do not parse,
    mean a bug in our writer: ValidationError."""
    name = e.get("name", "?")
    l1, l2 = e["line1"], e["line2"]
    for line in (l1, l2):
        if len(line) != 69:
            raise ValidationError(f"{name}: line length {len(line)}")
        if not line[68].isdigit() or checksum(line) != int(line[68]):
            raise ValidationError(f"{name}: bad checksum")
    try:
        return Satrec.twoline2rv(l1, l2)
    except Exception as exc:
        raise ValidationError(f"{name}: unparseable ({exc})") from exc


def _propagation_problem(sat: Satrec, now: datetime) -> str | None:
    """Why the lines fail to propagate now or 24 hours later, or None."""
    for hours in (0, 24):
        when = now + timedelta(hours=hours)
        jd, fr = jday(when.year, when.month, when.day, when.hour, when.minute,
                      when.second + when.microsecond / 1e6)
        err, _, _ = sat.sgp4(jd, fr)
        if err:
            return f"propagation error {err} at now" + (f" + {hours} h" if hours else "")
    return None


def check_lines(entries: list[dict], now: datetime) -> tuple[list[dict], list[tuple[dict, str]]]:
    """Split entries into those whose lines propagate now and 24 hours later (spec 6.9), and those
    that fail, each with the reason. A wrong line length or checksum, or lines that do not parse,
    mean a bug in our writer: ValidationError."""
    kept, failing = [], []
    for e in entries:
        why = _propagation_problem(_parse(e), now)
        if why is None:
            kept.append(e)
        else:
            failing.append((e, why))
    return kept, failing


def _unidentified(track_id: int) -> bool:
    return config.UNID_BASE < track_id <= config.UNID_MAX


def check_count(new: int, old: int | None, max_drop: float, what: str) -> None:
    if old and new < old * (1.0 - max_drop):
        raise ValidationError(f"{what}: count fell from {old} to {new} (limit {max_drop:.0%})")


def check_gnss_counts(entries: list[dict], previous: list[dict] | None) -> None:
    """Each constellation's count against the previous file's, so one constellation cannot vanish
    behind the others."""
    def counts(es):
        out: dict[str, int] = {}
        for e in es:
            out[e.get("constellation")] = out.get(e.get("constellation"), 0) + 1
        return out
    new, old = counts(entries), counts(previous or [])
    for _, constellation in config.GNSS_GROUPS:
        check_count(new.get(constellation, 0), old.get(constellation), config.MAX_GNSS_DROP,
                    f"GNSS {constellation}")


def height_km(r) -> float:
    """Height above the WGS84 ellipsoid of an Earth-centred position r in km (z towards the pole):
    |r| less the ellipsoid's radius at r's geocentric latitude, a.b / sqrt((b cos)^2 + (a sin)^2)."""
    a, b = config.EARTH_RADIUS_KM, config.EARTH_POLAR_RADIUS_KM
    norm = math.sqrt(sum(c * c for c in r))
    lat = math.asin(r[2] / norm)
    return norm - a * b / math.hypot(b * math.cos(lat), a * math.sin(lat))


def _orbit_problem(sat: Satrec, now: datetime) -> str | None:
    """Why a Starshield entry cannot be published: it fails to propagate, or its height is out of
    range, now or 24 hours later. None if it can be."""
    low, high = config.ALT_RANGE_KM
    for when in (now, now + timedelta(hours=24)):
        jd, fr = jday(when.year, when.month, when.day, when.hour, when.minute,
                      when.second + when.microsecond / 1e6)
        err, r, _ = sat.sgp4(jd, fr)
        if err:
            return f"propagation error {err} at {when:%Y-%m-%d %H:%M}"
        alt = height_km(r)
        if not low <= alt <= high:
            return f"altitude {alt:.1f} km outside {low:.0f}-{high:.0f} at {when:%Y-%m-%d %H:%M}"
    return None


def check_starshield(entries: list[dict], previous: list[dict] | None,
                     now: datetime) -> tuple[list[dict], list[tuple[dict, str]]]:
    """(entries to publish, low-class entries dropped, each with the reason). A low-class entry
    that fails to propagate or whose height is out of range is dropped: spec 6.9 is relaxed for
    the best-effort class only. Any other failure raises ValidationError: nothing is written."""
    published, dropped, sats = [], [], []
    for e in entries:
        sat = _parse(e)
        why = _propagation_problem(sat, now) or _orbit_problem(sat, now)
        if why is None:
            published.append(e)
            sats.append(sat)
        elif e.get("class") == "low":
            dropped.append((e, why))
        else:
            raise ValidationError(f"{e.get('name', '?')}: {why}")
    for key in ("name", "id"):
        seen = set()
        for e in published:
            if e[key] in seen:
                raise ValidationError(f"duplicate {key} {e[key]!r}")
            seen.add(e[key])
    for e in published:
        if config.UNID_BASE <= e["id"] <= 99999 and not _unidentified(e["id"]):
            raise ValidationError(f"{e['name']}: id {e['id']} outside the unidentified range")
    angles = [(e, orbit_angles(sat, now)) for e, sat in zip(published, sats) if e.get("class") == "operational"]
    for i, (a, angle_a) in enumerate(angles):
        for b, angle_b in angles[i + 1:]:
            if not (_unidentified(a["id"]) or _unidentified(b["id"])):
                continue        # two catalogued satellites: distinct by definition
            dr, ds = angle_separation(angle_a, angle_b)
            if abs(dr) <= config.SAME_PLANE_TOL_DEG and abs(ds) <= config.MERGE_MAX_SEP_S:
                raise ValidationError(f"{a['name']} and {b['name']} are the same satellite")
    old = sum(1 for e in previous or [] if e.get("class") == "operational")
    new = sum(1 for e in published if e.get("class") == "operational")
    check_count(new, old or None, config.MAX_OPERATIONAL_DROP, "Starshield operational")
    return published, dropped
