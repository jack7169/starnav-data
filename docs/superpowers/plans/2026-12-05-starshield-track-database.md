# Starshield Track Database (Stages 1, 2 and 4) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rebuild `tle/starlink.json` with every Starlink in orbit, and publish `tle/starshield.json`: Starshield orbits taken from Mike McCants' element sets, re-timed by public SeeSat-L sightings, each with an error figure measured from the pipeline's own scoring record.

**Architecture:** A Python package `pipeline/` run by GitHub Actions. Raw inputs (McCants element sets, SeeSat-L sighting lines, catalogue rows) are appended to `state/` and never rewritten. Every run recomputes all derived state from them in one chronological sweep in which each decision sees only evidence that was public at that moment, so the live job and the replay test run the same code. Pass reductions are cached in `state/passes/`.

**Tech Stack:** Python 3.12; numpy 2.5.5, sgp4 2.27, skyfield 1.55; pytest 9.2.0; Node 20 with satellite.js 5.0.0 for the contract test; GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-12-05-starshield-track-database-design.md`. Build stages 1, 2 and 4. Stage 3 is deferred: do not build geometry-only association, "possibly moved" handling, plane upkeep without McCants, or track creation from unassociated passes.

## Global Constraints

- Open public sources only. No hardware, no terminal queries, no Space-Track, no logins (a `GITHUB_TOKEN` for the public GitHub API is allowed).
- Python 3.12. Dependencies pinned with hashes in `requirements.lock`: numpy==2.5.5, sgp4==2.27, skyfield==1.55, pytest==9.2.0 (tests only). Install with `pip install --require-hashes -r requirements.lock`.
- Contract test uses satellite.js `5.0.0` exactly, the version StarNav ships.
- Fetching: at most one request per second; at most 40 SeeSat-L message pages per run; User-Agent `StarNav/1.2 (github.com/jack7169/starnav-data)`. A source that fails is skipped for that run and its previous state is kept.
- Downloaded content is parsed defensively: size limits on every response, zip archives read in memory only, fetched text never evaluated.
- Deterministic: the same inputs, including `now`, produce byte-identical files. Floats written to files are rounded (seconds to 3 decimals, kilometres to 3 decimals, ranges to 1 decimal). JSON keys are sorted, files end with `\n`, and writes are atomic (write a temporary file, then `os.replace`).
- If validation fails, write nothing and exit non-zero. The workflows commit only after a zero exit.
- Both published files keep StarNav's entry shape: `name`, `line1`, `line2` (Starshield entries add fields). `tle/starlink.json` keeps exactly `{"name","line1","line2"}` in that key order.
- All spec thresholds live in `pipeline/config.py` (Task 1) and are imported, never retyped.
- Work only on the feature branch created at execution time. Never push, and never touch `main`; the owner decides when anything is published.
- Every commit message ends with the line `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

1. A SeeSat-L message that quotes or reposts earlier sighting lines must not create duplicate sightings or double-scored passes. Test: Task 4, `test_quoted_and_reposted_lines_stored_once`.
2. A source that answers 200 with the wrong content (an HTML error page, a corrupt zip, a truncated CSV) must be skipped with its previous state kept. Tests: Task 2, `test_html_error_page_is_skipped`; Task 5, `test_corrupt_zip_keeps_previous_state`.
3. Messages are archived by posting month, so posts in the first days of a month can still land in the previous month's archive. Test: Task 4, `test_previous_month_checked_in_first_three_days`.
4. Message dates carry timezone offsets, and a sighting line can claim an observation time after the message was sent. Tests: Task 4, `test_date_header_offset_converted_to_utc` and `test_line_observed_after_post_is_dropped`.
5. McCants can publish a set whose epoch is slightly after `now`, or move a label from one class to another between sets. Test: Task 8, `test_future_epoch_and_class_change`.

## File Map

```
pyproject.toml, requirements.lock, .gitignore
pipeline/__init__.py, pipeline/__main__.py, pipeline/cli.py   entry point and subcommands
pipeline/config.py      every constant and threshold
pipeline/model.py       shared frozen dataclasses
pipeline/jsonio.py      deterministic JSON and JSON Lines I/O, ISO times
pipeline/tleformat.py   checksums, alpha-5, time shift, re-dating, export
pipeline/fetch.py       polite HTTP client
pipeline/starlink.py    CelesTrak CSV to starlink.json entries
pipeline/validate.py    pre-write checks for both published files
pipeline/contract.py    expected positions for the Node contract test
pipeline/iod.py         sighting-line parsing
pipeline/seesat.py      SeeSat-L archive parsing and collector
pipeline/mccants.py     classfd.zip parsing and collector
pipeline/catalogue.py   SATCAT parsing and collector
pipeline/store.py       raw-input stores and fetch cursors under state/
pipeline/astro.py       stations, pass reduction, orbit angles, grid slots
pipeline/passes.py      grouping sightings into passes
pipeline/tracks.py      ids, names, classes, merges, life cycle
pipeline/engine.py      the chronological sweep
pipeline/publish.py     starshield.json, meta, derived state files
pipeline/history.py     backfill from the mirror's git history and the archive
pipeline/report.py      replay marks
pipeline/status.py      STATUS.md
state/stations.json     hand-maintained station coordinates
tests/...               one test module per pipeline module; fixtures under tests/fixtures/
tests/contract/         package.json, package-lock.json, check.mjs
.github/workflows/      test.yml, update-tle.yml (modified), update-starshield.yml
README.md               data table, fields, sources and credits
```

---

## Stage 1: Foundations

### Task 1: Scaffold, shared types and TLE writing

**Files:**
- Create: `pyproject.toml`, `requirements.lock`, `.gitignore`, `pipeline/__init__.py`, `pipeline/config.py`, `pipeline/model.py`, `pipeline/jsonio.py`, `pipeline/tleformat.py`
- Test: `tests/conftest.py`, `tests/test_tleformat.py`, `tests/test_jsonio.py`

**Interfaces:**
- Produces `pipeline.config`, holding exactly these names and values:

```python
UTC = timezone.utc
USER_AGENT = "StarNav/1.2 (github.com/jack7169/starnav-data)"
MIN_REQUEST_INTERVAL_S = 1.0; MAX_MESSAGES_PER_RUN = 40
CELESTRAK_STARLINK_CSV = "https://celestrak.org/NORAD/elements/gp.php?GROUP=starlink&FORMAT=csv"
CELESTRAK_SATCAT_CSV = "https://celestrak.org/pub/satcat.csv"
MCCANTS_ZIP = "https://www.mmccants.org/tles/classfd.zip"
SEESAT_BASE = "https://www.satobs.org/seesat"
MIRROR_REPO = "caelo-works/tle-mirror"
MAX_BYTES = {"csv": 20_000_000, "zip": 1_000_000, "page": 2_000_000, "api": 2_000_000}
MCCANTS_MAX_UNCOMPRESSED = 2_000_000
SATCAT_REFRESH = timedelta(hours=20); SEESAT_PREVIOUS_MONTH_DAYS = 3
NOMINAL_MEAN_MOTION = 14.9671; MEAN_MOTION_TOL = 0.001
SHELL_INCLINATION_DEG = 70.0; INCLINATION_TOL_DEG = 0.1
SEC_PER_DEG = 86400.0 / 14.96713484 / 360.0          # 16.0351 s per degree of orbit
SHELL_PERIOD_MIN = (96.0, 96.4); SHELL_INCL_CAT_DEG = (69.8, 70.2)   # catalogue "inside the shell"
GRID_REF = datetime(2026, 12, 1, tzinfo=UTC); GRID_RAAN0_DEG = 13.049; GRID_U0_DEG = 5.299
PLANE_SPACING_DEG = 15.0; SLOT_SPACING_DEG = 12.0; PHASE_STEP_DEG = 1.5
N_PLANES = 24; N_SLOTS = 30; SAME_PLANE_TOL_DEG = 1.5
PASS_MAX_GAP = timedelta(minutes=10); PASS_MIN_POSITIONS = 2; PASS_MAX_POSITIONS = 7
REDUCE_WINDOW_S = 120.0; REDUCE_STEP_S = 0.25
OBS_AFTER_POST_TOLERANCE = timedelta(minutes=10)
GROUP_WINDOW = timedelta(hours=12); RETIME_MIN_LEAD = timedelta(hours=12)
GATE_SIDEWAYS_KM = 8.0; GATE_TIMING_MIN_S = 4.0; GATE_TIMING_SIGMAS = 5.0
MERGE_MAX_SEP_S = 6.0; MERGE_MAX_SET_AGE = timedelta(days=120)
TENTATIVE_AGE = timedelta(days=120); STALE_AGE = timedelta(days=90)
RETIRE_AGE = timedelta(days=240); LOW_PUBLISH_AGE = timedelta(days=10)
LOW_CLASS_ENABLED = False                              # Task 13 sets True
SCORE_WINDOW = timedelta(days=120); MIN_BAND_N = 30
BANDS = (("0-3", 0, 3), ("3-7", 3, 7), ("7-14", 7, 14), ("14-30", 14, 30), ("30-60", 30, 60), ("60+", 60, math.inf))
FALLBACK_OPERATIONAL = {"0-3": (0.56, 1.71), "3-7": (0.79, 2.32), "7-14": (0.83, 2.02),
                        "14-30": (1.18, 3.04), "30-60": (1.60, 3.45), "60+": (1.68, 3.62)}   # (p68_s, p95_s)
FALLBACK_LOW = (15.0, 15.0)
STATION_ZERO = "9926"; STATION_WINDOW = timedelta(days=60); STATION_MIN_N = 30
UNID_BASE = 80000; UNID_MAX = 89999
ALT_RANGE_KM = (250.0, 700.0); EARTH_RADIUS_KM = 6378.137
MAX_OPERATIONAL_DROP = 0.10; MAX_STARLINK_DROP = 0.20
SOURCE_ALERT_AGE = timedelta(days=3)
REPLAY_CUT = datetime(2026, 9, 15, tzinfo=UTC); REPLAY_NOW = datetime(2026, 11, 29, tzinfo=UTC)
REPLAY_MARKS = {"0-3": (0.50, 2.0), "3-14": (0.70, 2.7), "14-60": (1.2, 3.8), "60+": (1.5, 4.2)}   # (median_s, p95_s)
REPLAY_BASELINE_P95_RATIO = 0.7; REPLAY_SIDEWAYS_KM = (2.0, 5.0); REPLAY_MIN_ASSOCIATION = 0.98
RELABEL_PAIRS = (("62163", "99005"), ("62164", "99037"), ("62536", "99069"), ("63333", "99064"),
                 ("63334", "99074"), ("63335", "99079"), ("63338", "99090"), ("63339", "99128"),
                 ("63340", "99132"), ("63341", "99141"), ("63342", "99144"))
```

