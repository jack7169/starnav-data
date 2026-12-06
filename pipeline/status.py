"""STATUS.md: the owner's health page. Deterministic: no wall clock, sorted iteration, fixed formats."""
from datetime import timedelta

from pipeline.config import BANDS, SCORE_WINDOW, SOURCE_ALERT_AGE
from pipeline.engine import CLASSES, _median, band_of
from pipeline.jsonio import iso, parse_iso

EXPECTED_SOURCES = ("mccants", "satcat", "seesat")
STARLINK = "starlink (CelesTrak)"
GNSS = "gnss (CelesTrak)"
WEEKS = 8
UNMATCHED_WINDOW = timedelta(days=30)


def _table(header: list[str], rows: list[list[str]]) -> list[str]:
    lines = ["| " + " | ".join(header) + " |", "|" + "|".join(" --- " for _ in header) + "|"]
    lines += ["| " + " | ".join(r) + " |" for r in rows]
    return lines + [""]


def _s(x) -> str:
    return f"{x:.2f}"


def _tracks(result, entries) -> list[str]:
    counts: dict[tuple[str, str], int] = {}
    for t in result.tracks:
        counts[(t.cls, t.status)] = counts.get((t.cls, t.status), 0) + 1
    rows = [[cls, st, str(n)] for (cls, st), n in sorted(counts.items())]
    out = (["## Tracks", ""] + _table(["Class", "Status", "Tracks"], rows)
           + [f"Published: {len(entries)}", ""])
    errors = [[str(t.id), t.name, t.error] for t in result.tracks if t.status == "error"]
    if errors:
        out += ["Tracks whose state could not be computed (status error, not published):", ""]
        out += _table(["Id", "Name", "Error"], errors)
    return out


def _accuracy(result) -> list[str]:
    rows = []
    for cls in CLASSES:
        for name, _, _ in BANDS:
            fig = result.figures.get(cls, {}).get(name)
            if fig is None:
                continue
            if fig.fallback:
                rows.append([cls, name, str(fig.n), "fallback", _s(fig.p68_s), _s(fig.p95_s)])
            else:
                rows.append([cls, name, str(fig.n), _s(fig.median_s), _s(fig.p68_s), _s(fig.p95_s)])
    out = ["## Accuracy (last 120 days)", ""]
    out += _table(["Class", "Gap band (days)", "n", "Median (s)", "p68 (s)", "p95 (s)"], rows)
    out += ["Rows marked fallback have too few scored groups; their p68 and p95 are the spec's fixed fallbacks.", ""]

    errs: dict[tuple[int, object], list[float]] = {}
    base: dict[tuple[int, object], list[float]] = {}
    gaps: dict[tuple[int, object], float] = {}
    start = result.now - SCORE_WINDOW
    for s in result.scores:
        if s.cls == "operational" and s.gap_d is not None and start <= s.group_start < result.now:
            key = (s.track, s.group_start)
            errs.setdefault(key, []).append(s.err_s)
            base.setdefault(key, []).append(s.err_base_s)
            gaps.setdefault(key, s.gap_d)
    ours: dict[str, list[float]] = {name: [] for name, _, _ in BANDS}
    theirs: dict[str, list[float]] = {name: [] for name, _, _ in BANDS}
    for key in sorted(errs):
        band = band_of(gaps[key])
        ours[band].append(abs(_median(errs[key])))
        theirs[band].append(abs(_median(base[key])))
    rows = []
    for name, _, _ in BANDS:
        if ours[name]:
            mine, mc = _median(ours[name]), _median(theirs[name])
            rows.append([name, str(len(ours[name])), _s(mine), _s(mc), f"{mine - mc:+.2f}"])
        else:
            rows.append([name, "0", "-", "-", "-"])
    out += ["Operational class against McCants' file as published (same groups, median of group errors):", ""]
    out += _table(["Gap band (days)", "Groups", "Ours (s)", "McCants (s)", "Ours minus McCants (s)"], rows)
    return out


def _stamp_row(name: str, stamp, filename: str, now) -> list[str]:
    if stamp is None:
        return [name, "never", f"**FAILING** (no tle/{filename})"]
    age = now - stamp
    return [name, iso(stamp), f"**FAILING for {age.days} days**" if age > SOURCE_ALERT_AGE else "ok"]


