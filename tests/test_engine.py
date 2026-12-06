from dataclasses import replace
from datetime import date, datetime, timedelta

import pytest
from sgp4.api import WGS72, Satrec

from pipeline import config
from pipeline.astro import plane_slot
from pipeline.config import UTC
from pipeline.engine import (Figure, Prediction, ScoreRecord, band_of, figures_at, pass_digest,
                             run_engine, station_correction)
from pipeline.iod import parse_iod_line
from pipeline.model import CatalogueRow, ElementSet, RawSighting, Reduction, Station
from pipeline.passes import group_passes
from pipeline.tleformat import export_lines
from tests.conftest import make_set

BASE = datetime(2026, 10, 1, tzinfo=UTC)
H = timedelta(hours=1)
D = timedelta(days=1)
STATIONS = {"9926": Station("9926", 51.991546, 4.19886, 13.0),
            "0794": Station("0794", 53.1096, 6.1075, 46.0)}


def day(d: float) -> datetime:
    return BASE + timedelta(seconds=round(d * 86400))


class StubReducer:
    """Reduction(dt, xt, 1000.0, 0.05, 3) from a {(pass_id, set_id): (dt, xt) | None} table."""

    def __init__(self, table=None):
        self.table = dict(table or {})
        self.calls = 0

    def __call__(self, p, es, station):
        self.calls += 1
        value = self.table.get((p.id, es.set_id), (0.0, 0.5))
        return None if value is None else Reduction(value[0], value[1], 1000.0, 0.05, 3)


def iod(label, station, t):
    return (f"{label:>5} 26 001A   {station} G {t:%Y%m%d%H%M%S}{t.microsecond // 1000:03d} "
            f"17 25 0741097+851746 37 S")


def raw_pass(label, station, start, posted):
    """Three positions 10 s apart, all posted at `posted`: (pass id, raw sightings)."""
    raw = [RawSighting(iod(label, station, start + timedelta(seconds=10 * k)), posted, "msg")
           for k in range(3)]
    return f"{station}-{label}-{start:%Y%m%dT%H%M%S}", raw


def run(sets, raw, now, table=None, *, catalogue=()):
    return run_engine(sets, raw, list(catalogue), STATIONS, now, reducer=StubReducer(table))


def by_pass(result):
    return {r.pass_id: r for r in result.scores}


def score(station="9926", *, start, err=0.0, base=0.0, gap=1.0, track=1, cls="operational",
          posted=None):
    return ScoreRecord(f"{station}-{track}-{start:%Y%m%dT%H%M%S}", track, cls, station, start,
                       start if posted is None else posted, gap, err, base, 0.5)


@pytest.mark.parametrize("later, delta", [(10.8, 0.0), (11.2, 2.0)])
def test_prediction_uses_only_public_evidence(later, delta):
    s = make_set("99001", epoch=day(9), first_seen=day(9))
    newer = make_set("99001", epoch=day(10.5), first_seen=day(11.5))   # public after both passes
    older = make_set("99001", epoch=day(8), first_seen=day(11.6))      # published late, older epoch
    future = make_set("99001", epoch=day(11.9), first_seen=day(12.5))  # not public by now
    sets = [s, newer, older, future]
    first_id, first = raw_pass("99001", "9926", day(10), posted=day(11))
    later_id, second = raw_pass("99001", "9926", day(later), posted=day(later) + H)
    table = {(first_id, s.set_id): (2.0, 0.5), (later_id, s.set_id): (2.5, 0.5)}
    result = run(sets, first + second, day(12), table)
    scores = by_pass(result)
    assert scores[first_id].err_s == 2.0 and scores[first_id].gap_d is None
    # the day-10 pass was posted on day 11: unseen on day 10.8, used on day 11.2
    assert scores[later_id].err_base_s == 2.5
    assert scores[later_id].err_s == pytest.approx(2.5 - delta)
    # at now the prediction is the public set with the largest epoch
    assert result.tracks[0].prediction.set == newer
    # before its report is posted, a pass is not an input at all
    assert first_id not in {o.pass_id for o in run(sets, first + second, day(10.9), table).outcomes}


