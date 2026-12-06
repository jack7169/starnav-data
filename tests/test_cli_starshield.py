import os
import shutil
from datetime import datetime
from pathlib import Path

from pipeline.cli import main
from pipeline.config import UTC
from pipeline.model import ElementSet
from pipeline.store import SetStore

FIXTURE = Path(__file__).parent / "fixtures" / "classfd_sample.tle"
STATIONS = Path(__file__).parent.parent / "state" / "stations.json"
NOW = "2026-12-05T06:00:00Z"
SEEN = datetime(2026, 11, 20, tzinfo=UTC)


def make_state(root: Path, seen: datetime = SEEN) -> Path:
    state = root / "state"
    state.mkdir(parents=True)
    shutil.copy(STATIONS, state / "stations.json")
    (state / "bootstrap.json").write_text('{"completed": "2026-11-20T00:00:00Z", "since": "2026-07-01T00:00:00Z"}\n')
    lines = FIXTURE.read_text().splitlines()
    store = SetStore(state)
    for i in range(0, len(lines), 3):
        name, l1, l2 = lines[i:i + 3]
        if "StarSh" in name:
            store.add(ElementSet(l1[2:7].strip(), name, l1, l2, seen))
    store.save()
    return state


def snapshot(*roots: Path) -> dict:
    return {str(f.relative_to(r)): f.read_bytes() for r in roots for f in sorted(r.rglob("*")) if f.is_file()}


def test_writes_outputs_and_is_byte_identical_on_rerun(tmp_path):
    runs = []
    for name in ("a", "b"):
        state = make_state(tmp_path / name)
        out = tmp_path / name / "out"
        out.mkdir()
        assert main(["starshield", "--state", str(state), "--out", str(out), "--now", NOW]) == 0
        assert (out / "starshield.json").read_text().endswith("\n")
        assert (out / "starshield.meta.json").exists() and (state / "tracks.json").exists()
        runs.append(snapshot(state, out))
    assert runs[0] == runs[1]
    # a rerun on top of the written state (cache loaded from disk) changes nothing
    state, out = tmp_path / "a" / "state", tmp_path / "a" / "out"
    assert main(["starshield", "--state", str(state), "--out", str(out), "--now", NOW]) == 0
    assert snapshot(state, out) == runs[0]


def add_decaying_low_set(state: Path) -> None:
    """A low StarSh train set at about 220 km, fresh enough to be published (track 80003)."""
    from tests.conftest import make_set
    store = SetStore(state)
    store.add(make_set("99300", epoch=datetime(2026, 12, 1, tzinfo=UTC),
                       first_seen=datetime(2026, 12, 1, 1, tzinfo=UTC), name="StarSh train",
                       mean_motion=16.25))
    store.save()


def test_low_track_below_the_floor_dropped_and_the_rest_published(tmp_path, capsys):
    import json
    runs = {}
    for name, decaying in (("plain", False), ("with-low", True)):
        state = make_state(tmp_path / name)
        if decaying:
            add_decaying_low_set(state)
        out = tmp_path / name / "out"
        assert main(["starshield", "--state", str(state), "--out", str(out), "--now", NOW]) == 0
        runs[name] = json.loads((out / "starshield.json").read_text())
    assert runs["with-low"] == runs["plain"] and runs["plain"]
    tracks = json.loads((tmp_path / "with-low" / "state" / "tracks.json").read_text())
    assert [(t["id"], t["class"], t["published"]) for t in tracks if t["id"] == 80003] == [(80003, "low", True)]
    assert "STARSHIELD UNID 80003" in capsys.readouterr().err


def test_replay_starts_from_the_fixture_alone(tmp_path):
    from pipeline.model import RawSighting
    from pipeline.store import SightingStore
    from tests.test_history import L1
    fixture = make_state(tmp_path / "fixture")
    clean, dirty = tmp_path / "clean", tmp_path / "dirty"
    # what a run over another fixture leaves behind: its raw inputs and its reduction cache
    add_decaying_low_set(dirty / "state")
    junk = SightingStore(dirty / "state")
    junk.add(RawSighting(L1, datetime(2026, 11, 2, 18, tzinfo=UTC), "Nov-2026/0000"))
    junk.save()
    (dirty / "state" / "passes").mkdir()
    (dirty / "state" / "passes" / "2026-10.jsonl").write_text("")
    for work in (clean, dirty):
        main(["replay", "--fixture", str(fixture), "--work", str(work), "--now", NOW])
    assert snapshot(dirty) == snapshot(clean)


