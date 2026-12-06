import math
from datetime import datetime, timedelta

import pytest

from pipeline.config import UTC
from pipeline.tleformat import export_lines, shifted_satrec
from pipeline.validate import ValidationError, check_starshield, height_km
from tests.conftest import SL1048, make_set

NOW = datetime(2026, 12, 5, 6, 0, tzinfo=UTC)
DECAYING = 16.25            # rev/day: about 210-230 km, under the 250 km floor


def entry(name, tid, shift_s=0.0, cls="operational", **kw):
    es = make_set("59814", epoch=datetime(2026, 12, 5, tzinfo=UTC), first_seen=NOW, **kw)
    sat = shifted_satrec(es.satrec(), shift_s)
    line1, line2 = export_lines(sat, tid, es.intl)
    return {"class": cls, "id": tid, "name": name, "line1": line1, "line2": line2}


def test_duplicate_in_same_slot_rejected():
    with pytest.raises(ValidationError, match="same satellite"):
        check_starshield([entry("A", 60001), entry("B", 80002, 3.0)], None, NOW)
    with pytest.raises(ValidationError, match="same satellite"):
        check_starshield([entry("A", 80001), entry("B", 80002, -3.0)], None, NOW)


def test_two_catalogued_satellites_may_share_a_slot():
    # identical elements under two catalogue numbers: two satellites, not a duplicate
    check_starshield([entry("A", 60001), entry("B", 60002)], None, NOW)
    check_starshield([entry("A", 60001), entry("B", 100658, 3.0)], None, NOW)


def test_altitude_out_of_range_rejected():
    with pytest.raises(ValidationError, match="altitude"):
        check_starshield([entry("A", 60001, mean_motion=13.0)], None, NOW)


def test_operational_entry_below_the_floor_still_fails():
    with pytest.raises(ValidationError, match="A: altitude 2[0-4][0-9].[0-9] km outside 250-700"):
        check_starshield([entry("A", 60001, mean_motion=DECAYING), entry("B", 60002, 600.0)], None, NOW)


def test_low_entry_below_the_floor_is_dropped_and_the_rest_published():
    good = [entry("A", 60001), entry("B", 60002, 600.0), entry("C", 80003, 1200.0, cls="low")]
    low = entry("D", 80004, cls="low", mean_motion=DECAYING)
    published, dropped = check_starshield([good[0], good[1], low, good[2]], None, NOW)
    assert published == good
    assert [(e["name"], why[:9]) for e, why in dropped] == [("D", "altitude ")]
    assert "outside 250-700" in dropped[0][1]


def test_propagation_error_drops_a_low_entry_and_fails_an_operational_one():
    now = datetime(2026, 11, 29, 6, 0, tzinfo=UTC)                  # near SL1048's epoch
    falling = {"name": "F", "id": 80005, "line1": SL1048[0], "line2": SL1048[1]}
    published, dropped = check_starshield([dict(falling, **{"class": "low"})], None, now)
    assert published == [] and "propagation error" in dropped[0][1]
    with pytest.raises(ValidationError, match="F: propagation error"):
        check_starshield([dict(falling, **{"class": "operational"})], None, now)


def test_height_above_the_ellipsoid():
    assert height_km((0.0, 0.0, 6356.752 + 300.0)) == pytest.approx(300.0)       # pole
    assert height_km((0.0, 0.0, -(6356.752 + 300.0))) == pytest.approx(300.0)
    assert height_km((6378.137 + 300.0, 0.0, 0.0)) == pytest.approx(300.0)      # equator
    # 45 degrees geocentric latitude: radius a.b / sqrt(b^2 cos^2 + a^2 sin^2)
    r = 6800.0
    expected = r - 6378.137 * 6356.752 / math.sqrt((6356.752 ** 2 + 6378.137 ** 2) / 2)
    assert height_km((r / math.sqrt(2), 0.0, r / math.sqrt(2))) == pytest.approx(expected)


def test_operational_drop_rejected():
    entries = [entry(f"S{k}", 60000 + k, 60.0 * k) for k in range(89)]
    previous = [{"class": "operational"}] * 100
    with pytest.raises(ValidationError, match="fell"):
        check_starshield(entries, previous, NOW)
    check_starshield(entries, [{"class": "operational"}] * 98, NOW)


def test_unidentified_id_range():
    with pytest.raises(ValidationError, match="unidentified"):
        check_starshield([entry("A", 80000)], None, NOW)
    check_starshield([entry("A", 80001)], None, NOW)


def test_valid_file_passes():
    entries = [entry("A", 60001), entry("B", 60002, 600.0)]
    assert check_starshield(entries, [{"class": "operational"}] * 2, NOW) == (entries, [])
    with pytest.raises(ValidationError, match="duplicate"):
        check_starshield([entries[0], dict(entries[1], name="A")], None, NOW)