@pytest.mark.parametrize("first, retimed", [(10.3, False), (10.6, True)])
def test_retime_only_when_sighting_newer_than_set_by_12h(first, retimed):
    s = make_set("99001", epoch=day(10), first_seen=day(10))
    a_id, a = raw_pass("99001", "9926", day(first), posted=day(first) + H)
    b_id, b = raw_pass("99001", "9926", day(first + 1), posted=day(first + 1) + H)
    table = {(a_id, s.set_id): (1.5, 0.5), (b_id, s.set_id): (1.5, 0.5)}
    between = run([s], a, day(first + 0.5), table)
    expected = Prediction(s, 1.5, day(first)) if retimed else Prediction(s, 0.0, s.epoch)
    assert between.tracks[0].prediction == expected
    scores = by_pass(run([s], a + b, day(first + 2), table))
    assert scores[b_id].err_s == pytest.approx(0.0 if retimed else 1.5)


def test_group_scored_against_prediction_before_its_first_pass():
    s = make_set("99001", epoch=day(9), first_seen=day(9))
    a_id, a = raw_pass("99001", "9926", day(10), posted=day(10) + H)
    b_id, b = raw_pass("99001", "0794", day(10) + 3 * H, posted=day(10) + 4 * H)
    c_id, c = raw_pass("99001", "9926", day(12), posted=day(12) + H)
    table = {(pid, s.set_id): (1.0, 0.5) for pid in (a_id, b_id, c_id)}
    scores = by_pass(run([s], a + b + c, day(13), table))
    # b joins a's group: a was public before b started, yet b keeps the prediction made before a
    assert scores[a_id].group_start == scores[b_id].group_start == day(10)
    assert scores[a_id].err_s == scores[b_id].err_s == 1.0
    assert scores[a_id].gap_d is None and scores[b_id].gap_d is None
    # the next group is re-timed from a and b; its gap runs from the previous group's start
    assert scores[c_id].group_start == day(12)
    assert scores[c_id].gap_d == pytest.approx(2.0)
    assert scores[c_id].err_s == pytest.approx(0.0)


@pytest.mark.parametrize("earlier, gap", [(True, 6.0), (False, None)])
def test_gap_runs_from_the_last_public_sighting(earlier, gap):
    s = make_set("99001", epoch=day(4), first_seen=day(4))
    c = raw_pass("99001", "9926", day(5), posted=day(5) + H)[1] if earlier else []
    _, a = raw_pass("99001", "9926", day(10), posted=day(12))
    b_id, b = raw_pass("99001", "0794", day(11), posted=day(11.5))
    b_score = by_pass(run([s], c + a + b, day(13)))[b_id]
    # A started a day before B but was posted only on day 12, so on day 11 it is not B's previous
    # sighting: the gap runs from the day-5 group, or is None (first sighting) without it
    assert b_score.group_start == day(11)
    assert b_score.gap_d == gap


OPERATIONAL, LOW = 14.96713484, 15.4                    # mean motions, rev/day


@pytest.mark.parametrize("age_d, mean_motion, reduction, reason", [
    (1, OPERATIONAL, (0.0, 9.0), "gate-sideways"), (1, OPERATIONAL, (0.0, -9.0), "gate-sideways"),
    (1, OPERATIONAL, (4.1, 0.5), "gate-timing"), (1, OPERATIONAL, (-4.1, 0.5), "gate-timing"),
    (1, OPERATIONAL, (3.9, 0.5), "associated"), (1, OPERATIONAL, (-3.9, -7.9), "associated"),
    (1, OPERATIONAL, None, "reduce-failed"),
    (100, OPERATIONAL, (4.1, 0.5), "associated"), (100, OPERATIONAL, (8.5, 0.5), "gate-timing"),
    (1, LOW, (10.0, 0.5), "associated"),
])
def test_gates(age_d, mean_motion, reduction, reason):
    # Set epoch age_d days before the pass. 1 day: band 0-3, fallback p68 0.56 s, so the limit is
    # max(4.0, 5 x 0.56) = 4.0 s. 100 days: band 60+, p68 1.68 s, limit 8.4 s. Low class: p68 15 s.
    s = make_set("99001", epoch=day(10 - age_d), first_seen=day(10 - age_d),
                 mean_motion=mean_motion)
    p_id, p = raw_pass("99001", "9926", day(10), posted=day(10) + H)
    q_id, q = raw_pass("99001", "9926", day(10) + 6 * H, posted=day(10) + 7 * H)
    result = run([s], p + q, day(11), {(p_id, s.set_id): reduction})
    outcome = {o.pass_id: o for o in result.outcomes}[p_id]
    assert (outcome.track, outcome.reason) == (80001, reason)
    scores = by_pass(result)
    assert (p_id in scores) == (reason == "associated")
    # a group whose only pass was rejected is discarded: q then opens a fresh first group
    assert scores[q_id].group_start == (day(10) if reason == "associated" else day(10) + 6 * H)
    assert scores[q_id].gap_d is None


