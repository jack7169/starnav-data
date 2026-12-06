"""Build the full Starlink element list from CelesTrak's CSV (OMM) format."""
import io

from sgp4 import omm
from sgp4.api import Satrec

from pipeline.fetch import SourceFormatError
from pipeline.tleformat import export_lines


def entries_from_csv(text: str) -> list[dict]:
    if not text.startswith("OBJECT_NAME,"):
        raise SourceFormatError("Starlink CSV: unexpected first line")
    try:
        rows = list(omm.parse_csv(io.StringIO(text)))
        if not rows:
            raise SourceFormatError("Starlink CSV: no rows")
        entries = []
        for row in rows:
            sat = Satrec()
            omm.initialize(sat, row)
            catnum = int(row["NORAD_CAT_ID"])
            line1, line2 = export_lines(sat, catnum, sat.intldesg)
            entries.append((catnum, {"name": row["OBJECT_NAME"], "line1": line1, "line2": line2}))
    except (TypeError, ValueError, KeyError, AssertionError) as exc:
        raise SourceFormatError(f"Starlink CSV: bad row ({type(exc).__name__}: {exc})") from exc
    entries.sort(key=lambda t: t[0])
    return [e for _, e in entries]
