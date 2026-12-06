"""Command line entry point: python -m pipeline <subcommand>."""
import argparse
import dataclasses
import json
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path

from pipeline import (astro, catalogue, celestrak, config, contract, engine, gnss, history, mccants,
                      publish, report, seesat, status, validate)
from pipeline.config import (CELESTRAK_GROUP_CSV, CELESTRAK_STARLINK_CSV, GNSS_GROUPS, MAX_BYTES,
                             MAX_STARLINK_DROP, UTC)
from pipeline.fetch import Fetcher, FetchError, SourceFormatError
from pipeline.store import CatalogueStore, SetStore, SightingStore, Sources
from pipeline.jsonio import (iso, parse_iso, read_json, write_compact_json, write_json,
                             write_text)


def _cmd_starlink(args) -> int:
    now = parse_iso(args.now) if args.now else datetime.now(UTC)
    try:
        if args.csv:
            text = Path(args.csv).read_text(encoding="utf-8", errors="replace")
        else:
            body = Fetcher().get(CELESTRAK_STARLINK_CSV, max_bytes=MAX_BYTES["csv"]).body
            text = body.decode("utf-8", errors="replace")
        entries = celestrak.entries_from_csv(text, "Starlink")
    except (FetchError, SourceFormatError, OSError) as exc:
        print(f"starlink: source failed: {exc}", file=sys.stderr)
        return 3
    try:
        # A satellite re-entering within the day fails to propagate: drop it, publish the rest.
        entries = _propagating(entries, now, "starlink")
        old = read_json(args.out, None)
        validate.check_count(len(entries), len(old) if old else None, MAX_STARLINK_DROP, "Starlink")
    except validate.ValidationError as exc:
        print(f"starlink: validation failed: {exc}", file=sys.stderr)
        return 1
    _publish_list(args.out, args.stamp, entries, now)
    return 0


def _cmd_gnss(args, fetcher) -> int:
    now = parse_iso(args.now) if args.now else datetime.now(UTC)
    try:
        if args.csv_dir:
            texts = {g: (Path(args.csv_dir) / f"{g}.csv").read_text(encoding="utf-8", errors="replace")
                     for g, _ in GNSS_GROUPS}
        else:
            fetcher = fetcher or Fetcher()
            texts = {g: fetcher.get(CELESTRAK_GROUP_CSV.format(group=g), max_bytes=MAX_BYTES["csv"])
                     .body.decode("utf-8", errors="replace") for g, _ in GNSS_GROUPS}
        entries = gnss.entries(texts)
    except (FetchError, SourceFormatError, OSError) as exc:
        print(f"gnss: source failed: {exc}", file=sys.stderr)
        return 3
    try:
        entries = _propagating(entries, now, "gnss")
        validate.check_gnss_counts(entries, read_json(args.out, None))
    except validate.ValidationError as exc:
        print(f"gnss: validation failed: {exc}", file=sys.stderr)
        return 1
    _publish_list(args.out, args.stamp, entries, now)
    return 0


def _propagating(entries: list[dict], now: datetime, what: str) -> list[dict]:
    """The entries whose lines propagate now and 24 hours later; the rest are logged."""
    entries, failing = validate.check_lines(entries, now)
    if failing:
        print(f"{what}: dropped {len(failing)} entries that do not propagate: "
              + ", ".join(f"{e['name']} ({why})" for e, why in failing), file=sys.stderr)
    return entries


def _publish_list(out, stamp, entries: list[dict], now: datetime) -> None:
    """Write the element list, then its stamp: the stamp is never newer than the list."""
    write_compact_json(out, entries, sort_keys=False)
    stamp = Path(stamp)
    tmp = stamp.with_name(stamp.name + ".tmp")
    tmp.write_text(iso(now) + "\n", encoding="utf-8")
    os.replace(tmp, stamp)


def _cmd_contract_expect(args) -> int:
    entries = [e for f in args.files for e in read_json(f, [])]
    try:
        write_json(args.out, contract.expected_positions(entries))
    except ValueError as exc:
        print(f"contract-expect: {exc}", file=sys.stderr)
        return 1
    return 0