def test_station_correction():
    at = day(100)

    def batch(station, n, base, start=at - config.STATION_WINDOW, posted=None):
        return [score(station, start=start + k * H, base=base, posted=posted) for k in range(n)]

    noise = (batch("0794", 30, 9.0, start=at - config.STATION_WINDOW - 2 * D)   # before the window
             + batch("0794", 30, 9.0, start=at)                                  # not before `at`
             + batch("0794", 30, 9.0, posted=at + H))                            # posted after `at`
    assert station_correction(batch("0794", 30, 0.3) + batch("9926", 30, 0.1) + noise,
                              "0794", at) == 0.2
    assert station_correction(batch("0794", 29, 0.3) + batch("9926", 30, 0.1) + noise,
                              "0794", at) == 0.0
    assert station_correction(batch("0794", 30, 0.3) + batch("9926", 29, 0.1) + noise,
                              "0794", at) == 0.0
    assert station_correction(batch("9926", 30, 0.5) + batch("0794", 30, 0.1), "9926", at) == 0.0


def test_station_corrections_apply_to_misses_and_retiming():
    s = make_set("99001", epoch=day(0), first_seen=day(0))
    raw, table = [], {}
    for k in range(1, 31):         # each night 9926 sees the satellite 0.1 s ahead and 0794 0.3 s
        for station, offset, dt in (("9926", 0 * H, 0.1), ("0794", 2 * H, 0.3)):
            pid, rs = raw_pass("99001", station, day(k) + offset, posted=day(k) + offset + H)
            raw += rs
            table[(pid, s.set_id)] = (dt, 0.5)
    last_id, last = raw_pass("99001", "0794", day(60.5), posted=day(60.5) + H)
    table[(last_id, s.set_id)] = (0.5, 0.5)
    result = run([s], raw + last, day(60.5) + 2 * H, table)
    # 30 scores each, night 1 just inside the 60-day window: 0794 runs 0.2 s ahead of 9926. The
    # last group is re-timed from night 30 as median(0.1 - 0, 0.3 - 0.2) = 0.1 s, so its miss is
    # 0.5 - 0.2 - 0.1 = 0.2 s.
    assert by_pass(result)[last_id].err_s == pytest.approx(0.2)
    assert result.corrections == {"0794": 0.2, "9926": 0.0}


@pytest.mark.parametrize("miss, reason", [(6.0, "associated"), (10.5, "gate-timing")])
def test_measured_figures_widen_the_gate(miss, reason):
    # Nightly sightings alternately 1 s ahead and 1 s behind, so from night 2 on each group misses
    # its re-timed prediction by 2 s. Nights 2-31 are 30 marked groups in band 0-3: the figures
    # there are measured (p68 2.0 s, limit 10 s) instead of the fallback (limit 4 s).
    s = make_set("99001", epoch=day(0), first_seen=day(0))
    raw, table = [], {}
    for k in [*range(1, 32), 120]:
        pid, rs = raw_pass("99001", "9926", day(k), posted=day(k) + H)
        raw += rs
        table[(pid, s.set_id)] = (-1.0 if k % 2 == 0 and k != 120 else 1.0, 0.5)
    # 1.5 days after the day-120 group (band 0-3), with night 2 just inside the 120-day window
    last_id, last = raw_pass("99001", "9926", day(121.5), posted=day(121.5) + H)
    table[(last_id, s.set_id)] = (1.0 + miss, 0.5)                  # re-timed from day 120: +1 s
    result = run([s], raw + last, day(122), table)
    assert {o.pass_id: o.reason for o in result.outcomes}[last_id] == reason