- Produces `pipeline.model`, all `@dataclass(frozen=True)`:
  - `ElementSet(label: str, name: str, line1: str, line2: str, first_seen: datetime)`. Properties: `set_id` (first 12 hex characters of sha256 of `line1 + "\n" + line2`), `epoch: datetime`, `mean_motion: float` (line 2 columns 53–63), `inclination_deg: float`, `intl: str` (line 1 columns 10–17, stripped), `drag_free: bool` (ndot, nddot and bstar all zero after sgp4 parsing). Method `satrec() -> Satrec`.
  - `RawSighting(line: str, posted: datetime, msg: str)`; `Sighting(label, station, obs_time, ra_deg, dec_deg, posted, line)`.
  - `Pass(id: str, label: str, station: str, start: datetime, end: datetime, posted: datetime, sightings: tuple[Sighting, ...])`.
  - `Reduction(dt_s: float, xt_km: float, range_km: float, scatter_s: float, n: int)`.
  - `CatalogueRow(norad: int, name: str, period_min: float | None, inclination_deg: float | None, decay: date | None, seen: datetime)`.
  - `Station(code: str, lat_deg: float, lon_deg: float, height_m: float)`.
- Produces `pipeline.jsonio`: `iso(dt) -> str` (`YYYY-MM-DDTHH:MM:SSZ`; with milliseconds `.fffZ` only when non-zero), `parse_iso(s) -> datetime` (aware, UTC), `read_json(path, default)`, `write_json(path, obj)` (indent 1, sorted keys), `write_compact_json(path, obj, sort_keys: bool)` (default `json.dumps` separators, as `starlink.json` uses today), `read_jsonl(path) -> list[dict]`, `write_jsonl(path, rows)` (one compact sorted-key object per line).
- Produces `pipeline.tleformat`:
  - `checksum(line: str) -> int`, computed over the first 68 characters.
  - `alpha5(n: int) -> str`: digits below 100000; for 100000–339999 the first character is a letter, `A`–`Z` without `I` and `O`; `ValueError` otherwise.
  - `parse_catnum(field: str) -> int`, the inverse of `alpha5`.
  - `tle_epoch(line1: str) -> datetime`.
  - `shifted_satrec(sat: Satrec, shift_s: float, redate_to: datetime | None = None) -> Satrec`: the result puts the satellite where `sat` puts it `shift_s` seconds later. Build it with `sgp4init`, using epoch `sat epoch − shift_s`. When `redate_to` is given and the set is drag-free, also advance `mo`, `argpo` and `nodeo` by their secular rates (`mdot`, `argpdot`, `nodedot`, per minute) to `redate_to` and use that epoch. Sets with drag keep the shifted epoch. Copy `intldesg`, `classification` (`"U"`), `elnum` (999) and `revnum` onto the result.
  - `export_lines(sat: Satrec, catnum: int, intl: str) -> tuple[str, str]`: set `satnum`/`intldesg`, call `sgp4.exporter.export_tle`, and assert both lines are 69 characters with valid checksums.

- [ ] **Step 1: Scaffold.** Write `pyproject.toml` with `[project] name = "starnav-data-pipeline"`, `requires-python = ">=3.12"`, `dependencies = ["numpy==2.5.5", "sgp4==2.27", "skyfield==1.55"]`, `[project.optional-dependencies] test = ["pytest==9.2.0"]` and `[tool.pytest.ini_options] testpaths = ["tests"]`, `pythonpath = ["."]`, `markers = ["replay: end-to-end replay over the frozen fixture (slow)"]`. There is no build system; the package runs from the repo root. Write `.gitignore` with `.venv/`, `__pycache__/`, `.pytest_cache/`, `build/`, `.DS_Store`, `tests/contract/node_modules/`. Write `pipeline/config.py` exactly as above.

- [ ] **Step 2: Lock and install.**

Run: `uv pip compile pyproject.toml --extra test --generate-hashes --universal --python-version 3.12 -o requirements.lock && uv venv .venv --python 3.12 && uv pip install --python .venv/bin/python --require-hashes -r requirements.lock`
Expected: `requirements.lock` lists numpy, sgp4, skyfield, jplephem, certifi and pytest with `--hash=sha256:` lines; the install succeeds.

- [ ] **Step 3: Write the failing tests** in `tests/test_tleformat.py`. Put the two fixtures below in `tests/conftest.py` so later tasks can share them.

```python
USA354 = ("1 59814U 24096A   26317.75188933 0.00000000  00000-0  00000-0 0    04",
          "2 59814  70.0159 296.5357 0002000 183.9225 176.0775 14.96713484    00")
SL100001 = ("1 A0001U 26160A   26339.42525361  .00026901  00000-0  91280-3 0  9998",
            "2 A0001  70.0006 353.1368 0003444 275.1834  84.8949 15.30426717 23621")

def pos(sat, when):                       # TEME km at a datetime
    jd, fr = jday(when.year, when.month, when.day, when.hour, when.minute, when.second + when.microsecond / 1e6)
    e, r, _ = sat.sgp4(jd, fr); assert e == 0; return np.array(r)

def test_checksum():
    assert checksum(SL100001[0]) == 8 and checksum(SL100001[1]) == 1

def test_alpha5_round_trip():
    assert alpha5(59814) == "59814" and alpha5(100001) == "A0001" and alpha5(100658) == "A0658"
    assert alpha5(180000) == "J0000" and alpha5(339999) == "Z9999"
    assert parse_catnum("A0658") == 100658 and parse_catnum("59814") == 59814
    with pytest.raises(ValueError): alpha5(340000)

def test_tle_epoch():
    assert abs((tle_epoch(USA354[0]) - datetime(2026, 11, 13, 18, 2, 43, 238112, tzinfo=UTC)).total_seconds()) < 1e-3

def test_shift_puts_satellite_ahead():
    sat = Satrec.twoline2rv(*USA354); s = shifted_satrec(sat, 3.2)
    for h in (0, 5, 30):
        t = datetime(2026, 11, 14, tzinfo=UTC) + timedelta(hours=h)
        assert np.linalg.norm(pos(s, t) - pos(sat, t + timedelta(seconds=3.2))) < 0.01

def test_redate_is_exact_for_drag_free_sets_after_text_round_trip():
    sat = Satrec.twoline2rv(*USA354); P = datetime(2026, 12, 28, tzinfo=UTC)
    l1, l2 = export_lines(shifted_satrec(sat, -1.5, redate_to=P), 59814, "24096A")
    back = Satrec.twoline2rv(l1, l2); assert tle_epoch(l1) == P
    for k in range(0, 120, 7):
        t = P + timedelta(hours=k)
        assert np.linalg.norm(pos(back, t) - pos(sat, t - timedelta(seconds=1.5))) < 0.01

def test_redate_ignored_for_sets_with_drag():
    sat = Satrec.twoline2rv(*SL100001); P = datetime(2026, 12, 20, tzinfo=UTC)
    s = shifted_satrec(sat, 2.0, redate_to=P)
    assert abs((tle_epoch(export_lines(s, 100001, "26160A")[0]) - (tle_epoch(SL100001[0]) - timedelta(seconds=2))).total_seconds()) < 1e-3
    t = datetime(2026, 12, 6, tzinfo=UTC)
    assert np.linalg.norm(pos(s, t) - pos(sat, t + timedelta(seconds=2))) < 0.01

def test_export_writes_number_designator_and_checksums():
    l1, l2 = export_lines(Satrec.twoline2rv(*USA354), 80012, "26818B")
    assert l1[2:7] == "80012" and l2[2:7] == "80012" and l1[9:17].strip() == "26818B"
    assert len(l1) == len(l2) == 69 and checksum(l1) == int(l1[68]) and checksum(l2) == int(l2[68])
    l1, _ = export_lines(Satrec.twoline2rv(*USA354), 100658, "26206A"); assert l1[2:7] == "A0658"
```

  In `tests/test_jsonio.py`, add `test_iso_round_trip` and `test_writes_are_sorted_and_end_with_newline`: write `{"b": 1, "a": 2}` with `write_json` and `[{"b": 1, "a": 2}]` with `write_jsonl`, then assert the exact bytes `'{\n "a": 2,\n "b": 1\n}\n'` and `'{"a":2,"b":1}\n'`.

- [ ] **Step 4: Run** `.venv/bin/python -m pytest tests/test_tleformat.py tests/test_jsonio.py -q`. Expected: FAIL with `ModuleNotFoundError: No module named 'pipeline.tleformat'`.

- [ ] **Step 5: Implement** `pipeline/model.py`, `pipeline/jsonio.py` and `pipeline/tleformat.py` to the interfaces above.

- [ ] **Step 6: Run the same command.** Expected: all tests pass.

- [ ] **Step 7: Commit** `pyproject.toml requirements.lock .gitignore pipeline/ tests/` with the message `feat: pipeline scaffold, shared types and TLE writing`.

### Task 2: Polite fetcher and the full Starlink file

**Files:**
- Create: `pipeline/fetch.py`, `pipeline/starlink.py`, `pipeline/validate.py`, `pipeline/cli.py`, `pipeline/__main__.py`, `tests/fixtures/starlink_sample.csv`, `tests/fixtures/starlink_sample.tle`
- Test: `tests/test_fetch.py`, `tests/test_starlink.py`, `tests/test_validate.py`

