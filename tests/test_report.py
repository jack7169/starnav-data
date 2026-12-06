from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from pipeline.config import RELABEL_PAIRS, REPLAY_CUT, REPLAY_MARKS
from pipeline.engine import EngineResult, PassOutcome, ScoreRecord
from pipeline.report import format_marks, replay_marks

UTC = timezone.utc
AFTER = REPLAY_CUT + timedelta(days=10)
NOW = datetime(2026, 11, 29, tzinfo=UTC)
PAIR_TRACKS = [(i, pair) for i, pair in enumerate(RELABEL_PAIRS, 100)]


def score(i, gap, err, base=None, *, track=1, cls="operational", start=AFTER, xt=0.5):
    return ScoreRecord(f"p{i}", track, cls, "9926", start + timedelta(days=i), start,
                       gap, err, err if base is None else base, xt)


def outcome(i, reason, start=AFTER, track=1):
    return PassOutcome(f"o{i}", "62163", "9926", start, track, reason)


def result(scores=(), outcomes=(), pairs=None, extra_tracks=()):
    pairs = PAIR_TRACKS if pairs is None else pairs
    tracks = [SimpleNamespace(id=i, labels=l, cls="operational") for i, l in pairs]
    tracks += [SimpleNamespace(id=1, labels=("1",), cls="operational")] + list(extra_tracks)
    return EngineResult(NOW, tracks, list(scores), list(outcomes), {}, {}, {})


def good(n=20):
    return ([score(i, (1.0, 5.0, 30.0, 90.0)[i % 4], 0.2, base=0.4) for i in range(1, n + 1)],
            [outcome(i, "associated") for i in range(n)])


def test_fully_good_scenario_passes():
    s, o = good()
    m = replay_marks(result(s, o), REPLAY_CUT)
    assert m.passed is True and m.failures == []
    assert format_marks(m).endswith("PASSED")


def test_empty_bands_fail_by_name():
    s = [score(i, 1.0, 0.2, base=0.4) for i in range(1, 21)]
    m = replay_marks(result(s), REPLAY_CUT)
    assert not m.passed and "band 3-14: no scored groups" in m.failures


def test_band_merge_and_percentiles():
    # same (track, start) group of three passes merges by the median of signed errors
    first = [ScoreRecord(f"q{k}", 1, "operational", "9926", AFTER + timedelta(days=1), AFTER, 2.0, v, v, 0.5)
             for k, v in enumerate((0.1, 0.3, 9.0))]
    scores = first + [score(2, 3.0, 0.4), score(3, 3.5, 0.6), score(4, 20.0, 1.0), score(5, 90.0, 1.4),
                      score(6, None, 50.0), score(7, 5.0, 50.0, cls="low"),
                      score(8, 5.0, 50.0, start=REPLAY_CUT - timedelta(days=60))]
    m = replay_marks(result(scores), REPLAY_CUT)
    assert set(m.bands) == {"0-3", "3-14", "14-60", "60+"}
    assert m.bands["0-3"]["n"] == 2 and abs(m.bands["0-3"]["median"] - 0.35) < 1e-9
    assert m.bands["3-14"]["n"] == 1 and abs(m.bands["3-14"]["median"] - 0.6) < 1e-9
    assert m.bands["14-60"]["n"] == 1 and m.bands["60+"]["n"] == 1
    assert m.bands["0-3"]["limit"] == REPLAY_MARKS["0-3"] and m.bands["0-3"]["ok"]
    bad = replay_marks(result([score(1, 1.0, 0.9)]), REPLAY_CUT)
    assert not bad.bands["0-3"]["ok"] and not bad.passed
    assert any(f.startswith("band 0-3: median 0.900") for f in bad.failures)


def test_group_error_is_abs_of_signed_median():
    recs = [ScoreRecord(f"q{k}", 1, "operational", "9926", AFTER + timedelta(days=1), AFTER, 1.0,
                        v, v, 0.0) for k, v in enumerate((-3.0, -3.0, 1.0))]
    m = replay_marks(result(recs), REPLAY_CUT)
    assert m.bands["0-3"]["median"] == 3.0     # |median(-3,-3,1)| = 3, median(|e|) = 3 too
    recs = [ScoreRecord(f"q{k}", 1, "operational", "9926", AFTER + timedelta(days=1), AFTER, 1.0,
                        v, v, 0.0) for k, v in enumerate((-3.0, 1.0, 1.0))]
    m = replay_marks(result(recs), REPLAY_CUT)
    assert m.bands["0-3"]["median"] == 1.0
    recs = [ScoreRecord(f"q{k}", 1, "operational", "9926", AFTER + timedelta(days=1), AFTER, 1.0,
                        v, v, 0.0) for k, v in enumerate((-1.0, 0.0, 2.0))]
    assert replay_marks(result(recs), REPLAY_CUT).bands["0-3"]["median"] == 0.0   # median(|e|) is 1.0