def test_figures_fallback_and_window():
    at = day(200)

    def group(track, e, start, gap=1.0, cls="operational"):
        """Two members whose median is e, and a third posted after `at`, which must be ignored."""
        return [score(start=start, err=e - 0.05, track=track, gap=gap, cls=cls),
                score(start=start, err=e + 0.05, track=track, gap=gap, cls=cls),
                score(start=start, err=50.0, track=track, gap=gap, cls=cls, posted=at + H)]

    errs = [(-1) ** k * k / 10 for k in range(1, 31)]                  # |e| = 0.1 ... 3.0 s
    marked = [r for k, e in enumerate(errs) for r in group(k, e, at - (k + 1) * D)]
    ignored = ([r for k in range(30)                                     # older than 120 days
                for r in group(100 + k, 50.0, at - config.SCORE_WINDOW - (k + 1) * D)]
               + [r for k in range(30) for r in group(200 + k, 50.0, at - D, gap=None)]
               + [r for k in range(30) for r in group(300 + k, 50.0, at - D, cls="low")]
               + [r for k in range(30) for r in group(400 + k, 50.0, at)]
               + [score(start=at - D, err=50.0, track=500, posted=at + H)])
    fallback = config.FALLBACK_OPERATIONAL["0-3"]
    figs = figures_at(marked[3:] + ignored, "operational", at)          # 29 groups
    assert figs["0-3"] == Figure(29, None, fallback[0], fallback[1], True)
    figs = figures_at(marked + ignored, "operational", at)
    assert figs["0-3"] == Figure(30, 1.55, 2.072, 2.855, False)
    assert list(figs) == [name for name, _, _ in config.BANDS]
    assert figs["60+"] == Figure(0, None, *config.FALLBACK_OPERATIONAL["60+"], True)
    assert figures_at(marked, "low", at)["0-3"] == Figure(0, None, *config.FALLBACK_LOW, True)


def test_relabel_merge():
    old = make_set("99005", epoch=day(0), first_seen=day(0))
    new = make_set("62163", epoch=day(0), first_seen=day(30), name="USA 999 StarSh")   # relabelled
    p1_id, p1 = raw_pass("99005", "9926", day(5), posted=day(5) + H)
    p2_id, p2 = raw_pass("99005", "9926", day(10), posted=day(10) + H)
    p3_id, p3 = raw_pass("62163", "0794", day(31), posted=day(31) + H)
    track, = run([old, new], p1 + p2, day(30.5)).tracks
    assert (track.id, track.labels, track.name) == (62163, ("62163", "99005"), "STARSHIELD USA 999")
    assert track.last_sighting == day(10)
    assert track.prediction.set == new                        # equal epochs: later first_seen wins
    result = run([old, new], p1 + p2 + p3, day(32))
    assert [(o.pass_id, o.track, o.reason) for o in result.outcomes] == [
        (p1_id, 62163, "associated"), (p2_id, 62163, "associated"), (p3_id, 62163, "associated")]
    scores = by_pass(result)
    assert {r.track for r in scores.values()} == {62163}
    assert scores[p3_id].gap_d == pytest.approx(21.0)          # groups seen under 99005 carry over


def drag_set(label, *, epoch, first_seen, bstar):
    """make_set's orbit at `epoch`, with a drag term (make_set's sets are drag-free)."""
    s = make_set(label, epoch=epoch, first_seen=first_seen).satrec()
    sat = Satrec()
    sat.sgp4init(WGS72, "i", s.satnum, s.jdsatepoch + s.jdsatepochF - 2433281.5, bstar, 0.0, 0.0,
                 s.ecco, s.argpo, s.inclo, s.mo, s.no_kozai, s.nodeo)
    return ElementSet(label, "StarSh", *export_lines(sat, int(label), "24096A"), first_seen)


def test_track_whose_state_cannot_be_computed_is_an_error_and_the_run_continues():
    # Operational class, but with a heavy drag term it has decayed by the grid's reference date, so
    # its slot cannot be computed. Its elements are over 120 days old when seen, so no slot was
    # needed during the sweep: the final state is the first to propagate it there.
    bad = drag_set("99002", epoch=datetime(2026, 7, 1, tzinfo=UTC), first_seen=day(40), bstar=0.05)
    good = make_set("99001", epoch=day(39), first_seen=day(39))
    with pytest.raises(ValueError, match="sgp4 error 6"):
        plane_slot(bad.satrec())
    result = run([good, bad], [], day(41))
    assert [(t.id, t.status, t.published) for t in result.tracks] == [
        (80001, "active", True), (80002, "error", False)]
    assert result.tracks[1].error.startswith("sgp4 error 6")
    assert result.tracks[1].slot is None and result.tracks[1].prediction.set == bad


