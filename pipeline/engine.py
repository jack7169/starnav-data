"""One chronological sweep: association, re-timing, scoring, error figures and track state at now.

Every decision at time T uses only evidence that was public at T: element sets first seen by T,
merges made by T and passes posted by T. The live job and the frozen replay both run this.
"""
import hashlib
from bisect import bisect_left, insort
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta

import numpy as np

from pipeline import astro
from pipeline.config import (BANDS, FALLBACK_LOW, FALLBACK_OPERATIONAL, GATE_SIDEWAYS_KM,
                             GATE_TIMING_MIN_S, GATE_TIMING_SIGMAS, GROUP_WINDOW,
                             LOW_CLASS_ENABLED, MERGE_MAX_SET_AGE, MIN_BAND_N, RETIME_MIN_LEAD,
                             SCORE_WINDOW, STATION_MIN_N, STATION_WINDOW, STATION_ZERO)
from pipeline.iod import parse_iod_line
from pipeline.model import CatalogueRow, ElementSet, Pass, RawSighting, Reduction, Station
from pipeline.passes import group_passes
from pipeline.tleformat import parse_catnum, shifted_satrec
from pipeline.tracks import (Lineages, assign_ids, classify, is_placeholder, is_published,
                             left_shell, merge_candidate, status_at, track_name)

Reducer = Callable[[Pass, ElementSet, Station], Reduction | None]
CLASSES = ("operational", "low")


@dataclass(frozen=True)
class Prediction:
    set: ElementSet
    delta_s: float
    fix: datetime


@dataclass(frozen=True)
class Figure:
    n: int
    median_s: float | None
    p68_s: float
    p95_s: float
    fallback: bool


@dataclass(frozen=True)
class ScoreRecord:
    pass_id: str
    track: int
    cls: str
    station: str
    group_start: datetime
    posted: datetime
    gap_d: float | None
    err_s: float
    err_base_s: float
    xt_km: float


@dataclass(frozen=True)
class PassOutcome:
    pass_id: str
    label: str
    station: str
    start: datetime
    track: int | None
    reason: str


@dataclass(frozen=True)
class TrackState:
    id: int
    name: str
    labels: tuple[str, ...]
    cls: str
    status: str
    published: bool
    prediction: Prediction
    last_sighting: datetime | None
    last_seen: datetime
    band: str
    p68_s: float
    p95_s: float
    slot: tuple[int, int] | None
    error: str | None = None       # why the state could not be computed (status "error")


@dataclass
class EngineResult:
    now: datetime
    tracks: list[TrackState]
    scores: list[ScoreRecord]
    outcomes: list[PassOutcome]
    figures: dict[str, dict[str, Figure]]
    corrections: dict[str, float]
    reductions: dict[tuple[str, str, str], Reduction | None]   # (pass_id, pass_digest, set_id)


def _r3(x) -> float:
    """Round to 3 decimals, never giving -0.0."""
    return round(float(x), 3) + 0.0


def _median(values: list[float]) -> float:
    """numpy.median of a non-empty list, without numpy's per-call overhead (same result)."""
    v = sorted(values)
    half = len(v) // 2
    return v[half] if len(v) % 2 else (v[half - 1] + v[half]) / 2


def _days(td: timedelta) -> float:
    return td.total_seconds() / 86400.0


def band_of(days: float) -> str:
    for name, _low, high in BANDS:
        if days <= high:
            return name
    raise ValueError(f"no band holds {days!r} days")


def pass_digest(p: Pass, station: Station) -> str:
    """What a reduction reads apart from the set: the pass's lines, sorted, and its station's
    location. A pass keeps its id when a position is posted later or its station is corrected,
    so the reduction cache key carries this digest too."""
    text = ("\n".join(sorted(s.line for s in p.sightings))
            + f"\n{station.lat_deg!r} {station.lon_deg!r} {station.height_m!r}")
    return hashlib.sha256(text.encode()).hexdigest()[:12]


def _station_window(scores: Iterable[ScoreRecord], at: datetime) -> dict[str, list[float]]:
    """err_base_s by station, over scores whose group started in [at - STATION_WINDOW, at)
    and that were posted by `at`."""
    out: dict[str, list[float]] = {}
    start = at - STATION_WINDOW
    for s in scores:
        if start <= s.group_start < at and s.posted <= at:
            out.setdefault(s.station, []).append(s.err_base_s)
    return out


def _correction(window: dict[str, list[float]], station: str) -> float:
    own, zero = window.get(station, []), window.get(STATION_ZERO, [])
    if station == STATION_ZERO or len(own) < STATION_MIN_N or len(zero) < STATION_MIN_N:
        return 0.0
    return _r3(_median(own) - _median(zero))