def test_band_boundaries():
    scores = [score(i, g, 0.1) for i, g in enumerate((3.0, 3.001, 14.0, 14.001, 60.0, 60.001), 1)]
    m = replay_marks(result(scores), REPLAY_CUT)
    assert [m.bands[b]["n"] for b in ("0-3", "3-14", "14-60", "60+")] == [1, 2, 2, 1]


def test_baseline_comparison():
    s, o = good()
    m = replay_marks(result(s, o), REPLAY_CUT)
    assert m.overall["median"] == 0.2 and m.overall["baseline_median"] == 0.4 and m.overall["ok"]
    assert m.baseline["0-3"]["p95"] == 0.4
    worse = [score(i, 1.0, 0.45, base=0.3) for i in range(1, 21)]
    w = replay_marks(result(worse), REPLAY_CUT)
    assert not w.overall["ok"] and any(f.startswith("overall median 0.45") for f in w.failures)
    tight = [score(i, 1.0, 0.45, base=0.5) for i in range(1, 21)]
    t = replay_marks(result(tight), REPLAY_CUT)
    assert t.overall["ok"] and not t.overall["p95_ok"]
    assert any(f.startswith("0-3 p95 0.45") for f in t.failures)


def test_association_rate_excludes_no_track_and_unknown_station():
    outs = [outcome(i, "associated") for i in range(49)]
    outs += [outcome(100 + i, "no-track", track=None) for i in range(30)]
    outs += [outcome(200, "unknown-station", track=None), outcome(300, "gate-timing")]
    outs += [outcome(400, "gate-timing", start=REPLAY_CUT - timedelta(days=1))]   # before the cut
    m = replay_marks(result(outcomes=outs), REPLAY_CUT)
    assert m.association == 49 / 50 and m.association_ok
    outs.append(outcome(500, "reduce-failed"))
    m = replay_marks(result(outcomes=outs), REPLAY_CUT)
    assert abs(m.association - 49 / 51) < 1e-12 and not m.association_ok
    assert any(f.startswith("association 0.9608") for f in m.failures)


def test_association_ignores_low_class_tracks():
    low = SimpleNamespace(id=7, labels=("7",), cls="low")
    outs = [outcome(i, "associated") for i in range(50)]
    outs += [outcome(900 + i, "gate-timing", track=7) for i in range(10)]   # low-class: not counted
    m = replay_marks(result(outcomes=outs, extra_tracks=[low]), REPLAY_CUT)
    assert m.association == 1.0 and m.association_n == 50


def test_sideways_marks():
    # |median xt| per scored sighting; first sightings (gap None) are ignored
    g = [score(i, 1.0, 0.1, xt=(-1.5 if i % 2 else 1.5)) for i in range(1, 21)]
    g += [score(50 + i, None, 0.1, xt=40.0) for i in range(5)]
    m = replay_marks(result(g), REPLAY_CUT)
    assert m.sideways["ok"] and m.sideways["n"] == 20 and m.sideways["median"] == 1.5
    bad = [score(i, 1.0, 0.1, xt=-6.0) for i in range(1, 21)]
    m = replay_marks(result(bad), REPLAY_CUT)
    assert not m.sideways["ok"] and m.sideways["median"] == 6.0
    assert any(f.startswith("sideways median 6.0 km") for f in m.failures)
    # three passes of one sighting merge: signed median of -4, 1, 1 is 1
    recs = [ScoreRecord(f"q{k}", 1, "operational", "9926", AFTER + timedelta(days=1), AFTER, 1.0,
                        0.1, 0.1, v) for k, v in enumerate((-4.0, 1.0, 1.0))]
    m = replay_marks(result(recs), REPLAY_CUT)
    assert m.sideways["n"] == 1 and m.sideways["median"] == 1.0


def test_relabel_pairs_checked():
    m = replay_marks(result(), REPLAY_CUT)
    assert all(m.relabels.values()) and len(m.relabels) == len(RELABEL_PAIRS)
    split = list(PAIR_TRACKS)
    split[0] = (100, ("62163",))
    split.append((200, ("99005",)))
    m = replay_marks(result(pairs=split), REPLAY_CUT)
    assert m.relabels["62163/99005"] is False and not m.passed
    assert "relabel pair 62163/99005 is not one track" in m.failures
    assert "62163/99005" in format_marks(m)
