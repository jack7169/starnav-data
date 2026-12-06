"""TLE writing toolkit: checksums, Alpha-5 catalogue numbers, shifted/redated element sets."""
import math
from datetime import datetime, timedelta

from sgp4.api import WGS72, Satrec
from sgp4.exporter import export_tle

from pipeline.config import UTC

_ALPHA = "ABCDEFGHJKLMNPQRSTUVWXYZ"          # A-Z without I and O
_EPOCH_1949 = 2433281.5                      # JD of 1949-12-31 00:00 UTC
_TWO_PI = 2 * math.pi


def checksum(line: str) -> int:
    return sum(int(c) if c.isdigit() else 1 if c == "-" else 0 for c in line[:68]) % 10


def alpha5(n: int) -> str:
    if 0 <= n < 100000:
        return f"{n:05d}"
    if 100000 <= n < 340000:
        return _ALPHA[n // 10000 - 10] + f"{n % 10000:04d}"
    raise ValueError(f"catalogue number out of range: {n}")


def parse_catnum(field: str) -> int:
    field = field.strip()
    if field[:1].isalpha():
        return (_ALPHA.index(field[0].upper()) + 10) * 10000 + int(field[1:])
    return int(field)


def tle_epoch(line1: str) -> datetime:
    yy = int(line1[18:20])
    year = 2000 + yy if yy < 57 else 1900 + yy
    day = float(line1[20:32])
    return datetime(year, 1, 1, tzinfo=UTC) + timedelta(microseconds=round((day - 1.0) * 86400e6))


def _epoch_days(sat: Satrec) -> float:
    return sat.jdsatepoch + sat.jdsatepochF - _EPOCH_1949


def shifted_satrec(sat: Satrec, shift_s: float, redate_to: datetime | None = None) -> Satrec:
    """Satellite that sits where `sat` sits `shift_s` seconds later."""
    epoch = _epoch_days(sat) - shift_s / 86400.0
    mo, argpo, nodeo = sat.mo, sat.argpo, sat.nodeo
    if redate_to is not None and sat.ndot == 0 and sat.nddot == 0 and sat.bstar == 0:
        target = (redate_to.astimezone(UTC) - datetime(1949, 12, 31, tzinfo=UTC)).total_seconds() / 86400.0
        minutes = (target - epoch) * 1440.0
        mo = (mo + sat.mdot * minutes) % _TWO_PI
        argpo = (argpo + sat.argpdot * minutes) % _TWO_PI
        nodeo = (nodeo + sat.nodedot * minutes) % _TWO_PI
        epoch = target
    out = Satrec()
    out.sgp4init(WGS72, "i", sat.satnum, epoch, sat.bstar, sat.ndot, sat.nddot,
                 sat.ecco, argpo, sat.inclo, mo, sat.no_kozai, nodeo)
    out.intldesg = sat.intldesg
    out.classification = "U"
    out.elnum = 999
    out.revnum = sat.revnum
    return out


def export_lines(sat: Satrec, catnum: int, intl: str) -> tuple[str, str]:
    """Export `sat` as two TLE lines carrying `catnum` (Alpha-5) and international designator `intl`."""
    sat.intldesg = intl
    l1, l2 = export_tle(sat)
    field = alpha5(catnum)
    l1 = l1[:2] + field + l1[7:68]
    l2 = l2[:2] + field + l2[7:68]
    l1 += str(checksum(l1))
    l2 += str(checksum(l2))
    assert len(l1) == 69 and len(l2) == 69, (l1, l2)
    assert checksum(l1) == int(l1[68]) and checksum(l2) == int(l2[68])
    return l1, l2
