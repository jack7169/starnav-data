from datetime import datetime, timedelta
from types import SimpleNamespace

from pipeline import engine, status
from pipeline.cli import main
from pipeline.config import UTC
from pipeline.engine import EngineResult, Figure, PassOutcome, ScoreRecord
from pipeline.jsonio import iso
from tests.test_cli_starshield import NOW as CLI_NOW, make_state

NOW = datetime(2026, 12, 5, 6, 0, tzinfo=UTC)


def build_result():
    tracks = [SimpleNamespace(id=1, cls="operational", status="active", published=True),
              SimpleNamespace(id=2, cls="operational", status="stale", published=True),
              SimpleNamespace(id=3, cls="low", status="lost", published=False)]
    scores = [ScoreRecord(f"p{i}", 1, "operational", "9926", NOW - timedelta(days=10 + i),
                          NOW - timedelta(days=10), 1.0, 2.0 + i, 5.0 + i, 0.1) for i in range(3)]
    outcomes = [PassOutcome("p1", "L1", "9926", NOW - timedelta(days=2), 1, "associated"),
                PassOutcome("p2", "L1", "9926", NOW - timedelta(days=3), 2, "associated"),
                PassOutcome("p3", "L2", "9926", NOW - timedelta(days=4), None, "no-track"),
                PassOutcome("p4", "L2", "9926", NOW - timedelta(days=40), None, "no-track")]
    figures = {"operational": {"0-3": Figure(40, 1.5, 2.5, 4.5, False)},
               "low": {"0-3": Figure(3, None, 10.0, 20.0, True)}}
    return EngineResult(NOW, tracks, scores, outcomes, figures, {}, {})


SOURCES = {"mccants": {"last_ok": "2026-12-05T04:00:00Z"},
           "seesat": {"last_ok": "2026-12-01T06:00:00Z"},
           "satcat": {"last_ok": "2026-12-05T04:00:00Z"}}
FRESH = {"starlink_updated": NOW - timedelta(hours=2), "gnss_updated": NOW - timedelta(hours=2),
         "newest_set": NOW - timedelta(days=1),
         "newest_sighting": NOW - timedelta(days=2, hours=12)}
DROPPED = ({"class": "low", "id": 80003, "name": "STARSHIELD UNID 80003"},
           "altitude 216.7 km outside 250-700 at 2026-12-05 06:00")


def render(sources=SOURCES, **kw):
    return status.render(build_result(), [{}, {}], sources, NOW, **{**FRESH, **kw})


def test_contains_sections_in_order():
    text = render()
    heads = ["# ", "## Tracks", "## Dropped at validation", "## Accuracy (last 120 days)",
             "## Sources", "## Sightings", "## Unmatched passes (last 30 days)"]
    pos = [text.index(h) for h in heads]
    assert pos == sorted(pos)
    assert "no-track | 1" in text  # the 40-day-old one is outside the 30-day window


def test_failing_source_flagged():
    text = render()
    assert "FAILING for 4 days" in text
    assert text.count("FAILING") == 1


def test_starlink_row_from_its_stamp():
    assert "| starlink (CelesTrak) | 2026-12-05T04:00:00Z | ok |" in render()
    text = render(starlink_updated=NOW - timedelta(days=4, hours=1))
    assert "| starlink (CelesTrak) | 2026-12-01T05:00:00Z | **FAILING for 4 days** |" in text
    assert text.count("FAILING") == 2                   # with the seesat row
    assert "| starlink (CelesTrak) | never | **FAILING** (no tle/last_updated.txt) |" in \
        render(starlink_updated=None)


def test_gnss_row_from_its_stamp():
    assert "| gnss (CelesTrak) | 2026-12-05T04:00:00Z | ok |" in render()
    text = render(gnss_updated=NOW - timedelta(days=4, hours=1))
    assert "| gnss (CelesTrak) | 2026-12-01T05:00:00Z | **FAILING for 4 days** |" in text
    assert text.count("FAILING") == 2                   # with the seesat row
    assert "| gnss (CelesTrak) | never | **FAILING** (no tle/gnss_updated.txt) |" in render(gnss_updated=None)


