from datetime import datetime, timedelta

import pytest

from pipeline import seesat
from pipeline.config import SEESAT_BASE, UTC
from pipeline.fetch import Fetched, FetchError, SourceFormatError
from pipeline.jsonio import iso
from pipeline.seesat import index_messages, months_to_check, parse_message
from pipeline.store import SightingStore, Sources

L1 = "61651 24 192H   9926 G 20261102174109155 17 25 0741097+851746 37 S"
L2 = "37162 10 046A   3983 G 20261102022654695 17 15 1609500+674743"
NOW = datetime(2026, 11, 20, tzinfo=UTC)


def page(body, date="Tue, 3 Nov 2026 09:34:14 +0100"):
    return (f'<span id="date"><dfn>Date</dfn>: {date}</span><br />'
            f'<pre id="body">\n{body}\n</pre>').encode()


class FakeFetcher:
    def __init__(self, pages):
        self.pages = pages
        self.calls = []

    def get(self, url, *, max_bytes, etag=None, last_modified=None, headers=None):
        self.calls.append(url)
        if url not in self.pages:
            raise FetchError(url)
        return Fetched(200, self.pages[url], None, None)


def index(n):
    return "".join(f'<a href="{i:04d}.html">m{i}</a>\n' for i in range(n)).encode()


def test_date_header_offset_converted_to_utc():
    posted, _ = parse_message(page("x").decode())
    assert posted == datetime(2026, 11, 3, 8, 34, 14, tzinfo=UTC)


def test_unreadable_date_is_none():
    assert parse_message('<pre id="body">' + L1 + "</pre>")[0] is None


def test_out_of_range_date_is_none():
    # parses, but converting it to UTC overflows datetime
    assert parse_message(page(L1, date="Fri, 31 Dec 9999 23:30:00 -0100").decode()) == (None, [L1])
    assert parse_message(page(L1, date="Fri, 31 Dec 2026 23:30:00 +99999999999999999999").decode())[0] is None


def test_message_that_raises_is_not_seen_and_does_not_block_the_rest(tmp_path, monkeypatch, capsys):
    f = FakeFetcher({f"{SEESAT_BASE}/Nov-2026/": index(2),
                     f"{SEESAT_BASE}/Nov-2026/0000.html": page(L1),
                     f"{SEESAT_BASE}/Nov-2026/0001.html": page(L2)})
    real = seesat.parse_message

    def parse(html):
        if L1 in html:
            raise RuntimeError("parser bug")
        return real(html)

    monkeypatch.setattr(seesat, "parse_message", parse)
    st, src = SightingStore(tmp_path), Sources(tmp_path)
    assert seesat.collect(f, st, src, NOW) == 1
    assert [r.line for r in st.all()] == [L2]
    assert src.seen("Nov-2026") == {1}
    assert src.get("seesat").get("last_ok") is None
    assert "Nov-2026/0000" in capsys.readouterr().err


def test_index_messages():
    html = '<a href="0000.html" accesskey="j" name="first" id="first">x</a> <a href="0001.html">y</a>'
    assert index_messages(html) == [0, 1]


# The navigation bar of a real hypermail month index (satobs.org, Dec-2026), with its count set to 0
EMPTY_INDEX = '<li><dfn><a href="#first" title="jump to messages list" tabindex="1">0 messages</a></dfn>'


def test_index_without_links_fails_unless_it_says_it_is_empty():
    assert index_messages(EMPTY_INDEX) == []
    for html in ("", "<html><body>Service unavailable</body></html>",
                 EMPTY_INDEX.replace(">0 messages", ">10 messages"),        # links in a new format
                 '<a href="#first">5 messages</a> <a href="msg00000.html">x</a>'):
        with pytest.raises(SourceFormatError):
            index_messages(html)


def _seeded_sources(tmp_path):
    src = Sources(tmp_path)
    src.mark_ok("seesat", NOW - timedelta(hours=2))
    src.add_seen("Nov-2026", 7)
    return src


def test_changed_index_stores_nothing_and_keeps_cursor_and_last_ok(tmp_path, capsys):
    f = FakeFetcher({f"{SEESAT_BASE}/Nov-2026/": b"<html><body>Service unavailable</body></html>",
                     f"{SEESAT_BASE}/Nov-2026/0000.html": page(L1)})
    st, src = SightingStore(tmp_path), _seeded_sources(tmp_path)
    assert seesat.collect(f, st, src, NOW) == 0
    assert st.all() == [] and src.seen("Nov-2026") == {7}
    assert src.get("seesat")["last_ok"] == iso(NOW - timedelta(hours=2))
    assert f.calls == [f"{SEESAT_BASE}/Nov-2026/"]
    assert "seesat: Nov-2026 index: month index links no messages" in capsys.readouterr().err


