"""SeeSat-L archive: month indexes, message pages, and the collector."""
import re
import sys
from datetime import date, datetime
from email.utils import parsedate_to_datetime

from pipeline.config import (MAX_BYTES, MAX_MESSAGES_PER_RUN, SEESAT_BASE, SEESAT_MAX_MONTHS_BACK,
                             SEESAT_PREVIOUS_MONTH_DAYS, UTC)
from pipeline.fetch import FetchError, SourceFormatError
from pipeline.iod import find_iod_lines
from pipeline.jsonio import parse_iso
from pipeline.model import RawSighting

_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
_HREF_RE = re.compile(r'href="(\d{4})\.html"')
_DATE_RE = re.compile(r'<span id="date">(.*?)</span>', re.S)
_BODY_RE = re.compile(r'<pre id="body">(.*?)</pre>', re.S)
# hypermail 2.4.0 writes a month index's message count in its navigation bar, as in
# https://www.satobs.org/seesat/Dec-2026/ on 2026-12-05:
#   <a href="#first" title="jump to messages list" tabindex="1">5 messages</a>
# An index that links no message is accepted only when that count reads 0.
_EMPTY_INDEX_RE = re.compile(r'<a href="#first"[^>]*>\s*0 messages\s*</a>')


def month_name(d: date) -> str:
    return f"{_MONTHS[d.month - 1]}-{d.year}"


def months_to_check(now: datetime, last_ok: datetime | None = None) -> list[str]:
    """Month archives to read, newest first: the current month; the previous one during the first
    SEESAT_PREVIOUS_MONTH_DAYS days of a month; and every month back to that of the last
    successful run, so an outage across a month boundary loses nothing. At most
    SEESAT_MAX_MONTHS_BACK months back."""
    back = 1 if now.day <= SEESAT_PREVIOUS_MONTH_DAYS else 0
    if last_ok is not None:
        back = max(back, (now.year - last_ok.year) * 12 + now.month - last_ok.month)
    names = []
    for k in range(min(back, SEESAT_MAX_MONTHS_BACK) + 1):
        y, m = divmod(now.year * 12 + now.month - 1 - k, 12)
        names.append(month_name(date(y, m + 1, 1)))
    return names


def index_messages(html: str) -> list[int]:
    nums = sorted({int(n) for n in _HREF_RE.findall(html)})
    if not nums and not _EMPTY_INDEX_RE.search(html):
        raise SourceFormatError("month index links no messages and does not say it is empty")
    return nums


def parse_message(html: str) -> tuple[datetime | None, list[str]]:
    """(posted time, IOD lines) of a message page. The time is None when the Date header is
    missing, unreadable or out of range; a bad date never raises. A page without the message
    body block raises SourceFormatError: the archive's layout has changed."""
    posted = None
    m = _DATE_RE.search(html)
    if m:
        text = re.sub(r"<[^>]*>", "", m.group(1)).strip()
        text = text.split(":", 1)[1].strip() if text.startswith("Date:") else text
        try:
            dt = parsedate_to_datetime(text)
            posted = dt.astimezone(UTC) if dt.tzinfo else dt.replace(tzinfo=UTC)
        except Exception:  # unparseable, or out of datetime's range (OverflowError)
            posted = None
    b = _BODY_RE.search(html)
    if b is None:
        raise SourceFormatError('message page has no <pre id="body"> block')
    return posted, find_iod_lines(b.group(1))


def _page(fetcher, url: str) -> str:
    res = fetcher.get(url, max_bytes=MAX_BYTES["page"])
    if res.body is None:
        raise SourceFormatError(f"{url}: no body")
    return res.body.decode("utf-8", errors="replace")


def collect(fetcher, sightings, sources, now, *, max_messages=MAX_MESSAGES_PER_RUN) -> int:
    last_ok = sources.get("seesat").get("last_ok")
    sources.mark_attempt("seesat", now)
    ok = True
    todo: list[tuple[str, int]] = []
    for month in reversed(months_to_check(now, parse_iso(last_ok) if last_ok else None)):
        try:
            nums = index_messages(_page(fetcher, f"{SEESAT_BASE}/{month}/"))
        except (FetchError, SourceFormatError) as exc:
            print(f"seesat: {month} index: {exc}", file=sys.stderr)
            ok = False
            continue
        seen = sources.seen(month)
        todo += [(month, n) for n in nums if n not in seen]
    new = 0
    for month, n in todo[:max_messages]:
        msg = f"{month}/{n:04d}"
        try:
            posted, lines = parse_message(_page(fetcher, f"{SEESAT_BASE}/{msg}.html"))
            for line in lines:
                new += sightings.add(RawSighting(line, posted or now, msg))
        except Exception as exc:  # one message must never stop the others; it is retried next run
            print(f"seesat: {msg} skipped, not marked seen: {exc}", file=sys.stderr)
            ok = False
            continue
        sources.add_seen(month, n)   # only after its lines are in the store
    if ok:
        sources.mark_ok("seesat", now)
    return new