**Interfaces:**
- Consumes: `config`, `tleformat.export_lines`, `jsonio`.
- Produces:
  - `fetch.Fetched(status: int, body: bytes | None, etag: str | None, last_modified: str | None)`, `fetch.FetchError(Exception)`, and `fetch.SourceFormatError(Exception)`. The last is raised by every parser in this plan when a source answers with the wrong content.
  - `fetch.Fetcher(user_agent=USER_AGENT, min_interval_s=MIN_REQUEST_INTERVAL_S, timeout_s=60.0, retries=2, clock=time.monotonic, sleep=time.sleep)`.
  - `Fetcher.get(url, *, max_bytes: int, etag=None, last_modified=None, headers: dict | None = None) -> Fetched`. Sends `If-None-Match`/`If-Modified-Since` when given, returns status 304 with `body=None`, raises `FetchError` on other statuses, oversize bodies, or timeouts after retries (backoff 5 s, then 10 s, through `sleep`). Waits so that consecutive requests start at least `min_interval_s` apart. Uses `urllib.request` only.
  - `starlink.entries_from_csv(text: str) -> list[dict]`: parses with `sgp4.omm.parse_csv`, builds each Satrec with `omm.initialize`, writes lines with `export_lines(sat, int(NORAD_CAT_ID), sat.intldesg)`, and names each entry from `OBJECT_NAME`. Returns entries sorted by catalogue number. Raises `SourceFormatError` when the first line does not start with `OBJECT_NAME,` or there are no rows.
  - `validate.ValidationError(Exception)`.
  - `validate.check_lines(entries: list[dict]) -> None`: every line is 69 characters with a valid checksum, parses with `Satrec.twoline2rv`, and propagates without error at its own epoch and 24 h later.
  - `validate.check_count(new: int, old: int | None, max_drop: float, what: str) -> None`.
  - CLI `python -m pipeline starlink --out PATH --stamp PATH [--csv FILE] [--now ISO]`. Exit codes: 0 when written, 3 when the source failed or returned the wrong content (nothing written), 1 on a validation failure (nothing written). It compares against the existing `--out` file for `check_count(..., MAX_STARLINK_DROP, "Starlink")`. It writes the entries with `write_compact_json(out, entries, sort_keys=False)`, and writes `iso(now) + "\n"` to the stamp file.

- [ ] **Step 1: Capture fixtures** (two requests).

Run: `curl -s -A "StarNav/1.2 (github.com/jack7169/starnav-data)" "https://celestrak.org/NORAD/elements/gp.php?CATNR=44714&FORMAT=csv" > /tmp/a.csv && curl -s -A "StarNav/1.2 (github.com/jack7169/starnav-data)" "https://celestrak.org/NORAD/elements/gp.php?CATNR=44714&FORMAT=tle" > tests/fixtures/starlink_sample.tle`

Then build `tests/fixtures/starlink_sample.csv` from the header line, the 44714 row from `/tmp/a.csv`, and this row:

```
STARLINK-38128,2026-160A,2026-12-05T10:12:21.911904,15.30426717,.00034439,70.0006,353.1368,275.1834,84.8949,0,U,100001,999,2362,.91280354E-3,.26901E-3,0
```

- [ ] **Step 2: Write the failing tests.**
  - `test_fetch.py` runs a threaded `http.server` on localhost:
    - `test_sends_user_agent`: the handler echoes the header back; assert it equals `config.USER_AGENT`.
    - `test_conditional_get_returns_304`: the handler returns ETag `"x"` and answers 304 to `If-None-Match: "x"`; assert `status == 304` and `body is None`.
    - `test_oversize_body_raises`: a 2,000-byte body with `max_bytes=1000` raises `FetchError`.
    - `test_requests_are_spaced`: a fake clock and a recording fake sleep; two calls produce one sleep of ≥ 0.99 s.
    - `test_server_error_retries_then_raises`: the handler always returns 500; assert three requests and `FetchError`.
  - `test_starlink.py`:
    - `test_entries_sorted_and_six_digit_exact`: names are `["STARLINK-1008", "STARLINK-38128"]`, and the 100001 entry's lines equal `SL100001` exactly.
    - `test_five_digit_matches_celestrak_text`: propagate the 44714 entry and the line pair in `starlink_sample.tle` to 720 minutes after epoch; they agree within 0.001 km.
    - `test_html_error_page_is_skipped`: `"<html><body>Error</body></html>"` raises `SourceFormatError`. Through the CLI with `--csv` pointing at that text, the exit code is 3 and no file is written.
    - `test_header_only_csv_is_rejected`.
    - `test_cli_writes_shape_and_stamp`: the CLI with `--csv`, `--now 2026-12-05T18:00:00Z` and a temporary `--out` exits 0. The output is a JSON list whose entries have keys exactly `["name", "line1", "line2"]` in that order. The stamp file reads `2026-12-05T18:00:00Z\n`.
  - `test_validate.py`:
    - `test_bad_checksum_rejected`: change the last digit of a valid line.
    - `test_count_drop_limits`: `check_count(75, 100, 0.20, "x")` raises; `check_count(81, 100, 0.20, "x")` passes; `check_count(5, None, 0.20, "x")` passes.

- [ ] **Step 3: Run** `.venv/bin/python -m pytest tests/test_fetch.py tests/test_starlink.py tests/test_validate.py -q`. Expected: FAIL (modules missing).

- [ ] **Step 4: Implement** `fetch.py`, `starlink.py`, `validate.py`, and the `starlink` subcommand in `cli.py`. `__main__.py` is `raise SystemExit(cli.main())`, and `cli.main(argv=None) -> int`.

- [ ] **Step 5: Run the same command.** Expected: all tests pass.

- [ ] **Step 6: Live check** (one CelesTrak request).

Run: `.venv/bin/python -m pipeline starlink --out build/starlink.json --stamp build/stamp.txt && .venv/bin/python -c "import json; e=json.load(open('build/starlink.json')); print(len(e), sum(x['line1'][2].isalpha() for x in e))"`
Expected: about 11,000 entries, over 600 of them with alpha-5 numbers. The committed `tle/starlink.json` has 10,571 and none.

- [ ] **Step 7: Commit** `pipeline/ tests/` with the message `feat: polite fetcher and complete Starlink file from CelesTrak CSV`.

### Task 3: Node contract test

**Files:**
- Create: `pipeline/contract.py`, `tests/contract/package.json`, `tests/contract/package-lock.json`, `tests/contract/check.mjs`
- Modify: `pipeline/cli.py` (add `contract-expect`)
- Test: `tests/test_contract.py`

**Interfaces:**
- Consumes: entry shape `{name, line1, line2}`.
- Produces:
  - `contract.expected_positions(entries: list[dict]) -> dict`: returns `{"minutes": [0, 720], "positions": {name: [[x, y, z], [x, y, z]]}}`. Positions are TEME km from `Satrec.sgp4_tsince`, rounded to 4 decimals.
  - CLI `python -m pipeline contract-expect --out PATH FILE...`, which merges the entries of all files.
  - `node tests/contract/check.mjs EXPECTED FILE...`, which uses `twoline2satrec` and `sgp4(satrec, minutes)` from satellite.js. Exit 0 when every entry has `satrec.error === 0`, propagates, and lies within 1 km of expected at both times. Exit 1 otherwise, after printing `contract: N entries checked, max difference D km` and each failing name.

- [ ] **Step 1: Create the Node package.** `package.json` is `{"private": true, "type": "module", "dependencies": {"satellite.js": "5.0.0"}}`.

Run: `npm install --prefix tests/contract`
Expected: `package-lock.json` pins satellite.js 5.0.0.

- [ ] **Step 2: Write the failing test** `tests/test_contract.py`. It is skipped unless `shutil.which("node")` and `tests/contract/node_modules/satellite.js` exist.
  - `test_contract_passes_for_valid_files`: write one file holding the 100001 entry and one holding an entry exported from `USA354` with catalogue number 80012; generate expected positions; run node. Assert exit 0 and that the output contains `2 entries checked`.
  - `test_contract_fails_for_changed_orbit`: generate expected positions from the good files, then rewrite the USA354 entry with mean motion `14.98713484` (recompute its checksum) and run node against the changed file. Assert exit 1.

- [ ] **Step 3: Run** `.venv/bin/python -m pytest tests/test_contract.py -q`. Expected: FAIL (`pipeline.contract` missing).

- [ ] **Step 4: Implement** `contract.py`, the CLI subcommand and `check.mjs`.

- [ ] **Step 5: Run the same command.** Expected: 2 passed.

- [ ] **Step 6: Contract-check the live file from Task 2.**

Run: `.venv/bin/python -m pipeline contract-expect --out build/expected.json build/starlink.json && node tests/contract/check.mjs build/expected.json build/starlink.json`
Expected: exit 0, with a maximum difference under 0.001 km.

- [ ] **Step 7: Commit** `pipeline/ tests/` with the message `feat: satellite.js contract test for published element files`.

### Task 4: Sighting lines and the SeeSat-L collector

**Files:**
- Create: `pipeline/iod.py`, `pipeline/seesat.py`, `pipeline/store.py`
- Test: `tests/test_iod.py`, `tests/test_seesat.py`, `tests/test_store.py`