def test_two_catalogued_labels_never_merge():
    # USA 573 and USA 577 share a slot, seconds apart: two numbers are two satellites
    a = make_set("67485", epoch=day(0), first_seen=day(0), name="USA 573 StarSh")
    b = make_set("67489", epoch=day(0), first_seen=day(30), name="USA 577 StarSh")
    result = run([a, b], [], day(31))
    assert [(t.id, t.labels, t.published) for t in result.tracks] == [
        (67485, ("67485",), True), (67489, ("67489",), True)]


@pytest.mark.parametrize("apart, posted_after, labels", [
    (2 * H, 6 * H, [("99005",), ("99037",)]),        # same night, both reports public: kept apart
    (48 * H, 6 * H, [("99005", "99037")]),           # different nights: merged
    (2 * H, 30 * D, [("99005", "99037")]),           # same night, but one report is not yet public
])
def test_no_merge_when_both_sighted_same_night(apart, posted_after, labels):
    a = make_set("99005", epoch=day(0), first_seen=day(0))
    b = make_set("99037", epoch=day(0), first_seen=day(0), dmean_anomaly_deg=30.0)   # another slot
    b_moved = make_set("99037", epoch=day(29), first_seen=day(30))                  # on a's orbit
    _, pa = raw_pass("99005", "9926", day(5), posted=day(5) + 6 * H)
    _, pb = raw_pass("99037", "0794", day(5) + apart, posted=day(5) + apart + posted_after)
    result = run([a, b, b_moved], pa + pb, day(40))
    assert [t.labels for t in result.tracks] == labels


def test_unknown_station_and_no_track():
    s = make_set("99001", epoch=day(9), first_seen=day(9))
    late = make_set("99002", epoch=day(9), first_seen=day(10.5), dmean_anomaly_deg=90.0)
    u_id, u = raw_pass("99001", "1234", day(10), posted=day(10) + H)        # station not listed
    n_id, n = raw_pass("99003", "9926", day(10.1), posted=day(10.1) + H)    # label never published
    e_id, e = raw_pass("99002", "9926", day(10.2), posted=day(10.2) + H)    # set first seen later
    result = run([s, late], u + n + e, day(11))
    assert [(o.pass_id, o.track, o.reason) for o in result.outcomes] == [
        (u_id, None, "unknown-station"), (n_id, None, "no-track"), (e_id, None, "no-track")]
    assert result.scores == [] and result.reductions == {}


def test_cache_is_transparent():
    old = make_set("99001", epoch=day(0), first_seen=day(0))
    new = make_set("99001", epoch=day(2), first_seen=day(3.5))
    other = make_set("99002", epoch=day(0), first_seen=day(0), dmean_anomaly_deg=90.0)
    passes = {start: raw_pass(label, station, day(start), posted=day(start) + H)
              for label, station, start in (("99001", "9926", 3), ("99001", "0794", 3.1),
                                            ("99001", "9926", 5), ("99002", "9926", 5.2),
                                            ("99002", "0794", 7))}
    raw = [r for _, rs in passes.values() for r in rs]
    table = {(passes[5.2][0], other.set_id): None}                          # reduce-failed
    sets = [old, new, other]
    cache = {}
    first = StubReducer(table)
    r1 = run_engine(sets, raw, [], STATIONS, day(9), reducer=first, cache=cache)
    assert first.calls == len(cache) > 0 and cache == r1.reductions
    retimed = (passes[3][0], new.set_id)
    assert retimed in {(k[0], k[-1]) for k in r1.reductions}  # re-timing reductions are cached too
    second = StubReducer(table)
    r2 = run_engine(sets, raw, [], STATIONS, day(9), reducer=second, cache=cache)
    assert second.calls == 0 and r2 == r1
    assert run_engine(sets, raw, [], STATIONS, day(9), reducer=StubReducer(table)) == r1


