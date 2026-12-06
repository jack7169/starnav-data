"""IOD-format sighting lines: find them in text, parse them into positions."""
import html
import re
from datetime import datetime

from pipeline.config import OBS_AFTER_POST_TOLERANCE, UTC
from pipeline.model import Sighting

_IOD_RE = re.compile(r"^(\d{5}|[A-Z]\d{4}) \d\d \d{3}[A-Z ]{3} \d{4} [A-Z ] \d{17} \d\d \d\d \S{14}")
_TAG_RE = re.compile(r"<[^>]*>")


def find_iod_lines(text: str) -> list[str]:
    text = html.unescape(_TAG_RE.sub("", text))
    return [ln.rstrip() for ln in text.splitlines() if _IOD_RE.match(ln)]


def _angles(fmt: str, field: str) -> tuple[float, float] | None:
    ra, sign, dec = field[:7], field[7], field[8:]
    if sign not in "+-" or not (ra + dec).isdigit():
        return None
    if fmt in ("1", "7"):      # HHMMSSs
        ra_deg = (int(ra[0:2]) + int(ra[2:4]) / 60 + int(ra[4:7]) / 10 / 3600) * 15
    elif fmt in ("2", "3"):    # HHMMmmm
        ra_deg = (int(ra[0:2]) + int(ra[2:7]) / 1000 / 60) * 15
    else:
        return None
    if fmt in ("1",):          # DDMMSS
        dec_deg = int(dec[0:2]) + int(dec[2:4]) / 60 + int(dec[4:6]) / 3600
    elif fmt == "2":           # DDMMmm
        dec_deg = int(dec[0:2]) + int(dec[2:6]) / 100 / 60
    else:                      # DDdddd
        dec_deg = int(dec[0:2]) + int(dec[2:6]) / 10000
    return ra_deg, -dec_deg if sign == "-" else dec_deg


def parse_iod_line(line: str, posted: datetime) -> Sighting | None:
    if len(line) < 61 or not _IOD_RE.match(line):
        return None
    fmt, epoch = line[44], line[45]
    if epoch != "5" or fmt not in "1237":
        return None
    try:
        t = line[23:40]
        obs = datetime(int(t[0:4]), int(t[4:6]), int(t[6:8]), int(t[8:10]), int(t[10:12]),
                       int(t[12:14]), int(t[14:17]) * 1000, tzinfo=UTC)
        ang = _angles(fmt, line[47:61])
    except ValueError:
        return None
    if ang is None or obs > posted + OBS_AFTER_POST_TOLERANCE:
        return None
    ra, dec = ang
    if not (0 <= ra < 360 and -90 <= dec <= 90):
        return None
    return Sighting(line[0:5], line[16:20], obs, ra, dec, posted, line)
