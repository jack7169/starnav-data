from datetime import datetime, timedelta

from pipeline import history, seesat
from pipeline.config import MIRROR_REPO, SEESAT_BASE, UTC
from pipeline.fetch import Fetched, FetchError
from pipeline.store import SightingStore, Sources

L1 = "61651 24 192H   9926 G 20261102174109155 17 25 0741097+851746 37 S"
L2 = "37162 10 046A   3983 G 20261102022654695 17 15 1609500+674743"
NOW = datetime(2026, 11, 15, 12, tzinfo=UTC)          # the backfill's clock, injected


class PrefixFetcher:
    """Serves the first page whose key is a prefix of the url (the API urls carry date query strings)."""

    def __init__(self, pages):
        self.pages = pages

    def get(self, url, *, max_bytes, etag=None, last_modified=None, headers=None):
        for key, body in self.pages.items():
            if url.startswith(key):
                return Fetched(200, body, None, None)
        raise FetchError(url)


def _backfill(tmp_path, until):
    commits = f"https://api.github.com/repos/{MIRROR_REPO}/commits?path="
    body = f'<pre id="body">\n{L1}\n{L2}\n</pre>'  # no Date header at all
    f = PrefixFetcher({
        commits + "tle/classfd.tle": b"[]",
        commits + "tle/satcat.csv": b"[]",
        f"{SEESAT_BASE}/Nov-2026/0000.html": body.encode(),
        f"{SEESAT_BASE}/Nov-2026/": b'<a href="0000.html">m</a>',
    })
    return history.backfill(tmp_path, f, datetime(2026, 11, 1, tzinfo=UTC), until, now=NOW)


def test_undated_message_is_kept_at_fetch_time_and_marked_seen(tmp_path):
    counts = _backfill(tmp_path, NOW + timedelta(days=1))
    assert counts["sightings"] == 2
    assert [r.posted for r in SightingStore(tmp_path).all()] == [NOW, NOW]
    assert Sources(tmp_path).seen("Nov-2026") == {0}


def test_undated_message_after_until_is_dropped_but_seen(tmp_path):
    counts = _backfill(tmp_path, NOW - timedelta(days=1))
    assert counts["sightings"] == 0
    assert SightingStore(tmp_path).all() == []
    assert Sources(tmp_path).seen("Nov-2026") == {0}


def test_message_that_raises_is_skipped_unseen_and_the_rest_kept(tmp_path, monkeypatch, capsys):
    commits = f"https://api.github.com/repos/{MIRROR_REPO}/commits?path="

    def dated(line):
        return (f'<span id="date">Date: Tue, 3 Nov 2026 09:34:14 +0000</span>'
                f'<pre id="body">\n{line}\n</pre>').encode()

    f = PrefixFetcher({
        commits + "tle/classfd.tle": b"[]",
        commits + "tle/satcat.csv": b"[]",
        f"{SEESAT_BASE}/Nov-2026/0000.html": dated(L1),
        f"{SEESAT_BASE}/Nov-2026/0001.html": dated(L2),
        f"{SEESAT_BASE}/Nov-2026/": b'<a href="0000.html">a</a><a href="0001.html">b</a>',
    })
    real = seesat.parse_message

    def parse(html):
        if L1 in html:
            raise RuntimeError("parser bug")
        return real(html)

    monkeypatch.setattr(seesat, "parse_message", parse)
    counts = history.backfill(tmp_path, f, datetime(2026, 11, 1, tzinfo=UTC),
                              datetime(2026, 11, 30, tzinfo=UTC))
    assert counts["skipped_messages"] == ["Nov-2026/0000"]
    assert [r.line for r in SightingStore(tmp_path).all()] == [L2]
    assert Sources(tmp_path).seen("Nov-2026") == {1}
    assert "Nov-2026/0000" in capsys.readouterr().err


class CountingFetcher(PrefixFetcher):
    def __init__(self, pages):
        super().__init__(pages)
        self.urls = []

    def get(self, url, **kw):
        self.urls.append(url)
        return super().get(url, **kw)


def _three_messages():
    commits = f"https://api.github.com/repos/{MIRROR_REPO}/commits?path="
    lines = {0: L1, 1: L2, 2: "73333 24 192H   9926 G 20261102174109155 17 25 0741097+851746 37 S"}
    pages = {commits + "tle/classfd.tle": b"[]", commits + "tle/satcat.csv": b"[]",
             }
    for n, line in lines.items():
        pages[f"{SEESAT_BASE}/Nov-2026/{n:04d}.html"] = (
            f'<span id="date">Date: Tue, 3 Nov 2026 09:34:14 +0000</span>'
            f'<pre id="body">\n{line}\n</pre>').encode()
    # last: PrefixFetcher serves the first key that prefixes the url, and the month url prefixes them all
    pages[f"{SEESAT_BASE}/Nov-2026/"] = b"".join(b'<a href="%04d.html">m</a>' % n for n in lines)
    return pages


def _run(tmp_path, f):
    return history.backfill(tmp_path, f, datetime(2026, 11, 1, tzinfo=UTC), datetime(2026, 11, 30, tzinfo=UTC))


def test_second_backfill_fetches_the_index_but_no_message_already_seen(tmp_path):
    first, second = CountingFetcher(_three_messages()), CountingFetcher(_three_messages())
    _run(tmp_path, first)
    stored = [r.line for r in SightingStore(tmp_path).all()]
    assert len(stored) == 3 and sum(u.endswith(".html") for u in first.urls) == 3
    counts = _run(tmp_path, second)
    assert f"{SEESAT_BASE}/Nov-2026/" in second.urls
    assert not [u for u in second.urls if u.endswith(".html")]
    assert counts["messages"] == 0 and counts["sightings"] == 0
    assert [r.line for r in SightingStore(tmp_path).all()] == stored


def test_message_that_failed_in_the_first_run_is_fetched_again(tmp_path, monkeypatch):
    real = seesat.parse_message
    monkeypatch.setattr(seesat, "parse_message",
                        lambda html: (_ for _ in ()).throw(RuntimeError("bug")) if L1 in html else real(html))
    _run(tmp_path, CountingFetcher(_three_messages()))
    assert Sources(tmp_path).seen("Nov-2026") == {1, 2}
    monkeypatch.setattr(seesat, "parse_message", real)
    second = CountingFetcher(_three_messages())
    counts = _run(tmp_path, second)
    assert [u for u in second.urls if u.endswith(".html")] == [f"{SEESAT_BASE}/Nov-2026/0000.html"]
    assert counts["messages"] == 1 and counts["skipped_messages"] == []
    assert len(SightingStore(tmp_path).all()) == 3
