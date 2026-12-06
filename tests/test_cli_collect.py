from datetime import datetime

from pipeline import cli, seesat
from pipeline.config import CELESTRAK_SATCAT_CSV, MCCANTS_ZIP, SEESAT_BASE, UTC
from pipeline.fetch import Fetched, FetchError
from pipeline.model import ElementSet, RawSighting
from pipeline.store import SetStore, SightingStore, Sources

L1 = "61651 24 192H   9926 G 20261102174109155 17 25 0741097+851746 37 S"
L2 = "37162 10 046A   3983 G 20261102022654695 17 15 1609500+674743"
HEADER = "OBJECT_NAME,NORAD_CAT_ID,DECAY_DATE,PERIOD,INCLINATION\n"
NOW = "2026-12-05T12:00:00Z"


class FakeFetcher:
    def get(self, url, *, max_bytes, etag=None, last_modified=None, headers=None):
        if url == MCCANTS_ZIP:
            raise FetchError("mccants down")
        if url == CELESTRAK_SATCAT_CSV:
            return Fetched(200, HEADER.encode(), None, None)
        if url == f"{SEESAT_BASE}/Dec-2026/":
            return Fetched(200, b'<a href="0000.html">x</a>', None, None)
        if url == f"{SEESAT_BASE}/Dec-2026/0000.html":
            page = ('<span id="date"><dfn>Date</dfn>: Tue, 3 Dec 2026 09:34:14 +0000</span>'
                    f'<pre id="body">\n{L1}\n</pre>')
            return Fetched(200, page.encode(), None, None)
        raise FetchError(url)


def test_collect_survives_one_failing_source(tmp_path, capsys):
    seeded = SetStore(tmp_path)
    seeded.add(ElementSet("59814", "USA 354 StarSh", "1 59814U", "2 59814", datetime(2026, 12, 1, tzinfo=UTC)))
    seeded.save()
    sets_file = tmp_path / "mccants" / "sets.jsonl"
    before = sets_file.read_bytes()
    rc = cli.main(["collect", "--state", str(tmp_path), "--now", "2026-12-05T12:00:00Z"],
                  fetcher=FakeFetcher())
    assert rc == 0
    assert len(SightingStore(tmp_path).all()) == 1
    assert sets_file.read_bytes() == before
    out = capsys.readouterr().out.splitlines()
    assert len(out) == 3
    assert any(l.startswith("mccants: failed") for l in out)
    assert any(l.startswith("satcat:") and "ok" in l for l in out)
    import json
    sources = json.loads((tmp_path / "sources.json").read_text())["sources"]
    assert "last_ok" not in sources["mccants"]
    assert "last_ok" in sources["seesat"] and "last_ok" in sources["satcat"]


class Year9999(FakeFetcher):
    """Message 0 is normal; message 1's Date parses but overflows when converted to UTC."""

    def get(self, url, *, max_bytes, etag=None, last_modified=None, headers=None):
        if url == f"{SEESAT_BASE}/Dec-2026/":
            return Fetched(200, b'<a href="0000.html">a</a><a href="0001.html">b</a>', None, None)
        if url == f"{SEESAT_BASE}/Dec-2026/0001.html":
            page = ('<span id="date">Date: Fri, 31 Dec 9999 23:30:00 -0100</span>'
                    f'<pre id="body">\n{L2}\n</pre>')
            return Fetched(200, page.encode(), None, None)
        return super().get(url, max_bytes=max_bytes)


def test_bad_date_loses_nothing_and_the_run_continues(tmp_path, capsys):
    assert cli.main(["collect", "--state", str(tmp_path), "--now", NOW], fetcher=Year9999()) == 0
    stored = {r.line: r for r in SightingStore(tmp_path).all()}
    assert stored[L1].posted == datetime(2026, 12, 3, 9, 34, 14, tzinfo=UTC)
    assert stored[L2].posted == datetime(2026, 12, 5, 12, tzinfo=UTC)    # unreadable date: fetch time
    assert Sources(tmp_path).seen("Dec-2026") == {0, 1}
    out = capsys.readouterr().out.splitlines()
    assert any(l.startswith("seesat: ok, 2 new sightings") for l in out)
    assert any(l.startswith("satcat:") for l in out)


def test_lines_added_before_a_collector_raises_are_saved(tmp_path, monkeypatch, capsys):
    def boom(fetcher, sightings, sources, now):
        sightings.add(RawSighting(L1, now, "Dec-2026/0000"))
        raise RuntimeError("unexpected")

    monkeypatch.setattr(seesat, "collect", boom)
    assert cli.main(["collect", "--state", str(tmp_path), "--now", NOW], fetcher=FakeFetcher()) == 0
    assert [r.line for r in SightingStore(tmp_path).all()] == [L1]
    assert Sources(tmp_path).seen("Dec-2026") == set()
    assert "seesat: failed: unexpected" in capsys.readouterr().out