def station_correction(scores: list[ScoreRecord], station: str, at: datetime) -> float:
    if station == STATION_ZERO:
        return 0.0
    return _correction(_station_window(scores, at), station)


def figures_at(scores: list[ScoreRecord], cls: str, at: datetime) -> dict[str, Figure]:
    errors: dict[tuple[int, datetime], list[float]] = {}
    gaps: dict[tuple[int, datetime], float] = {}
    start = at - SCORE_WINDOW
    for s in scores:
        if (s.cls == cls and s.gap_d is not None and s.posted <= at
                and start <= s.group_start < at):
            key = (s.track, s.group_start)
            errors.setdefault(key, []).append(s.err_s)
            gaps.setdefault(key, s.gap_d)
    by_band: dict[str, list[float]] = {name: [] for name, _, _ in BANDS}
    for key in sorted(errors):
        by_band[band_of(gaps[key])].append(abs(_median(errors[key])))
    out: dict[str, Figure] = {}
    for name, _, _ in BANDS:
        e = by_band[name]
        if len(e) >= MIN_BAND_N:
            out[name] = Figure(len(e), _r3(_median(e)),
                               _r3(np.percentile(e, 68, method="linear")),
                               _r3(np.percentile(e, 95, method="linear")), False)
        else:
            p68, p95 = FALLBACK_OPERATIONAL[name] if cls == "operational" else FALLBACK_LOW
            out[name] = Figure(len(e), None, p68, p95, True)
    return out


def _newest_key(es: ElementSet):
    return es.epoch, es.first_seen, es.set_id


@dataclass
class _Group:
    """Passes of one track within GROUP_WINDOW of the first, scored against one prediction."""
    root: str                    # root label when the group opened; its track id is resolved at now
    start: datetime
    prediction: Prediction
    corrections: dict[str, float]
    figures: dict[str, Figure]
    cls: str
    gap_d: float | None          # days since the last sighting public at `start`; None if none
    members: list[Pass] = field(default_factory=list)


def _group_key(g: _Group):
    return g.start, g.members[0].id