def _cmd_collect(args, fetcher) -> int:
    now = parse_iso(args.now) if args.now else datetime.now(UTC)
    state = Path(args.state)
    fetcher = fetcher or Fetcher()
    sources = Sources(state)
    sightings, sets, cat = SightingStore(state), SetStore(state), CatalogueStore(state)
    steps = (
        ("seesat", sightings, "new sightings", lambda: seesat.collect(fetcher, sightings, sources, now)),
        ("mccants", sets, "new sets", lambda: mccants.collect(fetcher, sets, sources, now)),
        ("satcat", cat, "new rows", lambda: catalogue.collect(fetcher, cat, sets, sources, now)),
    )
    stamp = iso(now)
    for name, store, what, run in steps:
        try:
            n = run()
        except Exception as exc:  # one source must never stop the others
            print(f"{name}: failed: {exc}")
            continue
        finally:
            # Keep whatever was added before any exception. A collector adds lines before it
            # marks their message seen, and the cursors are saved last, after every store.
            store.save()
        entry = sources.get(name)
        if entry.get("last_ok") == stamp:
            status = "ok"
        elif entry.get("last_attempt") == stamp:
            status = "failed"
        else:
            status = "skipped"
        print(f"{name}: {status}, {n} {what}" if status != "failed" else f"{name}: failed, kept previous state")
    sources.save()
    return 0


def _load_stations(state: Path):
    """The hand-maintained station list, or None after printing why it cannot be used."""
    path = state / "stations.json"
    try:
        stations = astro.load_stations(path)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        print(f"starshield: cannot use {path}: {exc}", file=sys.stderr)
        return None
    if not stations:
        print(f"starshield: {path} holds no stations", file=sys.stderr)
        return None
    return stations


BOOTSTRAP_MARKER = "bootstrap.json"   # written by a successful bootstrap; starshield needs it


def _cmd_starshield(args) -> int:
    now = parse_iso(args.now) if args.now else datetime.now(UTC)
    state = Path(args.state)
    if not (state / BOOTSTRAP_MARKER).exists():
        print(f"starshield: {state / BOOTSTRAP_MARKER} is missing, so the state was never "
              "bootstrapped from history. Run `python -m pipeline bootstrap` first (the workflow "
              "does this by itself when the file is absent).", file=sys.stderr)
        return 1
    return _publish_starshield(state, Path(args.out), now, args.status)


def _cmd_bootstrap(args, fetcher) -> int:
    now = parse_iso(args.now) if args.now else datetime.now(UTC)
    state = Path(args.state)
    if _load_stations(state) is None:
        return 1
    since = parse_iso(args.since)
    counts = history.backfill(state, fetcher or Fetcher(), since, now, now=now)
    print(json.dumps({"backfill": counts}, sort_keys=True))
    code = _publish_starshield(state, Path(args.out), now, args.status)
    if code == 0:
        write_json(state / BOOTSTRAP_MARKER, {"completed": iso(now), "since": iso(since)})
    return code


