import shutil
from pathlib import Path

import pytest

from pipeline import astro, publish
from pipeline.config import REPLAY_CUT, REPLAY_NOW
from pipeline.engine import run_engine
from pipeline.jsonio import read_json, write_compact_json, write_json
from pipeline.report import format_marks, replay_marks
from pipeline.store import CatalogueStore, SetStore, SightingStore
from pipeline.validate import check_starshield

FIXTURE = Path(__file__).parent / "fixtures" / "replay"

pytestmark = pytest.mark.replay


def run(work: Path):
    state = work / "state"
    shutil.copytree(FIXTURE, state, dirs_exist_ok=True)
    result = run_engine(SetStore(state).all(), SightingStore(state).all(), CatalogueStore(state).all(),
                        astro.load_stations(state / "stations.json"), REPLAY_NOW,
                        cache=publish.load_cache(state))
    entries = publish.build_entries(result)
    out = work / "tle"
    out.mkdir(parents=True, exist_ok=True)
    write_compact_json(out / "starshield.json", entries, sort_keys=True)
    write_json(out / "starshield.meta.json",
               publish.build_meta(result, entries, read_json(state / "sources.json", {}).get("sources", {})))
    publish.write_state(state, result)
    return result


def derived(work: Path) -> dict:
    files = list((work / "tle").rglob("*")) + [f for d in ("passes", "scores") for f in (work / "state" / d).rglob("*")]
    files.append(work / "state" / "tracks.json")
    return {str(f.relative_to(work)): f.read_bytes() for f in sorted(files) if f.is_file()}


def test_replay_meets_marks(tmp_path):
    result = run(tmp_path / "a")
    marks = replay_marks(result, REPLAY_CUT)
    assert marks.passed, "\n" + format_marks(marks)
    # the live job's pre-write checks pass on the replay's file
    published, _ = check_starshield(publish.build_entries(result), None, REPLAY_NOW)
    assert published


def test_replay_rerun_with_cache_is_byte_identical(tmp_path):
    a = tmp_path / "a"
    run(a)
    b = tmp_path / "b"
    shutil.copytree(a / "state" / "passes", b / "state" / "passes")
    run(b)
    assert derived(a) == derived(b)
    assert any(k.startswith("tle/") for k in derived(a))
