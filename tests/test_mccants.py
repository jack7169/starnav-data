import io
import zipfile
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from pipeline import mccants
from pipeline.config import MCCANTS_ZIP, UTC
from pipeline.fetch import Fetched, FetchError, SourceFormatError
from pipeline.jsonio import iso
from pipeline.model import ElementSet
from pipeline.store import SetStore, Sources

FIXTURE = Path(__file__).parent / "fixtures" / "classfd_sample.tle"
NOW = datetime(2026, 12, 5, 12, tzinfo=UTC)


def make_zip(members: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in members.items():
            z.writestr(name, data)
    return buf.getvalue()


def fixture_zip() -> bytes:
    return make_zip({"classfd.tle": FIXTURE.read_bytes()})


class FakeFetcher:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def get(self, url, *, max_bytes, etag=None, last_modified=None, headers=None):
        self.calls.append((url, etag, last_modified))
        r = self.responses.pop(0)
        if isinstance(r, Exception):
            raise r
        return r


def test_parse_starshield_fixture():
    text = mccants.read_zip(fixture_zip())
    entries = mccants.parse_starshield(text)
    assert [l1[2:7].strip() for _, l1, _ in entries] == ["59814", "99238", "99275", "A0658"]
    assert all("\r" not in part for e in entries for part in e)


def test_read_zip_rules():
    assert "Canyon 2" in mccants.read_zip(fixture_zip())
    with pytest.raises(SourceFormatError):
        mccants.read_zip(make_zip({"classfd.tle": b"a", "other.txt": b"b"}))
    with pytest.raises(SourceFormatError):
        mccants.read_zip(make_zip({"classfd.tle": b"x" * 100}), max_uncompressed=50)
    with pytest.raises(SourceFormatError):
        mccants.read_zip(make_zip({"wrong.tle": b"a"}))
    with pytest.raises(SourceFormatError):
        mccants.read_zip(b"this is not a zip")


def es(label, line1, line2, seen):
    return ElementSet(label, "StarSh", line1, line2, seen)


def test_set_store_dedupes_and_sorts(tmp_path):
    entries = mccants.parse_starshield(mccants.read_zip(fixture_zip()))
    store = SetStore(tmp_path)
    late, early = NOW, NOW - timedelta(days=1)
    assert store.add(es("99275", entries[2][1], entries[2][2], late))
    assert store.add(es("59814", entries[0][1], entries[0][2], early))
    assert not store.add(es("59814", entries[0][1], entries[0][2], late))
    assert [s.label for s in store.all()] == ["59814", "99275"]
    store.save()
    again = SetStore(tmp_path)
    assert [(s.label, s.first_seen) for s in again.all()] == [("59814", early), ("99275", late)]
    path = tmp_path / "mccants" / "sets.jsonl"
    assert path.read_text().endswith("\n")
    assert '"first_seen":"' + iso(early) + '"' in path.read_text()


def test_collect_200_then_304(tmp_path):
    f = FakeFetcher([Fetched(200, fixture_zip(), '"e1"', "Mon, 01 Dec 2026 00:00:00 GMT"),
                     Fetched(304, None, None, None)])
    sets, src = SetStore(tmp_path), Sources(tmp_path)
    assert mccants.collect(f, sets, src, NOW) == 4
    assert len(sets.all()) == 4
    assert all(s.first_seen == NOW for s in sets.all())
    later = NOW + timedelta(hours=2)
    assert mccants.collect(f, sets, src, later) == 0
    assert f.calls[0][0] == MCCANTS_ZIP
    assert f.calls[1][1:] == ('"e1"', "Mon, 01 Dec 2026 00:00:00 GMT")
    assert src.get("mccants")["last_ok"] == iso(later)
    assert src.get("mccants")["etag"] == '"e1"'


def _after_good_fetch(tmp_path, second):
    """Collect the fixture (4 StarSh labels), then `second` two hours later: (sets file before and
    after, Sources, return value of the second collect)."""
    f = FakeFetcher([Fetched(200, fixture_zip(), '"e1"', "Mon, 01 Dec 2026 00:00:00 GMT"), second])
    sets, src = SetStore(tmp_path), Sources(tmp_path)
    assert mccants.collect(f, sets, src, NOW) == 4
    assert src.get("mccants")["labels"] == 4
    sets.save()
    path = tmp_path / "mccants" / "sets.jsonl"
    before = path.read_bytes()
    n = mccants.collect(f, sets, src, NOW + timedelta(hours=2))
    sets.save()
    return before, path.read_bytes(), src, n


def _assert_failed_closed(before, after, src, n):
    assert n == 0 and after == before
    assert src.get("mccants")["last_ok"] == iso(NOW)
    assert src.get("mccants")["etag"] == '"e1"'
    assert src.get("mccants")["labels"] == 4


def test_file_without_starshield_entries_fails_closed(tmp_path):
    renamed = FIXTURE.read_bytes().replace(b"StarSh", b"SS")       # McCants renames his tag
    _assert_failed_closed(*_after_good_fetch(
        tmp_path, Fetched(200, make_zip({"classfd.tle": renamed}), '"e2"', None)))


def test_file_with_under_half_the_previous_labels_fails_closed(tmp_path):
    lines = FIXTURE.read_text().splitlines()
    usa354 = "\n".join(lines[3:6]) + "\n"                           # 1 label of the previous 4
    _assert_failed_closed(*_after_good_fetch(
        tmp_path, Fetched(200, make_zip({"classfd.tle": usa354.encode()}), '"e2"', None)))


def test_file_with_half_the_previous_labels_is_accepted(tmp_path):
    lines = FIXTURE.read_text().splitlines()
    two = "\n".join(lines[3:9]) + "\n"                              # USA 354 and 99238, both known
    _, _, src, n = _after_good_fetch(
        tmp_path, Fetched(200, make_zip({"classfd.tle": two.encode()}), '"e2"', None))
    assert n == 0
    assert src.get("mccants")["last_ok"] == iso(NOW + timedelta(hours=2))
    assert src.get("mccants")["etag"] == '"e2"' and src.get("mccants")["labels"] == 2


def test_corrupt_zip_keeps_previous_state(tmp_path):
    f = FakeFetcher([Fetched(200, fixture_zip(), '"e1"', None),
                     Fetched(200, b"garbage", '"e2"', None),
                     FetchError("down")])
    sets, src = SetStore(tmp_path), Sources(tmp_path)
    mccants.collect(f, sets, src, NOW)
    sets.save()
    path = tmp_path / "mccants" / "sets.jsonl"
    before = path.read_bytes()
    ok = src.get("mccants")["last_ok"]
    for k in (1, 2):
        assert mccants.collect(f, sets, src, NOW + timedelta(hours=2 * k)) == 0
        sets.save()
        assert path.read_bytes() == before
        assert src.get("mccants")["last_ok"] == ok
        assert src.get("mccants")["etag"] == '"e1"'