def _sources(sources: dict, now, starlink_updated, gnss_updated, newest_set, newest_sighting) -> list[str]:
    rows = []
    for name in sorted(set(EXPECTED_SOURCES) | set(sources)):
        last_ok = (sources.get(name) or {}).get("last_ok")
        if not last_ok:
            rows.append([name, "never", "**FAILING** (never fetched)"])
            continue
        age = now - parse_iso(last_ok)
        flag = f"**FAILING for {age.days} days**" if age > SOURCE_ALERT_AGE else "ok"
        rows.append([name, last_ok, flag])
    rows.append(_stamp_row(STARLINK, starlink_updated, "last_updated.txt", now))
    rows.append(_stamp_row(GNSS, gnss_updated, "gnss_updated.txt", now))
    out = ["## Sources", ""] + _table(["Source", "Last successful fetch", "State"], rows)
    rows = []
    for what, newest in (("McCants set first seen", newest_set),
                         ("SeeSat-L sighting posted", newest_sighting)):
        if newest is None:
            rows.append([what, "never", "-", "**STALE** (none stored)"])
            continue
        age = now - newest
        flag = f"**STALE for {age.days} days**" if age > SOURCE_ALERT_AGE else "ok"
        rows.append([what, iso(newest), f"{age.total_seconds() / 86400:.1f}", flag])
    out += ["Newest input from each source (a source can answer and still bring nothing new):", ""]
    return out + _table(["Input", "Newest", "Age (days)", "State"], rows)


def _dropped(dropped) -> list[str]:
    rows = [[str(e["id"]), e["name"], why] for e, why in dropped] or [["none", "-", "-"]]
    return (["## Dropped at validation", "",
             "Low-class entries left out of the published file because they failed a check:", ""]
            + _table(["Id", "Name", "Reason"], rows))


def _week(dt) -> tuple[int, int]:
    iso_cal = dt.isocalendar()
    return iso_cal[0], iso_cal[1]


def _sightings(result, now) -> list[str]:
    monday = (now - timedelta(days=now.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
    weeks = [monday - timedelta(weeks=k) for k in range(WEEKS - 1, -1, -1)]
    passes: dict[tuple[int, int], int] = {}
    tracks: dict[tuple[int, int], set] = {}
    for o in result.outcomes:
        if o.reason == "associated":
            w = _week(o.start)
            passes[w] = passes.get(w, 0) + 1
            tracks.setdefault(w, set()).add(o.track)
    rows = []
    for m in weeks:
        w = _week(m)
        rows.append([f"{w[0]}-W{w[1]:02d}", m.strftime("%Y-%m-%d"), str(passes.get(w, 0)),
                     str(len(tracks.get(w, ())))])
    return ["## Sightings", ""] + _table(["ISO week", "Starts (Monday)", "Associated passes", "Distinct tracks"], rows)


def _unmatched(result, now) -> list[str]:
    counts: dict[str, int] = {}
    for o in result.outcomes:
        if o.reason != "associated" and now - UNMATCHED_WINDOW <= o.start < now:
            counts[o.reason] = counts.get(o.reason, 0) + 1
    rows = [[r, str(n)] for r, n in sorted(counts.items())] or [["none", "0"]]
    return ["## Unmatched passes (last 30 days)", ""] + _table(["Reason", "Passes"], rows)


def render(result, entries, sources: dict, now, *, starlink_updated, gnss_updated, newest_set,
           newest_sighting, dropped=()) -> str:
    """The page. starlink_updated and gnss_updated are the stamps in tle/last_updated.txt and
    tle/gnss_updated.txt, newest_set and newest_sighting the newest McCants first-seen and
    SeeSat-L posted times by now (None if none), dropped the (entry, reason) pairs validation
    left out of the published file."""
    lines = ["# Starshield tracks: status", "", f"Generated: {iso(now)}", ""]
    lines += _tracks(result, entries) + _dropped(dropped) + _accuracy(result)
    lines += _sources(sources, now, starlink_updated, gnss_updated, newest_set, newest_sighting)
    lines += _sightings(result, now) + _unmatched(result, now)
    return "\n".join(lines).rstrip("\n") + "\n"