def test_message_without_body_block_fails_closed(tmp_path):
    changed = f'<span id="date">Date: Tue, 3 Nov 2026 09:34:14 +0000</span><pre class="msgbody">\n{L1}\n</pre>'
    with pytest.raises(SourceFormatError):
        parse_message(changed)
    f = FakeFetcher({f"{SEESAT_BASE}/Nov-2026/": index(1),
                     f"{SEESAT_BASE}/Nov-2026/0000.html": changed.encode()})
    st, src = SightingStore(tmp_path), _seeded_sources(tmp_path)
    assert seesat.collect(f, st, src, NOW) == 0
    assert st.all() == [] and src.seen("Nov-2026") == {7}
    assert src.get("seesat")["last_ok"] == iso(NOW - timedelta(hours=2))


def test_previous_month_checked_in_first_three_days():
    assert months_to_check(datetime(2026, 12, 2, tzinfo=UTC)) == ["Dec-2026", "Nov-2026"]
    assert months_to_check(datetime(2026, 12, 4, tzinfo=UTC)) == ["Dec-2026"]
    assert months_to_check(datetime(2027, 1, 1, tzinfo=UTC)) == ["Jan-2027", "Dec-2026"]


def test_months_back_to_the_last_successful_run():
    now = datetime(2026, 12, 15, tzinfo=UTC)
    assert months_to_check(now, datetime(2026, 10, 20, tzinfo=UTC)) == ["Dec-2026", "Nov-2026", "Oct-2026"]
    assert months_to_check(now, datetime(2026, 12, 15, 10, tzinfo=UTC)) == ["Dec-2026"]
    # the first days of a month still read the previous one, whatever last_ok says
    assert months_to_check(datetime(2027, 1, 2, tzinfo=UTC), datetime(2027, 1, 1, tzinfo=UTC)) == \
        ["Jan-2027", "Dec-2026"]


def test_months_back_capped_at_three():
    assert months_to_check(datetime(2027, 2, 10, tzinfo=UTC), datetime(2026, 6, 1, tzinfo=UTC)) == \
        ["Feb-2027", "Jan-2027", "Dec-2026", "Nov-2026"]


def test_collect_reads_every_month_since_the_last_success_oldest_first(tmp_path):
    src = Sources(tmp_path)
    src.mark_ok("seesat", datetime(2026, 9, 28, tzinfo=UTC))
    f = FakeFetcher({f"{SEESAT_BASE}/{m}-2026/": EMPTY_INDEX.encode() for m in ("Sep", "Oct", "Nov")})
    assert seesat.collect(f, SightingStore(tmp_path), src, NOW) == 0
    assert f.calls == [f"{SEESAT_BASE}/{m}-2026/" for m in ("Sep", "Oct", "Nov")]
    assert src.get("seesat")["last_ok"] == iso(NOW)


def test_quoted_and_reposted_lines_stored_once(tmp_path):
    body = f"{L1}\n{L2}\n> {L1}\n{L1}"
    f = FakeFetcher({f"{SEESAT_BASE}/Nov-2026/": index(1), f"{SEESAT_BASE}/Nov-2026/0000.html": page(body)})
    st, src = SightingStore(tmp_path), Sources(tmp_path)
    assert seesat.collect(f, st, src, NOW) == 2
    assert len(st.all()) == 2
    assert seesat.collect(f, st, src, NOW) == 0


def test_collect_limits_and_cursor(tmp_path):
    pages = {f"{SEESAT_BASE}/Nov-2026/": index(45)}
    for i in range(45):
        pages[f"{SEESAT_BASE}/Nov-2026/{i:04d}.html"] = page("none")
    f = FakeFetcher(pages)
    st, src = SightingStore(tmp_path), Sources(tmp_path)
    seesat.collect(f, st, src, NOW)
    msgs = [c for c in f.calls if not c.endswith("/")]
    assert len(msgs) == 40
    f.calls.clear()
    seesat.collect(f, st, src, NOW)
    msgs2 = [c for c in f.calls if not c.endswith("/")]
    assert len(msgs2) == 5
    assert not set(msgs) & set(msgs2)


def test_undated_message_marked_seen_with_now_as_posted(tmp_path):
    f = FakeFetcher({f"{SEESAT_BASE}/Nov-2026/": index(1),
                     f"{SEESAT_BASE}/Nov-2026/0000.html": f'<pre id="body">{L1}</pre>'.encode()})
    st, src = SightingStore(tmp_path), Sources(tmp_path)
    assert seesat.collect(f, st, src, NOW) == 1
    assert st.all()[0].posted == NOW and src.seen("Nov-2026") == {0}


def test_failed_index_keeps_state(tmp_path):
    src = Sources(tmp_path)
    src.save()
    before = (tmp_path / "sources.json").read_text()
    st = SightingStore(tmp_path)
    assert seesat.collect(FakeFetcher({}), st, src, NOW) == 0
    assert src.get("seesat").get("last_ok") is None and src.seen("Nov-2026") == set()
    assert (tmp_path / "sources.json").read_text() == before