**Interfaces:**
- Consumes: `Fetcher`, `model.RawSighting`, `model.Sighting`, `jsonio`.
- Produces:
  - `iod.find_iod_lines(text: str) -> list[str]`: strips tags, unescapes, and returns the lines that start at column 0 and match `^(\d{5}|[A-Z]\d{4}) \d\d \d{3}[A-Z ]{3} \d{4} [A-Z ] \d{17} \d\d \d\d \S{14}`, trailing whitespace stripped, in order of appearance.
  - `iod.parse_iod_line(line: str, posted: datetime) -> Sighting | None`. Accepts epoch code 5 (J2000) only, and angle formats 1 (`HHMMSSs+DDMMSS`), 2 (`HHMMmmm+DDMMmm`), 3 (`HHMMmmm+DDdddd`) and 7 (`HHMMSSs+DDdddd`). Returns None for anything else, for invalid dates, and when the observation time is later than `posted + OBS_AFTER_POST_TOLERANCE`. The label is columns 1–5 as written, and the station is columns 17–20.
  - `seesat.month_name(d: date) -> str` (`"Nov-2026"`, English month abbreviations from a fixed list, not the locale).
  - `seesat.months_to_check(now: datetime) -> list[str]`: the current month, plus the previous month when `now.day <= SEESAT_PREVIOUS_MONTH_DAYS`.
  - `seesat.index_messages(html: str) -> list[int]`, from `href="NNNN.html"`.
  - `seesat.parse_message(html: str) -> tuple[datetime | None, list[str]]`: the date comes from the text of `<span id="date">` (`Date: Tue, 3 Nov 2026 09:34:14 +0100`), parsed with `email.utils.parsedate_to_datetime` and converted to UTC; the lines come from `find_iod_lines` applied to `<pre id="body">`.
  - `store.SightingStore(state_dir: Path)` with `.add(raw: RawSighting) -> bool` (False when the same line text is already stored), `.all() -> list[RawSighting]` and `.save()`. Files are `state/sightings/YYYY-MM.jsonl` by observation month (line characters 24–29), with rows `{"line", "msg", "posted"}` sorted by `(line[23:40], line)`.
  - `store.Sources(state_dir)`, backed by `state/sources.json`, with `.get(name) -> dict`, `.mark_attempt(name, now)`, `.mark_ok(name, now, **fields)`, `.seen(month) -> set[int]`, `.add_seen(month, n)` and `.save()`.
  - `seesat.collect(fetcher, sightings, sources, now, *, max_messages=MAX_MESSAGES_PER_RUN) -> int`, returning the number of new lines. It reads each index from `months_to_check`, then fetches unseen messages in ascending order, at most `max_messages` per run. A message whose date cannot be read is still marked seen, and its lines get `posted = now`. If any index fetch fails, `seesat` is not marked ok.

- [ ] **Step 1: Write the failing tests.**
  - `test_iod.py`, exact values:
    - `61651 24 192H   9926 G 20261102174109155 17 25 0741097+851746 37 S` → label `61651`, station `9926`, `obs_time` 2026-11-02T17:41:09.155Z, `ra_deg` 115.27425, `dec_deg` 85.291 (each within 1e-6).
    - `37162 10 046A   3983 G 20261106022654695 17 15 1609500+674743` → RA 242.458333, Dec 67.795278.
    - `A0178 26 174A   4353 G 20260808235839186 56 75 2155326+060092` → label `A0178`, RA 328.885833, Dec 6.0092.
    - The same line with epoch code `4` returns None, and with angle format `4` (azimuth and elevation) returns None.
    - `test_line_observed_after_post_is_dropped`: the first line with posted 2026-11-02T17:00Z returns None.
    - `find_iod_lines` skips `> 61651 24 192H ...` and returns duplicates in order.
  - `test_seesat.py`:
    - `test_date_header_offset_converted_to_utc`: a synthetic page with `<span id="date"><dfn>Date</dfn>: Tue, 3 Nov 2026 09:34:14 +0100</span>` gives 2026-11-03T08:34:14Z.
    - `test_index_messages`: `<a href="0000.html" accesskey="j" name="first" id="first">x</a> <a href="0001.html">y</a>` gives `[0, 1]`.
    - `test_previous_month_checked_in_first_three_days`: 2026-12-02 gives `["Dec-2026", "Nov-2026"]` and 2026-12-04 gives `["Dec-2026"]`.
    - `test_quoted_and_reposted_lines_stored_once`: a page whose body has two IOD lines, a `> ` quoted copy of one, and an unquoted repeat; collecting it into a store yields 2 rows. Collecting it again yields 0.
    - `test_collect_limits_and_cursor`: a fake fetcher maps URL to bytes, with 45 unseen messages; the first run fetches 40, the second fetches 5, and nothing is fetched twice.
    - `test_failed_index_keeps_state`: the fake fetcher raises `FetchError` for the index; `sources.json` is unchanged and the result is 0.
  - `test_store.py`: `test_sighting_store_round_trip_and_month_files`, with lines from two observation months.

- [ ] **Step 2: Run** `.venv/bin/python -m pytest tests/test_iod.py tests/test_seesat.py tests/test_store.py -q`. Expected: FAIL (modules missing).

- [ ] **Step 3: Implement** `iod.py`, `seesat.py`, and the `SightingStore` and `Sources` parts of `store.py`.

- [ ] **Step 4: Run the same command.** Expected: all tests pass.

- [ ] **Step 5: Commit** `pipeline/ tests/` with the message `feat: SeeSat-L sighting parser and collector`.

### Task 5: McCants and catalogue collectors, and the `collect` command

**Files:**
- Create: `pipeline/mccants.py`, `pipeline/catalogue.py`, `tests/fixtures/classfd_sample.tle`
- Modify: `pipeline/store.py` (add `SetStore`, `CatalogueStore`), `pipeline/cli.py` (add `collect`)
- Test: `tests/test_mccants.py`, `tests/test_catalogue.py`, `tests/test_cli_collect.py`

**Interfaces:**
- Consumes: `Fetcher`, `fetch.SourceFormatError`, `Sources`, `SightingStore`, `seesat.collect`, `model.ElementSet`, `model.CatalogueRow`, `tleformat.parse_catnum`.
- Produces:
  - `mccants.read_zip(data: bytes, max_uncompressed=MCCANTS_MAX_UNCOMPRESSED) -> str`: the archive must hold exactly one member, named `classfd.tle`, no larger than the limit; it is decoded as latin-1.
  - `mccants.parse_starshield(text: str) -> list[tuple[str, str, str]]`: entries whose name contains `starsh` (case-insensitive) and that `Satrec.twoline2rv` accepts, as (name, line1, line2), CRLF stripped.
  - `store.SetStore(state_dir)` with `.add(es) -> bool` (False when the same `(label, line1, line2)` exists), `.all() -> list[ElementSet]` (sorted by `first_seen`, `label`, `set_id`) and `.save()`, backed by `state/mccants/sets.jsonl` with rows `{"first_seen", "label", "line1", "line2", "name"}`.
  - `mccants.collect(fetcher, sets, sources, now) -> int`: a conditional GET using the stored ETag and Last-Modified; new sets get `first_seen = now`.
  - `catalogue.rows_from_csv(text: str, norads: set[int], seen: datetime) -> list[CatalogueRow]`, using the columns `NORAD_CAT_ID`, `OBJECT_NAME`, `PERIOD`, `INCLINATION` and `DECAY_DATE`, with empty fields read as None. Raises `SourceFormatError` when the header lacks `NORAD_CAT_ID`.
  - `store.CatalogueStore(state_dir)` with `.add(row) -> bool` (only when the row differs from the latest stored row for that number, ignoring `seen`), `.all()` and `.save()`, backed by `state/catalogue/satcat.jsonl`.
  - `catalogue.collect(fetcher, catalogue, sets, sources, now) -> int`: skipped while `now − last_ok < SATCAT_REFRESH`. Its numbers are those of the stored sets' labels that are real catalogue numbers (below 80000, or 100000 and above).
  - CLI `python -m pipeline collect --state DIR [--now ISO]` runs the three collectors independently. A failure is printed and leaves that source's state untouched; the command exits 0 and prints one summary line per source.

- [ ] **Step 1: Create `tests/fixtures/classfd_sample.tle`** with CRLF line endings and exactly these 15 lines:

```
Canyon 2
1 03889U 69036A   22058.58164633 0.00000000  00000-0  00000-0 0    08
2 03889  10.3920  54.5705 0924613 151.8146 208.1854  1.00414653    04
USA 354 StarSh
1 59814U 24096A   26317.75188933 0.00000000  00000-0  00000-0 0    04
2 59814  70.0159 296.5357 0002000 183.9225 176.0775 14.96713484    00
StarSh train
1 99238U 26768A   26268.77174007 0.00000000  00000-0  00000-0 0    00
2 99238  70.0200 257.7998 0002000 310.9071  49.0929 15.66500000    08
StarSh
1 99275U 26818B   26324.68656489 0.00000000  00000-0  00000-0 0    09
2 99275  70.0100 174.1909 0002000 244.1046 115.8954 14.96713400    04
USA 644 StarSh
1 A0658U 26206A   26325.21117804 0.00000000  00000-0  00000-0 0    00
2 A0658  70.0110 112.6589 0003000 270.0663  89.9336 14.96713635    02
```

- [ ] **Step 2: Write the failing tests.**
  - `test_mccants.py`:
    - `test_parse_starshield_fixture`: labels `["59814", "99238", "99275", "A0658"]`, Canyon excluded.
    - `test_read_zip_rules`: a zip built in memory from the fixture reads back; two members, an oversize member, and non-zip bytes each raise `SourceFormatError`.
    - `test_set_store_dedupes_and_sorts`.
    - `test_collect_200_then_304`: 4 added, then 0 with `last_ok` updated.
    - `test_corrupt_zip_keeps_previous_state`: 0 added, `last_ok` unchanged, and the sets file is byte-identical.
  - `test_catalogue.py`:
    - `test_rows_only_for_wanted_numbers`.
    - `test_unchanged_row_not_readded_and_changed_row_added`, where the period changes from 94.92 to 96.21.
    - `test_decay_date_parsed`.
    - `test_truncated_csv_rejected`: the header alone, without `NORAD_CAT_ID`.
  - `test_cli_collect.py`: `test_collect_survives_one_failing_source`. With a fake fetcher (injected through `cli.main(argv, fetcher=...)`), McCants raises while SeeSat-L and SATCAT succeed; the exit code is 0, sightings are stored, and the McCants state is untouched.

- [ ] **Step 3: Run** `.venv/bin/python -m pytest tests/test_mccants.py tests/test_catalogue.py tests/test_cli_collect.py -q`. Expected: FAIL (modules missing).