def test_newest_inputs_flagged_stale():
    text = render()
    assert "| McCants set first seen | 2026-12-04T06:00:00Z | 1.0 | ok |" in text
    assert "| SeeSat-L sighting posted | 2026-12-02T18:00:00Z | 2.5 | ok |" in text
    assert "STALE" not in text
    text = render(newest_set=NOW - timedelta(days=5))
    assert "| McCants set first seen | 2026-11-30T06:00:00Z | 5.0 | **STALE for 5 days** |" in text
    assert text.count("STALE") == 1
    text = render(newest_sighting=NOW - timedelta(days=3, hours=12))
    assert "| SeeSat-L sighting posted | 2026-12-01T18:00:00Z | 3.5 | **STALE for 3 days** |" in text
    assert text.count("STALE") == 1
    text = render(newest_set=None, newest_sighting=None)
    assert text.count("| never | - | **STALE** (none stored) |") == 2


def test_dropped_entries_listed_with_reasons():
    text = render(dropped=[DROPPED])
    assert ("| 80003 | STARSHIELD UNID 80003 | altitude 216.7 km outside 250-700 at 2026-12-05 06:00 |"
            in text)
    text = render()
    assert "## Dropped at validation" in text
    assert "| none | - | - |" in text.split("## Dropped at validation")[1].split("##")[0]


def test_tracks_in_error_listed():
    result = build_result()
    result.tracks.append(SimpleNamespace(id=80004, cls="operational", status="error", published=False,
                                         name="STARSHIELD UNID 80004",
                                         error="sgp4 error 6 at 2026-12-01 00:00"))
    text = status.render(result, [{}, {}], SOURCES, NOW, **FRESH)
    assert "| operational | error | 1 |" in text
    assert "| 80004 | STARSHIELD UNID 80004 | sgp4 error 6 at 2026-12-01 00:00 |" in text
    assert "error" not in render().split("## Tracks")[1].split("## Dropped")[0]


def test_fallback_marked():
    assert "fallback" in render()


def test_render_is_deterministic():
    assert render() == render()


def test_missing_source_flagged():
    assert "never fetched" in render({})


def test_mccants_comparison_present():
    assert "McCants" in render()


def test_cli_writes_status_after_validation(tmp_path):
    state = make_state(tmp_path)
    out = tmp_path / "out"
    out.mkdir()
    path = tmp_path / "STATUS.md"
    assert main(["starshield", "--state", str(state), "--out", str(out), "--now", CLI_NOW,
                 "--status", str(path)]) == 0
    assert path.read_text().startswith("# ")
    # validation failure writes no status
    (out / "starshield.json").write_text('[' + ",".join(['{"class":"operational"}'] * 100) + ']\n')
    path.unlink()
    assert main(["starshield", "--state", str(state), "--out", str(out), "--now", CLI_NOW,
                 "--status", str(path)]) == 1
    assert not path.exists()


def test_cli_status_shows_starlink_stamp_inputs_and_dropped_entries(tmp_path):
    from tests.test_cli_starshield import add_decaying_low_set
    state = make_state(tmp_path)
    add_decaying_low_set(state)
    out = tmp_path / "out"
    out.mkdir()
    (out / "last_updated.txt").write_text("2026-12-05T04:18:50Z\n")
    (out / "gnss_updated.txt").write_text("2026-12-05T04:19:02Z\n")
    path = tmp_path / "STATUS.md"
    assert main(["starshield", "--state", str(state), "--out", str(out), "--now", CLI_NOW,
                 "--status", str(path)]) == 0
    text = path.read_text()
    assert "| starlink (CelesTrak) | 2026-12-05T04:18:50Z | ok |" in text
    assert "| gnss (CelesTrak) | 2026-12-05T04:19:02Z | ok |" in text
    assert "| McCants set first seen | 2026-12-01T01:00:00Z | 4.2 | **STALE for 4 days** |" in text
    assert "| SeeSat-L sighting posted | never | - | **STALE** (none stored) |" in text
    assert "| 80003 | STARSHIELD UNID 80003 | altitude " in text
