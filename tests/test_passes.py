from datetime import datetime, timedelta

from pipeline.config import UTC
from pipeline.model import Sighting
from pipeline.passes import group_passes

T = datetime(2026, 11, 2, 17, 41, 9, tzinfo=UTC)
POST = datetime(2026, 11, 3, 8, 0, tzinfo=UTC)


def sg(station, t, posted=POST, label="61651"):
    return Sighting(label, station, t, 10.0, 20.0, posted, "")


def test_grouping():
    s = [sg("9926", T), sg("9926", T + timedelta(seconds=1)), sg("9926", datetime(2026, 11, 2, 17, 55, tzinfo=UTC)),
         sg("4353", T), sg("4353", T + timedelta(seconds=2))]
    ps = group_passes(s)
    assert [(p.station, len(p.sightings)) for p in ps] == [("4353", 2), ("9926", 2)]
    s2 = [sg("9926", T), sg("9926", T + timedelta(seconds=1)), sg("4353", T + timedelta(seconds=2))]
    assert [p.station for p in group_passes(s2)] == ["9926"]


def test_pass_id_and_posted():
    late = POST + timedelta(hours=3)
    p, = group_passes([sg("9926", T, late), sg("9926", T + timedelta(seconds=30)),
                       sg("9926", T + timedelta(seconds=60), POST)])
    assert p.id == "9926-61651-20261102T174109"
    assert p.posted == late and p.start == T and p.end == T + timedelta(seconds=60)