- [ ] **Step 4: Implement** `mccants.py`, `catalogue.py`, the store additions, and `collect` in `cli.py`, with an optional `fetcher` parameter on `cli.main` for tests.

- [ ] **Step 5: Run the same command.** Expected: all tests pass.

- [ ] **Step 6: Live check** (polite: about 45 requests at one per second).

Run: `.venv/bin/python -m pipeline collect --state build/state-live && wc -l build/state-live/mccants/sets.jsonl build/state-live/sightings/*.jsonl`
Expected: about 300 sets and the current month's sighting lines; `sources.json` shows `last_ok` for all three sources.

- [ ] **Step 7: Commit** `pipeline/ tests/` with the message `feat: McCants and catalogue collectors and the collect command`.

### Task 6: Workflows, stations and README (end of stage 1)

**Files:**
- Create: `.github/workflows/test.yml`, `.github/workflows/update-starshield.yml`, `state/stations.json`
- Modify: `.github/workflows/update-tle.yml`, `README.md`

**Interfaces:**
- Consumes: the CLI subcommands `starlink`, `contract-expect` and `collect`.
- Produces: `state/stations.json`, with coordinates as the observers published them on SeeSat-L:

```json
{"0794": {"height_m": 46, "lat_deg": 53.1096, "lon_deg": 6.1075},
 "4353": {"height_m": 0, "lat_deg": 52.15412, "lon_deg": 4.49081},
 "4355": {"height_m": -2, "lat_deg": 52.13878, "lon_deg": 4.49937},
 "9914": {"height_m": 50, "lat_deg": 52.5274, "lon_deg": 13.324},
 "9926": {"height_m": 13, "lat_deg": 51.991546, "lon_deg": 4.19886}}
```

- [ ] **Step 1: Write `test.yml`.** It triggers on `push` and `pull_request`. Steps: checkout@v4; setup-python@v5 with 3.12; `pip install --require-hashes -r requirements.lock`; setup-node@v4 with 20; `npm ci --prefix tests/contract`; `python -m pytest -q`.

- [ ] **Step 2: Rewrite `update-tle.yml`.** Keep `cron: '15 */2 * * *'`, `workflow_dispatch` and `permissions: contents: write`. Add `concurrency: {group: data-commit, cancel-in-progress: false}`. Steps:
  1. Install Python and Node as in `test.yml`.
  2. `python -m pipeline starlink --out tle/starlink.json --stamp tle/last_updated.txt`; on exit code 3, set `SKIP=true` and stop successfully.
  3. `python -m pipeline contract-expect --out build/expected.json tle/starlink.json && node tests/contract/check.mjs build/expected.json tle/starlink.json`.
  4. Commit `tle/starlink.json tle/last_updated.txt` when changed, with the message `Update Starlink TLEs $(cat tle/last_updated.txt)` and the existing bot identity.
  5. Push with `for i in 1 2 3; do git pull --rebase && git push && exit 0; sleep $((i*10)); done; exit 1`.

- [ ] **Step 3: Write `update-starshield.yml`.** Use `cron: '45 */2 * * *'` and `workflow_dispatch`, the same concurrency group and permissions. Steps: install Python; `python -m pipeline collect --state state`; commit `state/` with the message `Collect Starshield inputs <UTC time>`; push with the same retry loop.

- [ ] **Step 4: Validate the YAML.**

Run: `ruby -ryaml -e 'ARGV.each { |f| YAML.load_file(f) }' .github/workflows/*.yml && echo ok`
Expected: `ok`.

- [ ] **Step 5: Update the README.**
  - Add a `state/` row ("raw Starshield inputs: McCants element sets, SeeSat-L sightings, catalogue rows; maintained by the bot") to the data table.
  - Note that `tle/starlink.json` now includes six-digit catalogue numbers in alpha-5 form.
  - Add a "Sources and credits" section naming CelesTrak (Dr T.S. Kelso), Mike McCants' classified elements, and the SeeSat-L observers whose public sightings are used. List the stations by code from `state/stations.json`.

- [ ] **Step 6: Run the whole suite.**

Run: `.venv/bin/python -m pytest -q`
Expected: all tests pass.

- [ ] **Step 7: Commit** `.github/ state/stations.json README.md` with the message `ci: tests, Starlink rebuild through the pipeline, Starshield input collection`.

---

## Stage 2: Starshield from McCants and sightings

### Task 7: Pass grouping and pass reduction

**Files:**
- Create: `pipeline/passes.py`, `pipeline/astro.py`
- Test: `tests/test_passes.py`, `tests/test_astro.py`

**Interfaces:**
- Consumes: `model.Sighting`, `model.Pass`, `model.ElementSet`, `model.Reduction`, `model.Station`, `tleformat.shifted_satrec`, `config`.
- Produces:
  - `passes.group_passes(sightings: Iterable[Sighting]) -> list[Pass]`. Group by `(label, station)`; consecutive observation times less than `PASS_MAX_GAP` apart join a pass; keep passes with at least `PASS_MIN_POSITIONS` positions. The id is `f"{station}-{label}-{start:%Y%m%dT%H%M%S}"` and `posted` is the latest posted time of the pass's sightings. Results are sorted by `(start, station, label)`.
  - `astro.load_stations(path: Path) -> dict[str, Station]`.
  - `astro.reduce_pass(p: Pass, es: ElementSet, station: Station) -> Reduction | None`. Uses `skyfield` (`load.timescale(builtin=True)`, `EarthSatellite.from_satrec`, `wgs84.latlon`):
    1. Take at most `PASS_MAX_POSITIONS` positions, evenly spaced by index.
    2. For each position at clock time T, compare the observed J2000 direction with `(sat - site).at(T + τ).radec()` for τ from `−REDUCE_WINDOW_S` to `+REDUCE_WINDOW_S` in steps of `REDUCE_STEP_S`, and take the τ of minimum angular separation. Refine it with a parabola through the squared separations of the three nearest grid points. If the minimum is on the window edge, return None.
    3. The sideways miss is the separation at the best τ times the range. Its sign is that of `(u_obs − u_pred) · ĥ`, where `ĥ` is the unit orbit normal `r × v` from `sat.at(T + τ)`.
    4. Return `dt_s` = median τ (positive means the satellite is ahead), `xt_km` = median signed miss, `range_km` = median range, `scatter_s` = 1.4826 × the median absolute deviation of τ, and `n`, rounded as in Global Constraints.
  - `astro.orbit_angles(sat: Satrec, at: datetime) -> tuple[float, float]`: (RAAN in degrees, argument of latitude in degrees), from the TEME position and velocity.
  - `astro.plane_slot(sat: Satrec) -> tuple[int, int]`: at `GRID_REF`, `plane = round(((raan − GRID_RAAN0_DEG) mod 360) / PLANE_SPACING_DEG) mod N_PLANES` and `slot = round(((u − PHASE_STEP_DEG·plane − GRID_U0_DEG) mod 360) / SLOT_SPACING_DEG) mod N_SLOTS`.
  - `astro.separation(a: Satrec, b: Satrec, at: datetime) -> tuple[float, float]`: (RAAN difference in degrees, along-orbit separation in seconds = argument-of-latitude difference wrapped to (−180°, 180°] × `SEC_PER_DEG`).

- [ ] **Step 1: Write the failing tests.**
  - `test_astro.py`:
    - `test_plane_slot_values`: `USA354` gives (16, 0); the A0658 and 99275 fixture sets give (5, 13) and (9, 8).
    - `test_reduce_recovers_timing_offset`: find the first time after 2026-11-14T00:00:00Z at which USA354 is above 30° elevation from station 9926 (a 10 s scan). Build five synthetic sightings 5 s apart from there, each using the J2000 `radec()` of the USA354 orbit at its clock time T + 3.0 s. Assert `dt_s` = 3.0 ± 0.02 and `|xt_km| < 0.05`.
    - `test_reduce_sideways_sign`: synthetic sightings from copies of USA354 with RAAN ±0.02° give opposite signs, each with `|xt_km| > 0.5`.
    - `test_reduce_outside_window_returns_none`: an offset of 130 s.
    - `test_separation_same_orbit_shifted`: a copy shifted 5 s gives (0.0 ± 0.01, 5.0 ± 0.05).
  - `test_passes.py`:
    - `test_grouping`: three 61651 sightings at station 9926 at 17:41:09, 17:41:10 and 17:55:00 give one pass of 2; a sighting at another station is not grouped with them.
    - `test_pass_id_and_posted`.

- [ ] **Step 2: Run** `.venv/bin/python -m pytest tests/test_astro.py tests/test_passes.py -q`. Expected: FAIL (modules missing).

- [ ] **Step 3: Implement** `passes.py` and `astro.py`.

- [ ] **Step 4: Run the same command.** Expected: all tests pass.

- [ ] **Step 5: Commit** `pipeline/ tests/` with the message `feat: pass grouping and reduction against element sets`.

### Task 8: Tracks: ids, names, classes, merges and life cycle

**Files:**
- Create: `pipeline/tracks.py`
- Test: `tests/test_tracks.py`