class _Sweep:
    """State of the sweep. Tracks are Lineages roots; a merge moves the loser's sets and groups
    to the survivor."""

    def __init__(self, ids: dict[str, int], stations: dict[str, Station], reducer: Reducer,
                 cache: dict):
        self.ids, self.stations, self.reducer, self.cache = ids, stations, reducer, cache
        self.used: dict[tuple[str, str, str], Reduction | None] = {}
        self.lineages = Lineages(ids)
        self.labels: list[str] = []                        # labels with a set, kept sorted
        self.label_sets: dict[str, list[ElementSet]] = {}
        self.newest: dict[str, ElementSet] = {}            # label -> its newest set
        self._facts: dict[str, tuple[str, datetime]] = {}  # label -> class, epoch of that set
        self._slots: dict[str, tuple[int, int]] = {}       # label -> plane slot of that set
        self.root_sets: dict[str, list[ElementSet]] = {}
        self.groups: dict[str, list[_Group]] = {}          # root -> groups by start
        self.scores: list[ScoreRecord] = []                # in pass order
        self.score_starts: list[datetime] = []             # each score's pass start, ascending
        self.score_roots: list[str] = []                   # the opening root of each score's group
        self.outcomes: list[tuple[Pass, str | None, str]] = []

    def reduce(self, p: Pass, es: ElementSet) -> Reduction | None:
        station = self.stations[p.station]
        key = (p.id, pass_digest(p, station), es.set_id)
        if key not in self.cache:
            self.cache[key] = self.reducer(p, es, station)
        self.used[key] = self.cache[key]
        return self.used[key]

    # -- set events --------------------------------------------------------------------------

    def add_set(self, es: ElementSet, t: datetime) -> None:
        label = es.label
        if label not in self.label_sets:
            insort(self.labels, label)
            self.label_sets[label] = []
        self.label_sets[label].append(es)
        if label not in self.newest or _newest_key(es) > _newest_key(self.newest[label]):
            self.newest[label] = es
            self._facts[label] = (classify(es), es.epoch)
            self._slots.pop(label, None)
        root = self.lineages.find(label)
        self.root_sets.setdefault(root, []).append(es)
        self.groups.setdefault(root, [])
        floor = t - MERGE_MAX_SET_AGE
        if classify(es) != "operational" or es.epoch < floor:
            return                        # merge_candidate(es, ...) rejects every label
        slot = astro.plane_slot(es.satrec())
        for other in self.labels:
            # merge_candidate(es, newest set of other, t) rejects a pair failing its class, epoch
            # or slot check; those come first here, from stored facts, so most labels cost no
            # propagation. The roots, merge_candidate itself and the same-night rule follow.
            cls, epoch = self._facts[other]
            if cls != "operational" or epoch < floor or self._newest_slot(other) != slot:
                continue
            a, b = self.lineages.find(label), self.lineages.find(other)
            if (a == b or not merge_candidate(es, self.newest[other], t)
                    or self._same_night(a, b, t)):
                continue
            survivor = self.lineages.union(label, other, t, self.newest)
            loser = b if survivor == a else a
            self.root_sets[survivor] += self.root_sets.pop(loser)
            self.groups[survivor] = sorted(self.groups[survivor] + self.groups.pop(loser),
                                           key=_group_key)

    def _newest_slot(self, label: str) -> tuple[int, int]:
        if label not in self._slots:
            self._slots[label] = astro.plane_slot(self.newest[label].satrec())
        return self._slots[label]

    def _same_night(self, a: str, b: str, t: datetime) -> bool:
        """Roots a and b have associated passes, posted by t, starting within GROUP_WINDOW."""
        starts_a = [m.start for g in self.groups[a] for m in g.members if m.posted <= t]
        starts_b = [m.start for g in self.groups[b] for m in g.members if m.posted <= t]
        return any(abs(x - y) <= GROUP_WINDOW for x in starts_a for y in starts_b)

    # -- pass events -------------------------------------------------------------------------

    def add_pass(self, p: Pass) -> None:
        if p.station not in self.stations:
            self.outcomes.append((p, None, "unknown-station"))
            return
        if p.label not in self.label_sets:
            self.outcomes.append((p, None, "no-track"))
            return
        root = self.lineages.find(p.label)
        groups = self.groups[root]
        latest = groups[-1] if groups else None
        if latest is not None and p.start - latest.start < GROUP_WINDOW:
            group = latest
        else:
            group = self._open(root, p.start)
        reason, red, miss = self._check(p, group)
        self.outcomes.append((p, root, reason))
        if reason != "associated":
            return                       # a newly opened group with no pass is never kept
        if group is not latest:
            groups.append(group)
        group.members.append(p)
        self.scores.append(ScoreRecord(p.id, self.ids[group.root], group.cls, p.station,
                                       group.start, p.posted, group.gap_d, miss, red.dt_s,
                                       red.xt_km))
        self.score_starts.append(p.start)
        self.score_roots.append(group.root)

    def _recent(self, at: datetime, window: timedelta) -> list[ScoreRecord]:
        """The scores whose pass started at or after at - window. A group starts no later than
        its passes, so every score whose group started in that window is among them."""
        return self.scores[bisect_left(self.score_starts, at - window):]

    def _open(self, root: str, at: datetime) -> _Group:
        window = _station_window(self._recent(at, STATION_WINDOW), at)
        prediction = self.predict(root, at, window)
        cls = classify(prediction.set)
        corrections = {s: _correction(window, s) for s in sorted(self.stations)}
        figures = figures_at(self._recent(at, SCORE_WINDOW), cls, at)
        public, _ = self._latest_public(root, at)      # the last sighting that was public at `at`
        gap_d = None if public is None else _days(at - public.start)
        return _Group(root, at, prediction, corrections, figures, cls, gap_d)

    def _check(self, p: Pass, group: _Group):
        """(reason, reduction, timing miss) of pass p against its group's frozen prediction."""
        es = group.prediction.set
        red = self.reduce(p, es)
        if red is None:
            return "reduce-failed", None, None
        miss = red.dt_s - group.corrections[p.station] - group.prediction.delta_s
        age_d = group.gap_d if group.gap_d is not None else _days(p.start - es.epoch)
        limit = max(GATE_TIMING_MIN_S, GATE_TIMING_SIGMAS * group.figures[band_of(age_d)].p68_s)
        if abs(red.xt_km) > GATE_SIDEWAYS_KM:
            return "gate-sideways", red, miss
        if abs(miss) > limit:
            return "gate-timing", red, miss
        return "associated", red, miss

    # -- prediction and state --------------------------------------------------------------

    def _latest_public(self, root: str, at: datetime) -> tuple[_Group | None, list[Pass]]:
        """The root's latest group with members posted by `at`, and those members."""
        for g in reversed(self.groups[root]):
            members = [m for m in g.members if m.posted <= at]
            if members:
                return g, members
        return None, []

    def predict(self, root: str, at: datetime, window: dict[str, list[float]]) -> Prediction:
        """The root's newest set, re-timed from its latest group with members posted by `at`
        when that group started more than RETIME_MIN_LEAD after the set's epoch."""
        s = max(self.root_sets[root], key=_newest_key)
        g, members = self._latest_public(root, at)
        if g is None or g.start <= s.epoch + RETIME_MIN_LEAD:
            return Prediction(s, 0.0, s.epoch)
        dts = [r.dt_s - _correction(window, m.station)
               for m in members if (r := self.reduce(m, s)) is not None]
        return Prediction(s, _r3(_median(dts)) if dts else 0.0, g.start)

    def track_state(self, root: str, now: datetime, window: dict[str, list[float]],
                    figures: dict[str, dict[str, Figure]], rows: dict[int, list[CatalogueRow]],
                    low_enabled: bool) -> TrackState:
        error = None
        try:
            prediction = self.predict(root, now, window)
            es = prediction.set
            slot = (astro.plane_slot(shifted_satrec(es.satrec(), prediction.delta_s))
                    if classify(es) == "operational" else None)
        except astro.PropagationError as exc:   # one bad set must not stop the run: not published
            es = max(self.root_sets[root], key=_newest_key)
            prediction, slot, error = Prediction(es, 0.0, es.epoch), None, str(exc)
        cls = classify(es)
        last = max((m.start for g in self.groups[root] for m in g.members if m.posted <= now),
                   default=None)
        evidence = es.epoch if last is None else max(es.epoch, last)
        band = band_of(_days(now - (es.epoch if last is None else last)))
        labels = tuple(self.lineages.labels(root))
        histories = [rows.get(parse_catnum(label), []) for label in labels
                     if not is_placeholder(label)]
        decayed = any(h and h[-1].decay is not None for h in histories)
        left = any(left_shell(h) for h in histories)
        first_seen = min(e.first_seen for e in self.root_sets[root])
        status = "error" if error else status_at(evidence, first_seen, decayed, left, now)
        track_id = self.ids[root]
        first_set = min(self.label_sets[root], key=lambda e: (e.first_seen, e.set_id))
        fig = figures[cls][band]
        return TrackState(track_id, track_name(first_set, track_id), labels, cls, status,
                          is_published(status, cls, evidence, now, low_enabled), prediction, last,
                          evidence, band, fig.p68_s, fig.p95_s, slot, error)

    def result(self, now: datetime, catalogue: Iterable[CatalogueRow],
               low_enabled: bool) -> EngineResult:
        def track_of(label: str) -> int:
            return self.ids[self.lineages.find(label)]

        scores = sorted((replace(s, track=track_of(root))
                         for s, root in zip(self.scores, self.score_roots)),
                        key=lambda s: (s.group_start, s.pass_id))
        outcomes = sorted((PassOutcome(p.id, p.label, p.station, p.start,
                                       None if root is None else track_of(root), reason)
                           for p, root, reason in self.outcomes),
                          key=lambda o: (o.start, o.pass_id))
        figures = {cls: figures_at(scores, cls, now) for cls in CLASSES}
        window = _station_window(scores, now)
        rows: dict[int, list[CatalogueRow]] = {}
        for row in sorted((r for r in catalogue if r.seen <= now), key=lambda r: r.seen):
            rows.setdefault(row.norad, []).append(row)
        roots = sorted({self.lineages.find(label) for label in self.labels})
        tracks = sorted((self.track_state(root, now, window, figures, rows, low_enabled)
                         for root in roots), key=lambda t: t.id)
        corrections = {s: _correction(window, s) for s in sorted(self.stations)}
        return EngineResult(now, tracks, scores, outcomes, figures, corrections,
                            dict(sorted(self.used.items())))


