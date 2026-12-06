"""Backfill the raw stores from public history: mirror commits and the SeeSat-L archive.

Used by the replay fixture builder and by the first-run bootstrap. Every request goes through
the Fetcher, one per second.
"""
import json
import os
import sys
from datetime import date, datetime
from pathlib import Path

from pipeline import catalogue, mccants, seesat
from pipeline.config import MAX_BYTES, MIRROR_REPO, SEESAT_BASE, UTC
from pipeline.fetch import SourceFormatError
from pipeline.jsonio import iso, parse_iso
from pipeline.model import ElementSet, RawSighting
from pipeline.store import CatalogueStore, SetStore, SightingStore, Sources
from pipeline.tleformat import parse_catnum

_MAX_SKIPPED_MESSAGES = 10


def _auth_headers() -> dict | None:
    token = os.environ.get("GITHUB_TOKEN")
    return {"Authorization": f"Bearer {token}"} if token else None


def mirror_commits(fetcher, path: str, until: datetime, since: datetime | None = None
                   ) -> list[tuple[str, datetime]]:
    """(sha, author date) of the commits touching `path`, oldest first, none after `until`."""
    out: list[tuple[str, datetime]] = []
    page = 1
    while True:
        url = (f"https://api.github.com/repos/{MIRROR_REPO}/commits?path={path}&per_page=100"
               f"&page={page}&until={iso(until)}")
        if since is not None:
            url += f"&since={iso(since)}"
        res = fetcher.get(url, max_bytes=MAX_BYTES["api"], headers=_auth_headers())
        try:
            rows = json.loads((res.body or b"").decode("utf-8"))
            page_out = [(r["sha"], parse_iso(r["commit"]["author"]["date"])) for r in rows]
        except (ValueError, KeyError, TypeError) as exc:
            raise SourceFormatError(f"unexpected commit list for {path}: {exc}") from exc
        out += page_out
        if len(rows) < 100:
            break
        page += 1
    return sorted((c for c in out if c[1] <= until), key=lambda c: (c[1], c[0]))


def _raw(fetcher, sha: str, path: str) -> str:
    url = f"https://raw.githubusercontent.com/{MIRROR_REPO}/{sha}/{path}"
    res = fetcher.get(url, max_bytes=MAX_BYTES["csv"])
    return (res.body or b"").decode("utf-8", errors="replace")


def _months(since: datetime, until: datetime) -> list[date]:
    y, m, out = since.year, since.month, []
    while (y, m) <= (until.year, until.month):
        out.append(date(y, m, 1))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def backfill(state_dir, fetcher, since: datetime, until: datetime, *,
             now: datetime | None = None) -> dict:
    """Fill the raw stores from public history between since and until. A message without a
    readable date is taken as posted at `now` (default: the clock when it is fetched)."""
    state = Path(state_dir)
    state.mkdir(parents=True, exist_ok=True)
    sets, sightings, cat, sources = SetStore(state), SightingStore(state), CatalogueStore(state), Sources(state)
    counts: dict = {"classfd_commits": 0, "sets": 0, "months": 0, "messages": 0, "sightings": 0,
                    "skipped_messages": [], "catalogue_rows": 0, "satcat_commit": None}

    commits = mirror_commits(fetcher, "tle/classfd.tle", until, since)
    counts["classfd_commits"] = len(commits)
    labels = 0
    for sha, when in commits:
        entries = mccants.parse_starshield(_raw(fetcher, sha, "tle/classfd.tle"))
        for name, l1, l2 in entries:
            counts["sets"] += sets.add(ElementSet(l1[2:7].strip(), name, l1, l2, when))
        labels = mccants.label_count(entries)
    sets.save()
    if commits:
        counts["first_classfd"], counts["last_classfd"] = commits[0][0], commits[-1][0]
        # the mirror's last file stands for the last good fetch: the live collector compares with it
        sources.mark_ok("mccants", commits[-1][1], labels=labels)

    for month_start in _months(since, until):
        month = seesat.month_name(month_start)
        nums = seesat.index_messages(seesat._page(fetcher, f"{SEESAT_BASE}/{month}/"))
        counts["months"] += 1
        done = sources.seen(month)   # a rerun after a failed bootstrap must not re-crawl these
        for n in nums:
            if n in done:
                continue
            msg = f"{month}/{n:04d}"
            try:
                posted, lines = seesat.parse_message(seesat._page(fetcher, f"{SEESAT_BASE}/{msg}.html"))
                posted = posted or now or datetime.now(UTC)  # as seesat.collect does: an unreadable date is not a reason to lose sightings
                if posted <= until:
                    for line in lines:
                        counts["sightings"] += sightings.add(RawSighting(line, posted, msg))
            except Exception as exc:  # one message must never stop the others; it stays unseen
                counts["skipped_messages"].append(msg)
                print(f"backfill: {msg} skipped, not marked seen: {exc}", file=sys.stderr)
                if len(counts["skipped_messages"]) > _MAX_SKIPPED_MESSAGES:
                    raise
                continue
            counts["messages"] += 1
            sources.add_seen(month, n)   # only after its lines are in the store
    sightings.save()
    sources.mark_ok("seesat", until)

    norads = {n for n in (parse_catnum(s.label) for s in sets.all()) if n < 80000 or n >= 100000}
    sat_commits = _last_commit(fetcher, "tle/satcat.csv", until)
    if sat_commits and norads:
        sha, when = sat_commits
        counts["satcat_commit"] = sha
        rows = catalogue.rows_from_csv(_raw(fetcher, sha, "tle/satcat.csv"), norads, when)
        counts["catalogue_rows"] = sum(cat.add(r) for r in rows)
        sources.mark_ok("satcat", when)
    cat.save()
    sources.save()
    return counts


def _last_commit(fetcher, path: str, until: datetime):
    """Newest commit of `path` by `until`: the first page of the newest-first listing suffices."""
    url = (f"https://api.github.com/repos/{MIRROR_REPO}/commits?path={path}&per_page=1"
           f"&until={iso(until)}")
    res = fetcher.get(url, max_bytes=MAX_BYTES["api"], headers=_auth_headers())
    try:
        rows = json.loads((res.body or b"").decode("utf-8"))
        return (rows[0]["sha"], parse_iso(rows[0]["commit"]["author"]["date"])) if rows else None
    except (ValueError, KeyError, TypeError, IndexError) as exc:
        raise SourceFormatError(f"unexpected commit list for {path}: {exc}") from exc
