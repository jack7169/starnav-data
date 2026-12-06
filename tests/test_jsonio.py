from datetime import datetime, timedelta, timezone

from pipeline.jsonio import iso, parse_iso, write_json, write_jsonl

UTC = timezone.utc


def test_iso_round_trip():
    d = datetime(2026, 12, 5, 1, 2, 3, tzinfo=UTC)
    assert iso(d) == "2026-12-05T01:02:03Z" and parse_iso(iso(d)) == d
    m = d.replace(microsecond=250000)
    assert iso(m) == "2026-12-05T01:02:03.250Z" and parse_iso(iso(m)) == m
    assert parse_iso("2026-12-05T01:02:03Z").utcoffset() == timedelta(0)
    assert iso(datetime(2026, 12, 5, 3, 2, 3, tzinfo=timezone(timedelta(hours=2)))) == "2026-12-05T01:02:03Z"


def test_writes_are_sorted_and_end_with_newline(tmp_path):
    write_json(tmp_path / "a.json", {"b": 1, "a": 2})
    write_jsonl(tmp_path / "a.jsonl", [{"b": 1, "a": 2}])
    assert (tmp_path / "a.json").read_text() == '{\n "a": 2,\n "b": 1\n}\n'
    assert (tmp_path / "a.jsonl").read_text() == '{"a":2,"b":1}\n'
