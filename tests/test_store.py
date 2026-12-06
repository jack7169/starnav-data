from datetime import datetime

from pipeline.config import UTC
from pipeline.model import RawSighting
from pipeline.store import SightingStore, Sources

OCT = "37162 10 046A   3983 G 20261031022654695 17 15 1609500+674743"
NOV = "61651 24 192H   9926 G 20261102174109155 17 25 0741097+851746 37 S"
P = datetime(2026, 11, 3, 8, 34, 14, tzinfo=UTC)


def test_sighting_store_round_trip_and_month_files(tmp_path):
    st = SightingStore(tmp_path)
    assert st.add(RawSighting(NOV, P, "Nov-2026/0001"))
    assert st.add(RawSighting(OCT, P, "Nov-2026/0001"))
    assert not st.add(RawSighting(NOV, P, "Nov-2026/0002"))
    st.save()
    assert sorted(p.name for p in (tmp_path / "sightings").iterdir()) == ["2026-10.jsonl", "2026-11.jsonl"]
    again = SightingStore(tmp_path)
    assert again.all() == [RawSighting(OCT, P, "Nov-2026/0001"), RawSighting(NOV, P, "Nov-2026/0001")]
    assert not again.add(RawSighting(OCT, P, "x"))


def test_sources_round_trip(tmp_path):
    s = Sources(tmp_path)
    s.mark_attempt("a", P)
    s.mark_ok("a", P, etag="e")
    s.add_seen("Nov-2026", 3)
    s.add_seen("Nov-2026", 1)
    s.save()
    t = Sources(tmp_path)
    assert t.get("a") == {"last_attempt": "2026-11-03T08:34:14Z", "last_ok": "2026-11-03T08:34:14Z", "etag": "e"}
    assert t.seen("Nov-2026") == {1, 3}
    assert t.get("none") == {}