**Interfaces:**
- Consumes: `ElementSet`, `CatalogueRow`, `astro.plane_slot`, `astro.separation`, `tleformat.parse_catnum`, `config`.
- Produces:
  - `tracks.is_placeholder(label: str) -> bool`: true for numeric labels from 80000 to 99999.
  - `tracks.assign_ids(sets: list[ElementSet]) -> dict[str, int]`. Real labels map to `parse_catnum(label)`. Placeholders map to `UNID_BASE + k`, where k (starting at 1) ranks the label by `(first first_seen, label)`. Ids never change, because raw inputs are append-only.
  - `tracks.track_name(first_set: ElementSet, track_id: int) -> str`: `"STARSHIELD " + name` when McCants' name, with `StarSh` and `train` removed and spaces collapsed, starts with `USA `; otherwise `f"STARSHIELD UNID {track_id}"`.
  - `tracks.classify(es: ElementSet) -> str`: `"operational"` when `|mean_motion − NOMINAL_MEAN_MOTION| ≤ MEAN_MOTION_TOL` and `|inclination − SHELL_INCLINATION_DEG| ≤ INCLINATION_TOL_DEG`, else `"low"`.
  - `tracks.merge_candidate(a: ElementSet, b: ElementSet, at: datetime) -> bool`: both operational, both epochs at least `at − MERGE_MAX_SET_AGE`, equal `plane_slot`, and `|along-orbit separation at at| ≤ MERGE_MAX_SEP_S`.
  - `tracks.Lineages(ids: dict[str, int])`:
    - `.find(label) -> str`
    - `.union(a, b, at, newest: dict[str, ElementSet]) -> str`. The survivor is the catalogued label over the placeholder, then the label with the newer set epoch, then the lower id. Records `merged_at[loser] = at` and returns the survivor.
    - `.labels(root) -> list[str]`, sorted.
    - `.merged_by(label, at) -> bool`.
  - `tracks.left_shell(rows: list[CatalogueRow]) -> bool`: some row has period in `SHELL_PERIOD_MIN` and inclination in `SHELL_INCL_CAT_DEG`, and a later row (by `seen`) does not.
  - `tracks.status_at(evidence: datetime, first_seen: datetime, decayed: bool, left: bool, now: datetime) -> str`, in this order:
    1. `"retired"` if decayed, if left, or if `now − evidence > RETIRE_AGE`;
    2. `"tentative"` if `evidence < first_seen − TENTATIVE_AGE`;
    3. `"stale"` if `now − evidence > STALE_AGE`;
    4. otherwise `"active"`.
  - `tracks.is_published(status, cls, evidence, now, low_enabled: bool) -> bool`: the status is `"active"` or `"stale"`, and either the class is `"operational"` or low is enabled and `now − evidence ≤ LOW_PUBLISH_AGE`.

- [ ] **Step 1: Write the failing tests** in `tests/test_tracks.py`. Shared helper in `conftest.py`: `make_set(label, *, epoch, first_seen, name="StarSh", dmean_anomaly_deg=0.0, mean_motion=14.96713484, inclination=None)` builds from `USA354` with `sgp4init`, re-dated with `shifted_satrec`, and exports with `export_lines`.
  - `test_ids`: with 99238 first seen before 99275, the ids are `{"59814": 59814, "A0658": 100658, "99238": 80001, "99275": 80002}`.
  - `test_names`: `"STARSHIELD USA 354"`, `"STARSHIELD UNID 80001"`, and `"STARSHIELD UNID 80002"` for `StarSh train`.
  - `test_classify`: USA354 is operational; the 99238 fixture (15.665 rev/day) is low; mean motion 14.96713484 with inclination 80.0 is low.
  - `test_merge_candidate`: identical elements under two labels gives True; mean anomaly +0.5° (8 s) gives False; one epoch 130 days old gives False; a low-class set gives False.
  - `test_union_survivor`: the catalogued label survives a placeholder; between two catalogued labels, the newer epoch survives.
  - `test_status_rules`: evidence 100 days old is stale; 250 days is retired; first seen 2026-07-09 with evidence from 2025-01-01 is tentative; decayed is retired.
  - `test_left_shell`: an inside row then an outside row gives True; an outside row then an inside row gives False.
  - `test_future_epoch_and_class_change`: a set with an epoch 2 h after `now` gives `"active"` without error; a label whose newest set has mean motion 15.40 classifies as low.
  - `test_low_publish_window`: with low enabled, evidence 9 days old publishes and 11 days does not; with low disabled, never.

- [ ] **Step 2: Run** `.venv/bin/python -m pytest tests/test_tracks.py -q`. Expected: FAIL (module missing).

- [ ] **Step 3: Implement** `tracks.py`.

- [ ] **Step 4: Run the same command.** Expected: all tests pass.

- [ ] **Step 5: Commit** `pipeline/ tests/` with the message `feat: track ids, names, classes, merges and life cycle`.

### Task 9: The engine sweep

**Files:**
- Create: `pipeline/engine.py`
- Test: `tests/test_engine.py`

**Interfaces:**
- Consumes: everything from Tasks 1, 7 and 8; `iod.parse_iod_line`; `passes.group_passes`.
- Produces (all frozen dataclasses except `EngineResult`):
  - `Prediction(set: ElementSet, delta_s: float, fix: datetime)`.
  - `Figure(n: int, median_s: float | None, p68_s: float, p95_s: float, fallback: bool)`.
  - `ScoreRecord(pass_id, track: int, cls: str, station, group_start: datetime, posted: datetime, gap_d: float | None, err_s: float, err_base_s: float, xt_km: float)`.
  - `PassOutcome(pass_id, label, station, start: datetime, track: int | None, reason: str)`, where `reason` is one of `associated`, `no-track`, `unknown-station`, `reduce-failed`, `gate-sideways`, `gate-timing`.
  - `TrackState(id: int, name: str, labels: tuple[str, ...], cls: str, status: str, published: bool, prediction: Prediction, last_sighting: datetime | None, last_seen: datetime, band: str, p68_s: float, p95_s: float, slot: tuple[int, int] | None)`.
  - `EngineResult(now, tracks: list[TrackState], scores: list[ScoreRecord], outcomes: list[PassOutcome], figures: dict[str, dict[str, Figure]], corrections: dict[str, float], reductions: dict[tuple[str, str], Reduction | None])`.
  - `Reducer = Callable[[Pass, ElementSet, Station], Reduction | None]`.
  - `run_engine(sets, raw_sightings, catalogue, stations, now, *, reducer: Reducer = astro.reduce_pass, cache: dict | None = None, low_enabled: bool = LOW_CLASS_ENABLED) -> EngineResult`.
  - `band_of(days: float) -> str`, using `BANDS` (upper bound inclusive).
  - `figures_at(scores, cls, at) -> dict[str, Figure]`.
  - `station_correction(scores, station, at) -> float`.

**Algorithm** (one chronological sweep; every lookup at time T uses only sets with `first_seen ≤ T`, merges made by T, and passes with `posted ≤ T`):

1. Inputs are only those with `first_seen ≤ now` or `posted ≤ now`. Parse sightings with `parse_iod_line` and drop the unparseable. Group passes, keeping those starting before `now`. Assign ids with `assign_ids`.
2. Events: each set at `(first_seen, 0, label, set_id)` and each pass at `(start, 1, pass_id)`, processed in sorted order. Reductions go through `cache[(pass_id, set_id)]`, computed with `reducer` on a miss; every key used is recorded in `result.reductions`.
3. **Set event at t.** Register the set. If it is operational, then for every other label (sorted) with a different root whose newest available set S′ passes `merge_candidate(set, S′, t)`, union the two unless any associated pass of one root and any of the other, both posted by t, started within `GROUP_WINDOW` of each other.
4. **Pass event at T.**
   1. An unknown station gives `unknown-station`; a label with no available set gives `no-track`.
   2. Let root = `find(label)`. If root's latest group started less than `GROUP_WINDOW` before T, join it, with its prediction, corrections and figures frozen. Otherwise open a group at T: `prediction = predict(root, T)`, `corrections = {s: station_correction(scores, s, T)}`, `figures = figures_at(scores, class of prediction.set, T)`, `gap = T − previous group start` (None for the first group).
   3. Reduce the pass against the group's set; None gives `reduce-failed`.
   4. Compute `miss = dt_s − corrections[station] − delta_s` and gate band `band_of(gap or (T − set epoch) in days)`; then `limit = max(GATE_TIMING_MIN_S, GATE_TIMING_SIGMAS × figures[band].p68_s)`. `|xt_km| > GATE_SIDEWAYS_KM` gives `gate-sideways`; `|miss| > limit` gives `gate-timing`.
   5. Otherwise the pass is associated. Append it to the group and add a `ScoreRecord` with `err_s = miss` and `err_base_s = dt_s` (the miss against McCants as published: no shift, no correction).
   6. A group left with no associated pass is discarded.
5. **predict(root, T).**
   1. S is the root's available set with the largest epoch (ties broken by later `first_seen`, then `set_id`).
   2. G is the root's latest group that has members posted by T, using only those members.
   3. If G exists and `G.start > S.epoch + RETIME_MIN_LEAD`, then `delta_s` = median over those members of `(reduce(member, S).dt_s − station_correction(scores, member.station, T))`, skipping None reductions (0 if none remain), and `fix = G.start`. Otherwise `delta_s = 0` and `fix = S.epoch`.
6. **station_correction(scores, s, T)** is 0 for `STATION_ZERO`. Otherwise take scores with `group_start` in `[T − STATION_WINDOW, T)` and posted by T. When both station s and `STATION_ZERO` have at least `STATION_MIN_N` of them, it is `median(err_base_s of s) − median(err_base_s of STATION_ZERO)`, rounded to 3 decimals; otherwise 0.
7. **figures_at(scores, cls, T)** takes groups (track, `group_start`) of class cls with `group_start` in `[T − SCORE_WINDOW, T)` and `gap_d` not None, using members posted by T. Each group's error is the median of its members' `err_s`, banded by `gap_d`. A band with at least `MIN_BAND_N` groups gets `Figure(n, median |e|, 68th percentile |e|, 95th percentile |e|, False)`, using `numpy.percentile` with linear interpolation and rounded to 3 decimals. Otherwise it gets `Figure(n, None, *FALLBACK_OPERATIONAL[band] or FALLBACK_LOW, True)`.
8. **At now**, for every root:
   - the prediction is `predict(root, now)`, and the class comes from its set;
   - `last_sighting` is the latest associated member start posted by now; `evidence = max(set epoch, last_sighting)`;
   - `last_seen = evidence`, and `band = band_of(now − (last_sighting or set epoch))`;
   - p68 and p95 come from `figures_at(scores, cls, now)[band]`;
   - for the status, `decayed` and `left_shell` use the root's catalogued labels' rows seen by now;
   - `slot = plane_slot(shifted_satrec(set.satrec(), delta_s))` for the operational class, else None;
   - the id is `ids[root]` and the name is `track_name` of the root label's first set;
   - `published = is_published(...)`.
   - Tracks are sorted by id; scores by `(group_start, pass_id)`; outcomes by `(start, pass_id)`.