def run_engine(sets: Iterable[ElementSet], raw_sightings: Iterable[RawSighting],
               catalogue: Iterable[CatalogueRow], stations: dict[str, Station], now: datetime, *,
               reducer: Reducer = astro.reduce_pass, cache: dict | None = None,
               low_enabled: bool = LOW_CLASS_ENABLED) -> EngineResult:
    """Replay every input public by `now` in time order. `cache` maps (pass_id, pass_digest,
    set_id) to a reduction and is filled with every reduction computed here."""
    cache = {} if cache is None else cache
    sets = [es for es in sets if es.first_seen <= now]
    sightings = [s for r in raw_sightings
                 if r.posted <= now and (s := parse_iod_line(r.line, r.posted)) is not None]
    sightings.sort(key=lambda s: (s.obs_time, s.line, s.posted))
    passes = [p for p in group_passes(sightings) if p.start < now]
    sweep = _Sweep(assign_ids(sets), stations, reducer, cache)
    events = sorted([((es.first_seen, 0, es.label, es.set_id), es) for es in sets]
                    + [((p.start, 1, p.id), p) for p in passes], key=lambda e: e[0])
    for key, item in events:
        if isinstance(item, Pass):
            sweep.add_pass(item)
        else:
            sweep.add_set(item, key[0])
    return sweep.result(now, catalogue, low_enabled)