def test_refuses_to_publish_before_the_bootstrap(tmp_path, capsys):
    state = make_state(tmp_path)
    (state / "bootstrap.json").unlink()
    out = tmp_path / "out"
    before = snapshot(tmp_path)
    assert main(["starshield", "--state", str(state), "--out", str(out), "--now", NOW,
                 "--status", str(tmp_path / "STATUS.md")]) == 1
    assert snapshot(tmp_path) == before and not out.exists()
    assert "bootstrap" in capsys.readouterr().err


def test_validation_failure_writes_nothing(tmp_path):
    state = make_state(tmp_path)
    out = tmp_path / "out"
    out.mkdir()
    (out / "starshield.json").write_text('[' + ",".join(['{"class":"operational"}'] * 100) + ']\n')
    before = {str(f): f.stat().st_mtime_ns for f in tmp_path.rglob("*") if f.is_file()}
    os.utime(out / "starshield.json", ns=(1, 1))
    before[str(out / "starshield.json")] = 1
    assert main(["starshield", "--state", str(state), "--out", str(out), "--now", NOW]) == 1
    after = {str(f): f.stat().st_mtime_ns for f in tmp_path.rglob("*") if f.is_file()}
    assert after == before


def _iod(label, station, t, ra_deg, dec_deg):
    minutes = round(ra_deg / 15.0 * 60.0, 3)
    hh, mm = divmod(minutes, 60.0)
    ra = f"{int(hh):02d}{int(mm):02d}{round((mm - int(mm)) * 1000):03d}"
    d = abs(dec_deg)
    dd, dm = int(d), (d - int(d)) * 60.0
    dec = f"{dd:02d}{int(dm):02d}{round((dm - int(dm)) * 100):02d}"
    return (f"{label:>5} 26 001A   {station} G {t:%Y%m%d%H%M%S}{t.microsecond // 1000:03d} "
            f"17 25 {ra}{'+' if dec_deg >= 0 else '-'}{dec} 37 S")


def test_cache_from_disk_equals_empty_cache_with_real_reductions(tmp_path):
    from datetime import timedelta
    from skyfield.api import EarthSatellite, load, wgs84
    from pipeline.astro import load_stations
    from pipeline.jsonio import read_jsonl
    from pipeline.model import RawSighting
    from pipeline.store import SightingStore
    from tests.conftest import USA354

    ts = load.timescale(builtin=True)
    st = load_stations(STATIONS)["9926"]
    site = wgs84.latlon(st.lat_deg, st.lon_deg, elevation_m=st.height_m)
    sat = EarthSatellite(*USA354, "U", ts)
    t = datetime(2026, 11, 14, tzinfo=UTC)
    while (sat - site).at(ts.utc(t.year, t.month, t.day, t.hour, t.minute, t.second)).altaz()[0].degrees <= 30:
        t += timedelta(seconds=10)
    posted = t + timedelta(hours=1)
    lines = []
    for k in range(4):
        tk = t + timedelta(seconds=5 * k)
        ra, dec, _ = (sat - site).at(ts.utc(tk.year, tk.month, tk.day, tk.hour, tk.minute, tk.second)).radec()
        lines.append(_iod("59814", "9926", tk, ra.hours * 15.0, dec.degrees))

    def build(name):
        root = tmp_path / name
        state = make_state(root, datetime(2026, 11, 10, tzinfo=UTC))
        store = SightingStore(state)
        for line in lines:
            store.add(RawSighting(line, posted, "msg"))
        store.save()
        out = root / "out"
        out.mkdir()
        return state, out

    def run(state, out):
        assert main(["starshield", "--state", str(state), "--out", str(out), "--now", NOW]) == 0
        return snapshot(state, out)

    state_a, out_a = build("a")
    first = run(state_a, out_a)
    rows = [r for f in sorted((state_a / "passes").glob("*.jsonl")) for r in read_jsonl(f)]
    assert any(r["digest"] and any(v is not None for v in r["reductions"].values()) for r in rows)
    second = run(state_a, out_a)
    state_b, out_b = build("b")
    third = run(state_b, out_b)
    assert first == second == third