- [ ] **Step 1: Write the failing tests** in `tests/test_engine.py`. Use a `StubReducer(table)` that returns `Reduction(dt, xt, 1000.0, 0.05, 3)` from a `{(pass_id, set_id): (dt, xt)}` table (default `(0.0, 0.5)`), and helpers that build raw sightings for a pass with 3 positions.
  - `test_prediction_uses_only_public_evidence`: a pass observed on day 10, posted on day 11, with dt 2.0. A later pass on day 10.8 is scored against `delta_s` 0; a pass on day 11.2 is scored against `delta_s` 2.0.
  - `test_retime_only_when_sighting_newer_than_set_by_12h`: set epoch on day 10.0; a group on day 10.3 leaves `delta_s` 0 for the next group; a group on day 10.6 sets it.
  - `test_group_scored_against_prediction_before_its_first_pass`: two passes 3 h apart at stations 9926 and 0794 share one prediction and one group. The first group's `gap_d` is None; the second group's `gap_d` is the gap between group starts.
  - `test_gates`: a sideways miss of 9 km gives `gate-sideways`. With fallback p68 0.56, a miss of 4.1 s gives `gate-timing` and 3.9 s is associated.
  - `test_station_correction`: 30 scores from 0794 with `err_base` 0.3 and 30 from 9926 with 0.1 in the window give 0.2; 29 give 0.0; 9926 is always 0.0.
  - `test_figures_fallback_and_window`: 29 groups give the fallback values from config; 30 give percentiles; groups older than 120 days are ignored.
  - `test_relabel_merge`: sets for 99005, then the identical set under 62163 first seen 30 days later. One track has id 62163 and labels `("62163", "99005")`; passes labelled 99005 from before the relabel count as that track's sightings.
  - `test_no_merge_when_both_sighted_same_night`.
  - `test_unknown_station_and_no_track`.
  - `test_cache_is_transparent`: running with an empty cache, then with the cache from the first run, gives equal results, and the second run calls the reducer zero times.

- [ ] **Step 2: Run** `.venv/bin/python -m pytest tests/test_engine.py -q`. Expected: FAIL (module missing).

- [ ] **Step 3: Implement** `engine.py` following the algorithm. Keep sorting explicit at every step for determinism.

- [ ] **Step 4: Run the same command.** Expected: all tests pass.

- [ ] **Step 5: Commit** `pipeline/ tests/` with the message `feat: chronological engine with association, re-timing, scoring and error figures`.

### Task 10: Publishing the Starshield file

**Files:**
- Create: `pipeline/publish.py`
- Modify: `pipeline/validate.py`, `pipeline/cli.py` (add `starshield`)
- Test: `tests/test_publish.py`, `tests/test_validate_starshield.py`, `tests/test_cli_starshield.py`

**Interfaces:**
- Consumes: `EngineResult`, `TrackState`, `tleformat`, `astro.separation`, the stores, `jsonio`.
- Produces:
  - `publish.publish_epoch(now) -> datetime`: 00:00 UTC of `now`'s date.
  - `publish.build_entries(result) -> list[dict]`. One entry per published track, sorted by id, with keys `class`, `id`, `last_seen` (`YYYY-MM-DD`), `line1`, `line2`, `name`, `p68_s`, `p95_s` (2 decimals), `slot` (`[plane, slot]` or null) and `stale` (bool). The lines come from `export_lines(shifted_satrec(set.satrec(), delta_s, redate_to=publish_epoch(now)), id, set.intl)`.
  - `publish.build_meta(result, entries, sources: dict) -> dict`, containing:
    - `schema` (1);
    - `generated` (`iso(now)`);
    - `counts`: `{class: {status: n}}` over all tracks, plus a `published` total;
    - `accuracy`: `{class: {band: {n, median_s, p68_s, p95_s, fallback}}}` from `result.figures` at now;
    - `sources`: `{name: last_ok}`.
  - `publish.load_cache(state_dir) -> dict[(pass_id, set_id), Reduction | None]`.
  - `publish.write_state(state_dir, result)`, which rewrites:
    - `state/passes/YYYY-MM.jsonl`: one row per pass, holding `id`, `label`, `station`, `start`, `posted`, `n`, `track`, `reason`, and `reductions` (`{set_id: {dt_s, xt_km, range_km, scatter_s, n} | null}`, only the keys used);
    - `state/tracks.json`: every track's state fields, with times in ISO form;
    - `state/scores/YYYY-MM.jsonl`, by `group_start` month.
  - `validate.check_starshield(entries, previous: list[dict] | None, now) -> None`:
    - `check_lines(entries)`;
    - altitude at now and now + 24 h inside `ALT_RANGE_KM`;
    - names unique and ids unique;
    - ids between `UNID_BASE` and 99999 must lie in `UNID_BASE + 1 … UNID_MAX`;
    - no two operational entries with `|RAAN difference| ≤ SAME_PLANE_TOL_DEG` and `|along-orbit separation at now| ≤ MERGE_MAX_SEP_S`;
    - the operational count is at least `(1 − MAX_OPERATIONAL_DROP) ×` the previous file's operational count, when that count is greater than 0.
  - CLI `python -m pipeline starshield --state DIR --out DIR [--now ISO]`:
    1. Load the stores, stations and cache.
    2. Run `run_engine(..., low_enabled=config.LOW_CLASS_ENABLED)` and build the entries and meta.
    3. Run `check_starshield` against the previous `out/starshield.json`.
    4. Only then write `out/starshield.json` (`write_compact_json`, sorted keys), `out/starshield.meta.json` (`write_json`) and the state files.
    5. Exit 1 on a validation failure with nothing written; exit 0 otherwise.

- [ ] **Step 1: Write the failing tests.**
  - `test_publish.py`:
    - `test_entry_fields_and_order`, on a hand-built `EngineResult` with two published tracks and one unpublished.
    - `test_published_lines_reproduce_prediction`: the published line pair at t equals the prediction set at t + `delta_s`, within 0.01 km, for t = now and now + 30 h.
    - `test_epoch_is_publish_day_midnight`.
    - `test_write_state_round_trips_cache`: `write_state`, then `load_cache`, returns the same keys and values.
  - `test_validate_starshield.py`:
    - `test_duplicate_in_same_slot_rejected`: USA354 under two ids, 3 s apart.
    - `test_altitude_out_of_range_rejected`: mean motion 13.0 rev/day.
    - `test_operational_drop_rejected`: 89 against a previous 100.
    - `test_unidentified_id_range`: 80000 is rejected and 80001 accepted.
    - `test_valid_file_passes`.
  - `test_cli_starshield.py`, on a tiny state built in `tmp_path` (the fixture sets with `first_seen` 2026-11-20 and no sightings), `--now 2026-12-05T06:00:00Z`:
    - `test_writes_outputs_and_is_byte_identical_on_rerun`: two runs into separate copies give identical bytes for every written file.
    - `test_validation_failure_writes_nothing`: a previous `starshield.json` with 100 operational entries gives exit 1, with every file's modification time unchanged.

- [ ] **Step 2: Run** `.venv/bin/python -m pytest tests/test_publish.py tests/test_validate_starshield.py tests/test_cli_starshield.py -q`. Expected: FAIL.

- [ ] **Step 3: Implement** `publish.py`, the validation additions and the CLI subcommand.

- [ ] **Step 4: Run the same command.** Expected: all tests pass.

- [ ] **Step 5: Commit** `pipeline/ tests/` with the message `feat: publish starshield.json with error figures and pre-write validation`.

### Task 11: Replay fixture and replay marks

**Files:**
- Create: `pipeline/history.py`, `pipeline/report.py`, `tests/fixtures/replay/` (generated, then committed)
- Modify: `pipeline/cli.py` (add `make-fixture`, `replay`)
- Test: `tests/test_report.py`, `tests/test_replay.py`

**Interfaces:**
- Consumes: `Fetcher` (with `headers`), the stores, `mccants.parse_starshield`, `seesat.parse_message`/`index_messages`/`month_name`, `catalogue.rows_from_csv`, `run_engine`, `publish.write_state`/`build_entries`/`build_meta`.
- Produces:
  - `history.mirror_commits(fetcher, path: str, until: datetime) -> list[tuple[str, datetime]]`: from `https://api.github.com/repos/{MIRROR_REPO}/commits?path={path}&per_page=100&page=N`, paginated until a page has fewer than 100 commits; returns (sha, author date), oldest first, up to `until`. Sends `Authorization: Bearer $GITHUB_TOKEN` when the variable is set.
  - `history.backfill(state_dir, fetcher, since: datetime, until: datetime) -> dict`:
    1. Every StarSh set from `https://raw.githubusercontent.com/{MIRROR_REPO}/{sha}/tle/classfd.tle` at each commit, with `first_seen` = the commit date.
    2. Every message in each SeeSat-L month from `since` to `until`, keeping lines posted by `until`, and marking all fetched messages seen in `sources.json`.
    3. Catalogue rows for the sets' real numbers from the last `tle/satcat.csv` commit by `until`, with `seen` = that commit date.
    4. Returns the counts.
  - `report.Marks(bands: dict[str, dict], baseline: dict[str, dict], overall: dict, sideways: dict, association: float, relabels: dict[str, bool], passed: bool, failures: list[str])`.
  - `report.replay_marks(result: EngineResult, cut: datetime) -> Marks`. Scored groups are the operational-class groups with `group_start ≥ cut` and `gap_d` not None, merged by median. Bands are merged into `0-3` (gap ≤ 3), `3-14`, `14-60` and `60+`. The checks are:
    - each band's median and p95 of |error| against `REPLAY_MARKS`;
    - the overall median against the overall median of the same groups' `err_base_s` (median by group);
    - the `0-3` p95 against `REPLAY_BASELINE_P95_RATIO` × the baseline `0-3` p95;
    - sideways |`xt_km`| over associated passes after cut against `REPLAY_SIDEWAYS_KM`;
    - the association rate: associated passes after cut over all passes after cut except `no-track` and `unknown-station`, against `REPLAY_MIN_ASSOCIATION`;
    - each `RELABEL_PAIRS` pair must share one track id at `result.now`.
  - `report.format_marks(m) -> str`, a plain-text table.
  - CLI `python -m pipeline make-fixture --out DIR --since 2026-07-01T00:00:00Z --until 2026-11-28T23:59:59Z` calls `backfill` into the fixture directory, copies `state/stations.json`, and writes `MANIFEST.json` (since, until, counts).
  - CLI `python -m pipeline replay --fixture DIR --work DIR [--now REPLAY_NOW] [--cut REPLAY_CUT]` copies the fixture into `--work` (reusing an existing cache there), runs the engine, writes outputs and `replay_report.json`, and prints `format_marks`. Exit 0 when every mark passes, 2 otherwise.