def test_cache_follows_positions_posted_later():
    # Two positions posted on day 10 and a third on day 10.5: the pass keeps its id throughout
    s = make_set("99001", epoch=day(9), first_seen=day(9))
    start = day(9.9)
    raw = [RawSighting(iod("99001", "9926", start + timedelta(seconds=10 * k)), posted, "msg")
           for k, posted in ((0, day(10)), (1, day(10)), (2, day(10.5)))]

    def by_positions(p, es, station):
        return Reduction(round(0.1 * len(p.sightings), 3), 0.5, 1000.0, 0.05, len(p.sightings))

    cache = {}
    early = run_engine([s], raw, [], STATIONS, day(10.2), reducer=by_positions, cache=cache)
    assert [r.err_base_s for r in early.scores] == [0.2]
    warm = run_engine([s], raw, [], STATIONS, day(11), reducer=by_positions, cache=cache)
    cold = run_engine([s], raw, [], STATIONS, day(11), reducer=by_positions)
    assert warm == cold and [r.err_base_s for r in warm.scores] == [0.3]


@pytest.mark.parametrize("coordinate", ["lat_deg", "lon_deg", "height_m"])
def test_cache_misses_when_a_station_moves(coordinate):
    s = make_set("99001", epoch=day(9), first_seen=day(9))
    a_id, a = raw_pass("99001", "9926", day(10), posted=day(10) + H)
    b_id, b = raw_pass("99001", "0794", day(12), posted=day(12) + H)
    cache, first = {}, StubReducer()
    r1 = run_engine([s], a + b, [], STATIONS, day(13), reducer=first, cache=cache)
    old = STATIONS["9926"]
    moved = {**STATIONS, "9926": replace(old, **{coordinate: getattr(old, coordinate) + 0.001})}
    second = StubReducer()
    r2 = run_engine([s], a + b, [], moved, day(13), reducer=second, cache=cache)
    assert (first.calls, second.calls) == (2, 1)    # only the moved station's pass is reduced again
    assert [k for k in r2.reductions if k[0] == b_id] == [k for k in r1.reductions if k[0] == b_id]


def test_pass_digest():
    p, = group_passes(parse_iod_line(r.line, r.posted)
                      for r in raw_pass("99001", "9926", day(10), posted=day(10) + H)[1])
    station = STATIONS["9926"]
    digest = pass_digest(p, station)
    assert len(digest) == 12 and set(digest) <= set("0123456789abcdef")
    assert pass_digest(replace(p, sightings=p.sightings[::-1]), station) == digest   # lines sorted
    assert pass_digest(replace(p, posted=day(11)), station) == digest   # posting time not read
    assert pass_digest(replace(p, sightings=p.sightings[:2]), station) != digest
    for coordinate in ("lat_deg", "lon_deg", "height_m"):
        moved = replace(station, **{coordinate: getattr(station, coordinate) + 0.001})
        assert pass_digest(p, moved) != digest


def test_band_of():
    days = (-0.5, 0.0, 3.0, 3.01, 7.0, 14.0, 30.0, 60.0, 60.5, 400.0)
    assert [band_of(d) for d in days] == [
        "0-3", "0-3", "0-3", "3-7", "3-7", "7-14", "14-30", "30-60", "60+", "60+"]


def test_state_at_now_uses_catalogue_seen_by_now():
    s = make_set("62163", epoch=day(0), first_seen=day(0))
    _, p = raw_pass("62163", "9926", day(10), posted=day(10) + H)
    inside = CatalogueRow(62163, "USA 999", 96.2, 70.0, None, day(1))
    decayed = CatalogueRow(62163, "USA 999", 96.2, 70.0, date(2026, 10, 19), day(20))
    left = CatalogueRow(62163, "USA 999", 90.0, 53.0, None, day(12))
    track, = run([s], p, day(15), catalogue=[inside, decayed]).tracks
    assert (track.id, track.cls, track.status, track.published) == (
        62163, "operational", "active", True)
    assert (track.last_sighting, track.last_seen, track.band) == (day(10), day(10), "3-7")
    assert (track.p68_s, track.p95_s) == config.FALLBACK_OPERATIONAL["3-7"]
    assert track.slot == plane_slot(s.satrec())
    track, = run([s], p, day(25), catalogue=[inside, decayed]).tracks
    assert (track.status, track.published) == ("retired", False)
    track, = run([s], p, day(11), catalogue=[inside, left]).tracks
    assert track.status == "active"
    track, = run([s], p, day(13), catalogue=[inside, left]).tracks
    assert track.status == "retired"
    seed = make_set("62164", epoch=day(0), first_seen=day(130))     # 130-day-old elements when seen
    track, = run([seed], [], day(131)).tracks
    assert (track.status, track.published) == ("tentative", False)
