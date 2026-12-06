"""Track ids, names, classes, relabel merges and life cycle. Pure functions, no I/O."""
import re
from datetime import datetime

from pipeline import config
from pipeline.astro import plane_slot, separation
from pipeline.model import CatalogueRow, ElementSet
from pipeline.tleformat import parse_catnum


def is_placeholder(label: str) -> bool:
    return label.isdigit() and 80000 <= int(label) <= 99999


def assign_ids(sets: list[ElementSet]) -> dict[str, int]:
    first: dict[str, datetime] = {}
    for es in sets:
        if es.label not in first or es.first_seen < first[es.label]:
            first[es.label] = es.first_seen
    ids = {label: parse_catnum(label) for label in first if not is_placeholder(label)}
    placeholders = sorted((label for label in first if is_placeholder(label)),
                          key=lambda label: (first[label], label))
    for k, label in enumerate(placeholders, start=1):
        ids[label] = config.UNID_BASE + k
    return ids


def track_name(first_set: ElementSet, track_id: int) -> str:
    cleaned = " ".join(re.sub(r"\b(StarSh|train)\b", " ", first_set.name).split())
    if cleaned.startswith("USA "):
        return "STARSHIELD " + cleaned
    return f"STARSHIELD UNID {track_id}"


def classify(es: ElementSet) -> str:
    if (abs(es.mean_motion - config.NOMINAL_MEAN_MOTION) <= config.MEAN_MOTION_TOL
            and abs(es.inclination_deg - config.SHELL_INCLINATION_DEG) <= config.INCLINATION_TOL_DEG):
        return "operational"
    return "low"


def merge_candidate(a: ElementSet, b: ElementSet, at: datetime) -> bool:
    if not (is_placeholder(a.label) or is_placeholder(b.label)):
        return False            # two catalogue numbers are two satellites, however close they fly
    if classify(a) != "operational" or classify(b) != "operational":
        return False
    floor = at - config.MERGE_MAX_SET_AGE
    if a.epoch < floor or b.epoch < floor:
        return False
    sa, sb = a.satrec(), b.satrec()
    if plane_slot(sa) != plane_slot(sb):
        return False
    return abs(separation(sa, sb, at)[1]) <= config.MERGE_MAX_SEP_S


class Lineages:
    """Union-find over labels; the root is always the surviving label."""

    def __init__(self, ids: dict[str, int]):
        self.ids = ids
        self.parent: dict[str, str] = {}
        self.merged_at: dict[str, datetime] = {}

    def find(self, label: str) -> str:
        while label in self.parent:
            label = self.parent[label]
        return label

    def union(self, a: str, b: str, at: datetime, newest: dict[str, ElementSet]) -> str:
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return ra

        def rank(label: str):
            es = newest.get(label)
            epoch = es.epoch.timestamp() if es is not None else float("-inf")
            return (not is_placeholder(label), epoch, -self.ids[label])

        survivor, loser = (ra, rb) if rank(ra) >= rank(rb) else (rb, ra)
        self.parent[loser] = survivor
        self.merged_at[loser] = at
        return survivor

    def labels(self, root: str) -> list[str]:
        known = set(self.ids) | set(self.parent) | {root}
        return sorted(label for label in known if self.find(label) == root)

    def merged_by(self, label: str, at: datetime) -> bool:
        return label in self.merged_at and self.merged_at[label] <= at


def _inside(row: CatalogueRow) -> bool:
    return (config.SHELL_PERIOD_MIN[0] <= row.period_min <= config.SHELL_PERIOD_MIN[1]
            and config.SHELL_INCL_CAT_DEG[0] <= row.inclination_deg <= config.SHELL_INCL_CAT_DEG[1])


def left_shell(rows: list[CatalogueRow]) -> bool:
    known = [r for r in sorted(rows, key=lambda r: r.seen)
             if r.period_min is not None and r.inclination_deg is not None]
    flags = [_inside(r) for r in known]
    if True not in flags:
        return False
    return False in flags[flags.index(True):]


def status_at(evidence: datetime, first_seen: datetime, decayed: bool, left: bool,
              now: datetime) -> str:
    if decayed or left or now - evidence > config.RETIRE_AGE:
        return "retired"
    if evidence < first_seen - config.TENTATIVE_AGE:
        return "tentative"
    if now - evidence > config.STALE_AGE:
        return "stale"
    return "active"


def is_published(status: str, cls: str, evidence: datetime, now: datetime,
                 low_enabled: bool) -> bool:
    if status not in ("active", "stale"):
        return False
    return cls == "operational" or (low_enabled and now - evidence <= config.LOW_PUBLISH_AGE)