def bootstrap_fetcher():
    from pipeline.config import MIRROR_REPO, SEESAT_BASE
    from tests.test_history import PrefixFetcher, L1, L2
    commits = f"https://api.github.com/repos/{MIRROR_REPO}/commits?path="
    raw = f"https://raw.githubusercontent.com/{MIRROR_REPO}/"
    api = lambda sha: ('[{"sha":"%s","commit":{"author":{"date":"2026-11-20T00:00:00Z"}}}]' % sha).encode()
    return PrefixFetcher({
        commits + "tle/classfd.tle": api("c1"),
        commits + "tle/satcat.csv": api("s1"),
        raw + "c1/tle/classfd.tle": FIXTURE.read_bytes(),
        raw + "s1/tle/satcat.csv": b"OBJECT_NAME,NORAD_CAT_ID,PERIOD,INCLINATION,DECAY_DATE\n",
        f"{SEESAT_BASE}/Nov-2026/0000.html": (f'<span id="date">Date: Tue, 3 Nov 2026 09:34:14 +0000</span>'
                                              f'<pre id="body">\n{L1}\n{L2}\n</pre>').encode(),
        f"{SEESAT_BASE}/Nov-2026/": b'<a href="0000.html">m</a>',
        f"{SEESAT_BASE}/Dec-2026/": b'<a href="#first" title="jump to messages list">0 messages</a>',
    })


def test_bootstrap_runs_backfill_then_publish(tmp_path):
    import json
    from pipeline.store import Sources
    state, out = tmp_path / "state", tmp_path / "out"
    state.mkdir()
    shutil.copy(STATIONS, state / "stations.json")
    code = main(["bootstrap", "--state", str(state), "--out", str(out), "--since", "2026-11-01T00:00:00Z",
                 "--now", NOW], fetcher=bootstrap_fetcher())
    assert code == 0
    assert (out / "starshield.json").exists() and (out / "starshield.meta.json").exists()
    assert Sources(state).seen("Nov-2026") == {0}
    assert Sources(state).get("mccants")["labels"] == 4     # the mirror's last file: arms the guard
    assert json.loads((state / "bootstrap.json").read_text()) == {
        "completed": NOW, "since": "2026-11-01T00:00:00Z"}
    # once bootstrapped, the live command publishes
    assert main(["starshield", "--state", str(state), "--out", str(out), "--now", NOW]) == 0


def test_failed_bootstrap_publish_writes_no_marker(tmp_path):
    state, out = tmp_path / "state", tmp_path / "out"
    state.mkdir()
    out.mkdir()
    shutil.copy(STATIONS, state / "stations.json")
    (out / "starshield.json").write_text('[' + ",".join(['{"class":"operational"}'] * 100) + ']\n')
    code = main(["bootstrap", "--state", str(state), "--out", str(out), "--since", "2026-11-01T00:00:00Z",
                 "--now", NOW], fetcher=bootstrap_fetcher())
    assert code == 1
    assert not (state / "bootstrap.json").exists()


import pytest


@pytest.mark.parametrize("content", [None, "{}", "not json"])
@pytest.mark.parametrize("command", ["starshield", "bootstrap"])
def test_missing_or_empty_stations_refuses_and_writes_nothing(tmp_path, command, content):
    state = make_state(tmp_path)
    (state / "stations.json").unlink()
    if content is not None:
        (state / "stations.json").write_text(content)
    out = tmp_path / "out"
    before = {str(f): f.stat().st_mtime_ns for f in tmp_path.rglob("*") if f.is_file()}
    argv = [command, "--state", str(state), "--out", str(out), "--now", NOW]
    if command == "bootstrap":
        argv += ["--since", "2026-11-01T00:00:00Z"]

    class NoNetwork:
        def get(self, *a, **k):
            raise AssertionError("fetched before refusing")

    assert main(argv, fetcher=NoNetwork()) == 1
    assert {str(f): f.stat().st_mtime_ns for f in tmp_path.rglob("*") if f.is_file()} == before
    assert not out.exists()