- [ ] **Step 1: Write the failing test** `tests/test_report.py`, using hand-built `ScoreRecord`s and `PassOutcome`s:
  - `test_band_merge_and_percentiles`;
  - `test_baseline_comparison`;
  - `test_association_rate_excludes_no_track_and_unknown_station`;
  - `test_relabel_pairs_checked`.

- [ ] **Step 2: Run** `.venv/bin/python -m pytest tests/test_report.py -q`. Expected: FAIL.

- [ ] **Step 3: Implement** `history.py`, `report.py` and both subcommands. Then run `report` tests. Expected: pass.

- [ ] **Step 4: Build the fixture** (network, about 600 requests at one per second, 10–15 minutes).

Run: `GITHUB_TOKEN=$(gh auth token) .venv/bin/python -m pipeline make-fixture --out tests/fixtures/replay --since 2026-07-01T00:00:00Z --until 2026-11-28T23:59:59Z && du -sh tests/fixtures/replay && cat tests/fixtures/replay/MANIFEST.json`
Expected: under 5 MB, sets from 2026-07-09 onward, and sighting files for 2026-07 to 2026-11.

- [ ] **Step 5: Write the replay test** `tests/test_replay.py` (`@pytest.mark.replay`):
  - `test_replay_meets_marks`: copy the fixture into `tmp_path / "a"`, run the engine with `REPLAY_NOW`, compute `replay_marks(result, REPLAY_CUT)`, and assert `marks.passed`, with `format_marks(marks)` as the failure message.
  - `test_replay_rerun_with_cache_is_byte_identical`: write outputs from run a; copy the fixture plus run a's `state/passes` into `tmp_path / "b"`; run again; assert every file under `tle/` and the derived `state/` files is byte-identical between a and b.

- [ ] **Step 6: Run the replay.**

Run: `.venv/bin/python -m pytest tests/test_replay.py -q -m replay`
Expected: 2 passed. If a mark fails, do not change it. Record the measured figures from `format_marks` in the task report; only the project owner may relax a mark.

- [ ] **Step 7: Commit** `pipeline/ tests/` with the message `test: frozen replay fixture and the spec's pass marks`.

### Task 12: Bootstrap and the live Starshield job (end of stage 2)

**Files:**
- Modify: `pipeline/cli.py` (add `bootstrap`), `.github/workflows/update-starshield.yml`, `README.md`

**Interfaces:**
- Consumes: `history.backfill`, the `starshield` subcommand's internals.
- Produces: CLI `python -m pipeline bootstrap --state DIR --out DIR --since ISO [--now ISO]`, which runs `backfill(state, fetcher, since, now)` and then exactly what `starshield` does.

- [ ] **Step 1: Write the failing test** `test_bootstrap_runs_backfill_then_publish` in `tests/test_cli_starshield.py`. With a fake fetcher serving one mirror commit (holding the fixture classfd), one SeeSat-L month with one message, and one satcat file, the exit code is 0, `starshield.json` exists, and `sources.json` marks that month's message seen.

- [ ] **Step 2: Run it.** Expected: FAIL. **Implement.** **Run again.** Expected: PASS.

- [ ] **Step 3: Update `update-starshield.yml`.**
  - Add a `workflow_dispatch` input `mode` (choices `update` and `bootstrap`, default `update`).
  - `update` runs `collect`, then `starshield --state state --out tle`.
  - `bootstrap` runs `bootstrap --state state --out tle --since 2026-07-01T00:00:00Z` with `GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}`.
  - Both modes then install Node and run `contract-expect` and `check.mjs` on `tle/starshield.json`.
  - Commit `state/ tle/starshield.json tle/starshield.meta.json` with the message `Update Starshield tracks <UTC time>`.
  - Validate the YAML as in Task 6.

- [ ] **Step 4: Dry-run the bootstrap locally into a scratch directory** (network, 10–15 minutes).

Run: `GITHUB_TOKEN=$(gh auth token) .venv/bin/python -m pipeline bootstrap --state build/boot/state --out build/boot/tle --since 2026-07-01T00:00:00Z && .venv/bin/python -m pipeline contract-expect --out build/boot/expected.json build/boot/tle/starshield.json && node tests/contract/check.mjs build/boot/expected.json build/boot/tle/starshield.json && .venv/bin/python -c "import json; m=json.load(open('build/boot/tle/starshield.meta.json')); print(m['counts']); print(m['accuracy']['operational'])"`
Expected: the contract check passes, about 200 or more operational tracks are published, and the accuracy bands are populated. Do not copy `build/boot/` into the repo; the real bootstrap runs from the workflow once the owner merges.

- [ ] **Step 5: Update the README.**
  - Add rows for `tle/starshield.json` and `tle/starshield.meta.json`.
  - List the entry fields and their meaning, from spec section 6.8.
  - State the suggested StarNav rule: use an entry for picking only when `p95_s ≤ 4`.
  - Explain that the error figures are measured from the scoring record.
  - Credit the mirror `caelo-works/tle-mirror` for McCants' dated history.

- [ ] **Step 6: Run the whole suite.** Run: `.venv/bin/python -m pytest -q`. Expected: all tests pass, replay included.

- [ ] **Step 7: Commit** `pipeline/ tests/ .github/ README.md` with the message `feat: bootstrap and live Starshield publishing job`.

---

## Stage 4: Low class and reporting

### Task 13: Publishing the low class

**Files:**
- Modify: `pipeline/config.py` (`LOW_CLASS_ENABLED = True`)
- Test: `tests/test_low_class.py`, `tests/test_validate_starshield.py`

**Interfaces:**
- Consumes: `run_engine(low_enabled=...)`, `build_entries`, `check_starshield`.
- Produces: low-class entries in `starshield.json`, with `class: "low"`, `slot: null`, and `p68_s`/`p95_s` from the low figures (fallback 15.0/15.0). The duplicate check in `check_starshield` already covers only the operational class.

- [ ] **Step 1: Write the failing tests** in `tests/test_low_class.py`, using the 99238 fixture set (`StarSh train`, 15.665 rev/day, altitude in range):
  - `test_low_track_published_within_10_days`: evidence 9 days old publishes with `class` `"low"` and `p95_s` 15.0.
  - `test_low_track_hidden_after_10_days`: 11 days old does not publish.
  - `test_two_low_tracks_close_together_pass_validation`: two copies 3 s apart pass `check_starshield`.

- [ ] **Step 2: Run** `.venv/bin/python -m pytest tests/test_low_class.py -q`. Expected: FAIL, because low tracks are not published while `LOW_CLASS_ENABLED` is False.

- [ ] **Step 3: Set `LOW_CLASS_ENABLED = True`.** Adjust only what the failing tests show is needed.

- [ ] **Step 4: Run** `.venv/bin/python -m pytest -q -m "not replay"`, then `.venv/bin/python -m pytest -q -m replay`. Expected: all tests pass, and the replay marks are unchanged; they cover only the operational class.

- [ ] **Step 5: Commit** `pipeline/ tests/` with the message `feat: publish low-class Starshield tracks while their evidence is fresh`.

### Task 14: STATUS.md

**Files:**
- Create: `pipeline/status.py`
- Modify: `pipeline/cli.py` (`starshield` and `bootstrap` take `--status PATH`), `.github/workflows/update-starshield.yml` (pass `--status STATUS.md` and commit it), `README.md` (link `STATUS.md`)
- Test: `tests/test_status.py`

**Interfaces:**
- Consumes: `EngineResult`, the entries, the meta, `Sources`.
- Produces: `status.render(result, entries, sources: dict, now) -> str`, deterministic Markdown with these sections:
  1. A title and generation time.
  2. **Tracks**: a table of counts by class and status, plus the published total.
  3. **Accuracy (last 120 days)**: one row per class and band, with n, median, p68, p95, and "fallback" when the figure is not measured. For the operational class, a second table compares our median with McCants' as published (`err_base_s`) on the same groups.
  4. **Sources**: name, last successful fetch, and **FAILING for N days** when `now − last_ok > SOURCE_ALERT_AGE`.
  5. **Sightings**: associated passes and distinct tracks for each of the last 8 ISO weeks.
  6. **Unmatched passes (last 30 days)**: counts by outcome reason.

- [ ] **Step 1: Write the failing tests** in `tests/test_status.py`, on a hand-built result:
  - `test_contains_sections_in_order`;
  - `test_failing_source_flagged`: `last_ok` 4 days old gives `FAILING for 4 days`;
  - `test_fallback_marked`;
  - `test_render_is_deterministic`: two renders are equal strings.

- [ ] **Step 2: Run** `.venv/bin/python -m pytest tests/test_status.py -q`. Expected: FAIL.

- [ ] **Step 3: Implement** `status.py` and the CLI option. The CLI writes `STATUS.md` only after validation passes, like the other outputs. Update the workflow and README.

- [ ] **Step 4: Run** `.venv/bin/python -m pytest -q`. Expected: all tests pass. Then run `ruby -ryaml -e 'ARGV.each { |f| YAML.load_file(f) }' .github/workflows/*.yml && echo ok`. Expected: `ok`.

- [ ] **Step 5: Commit** `pipeline/ tests/ .github/ README.md` with the message `feat: STATUS.md coverage, accuracy and source health report`.
