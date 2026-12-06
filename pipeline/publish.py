"""Publishing: the Starshield entries and metadata, and the derived state files."""
from datetime import datetime
from pathlib import Path

from pipeline.engine import EngineResult
from pipeline.jsonio import iso, parse_iso, read_jsonl, write_json, write_jsonl
from pipeline.model import Reduction
from pipeline.tleformat import export_lines, shifted_satrec

CLASSES = ("operational", "low")


def publish_epoch(now: datetime) -> datetime:
    return now.replace(hour=0, minute=0, second=0, microsecond=0)


def _r3(x) -> float:
    return round(float(x), 3) + 0.0


def build_entries(result: EngineResult) -> list[dict]:
    epoch = publish_epoch(result.now)
    entries = []
    for t in sorted((t for t in result.tracks if t.published), key=lambda t: t.id):
        es = t.prediction.set
        sat = shifted_satrec(es.satrec(), t.prediction.delta_s, redate_to=epoch)
        line1, line2 = export_lines(sat, t.id, es.intl)
        entries.append({
            "class": t.cls, "id": t.id, "last_seen": t.last_seen.strftime("%Y-%m-%d"),
            "line1": line1, "line2": line2, "name": t.name,
            "p68_s": round(t.p68_s, 2) + 0.0, "p95_s": round(t.p95_s, 2) + 0.0,
            "slot": list(t.slot) if t.slot is not None else None,
            "stale": t.status == "stale",
        })
    return entries


def build_meta(result: EngineResult, entries: list[dict], sources: dict) -> dict:
    counts: dict[str, dict[str, int]] = {}
    for t in result.tracks:
        by = counts.setdefault(t.cls, {})
        by[t.status] = by.get(t.status, 0) + 1
    counts["published"] = len(entries)
    accuracy = {cls: {band: {"n": f.n, "median_s": None if f.median_s is None else _r3(f.median_s),
                             "p68_s": _r3(f.p68_s), "p95_s": _r3(f.p95_s), "fallback": f.fallback}
                      for band, f in bands.items()}
                for cls, bands in result.figures.items()}
    return {"schema": 1, "generated": iso(result.now), "counts": counts, "accuracy": accuracy,
            "sources": {name: v.get("last_ok") for name, v in sorted(sources.items())}}


def _red(r: Reduction | None) -> dict | None:
    if r is None:
        return None
    return {"dt_s": _r3(r.dt_s), "xt_km": _r3(r.xt_km), "range_km": round(r.range_km, 1),
            "scatter_s": _r3(r.scatter_s), "n": r.n}


def load_cache(state_dir) -> dict:
    cache = {}
    for f in sorted((Path(state_dir) / "passes").glob("*.jsonl")):
        for row in read_jsonl(f):
            for set_id, r in row["reductions"].items():
                cache[(row["id"], row["digest"], set_id)] = None if r is None else Reduction(
                    r["dt_s"], r["xt_km"], r["range_km"], r["scatter_s"], r["n"])
    return cache


def _write_months(directory: Path, rows_by_month: dict[str, list[dict]]) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    for old in directory.glob("*.jsonl"):
        if old.stem not in rows_by_month:
            old.unlink()
    for month, rows in sorted(rows_by_month.items()):
        write_jsonl(directory / f"{month}.jsonl", rows)


def write_state(state_dir, result: EngineResult) -> None:
    state = Path(state_dir)
    posted = {s.pass_id: s.posted for s in result.scores}
    used: dict[str, dict[str, dict]] = {}
    for (pass_id, digest, set_id), r in result.reductions.items():
        used.setdefault(pass_id, {}).setdefault(digest, {})[set_id] = r
    passes: dict[str, list[dict]] = {}
    for o in result.outcomes:
        by_digest = used.get(o.pass_id) or {None: {}}
        for digest, reds in sorted(by_digest.items(), key=lambda kv: kv[0] or ""):
            n = max((r.n for r in reds.values() if r is not None), default=None)
            p = posted.get(o.pass_id)
            passes.setdefault(o.start.strftime("%Y-%m"), []).append({
                "digest": digest, "id": o.pass_id, "label": o.label, "n": n,
                "posted": None if p is None else iso(p), "reason": o.reason,
                "reductions": {k: _red(v) for k, v in sorted(reds.items())},
                "start": iso(o.start), "station": o.station, "track": o.track})
    _write_months(state / "passes", passes)
    scores: dict[str, list[dict]] = {}
    for s in result.scores:
        scores.setdefault(s.group_start.strftime("%Y-%m"), []).append({
            "class": s.cls, "err_base_s": _r3(s.err_base_s), "err_s": _r3(s.err_s),
            "gap_d": None if s.gap_d is None else _r3(s.gap_d), "group_start": iso(s.group_start),
            "pass_id": s.pass_id, "posted": iso(s.posted), "station": s.station,
            "track": s.track, "xt_km": _r3(s.xt_km)})
    _write_months(state / "scores", scores)
    write_json(state / "tracks.json", [{
        "band": t.band, "class": t.cls, "delta_s": _r3(t.prediction.delta_s),
        "fix": iso(t.prediction.fix), "id": t.id, "labels": list(t.labels),
        "last_seen": iso(t.last_seen),
        "last_sighting": None if t.last_sighting is None else iso(t.last_sighting),
        "name": t.name, "p68_s": _r3(t.p68_s), "p95_s": _r3(t.p95_s), "published": t.published,
        "set_id": t.prediction.set.set_id, "slot": list(t.slot) if t.slot is not None else None,
        "status": t.status} for t in result.tracks])
