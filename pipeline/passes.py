"""Group parsed sightings into passes (one satellite crossing one station)."""
from collections import defaultdict
from collections.abc import Iterable

from pipeline.config import PASS_MAX_GAP, PASS_MIN_POSITIONS
from pipeline.model import Pass, Sighting


def _make(group: list[Sighting]) -> Pass:
    start, end = group[0].obs_time, group[-1].obs_time
    return Pass(id=f"{group[0].station}-{group[0].label}-{start:%Y%m%dT%H%M%S}",
                label=group[0].label, station=group[0].station, start=start, end=end,
                posted=max(s.posted for s in group), sightings=tuple(group))


def group_passes(sightings: Iterable[Sighting]) -> list[Pass]:
    by_key: dict[tuple[str, str], list[Sighting]] = defaultdict(list)
    for s in sightings:
        by_key[(s.label, s.station)].append(s)
    out: list[Pass] = []
    for items in by_key.values():
        items.sort(key=lambda s: s.obs_time)
        group = [items[0]]
        for s in items[1:]:
            if s.obs_time - group[-1].obs_time < PASS_MAX_GAP:
                group.append(s)
            else:
                out.append(_make(group))
                group = [s]
        out.append(_make(group))
    out = [p for p in out if len(p.sightings) >= PASS_MIN_POSITIONS]
    out.sort(key=lambda p: (p.start, p.station, p.label))
    return out