def _stamp(path: Path) -> datetime | None:
    """A TLE job's last update, from its stamp file beside the published files."""
    try:
        return parse_iso(path.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return None


def _publish_starshield(state: Path, out: Path, now: datetime, status_path: str | None = None) -> int:
    stations = _load_stations(state)
    if stations is None:
        return 1
    cache = publish.load_cache(state)
    sets, sightings = SetStore(state).all(), SightingStore(state).all()
    result = engine.run_engine(sets, sightings, CatalogueStore(state).all(), stations, now,
                               cache=cache, low_enabled=config.LOW_CLASS_ENABLED)
    target = out / "starshield.json"
    try:
        entries, dropped = validate.check_starshield(publish.build_entries(result),
                                                     read_json(target, None), now)
    except validate.ValidationError as exc:
        print(f"starshield: validation failed: {exc}", file=sys.stderr)
        return 1
    for e, why in dropped:
        print(f"starshield: dropped low-class {e['name']}: {why}", file=sys.stderr)
    sources = read_json(state / "sources.json", {}).get("sources", {})
    meta = publish.build_meta(result, entries, sources)
    out.mkdir(parents=True, exist_ok=True)
    write_compact_json(target, entries, sort_keys=True)
    write_json(out / "starshield.meta.json", meta)
    publish.write_state(state, result)
    if status_path:
        path = Path(status_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        write_text(path, status.render(
            result, entries, sources, now, starlink_updated=_stamp(out / "last_updated.txt"),
            gnss_updated=_stamp(out / "gnss_updated.txt"),
            newest_set=max((s.first_seen for s in sets if s.first_seen <= now), default=None),
            newest_sighting=max((r.posted for r in sightings if r.posted <= now), default=None),
            dropped=dropped))
    return 0


def _cmd_make_fixture(args, fetcher) -> int:
    since, until = parse_iso(args.since), parse_iso(args.until)
    out = Path(args.out)
    counts = history.backfill(out, fetcher or Fetcher(), since, until)
    shutil.copy(Path(args.stations), out / "stations.json")
    manifest = {"since": iso(since), "until": iso(until), "source_repo": config.MIRROR_REPO,
                "seesat_base": config.SEESAT_BASE, "counts": counts}
    write_json(out / "MANIFEST.json", manifest)
    print(json.dumps(manifest, indent=1, sort_keys=True))
    return 0


def _cmd_replay(args) -> int:
    now, cut = parse_iso(args.now), parse_iso(args.cut)
    work = Path(args.work)
    state = work / "state"
    # Start from the fixture alone. Only the reduction cache (state/passes) is kept: its keys
    # carry digests of each pass's lines, its station and the set, so it cannot go stale.
    if state.exists():
        for child in state.iterdir():
            if child.name != "passes":
                shutil.rmtree(child) if child.is_dir() else child.unlink()
    shutil.copytree(args.fixture, state, dirs_exist_ok=True)
    result = engine.run_engine(SetStore(state).all(), SightingStore(state).all(),
                               CatalogueStore(state).all(), astro.load_stations(state / "stations.json"),
                               now, cache=publish.load_cache(state), low_enabled=config.LOW_CLASS_ENABLED)
    entries = publish.build_entries(result)
    meta = publish.build_meta(result, entries, read_json(state / "sources.json", {}).get("sources", {}))
    out = work / "tle"
    out.mkdir(parents=True, exist_ok=True)
    write_compact_json(out / "starshield.json", entries, sort_keys=True)
    write_json(out / "starshield.meta.json", meta)
    publish.write_state(state, result)
    marks = report.replay_marks(result, cut)
    write_json(work / "replay_report.json", dataclasses.asdict(marks))
    print(report.format_marks(marks))
    return 0 if marks.passed else 2


def main(argv=None, fetcher=None) -> int:
    parser = argparse.ArgumentParser(prog="pipeline")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("starlink", help="rebuild the Starlink file from CelesTrak CSV")
    p.add_argument("--out", required=True)
    p.add_argument("--stamp", required=True)
    p.add_argument("--csv")
    p.add_argument("--now")
    p.set_defaults(func=_cmd_starlink)
    p = sub.add_parser("gnss", help="rebuild the GNSS file from CelesTrak CSV")
    p.add_argument("--out", required=True)
    p.add_argument("--stamp", required=True)
    p.add_argument("--csv-dir", help="read <group>.csv for each GNSS group here instead of fetching")
    p.add_argument("--now")
    p.set_defaults(func=lambda a: _cmd_gnss(a, fetcher))
    p = sub.add_parser("contract-expect", help="write expected positions for the satellite.js contract test")
    p.add_argument("--out", required=True)
    p.add_argument("files", nargs="+")
    p.set_defaults(func=_cmd_contract_expect)
    p = sub.add_parser("collect", help="fetch SeeSat-L, McCants and SATCAT into the state directory")
    p.add_argument("--state", required=True)
    p.add_argument("--now")
    p.set_defaults(func=lambda a: _cmd_collect(a, fetcher))
    p = sub.add_parser("starshield", help="build tle/starshield.json from the state directory")
    p.add_argument("--state", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--status", help="also write the STATUS.md health page here")
    p.add_argument("--now")
    p.set_defaults(func=_cmd_starshield)
    p = sub.add_parser("bootstrap", help="first run: backfill the state from public history, then publish")
    p.add_argument("--state", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--since", required=True)
    p.add_argument("--status", help="also write the STATUS.md health page here")
    p.add_argument("--now")
    p.set_defaults(func=lambda a: _cmd_bootstrap(a, fetcher))
    p = sub.add_parser("make-fixture", help="download the frozen replay inputs from public history")
    p.add_argument("--out", required=True)
    p.add_argument("--since", required=True)
    p.add_argument("--until", required=True)
    p.add_argument("--stations", default="state/stations.json")
    p.set_defaults(func=lambda a: _cmd_make_fixture(a, fetcher))
    p = sub.add_parser("replay", help="run the engine over a fixture and grade it against the marks")
    p.add_argument("--fixture", required=True)
    p.add_argument("--work", required=True)
    p.add_argument("--now", default=iso(config.REPLAY_NOW))
    p.add_argument("--cut", default=iso(config.REPLAY_CUT))
    p.set_defaults(func=_cmd_replay)
    args = parser.parse_args(argv)
    return args.func(args)
