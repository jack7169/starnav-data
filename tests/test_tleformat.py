from datetime import datetime, timedelta, timezone

import numpy as np
import pytest
from sgp4.api import Satrec

from conftest import SL100001, USA354, pos
from pipeline.tleformat import alpha5, checksum, export_lines, parse_catnum, shifted_satrec, tle_epoch

UTC = timezone.utc


def test_checksum():
    assert checksum(SL100001[0]) == 8 and checksum(SL100001[1]) == 1


def test_alpha5_round_trip():
    assert alpha5(59814) == "59814" and alpha5(100001) == "A0001" and alpha5(100658) == "A0658"
    assert alpha5(180000) == "J0000" and alpha5(339999) == "Z9999"
    assert parse_catnum("A0658") == 100658 and parse_catnum("59814") == 59814
    with pytest.raises(ValueError):
        alpha5(340000)


def test_tle_epoch():
    assert abs((tle_epoch(USA354[0]) - datetime(2026, 11, 13, 18, 2, 43, 238112, tzinfo=UTC)).total_seconds()) < 1e-3


def test_shift_puts_satellite_ahead():
    sat = Satrec.twoline2rv(*USA354)
    s = shifted_satrec(sat, 3.2)
    for h in (0, 5, 30):
        t = datetime(2026, 11, 14, tzinfo=UTC) + timedelta(hours=h)
        assert np.linalg.norm(pos(s, t) - pos(sat, t + timedelta(seconds=3.2))) < 0.01


def test_redate_is_exact_for_drag_free_sets_after_text_round_trip():
    sat = Satrec.twoline2rv(*USA354)
    P = datetime(2026, 12, 28, tzinfo=UTC)
    l1, l2 = export_lines(shifted_satrec(sat, -1.5, redate_to=P), 59814, "24096A")
    back = Satrec.twoline2rv(l1, l2)
    assert tle_epoch(l1) == P
    for k in range(0, 120, 7):
        t = P + timedelta(hours=k)
        assert np.linalg.norm(pos(back, t) - pos(sat, t - timedelta(seconds=1.5))) < 0.01


def test_redate_ignored_for_sets_with_drag():
    sat = Satrec.twoline2rv(*SL100001)
    P = datetime(2026, 12, 20, tzinfo=UTC)
    s = shifted_satrec(sat, 2.0, redate_to=P)
    assert abs((tle_epoch(export_lines(s, 100001, "26160A")[0]) - (tle_epoch(SL100001[0]) - timedelta(seconds=2))).total_seconds()) < 1e-3
    t = datetime(2026, 12, 6, tzinfo=UTC)
    assert np.linalg.norm(pos(s, t) - pos(sat, t + timedelta(seconds=2))) < 0.01


def test_export_writes_number_designator_and_checksums():
    l1, l2 = export_lines(Satrec.twoline2rv(*USA354), 80012, "26818B")
    assert l1[2:7] == "80012" and l2[2:7] == "80012" and l1[9:17].strip() == "26818B"
    assert len(l1) == len(l2) == 69 and checksum(l1) == int(l1[68]) and checksum(l2) == int(l2[68])
    l1, _ = export_lines(Satrec.twoline2rv(*USA354), 100658, "26206A")
    assert l1[2:7] == "A0658"
