"""Element lists from a CelesTrak group in CSV (OMM) format, with TLE lines written locally."""
import io

from sgp4 import omm
from sgp4.api import Satrec

from pipeline.fetch import SourceFormatError
from pipeline.tleformat import export_lines


def entries_from_csv(text: str, what: str) -> list[dict]:
    """{name, line1, line2} per row, sorted by catalogue number (alpha-5 above 99,999). `what` names
    the group in errors."""
    if not text.startswith("OBJECT_NAME,"):
        raise SourceFormatError(f"{what} CSV: unexpected first line")
    try:
        rows = list(omm.parse_csv(io.StringIO(text)))
        if not rows:
            raise SourceFormatError(f"{what} CSV: no rows")
        entries = []
        for row in rows:
            sat = Satrec()
            omm.initialize(sat, row)
            catnum = int(row["NORAD_CAT_ID"])
            line1, line2 = export_lines(sat, catnum, sat.intldesg)
            entries.append((catnum, {"name": row["OBJECT_NAME"], "line1": line1, "line2": line2}))
    except (TypeError, ValueError, KeyError, AssertionError) as exc:
        raise SourceFormatError(f"{what} CSV: bad row ({type(exc).__name__}: {exc})") from exc
    entries.sort(key=lambda t: t[0])
    return [e for _, e in entries]
