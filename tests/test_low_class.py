from datetime import datetime, timedelta

from pipeline import config
from pipeline.config import UTC
from pipeline.engine import run_engine
from pipeline.publish import build_entries
from pipeline.validate import check_starshield
from tests.conftest import make_set

NOW = datetime(2026, 12, 5, 6, 0, tzinfo=UTC)
LOW_MOTION = 15.665          # rev/day: about 365 km, a "StarSh train"


def low_set(age_days, label="99238", **kw):
    epoch = NOW - timedelta(days=age_days)
    return make_set(label, epoch=epoch, first_seen=epoch + timedelta(hours=1),
                    name="StarSh train", mean_motion=LOW_MOTION, **kw)


def published(sets):
    return build_entries(run_engine(sets, [], [], {}, NOW))


def test_low_track_published_within_10_days():
    (entry,) = published([low_set(9)])
    assert entry["class"] == "low"
    assert entry["slot"] is None
    assert entry["p68_s"] == config.FALLBACK_LOW[0] == 15.0
    assert entry["p95_s"] == config.FALLBACK_LOW[1] == 15.0


def test_low_track_hidden_after_10_days():
    assert published([low_set(11)]) == []


def test_two_low_tracks_close_together_pass_validation():
    pair = [low_set(2, "99238"), low_set(2, "99239", dmean_anomaly_deg=0.2)]
    entries = published(pair)
    assert [e["class"] for e in entries] == ["low", "low"]
    check_starshield(entries, None, NOW)
