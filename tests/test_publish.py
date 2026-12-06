from datetime import datetime, timedelta

import pytest

from pipeline.config import UTC
from pipeline.engine import EngineResult, Figure, Prediction, TrackState
from pipeline.model import Reduction
from pipeline.publish import (build_entries, build_meta, load_cache, publish_epoch, write_state)
from pipeline.tleformat import shifted_satrec
from tests.conftest import make_set, pos

NOW = datetime(2026, 12, 5, 6, 0, tzinfo=UTC)
EPOCH = datetime(2026, 12, 4, 12, 0, tzinfo=UTC)
SEEN = datetime(2026, 11, 20, tzinfo=UTC)


def track(tid, label, *, delta_s=1.5, published=True, status="active", slot=(3, 4)):
    es = make_set(label, epoch=EPOCH, first_seen=SEEN)
    return TrackState(tid, f"STARSH-{tid}", (label,), "operational", status, published,
                      Prediction(es, delta_s, SEEN), NOW - timedelta(days=2), NOW - timedelta(days=2),
                      "0-3", 0.5612, 1.7149, slot)


def result(tracks, reductions=None):
    figs = {"operational": {"0-3": Figure(31, 0.5, 0.5612, 1.7149, False)},
            "low": {"0-3": Figure(0, None, 15.0, 15.0, True)}}
    return EngineResult(NOW, tracks, [], [], figs, {}, reductions or {})


def test_entry_fields_and_order():
    r = result([track(60002, "60002"), track(60001, "60001", status="stale", slot=None),
                track(60003, "60003", published=False)])
    entries = build_entries(r)
    assert [e["id"] for e in entries] == [60001, 60002]
    assert set(entries[0]) == {"class", "id", "last_seen", "line1", "line2", "name",
                               "p68_s", "p95_s", "slot", "stale"}
    assert entries[0]["stale"] is True and entries[0]["slot"] is None
    assert entries[1]["stale"] is False and entries[1]["slot"] == [3, 4]
    assert entries[0]["last_seen"] == "2026-12-03"
    assert (entries[0]["p68_s"], entries[0]["p95_s"]) == (0.56, 1.71)
    assert entries[0]["line1"][2:7] == "60001"
    meta = build_meta(r, entries, {"seesat": {"last_ok": "2026-12-05T05:00:00Z"}})
    assert meta["schema"] == 1 and meta["generated"] == "2026-12-05T06:00:00Z"
    assert meta["counts"] == {"operational": {"active": 2, "stale": 1}, "published": 2}
    assert meta["accuracy"]["operational"]["0-3"]["n"] == 31
    assert meta["sources"] == {"seesat": "2026-12-05T05:00:00Z"}


@pytest.mark.parametrize("hours", [0, 30])
def test_published_lines_reproduce_prediction(hours):
    t = track(60001, "60001", delta_s=4.25)
    entry = build_entries(result([t]))[0]
    from sgp4.api import Satrec
    published = Satrec.twoline2rv(entry["line1"], entry["line2"])
    when = NOW + timedelta(hours=hours)
    want = pos(t.prediction.set.satrec(), when + timedelta(seconds=4.25))
    assert abs(pos(published, when) - want).max() < 0.01
    assert shifted_satrec(t.prediction.set.satrec(), 4.25) is not None


def test_epoch_is_publish_day_midnight():
    assert publish_epoch(NOW) == datetime(2026, 12, 5, tzinfo=UTC)
    entry = build_entries(result([track(60001, "60001")]))[0]
    assert entry["line1"][18:32] == "26339.00000000"


def test_write_state_round_trips_cache(tmp_path):
    from pipeline.engine import PassOutcome, ScoreRecord
    red = Reduction(0.125, -0.5, 812.3, 0.04, 5)
    reductions = {("p1", "dig1", "setA"): red, ("p1", "dig1", "setB"): None,
                  ("p2", "dig2", "setA"): Reduction(-1.0, 0.25, 900.0, 0.1, 3)}
    r = result([track(60001, "60001")], reductions)
    r.outcomes = [PassOutcome("p1", "60001", "9926", NOW - timedelta(days=3), 60001, "associated"),
                  PassOutcome("p2", "60001", "0794", NOW - timedelta(days=40), None, "unknown station"),
                  PassOutcome("p3", "60001", "0000", NOW - timedelta(days=2), None, "unknown station")]
    r.scores = [ScoreRecord("p1", 60001, "operational", "9926", NOW - timedelta(days=3),
                            NOW - timedelta(days=2), 1.5, 0.4, 0.9, 0.5)]
    write_state(tmp_path, r)
    assert load_cache(tmp_path) == reductions
    assert (tmp_path / "passes" / "2026-12.jsonl").exists()
    assert (tmp_path / "passes" / "2026-10.jsonl").exists()
    assert (tmp_path / "scores" / "2026-12.jsonl").exists()
    assert (tmp_path / "tracks.json").exists()
