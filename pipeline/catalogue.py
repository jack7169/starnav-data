"""CelesTrak SATCAT rows (period, inclination, decay) for the Starshield satellites we hold."""
import csv
import io
import sys
from datetime import date, datetime

from pipeline.config import CELESTRAK_SATCAT_CSV, MAX_BYTES, SATCAT_REFRESH
from pipeline.fetch import FetchError, SourceFormatError
from pipeline.jsonio import parse_iso
from pipeline.model import CatalogueRow
from pipeline.tleformat import parse_catnum


def _float(s):
    s = (s or "").strip()
    return float(s) if s else None


def rows_from_csv(text: str, norads: set[int], seen: datetime) -> list[CatalogueRow]:
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames or "NORAD_CAT_ID" not in reader.fieldnames:
        raise SourceFormatError("SATCAT header lacks NORAD_CAT_ID")
    rows = []
    for rec in reader:
        try:
            norad = int((rec.get("NORAD_CAT_ID") or "").strip())
        except ValueError:
            continue
        if norad not in norads:
            continue
        try:
            decay = (rec.get("DECAY_DATE") or "").strip()
            rows.append(CatalogueRow(norad, (rec.get("OBJECT_NAME") or "").strip(),
                                     _float(rec.get("PERIOD")), _float(rec.get("INCLINATION")),
                                     date.fromisoformat(decay) if decay else None, seen))
        except ValueError as exc:     # a value we need is there but unreadable: the format changed
            raise SourceFormatError(f"SATCAT row {norad}: unreadable value ({exc})") from exc
    return rows


def _wanted(sets) -> set[int]:
    nums = {parse_catnum(s.label) for s in sets.all()}
    return {n for n in nums if n < 80000 or n >= 100000}


def collect(fetcher, catalogue, sets, sources, now) -> int:
    prev = sources.get("satcat")
    last_attempt = prev.get("last_attempt")
    if last_attempt and now - parse_iso(last_attempt) < SATCAT_REFRESH:
        return 0           # at most one request per refresh period, whether the last one worked or not
    norads = _wanted(sets)
    if not norads:
        return 0
    sources.mark_attempt("satcat", now)
    try:
        res = fetcher.get(CELESTRAK_SATCAT_CSV, max_bytes=MAX_BYTES["csv"],
                          etag=prev.get("etag"), last_modified=prev.get("last_modified"))
        if res.status == 304:
            sources.mark_ok("satcat", now)           # unchanged since the last fetch
            return 0
        if res.body is None:
            raise SourceFormatError("SATCAT: no body")
        rows = rows_from_csv(res.body.decode("utf-8", errors="replace"), norads, now)
    except (FetchError, SourceFormatError) as exc:
        print(f"satcat: {exc}", file=sys.stderr)
        return 0
    new = sum(catalogue.add(r) for r in rows)
    sources.mark_ok("satcat", now, etag=res.etag, last_modified=res.last_modified)
    return new
