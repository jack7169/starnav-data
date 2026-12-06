"""Mike McCants' classified-satellite element sets: keep every distinct Starshield set."""
import io
import sys
import zipfile
import zlib

from sgp4.api import Satrec

from pipeline.config import MAX_BYTES, MCCANTS_MAX_UNCOMPRESSED, MCCANTS_ZIP
from pipeline.fetch import FetchError, SourceFormatError
from pipeline.model import ElementSet

_MEMBER = "classfd.tle"


def read_zip(data: bytes, max_uncompressed: int = MCCANTS_MAX_UNCOMPRESSED) -> str:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            infos = z.infolist()
            if len(infos) != 1 or infos[0].filename != _MEMBER:
                raise SourceFormatError(f"classfd.zip must hold exactly one member named {_MEMBER}")
            if infos[0].file_size > max_uncompressed:
                raise SourceFormatError("classfd.tle exceeds the size limit")
            with z.open(infos[0]) as f:
                raw = f.read(max_uncompressed + 1)
    except (zipfile.BadZipFile, zlib.error, EOFError, RuntimeError, NotImplementedError) as exc:
        raise SourceFormatError(f"classfd.zip is unreadable: {exc}") from exc
    if len(raw) > max_uncompressed:
        raise SourceFormatError("classfd.tle exceeds the size limit")
    return raw.decode("latin-1")


def parse_starshield(text: str) -> list[tuple[str, str, str]]:
    lines = [ln.rstrip("\r\n").rstrip() for ln in text.splitlines()]
    out = []
    for i in range(len(lines) - 2):
        name, l1, l2 = lines[i], lines[i + 1], lines[i + 2]
        if "starsh" not in name.lower() or not (l1.startswith("1 ") and l2.startswith("2 ")):
            continue
        try:
            sat = Satrec.twoline2rv(l1, l2)
        except (ValueError, TypeError):
            continue
        if sat.error:
            continue
        out.append((name.strip(), l1, l2))
    return out


def label_count(entries: list[tuple[str, str, str]]) -> int:
    """Distinct catalogue-number labels among parsed Starshield entries."""
    return len({l1[2:7].strip() for _, l1, _ in entries})


def collect(fetcher, sets, sources, now) -> int:
    sources.mark_attempt("mccants", now)
    prev = sources.get("mccants")
    try:
        res = fetcher.get(MCCANTS_ZIP, max_bytes=MAX_BYTES["zip"],
                          etag=prev.get("etag"), last_modified=prev.get("last_modified"))
        if res.status == 304 or res.body is None:
            sources.mark_ok("mccants", now)
            return 0
        entries = parse_starshield(read_zip(res.body))
        # A file that lost its StarSh tag or most of its labels means his format changed.
        labels, before = label_count(entries), prev.get("labels", 0)
        if labels == 0:
            raise SourceFormatError("classfd.tle holds no StarSh entries")
        if labels < before / 2:
            raise SourceFormatError(f"classfd.tle holds {labels} StarSh labels, fewer than half "
                                    f"the {before} of the last good fetch")
    except (FetchError, SourceFormatError) as exc:
        print(f"mccants: {exc}", file=sys.stderr)
        return 0
    new = 0
    for name, l1, l2 in entries:
        new += sets.add(ElementSet(l1[2:7].strip(),
                                   name, l1, l2, now))
    sources.mark_ok("mccants", now, etag=res.etag, last_modified=res.last_modified, labels=labels)
    return new
