"""The spec's replay marks (section 6.10), computed from an engine result."""
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime

import numpy as np

from pipeline.config import (RELABEL_PAIRS, REPLAY_BASELINE_P95_RATIO, REPLAY_MARKS,
                             REPLAY_MIN_ASSOCIATION, REPLAY_SIDEWAYS_KM)
from pipeline.engine import EngineResult, band_of

BAND_ORDER = ("0-3", "3-14", "14-60", "60+")


@dataclass(frozen=True)
class Marks:
    bands: dict[str, dict]
    baseline: dict[str, dict]
    overall: dict
    sideways: dict
    association: float
    relabels: dict[str, bool]
    passed: bool
    failures: list[str]
    association_ok: bool = True
    association_n: int = 0


# The engine's six bands (from config.BANDS) merged into the spec's four marking bands.
_MERGED = {"0-3": "0-3", "3-7": "3-14", "7-14": "3-14", "14-30": "14-60", "30-60": "14-60", "60+": "60+"}


def _band(gap_d: float) -> str:
    return _MERGED[band_of(gap_d)]


def _p95(values) -> float:
    return float(np.percentile(values, 95, method="linear"))


def _scored(result: EngineResult, cut: datetime):
    """Operational scored sightings after the cut: one per (track, group_start), merged by median.
    Yields (gap_d, signed median error, signed median baseline error, signed median xt_km)."""
    by = defaultdict(list)
    for s in result.scores:
        if s.cls == "operational" and s.group_start >= cut and s.gap_d is not None:
            by[(s.track, s.group_start)].append(s)
    return [(g[0].gap_d, float(np.median([s.err_s for s in g])),
             float(np.median([s.err_base_s for s in g])), float(np.median([s.xt_km for s in g])))
            for _, g in sorted(by.items())]


def _groups(result: EngineResult, cut: datetime):
    return [(gap, abs(err), abs(base)) for gap, err, base, _ in _scored(result, cut)]


def replay_marks(result: EngineResult, cut: datetime) -> Marks:
    failures: list[str] = []
    groups = _groups(result, cut)
    bands, baseline = {}, {}
    for name in BAND_ORDER:
        sel = [g for g in groups if _band(g[0]) == name]
        med_lim, p95_lim = REPLAY_MARKS[name]
        errs, base = [g[1] for g in sel], [g[2] for g in sel]
        med = float(np.median(errs)) if errs else None
        p95 = _p95(errs) if errs else None
        ok = bool(errs) and med <= med_lim and p95 <= p95_lim
        bands[name] = {"n": len(sel), "median": med, "p95": p95, "limit": (med_lim, p95_lim), "ok": ok}
        baseline[name] = {"n": len(sel), "median": float(np.median(base)) if base else None,
                          "p95": _p95(base) if base else None}
        if not errs:
            failures.append(f"band {name}: no scored groups")
        elif not ok:
            failures.append(f"band {name}: median {med:.3f} s (limit {med_lim}), "
                            f"p95 {p95:.3f} s (limit {p95_lim})")
    errs, base = [g[1] for g in groups], [g[2] for g in groups]
    omed = float(np.median(errs)) if errs else None
    bmed = float(np.median(base)) if base else None
    near = [g[1] for g in groups if _band(g[0]) == "0-3"]
    near_base_p95 = baseline["0-3"]["p95"]
    p95_limit = None if near_base_p95 is None else REPLAY_BASELINE_P95_RATIO * near_base_p95
    p95_ok = bool(near) and near_base_p95 is not None and _p95(near) <= p95_limit
    overall = {"n": len(groups), "median": omed, "baseline_median": bmed,
               "ok": bool(errs) and omed <= bmed, "p95_0_3": _p95(near) if near else None,
               "p95_limit": p95_limit, "p95_ok": p95_ok}
    if not overall["ok"]:
        failures.append(f"overall median {omed} s above the baseline {bmed} s")
    if not p95_ok:
        failures.append(f"0-3 p95 {overall['p95_0_3']} s above {REPLAY_BASELINE_P95_RATIO} x baseline "
                        f"p95 ({p95_limit})")
    xt = [abs(x) for *_, x in _scored(result, cut)]
    smed, sp95 = (float(np.median(xt)), _p95(xt)) if xt else (None, None)
    sideways = {"n": len(xt), "median": smed, "p95": sp95, "limit": REPLAY_SIDEWAYS_KM,
                "ok": bool(xt) and smed <= REPLAY_SIDEWAYS_KM[0] and sp95 <= REPLAY_SIDEWAYS_KM[1]}
    if not sideways["ok"]:
        failures.append(f"sideways median {smed} km, p95 {sp95} km (limits {REPLAY_SIDEWAYS_KM})")
    operational = {t.id for t in result.tracks if t.cls == "operational"}
    after = [o for o in result.outcomes
             if o.start >= cut and o.reason not in ("no-track", "unknown-station")
             and (o.track is None or o.track in operational)]
    assoc_n = sum(o.reason == "associated" for o in after)
    association = assoc_n / len(after) if after else 0.0
    association_ok = bool(after) and association >= REPLAY_MIN_ASSOCIATION
    if not association_ok:
        failures.append(f"association {association:.4f} below {REPLAY_MIN_ASSOCIATION}")
    relabels = {}
    for a, b in RELABEL_PAIRS:
        relabels[f"{a}/{b}"] = any(a in t.labels and b in t.labels for t in result.tracks)
        if not relabels[f"{a}/{b}"]:
            failures.append(f"relabel pair {a}/{b} is not one track")
    return Marks(bands, baseline, overall, sideways, association, relabels, not failures, failures,
                 association_ok, len(after))


def _f(x, spec=".3f") -> str:
    return "n/a" if x is None else format(x, spec)


def format_marks(m: Marks) -> str:
    lines = ["Replay marks (operational class, groups after the cut)",
             f"{'gap':<7}{'n':>5}{'median':>9}{'<=':>7}{'p95':>9}{'<=':>7}{'base med':>10}{'base p95':>10}  ok"]
    for name in BAND_ORDER:
        b, base = m.bands[name], m.baseline[name]
        lines.append(f"{name:<7}{b['n']:>5}{_f(b['median']):>9}{b['limit'][0]:>7}{_f(b['p95']):>9}"
                     f"{b['limit'][1]:>7}{_f(base['median']):>10}{_f(base['p95']):>10}  "
                     f"{'ok' if b['ok'] else 'FAIL'}")
    o = m.overall
    lines.append(f"overall median {_f(o['median'])} s vs baseline {_f(o['baseline_median'])} s "
                 f"({o['n']} groups): {'ok' if o['ok'] else 'FAIL'}")
    lines.append(f"0-3 p95 {_f(o['p95_0_3'])} s vs limit {_f(o['p95_limit'])} s "
                 f"({REPLAY_BASELINE_P95_RATIO} x baseline): {'ok' if o['p95_ok'] else 'FAIL'}")
    s = m.sideways
    lines.append(f"sideways median {_f(s['median'])} km (<= {s['limit'][0]}), p95 {_f(s['p95'])} km "
                 f"(<= {s['limit'][1]}), n={s['n']}: {'ok' if s['ok'] else 'FAIL'}")
    lines.append(f"association {m.association:.4f} of {m.association_n} passes "
                 f"(>= {REPLAY_MIN_ASSOCIATION}): {'ok' if m.association_ok else 'FAIL'}")
    for pair, ok in m.relabels.items():
        lines.append(f"relabel {pair}: {'one track' if ok else 'FAIL, split'}")
    lines.append("PASSED" if m.passed else "FAILED: " + "; ".join(m.failures))
    return "\n".join(lines)
