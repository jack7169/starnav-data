# Starshield track database: design

Date: 2026-12-05. Status: approved by the project owner on 2026-12-05, with stage 3 deferred (section 10). Nothing described here is built yet.

## 1. Intent

StarNav's HUD draws a "link line" from the aircraft's terminal to the satellite it is using. For Starshield terminals that needs Starshield satellite positions, and the official catalogue withholds those orbits.

This project adds an automated job to this repo that derives Starshield orbits from open sources only, keeps them current, and publishes them next to `tle/starlink.json` with an honest error figure for every satellite.

**How StarNav uses the data today** (read from the TL-Starnav, Kuruka-Starnav and Starnav code on 2026-12-05):

- The HUD (`www-next/src/hooks/useSatellites.ts`) looks for Starlink elements in this order: the browser's two-hour cache, then the device's own backend (`/api/starnav/tle`), and only if that fails, `tle/starlink.json` from this repo.
- The device backend (`starnav/helper.py`) fetches CelesTrak directly in TLE format. So this repo's file is the fallback path, not the main one.
- Entries are `{name, line1, line2}`. The worker (`www-next/src/workers/sgp4Worker.ts`) passes the two lines to `satellite.js` v5 `twoline2satrec`, keys satellites by `name`, propagates at 5 Hz and keeps those above 10° elevation. No StarNav code reads the catalogue number out of a Starlink line.
- `www-next/src/lib/boresight.ts` picks the satellite nearest the dish's reported boresight, within 15°, and the HUD draws the line to that satellite's propagated position.

So a position error either tilts the line or makes the pick jump to a neighbouring Starlink. One second of error along the orbit is about 7.6 km, which is about 0.75° on the sky when the satellite is overhead.

## 2. What the data says

Measured on 2026-12-05 from public data: sightings posted to the SeeSat-L list between 31 Jul and 28 Nov 2026, 92 dated versions of Mike McCants' element file from 9 Jul to 4 Dec 2026, and the CelesTrak catalogue. A "pass" is one satellite crossing over one observing station, recorded as a handful of timed sky positions.

**The operational shell**

- About 245 satellites at 575 km, 70° inclination.
- They sit on a regular grid: 24 plane positions 15° apart (21 occupied), 30 slot positions 12° apart in each plane, with slots stepping 1.50° from one plane to the next. Grid alignment across the fleet is 0.997.
- Each satellite's long-run position is offset from its ideal grid slot by 2.6 s (one sigma). The grid identifies a satellite's slot; it cannot supply its timing.

**Sightings**

- 3,302 sighting lines form 1,297 passes of 244 satellites (station 0794: 703 passes, station 9926: 587, station 9914: 7). 987 passes have two or more timed positions. Between 18 and 152 distinct satellites are sighted per week. A typical satellite is seen about once a month.
- One pass fixes timing along the orbit to 0.04 s (median scatter within a pass) and sideways position to 0.008°.
- The two main stations differ by a steady 0.11 s.

**How satellites move**

- Sideways: McCants' newest published orbit is within 1.6 km (median) and 4.2 km (95th percentile) of the sightings. An orbit that is never updated stays within 1.6 km and 5.4 km for 80 days.
- Along the orbit: each satellite wanders on its own. Predicting from plane neighbours or from the whole shell gave no improvement. Each satellite also has its own slightly different mean motion: McCants' sets vary by a few parts in ten million, worth up to about 0.02 s per day.
- Jumps are rare: 2 of 1,297 passes were more than 40 s from prediction.

**Prediction error, tested strictly forward in time**

Every prediction used only material public before the sighting. Figures are for sightings after 15 Sep 2026; the earlier weeks were used for tuning. Passes of one satellite within 12 hours count as one sighting, and a satellite's first sighting is not scored. There are 406 scored sightings in this window.

| Time since that satellite's previous sighting | McCants as published: median / 95% | His newest orbit, re-timed where he lags: median / 95% |
|---|---|---|
| Up to 3 days | 0.62 s / 3.0 s | 0.39 s / 1.7 s |
| 3–7 days | 0.55 s / 2.6 s | 0.55 s / 2.3 s |
| 7–14 days | 0.52 s / 2.7 s | 0.52 s / 2.0 s |
| 14–30 days | 0.90 s / 2.9 s | 0.90 s / 3.0 s |
| 30–60 days | 1.09 s / 3.5 s | 1.06 s / 3.5 s |
| Over 60 days | 1.31 s / 3.6 s | 1.31 s / 3.6 s |
| All together | 0.88 s / 3.2 s | 0.80 s / 3.1 s |

- Re-timing from raw sightings helps only where McCants has not yet absorbed the latest sighting. That applied to 77 of the 406 sightings. His file lags the sightings by a median 2.5 days.
- Three other predictors were tried on the same footing: holding the last sighting, a filter that reverts toward a centre, and a filter that learns each satellite's drift rate. None beat the re-timed column. The drift filter's own error bars were badly overconfident (38% of sightings inside one sigma).
- Accuracy varies by period: over the whole four months the re-timed median is 0.64 s, against 0.80 s in the later window alone.
- An earlier version of this table showed better long-gap figures. It measured each satellite against an orbit chosen with hindsight and is superseded.

**Matching sightings to tracks without observer labels**

With tracks seeded only from what McCants had published by 15 Sep 2026 and observer labels ignored, 409 of 411 later passes of those satellites matched a track by geometry alone, and all 409 agreed with the observer's label. A further 70 passes belonged to satellites McCants listed only later: 20 were existing satellites under a new label, 50 were satellites with no track.

**McCants' file**

- 300 entries labelled `StarSh`: 255 at the operational mean motion, 45 elsewhere.
- 92% of his updates have a public sighting of that satellite within a day.
- When he identifies a satellite he replaces its placeholder number with its catalogue number. Eleven such relabellings happened between 24 Sep and 30 Oct 2026 (appendix A); nine kept the same element set and the other two moved less than 2 s. The two labels never appeared in the same file, so his file has no true duplicates.
- It keeps entries whose elements are over two years old.

**Everything else**

- The CelesTrak catalogue lists 207 withheld satellites at the operational shell and 199 below it (new low batches at 280–380 km, some at 80° inclination, and satellites still raising). It gives altitude and inclination for 427 of 434, refreshed irregularly, and never position along the orbit.
- Elements for the low satellites go stale fast: of 18 measured cases, the miss was 26 km (median) within a week and reached hundreds to thousands of km within two months.
- A Starlink sits within 2° of a Starshield satellite 7–9% of the time and within 1° 1–2% of the time. Only one or two operational Starshield satellites are above 25° at once at mid-latitudes, and at 35°N none is for 17% of the time. A terminal therefore cannot be served by this shell alone.
- `tle/starlink.json` holds 10,571 satellites; 11,179 are in orbit. The 606 with six-digit catalogue numbers are missing because CelesTrak's TLE format cannot carry them. StarNav's backend fetch has the same gap.

**Checked on 2026-12-05**

- CelesTrak's CSV format returns catalogue number 100001 where its TLE format answers "No GP data found".
- Python `sgp4` 2.27 writes that satellite's lines in alpha-5 form (`A0001`), and `satellite.js` 5.0.0 reads them and agrees to 0.1 m.
- Re-dating a drag-free element set by 45 days with the propagator's own secular rates is exact; after rounding to TLE text the difference is 5 m.

## 3. Goals, non-goals, anti-goals

**Goals**

1. Publish `tle/starshield.json`, refreshed automatically, in the entry shape StarNav already reads, plus an expected-error figure and last-sighting date for every satellite.
2. Never be less accurate than McCants' file as published, be clearly better for recently sighted satellites, and prove both continuously: every new sighting is scored against the prediction before it is used.
3. Remove long-dead entries from his file, and keep each satellite's history when he relabels it.
4. Keep working if McCants' file stops updating. This is stage 3, which is deferred; the history stored from stage 1 onward keeps it possible.
5. Publish low satellites as clearly flagged best-effort entries.
6. Rebuild `tle/starlink.json` so it contains every Starlink in orbit.
7. Fetch politely from volunteer-run sources.

**Non-goals**

- No hardware of any kind: no terminal queries, cameras, or receivers.
- No Space-Track data. It needs a login and restricts passing on analysis of its data.
- No changes to StarNav. Three follow-ups there are outside this project: loading the new file, using the error figure when picking, and fixing the backend's own CelesTrak fetch, which has the same six-digit gap.
- No attempt to work out which `USA` number an unidentified track is. Link lines need positions, not identities.
- Not real time. The data improves when someone posts a sighting.

**Anti-goals** (failure even if it runs)

- A confident line to the wrong place. No entry is published without an error figure, and entries with no recent evidence are marked stale.
- Breaking StarNav in the field. A bad file must never be committed.
- Hammering volunteer servers.
- Silent decay. If sources go quiet, the published error figures must grow and the status page must say so.
- State that cannot be rebuilt. Everything derived must be reproducible from the raw inputs stored in the repo.

## 4. Constraints

- Open sources only (decided by the project owner).
- Runs in GitHub Actions in this public repo, committing as the existing bot does.
- Deterministic: the same inputs produce byte-identical outputs.
- The job has write access to data that aircraft systems read, so dependencies are pinned with hashes and downloaded content is parsed defensively (size limits, no archive extraction to disk, no evaluation of fetched text).
- Credit sources in the README.

## 5. Approaches considered

**A. Republish McCants.** One workflow step filters and reformats his file. Simplest. Inherits his 2.5-day lag and stale entries, gives no error estimate, and stops if his file stops.

**B. Re-time McCants from raw sightings.** Keep his orbits, reset each satellite's timing from its latest public sighting. Better than A for satellites sighted in the last three days, equal otherwise. Still depends on his file, and has no memory between runs.

**C. Own track database.** The repo holds a record per satellite and updates it from sightings, with McCants' orbits as the backbone while they keep coming. Most code. It is the only option that scores itself, keeps a satellite's history across relabellings, and can keep going without his file.

A grid-only model was dropped: satellite positions sit 2.6 s off the ideal grid.

**Chosen: C**, by the project owner on 2026-12-05. After the corrected comparison (section 2) the owner kept C and deferred stage 3.

## 6. Design

### 6.1 Sources

| Source | Address | Checked | Used for |
|---|---|---|---|
| SeeSat-L archive | `satobs.org/seesat/<Mon-YYYY>/` index and message pages | Every run, new messages only | Sightings |
| McCants classified elements | `mmccants.org/tles/classfd.zip` | Every run, conditional request | Orbits, extra timing input |
| CelesTrak catalogue | `celestrak.org/pub/satcat.csv` | Daily, conditional request | Names, decay dates, shell membership |
| CelesTrak Starlink elements | `gp.php?GROUP=starlink&FORMAT=csv` | Every run, as today | Starlink file |
| `caelo-works/tle-mirror` git history | `tle/classfd.tle` at each commit | Once, for the test fixture and first run | Dated history of McCants' file since 9 Jul 2026 |

Fetching rules: at most one request per second, at most 40 message pages per run, the same identifying User-Agent the current workflow uses. A source that fails is skipped for that run and the previous state is kept.

McCants' address serves only his current file. From the first day the job runs, every distinct element set it sees is stored with the time it was first seen, so this repo builds its own dated history and no longer relies on the mirror.

### 6.2 Repository layout

```
pipeline/        Python package: fetch, parse, astro, tracks, publish, cli
state/           maintained by the bot; sorted JSON and JSON Lines
  sources.json        fetch cursors (seen message ids, ETags)
  stations.json       station code -> latitude, longitude, height (hand-maintained)
  sightings/YYYY-MM.jsonl   sighting lines as posted, with message link
  passes/YYYY-MM.jsonl      one record per pass: offsets, track, station
  mccants/sets.jsonl        every distinct element set seen, with first-seen time
  tracks.json               one record per satellite
  scores/YYYY-MM.jsonl      prediction-versus-sighting record
tle/             starlink.json, starshield.json, starshield.meta.json, last_updated.txt
STATUS.md        generated coverage and accuracy record
tests/           unit tests, replay fixture, Node contract test
.github/workflows/   update-tle.yml (existing), update-starshield.yml, test.yml
```

### 6.3 What one run does

1. **Fetch** new material from each source.
2. **Parse** sighting lines (IOD format, right ascension and declination variants) and McCants entries labelled `StarSh`.
3. **Group** sighting lines into passes: same station, consecutive lines less than ten minutes apart. Passes need two or more timed positions to be used.
4. **Associate** each pass with a track (section 6.4).
5. **Score** the pass against the track's currently published prediction and append the result to the scores file. This happens before the pass changes anything.
6. **Update** the track (section 6.5).
7. **Maintain** the track list: seed, merge, mark stale, retire (section 6.7).
8. **Publish** the Starshield and Starlink files and the status page (section 6.8).
9. **Validate** everything about to be committed (section 6.9). If validation fails, commit nothing and fail the job.

### 6.4 Associating a pass with a track

For each candidate track, the pass is compared with that track's prediction: a timing offset in seconds along the orbit (positive means the satellite is ahead) and a sideways miss in kilometres (angle times range).

- **Stage 2** uses the observer's label to choose the candidate, and checks it by geometry.
- **Stage 3** ignores labels: every track above the station's horizon is a candidate.
- Accept the nearest candidate when the sideways miss is at most 8 km, the timing miss is at most the larger of 4 s or five times the track's expected error, and no other track is within three times that distance.
- A pass that matches nothing is stored unassociated. If it would have matched on sideways miss alone, the track is flagged "possibly moved"; a second consistent pass within 14 days re-times it.

Operational tracks are assigned a grid slot (plane, slot). Two tracks in one slot whose positions agree within 6 s, and that were never sighted on the same night, are the same satellite and are merged, keeping every alias. In practice this is a satellite McCants has relabelled.

### 6.5 Each track's orbit and timing

- **Orbit:** the newest McCants element set for that track, for as long as he publishes one.
- **Timing:** if a sighting is newer than that set's epoch by more than 12 hours, the orbit is shifted in time so it passes through the sighting. Otherwise his orbit is used as it is.
- **Without McCants (stage 3):** when he has published nothing for a track, the track keeps its last orbit and is re-timed from every new sighting.
- **Station correction:** each station gets a timing correction equal to the running median of its scored misses over 60 days once it has 30 or more, with station 9926 (GPS-disciplined) as the zero point.
- No statistical filter is used. The ones tested did not beat this. The replay in section 6.10 is the judge of any future change.

### 6.6 Expected error

Error figures come from the scores record, not from a model.

- For each class, the record is grouped by time since the track's previous sighting, in the six bands of section 2.
- A track's `p68_s` and `p95_s` are the 68th and 95th percentiles of the absolute timing miss in its band over the last 120 days.
- A band with fewer than 30 scored sightings falls back to these figures for the operational class (measured with the re-timed predictor after 15 Sep 2026), and to 15 s for both percentiles in the low class:

| Band | p68 | p95 |
|---|---|---|
| Up to 3 days | 0.56 s | 1.71 s |
| 3–7 days | 0.79 s | 2.32 s |
| 7–14 days | 0.83 s | 2.02 s |
| 14–30 days | 1.18 s | 3.04 s |
| 30–60 days | 1.60 s | 3.45 s |
| Over 60 days | 1.68 s | 3.62 s |

### 6.7 Track life cycle

- **Classes.** Operational: mean motion within 0.001 rev/day of 14.9671 and inclination within 0.1° of 70°. Low: every other `StarSh` object.
- **Seed** from McCants entries. Entries whose elements are over 120 days old start as tentative and are not published until a sighting or fresh element set confirms them.
- **Stale** after 90 days without a sighting or element update: still published, flagged.
- **Retire** when the catalogue records a decay date, when the catalogue shows the satellite has left its shell, or after 240 days without evidence.
- **Low class** tracks are published only while their newest evidence is 10 days old or less.

### 6.8 What gets published

`tle/starshield.json` is an array sorted by track id. Each entry:

| Field | Meaning |
|---|---|
| `name`, `line1`, `line2` | As in `starlink.json`. Names are unique and stay fixed for a track's life. |
| `id` | The track's permanent id. |
| `class` | `operational` or `low`. |
| `p68_s`, `p95_s` | Expected timing miss, 68th and 95th percentile, seconds (section 6.6). |
| `last_seen` | Date of the last sighting or element update. |
| `stale` | True after 90 days without evidence. |
| `slot` | Plane and slot index, operational class only. |

- The TLE is the track's orbit with its timing shift applied, re-dated to 00:00 UTC of the publish day.
- Catalogued satellites keep their real catalogue number, written in alpha-5 form above 99,999. Unidentified tracks use numbers in the 80,000 range, which the official catalogue does not assign.
- The file is rewritten when any track changes, and at least once a day.
- Suggested rule for StarNav: use an entry for picking only when `p95_s` is 4 s or less.

`tle/starshield.meta.json` carries the schema version, generation time, counts by class and status, the rolling accuracy table, and the last successful fetch per source. `STATUS.md` shows the same for people.

`tle/starlink.json` is rebuilt from CelesTrak's CSV, with TLE lines written locally so six-digit catalogue numbers survive in alpha-5 form. Its shape does not change.

### 6.9 Checks before anything is committed

- Every published line parses and propagates, now and 24 hours ahead, and Starshield altitudes fall between 250 and 700 km.
- Line length and checksums are correct.
- No two published operational tracks lie in the same plane within 6 s of each other along the orbit at the publish epoch; that would mean one satellite published twice. A plain distance check cannot be used: on 5 Dec 2026, 315 pairs of genuine satellites passed within 100 km of each other each day where the planes cross at high latitude.
- The operational Starshield count has not dropped by more than 10% since the last publish, and the Starlink count has not dropped by more than 20%.

### 6.10 Tests

**Definitions used by every mark below.** A scored sighting is all passes of one track within 12 hours, merged by median, compared with the prediction published before the first of them. A track's first sighting is recorded but not marked. "Gap" is the time since that track's previous scored sighting. Marks apply to the operational class.

**Replay.** A frozen copy of the inputs from 9 Jul to 28 Nov 2026 is fed through the whole pipeline in the order it became public, with a simulated clock. Marks are taken on sightings after 15 Sep 2026.

| Gap | Median miss at most | 95% within |
|---|---|---|
| Up to 3 days | 0.50 s | 2.0 s |
| 3–14 days | 0.70 s | 2.7 s |
| 14–60 days | 1.2 s | 3.8 s |
| Over 60 days | 1.5 s | 4.2 s |

It must also show:

- On the same sightings, a median miss no larger than McCants' file as published, and for gaps up to 3 days a 95th-percentile miss no more than 0.7 times his.
- Sideways miss at most 2 km (median) and 5 km (95th percentile).
- At least 98% of passes of tracked satellites associated.
- Each pair in appendix A ending up as one track.
- Two runs producing identical bytes.

**Independence replay (stage 3, deferred).** The same replay with observer labels ignored and McCants' input cut off on 2026-09-15. On sightings after that date, for tracks that existed at the cut-off:

- At least 98% of passes associated, with none assigned to a different satellite than the observer's label names.
- Timing: gaps up to 3 days within 0.5 s (median) and 2.0 s (95%); 14–60 days within 1.2 s and 3.5 s.
- Sideways miss at most 2.5 km (median) and 6.5 km (95th percentile).
- The share of the 50 passes of new satellites that end up on a track created from sightings is reported. It is a measure, not a pass mark.

**Contract test.** A Node test loads both published files with `satellite.js` v5 and checks every line propagates to within 1 km of the Python result. This must pass before the rebuilt Starlink file is ever committed.

**Unit tests** cover the sighting parser, TLE writing (checksum, alpha-5, exact re-dating), association gates, and re-timing.

Only the project owner may relax a mark. A builder who cannot meet one reports the measured figure.

### 6.11 Workflows and operations

- `test.yml` runs all tests on every push and pull request.
- `update-tle.yml` keeps its two-hour schedule and calls the pipeline for the Starlink file.
- `update-starshield.yml` runs every two hours, offset by half an hour, sharing a concurrency group with the Starlink job so pushes never race. It rebases before pushing and retries.
- A source that has failed for three days running is called out in `STATUS.md`. A validation failure fails the job.
- **First run.** The live state is created by replaying history, not by loading McCants' current file. The dated element sets come from the mirror's git history and the sightings from the SeeSat-L archive back to July 2026, read at one request per second. Every sighting is then scored against what was known before it, so the published error figures are honest from day one.

### 6.12 Stages

Built now, in this order:

1. **Foundations.** Package, TLE writer, CSV ingestion, contract test, full Starlink file. Start storing McCants' element sets and SeeSat-L sightings every run, so no history is lost while the rest is built.
2. **Starshield from McCants and sightings.** Pass reduction, label-checked association, slots and merging, re-timing, scores record, error figures, first `starshield.json` for the operational class. The replay passes.
4. **Low class and reporting.** Low-class entries, `STATUS.md`.

Deferred by the project owner:

3. **Independence.** Geometry-only association, "possibly moved" handling, keeping planes aligned without McCants, track creation from unassociated passes. The independence replay passes. It is the largest and least proven part: its association step has been shown to work (section 2), but plane upkeep and track creation have not been tried.

Later, optional:

5. Station calibration against SpaceX's public Starlink ephemerides, more sighting sources, better predictors judged by the replay.

## 7. Who decided what

**Project owner**

- Purpose: link lines from a real terminal, so accuracy matters.
- Open sources only; no hardware.
- Approach C, kept after the corrected comparison.
- Stages 1, 2 and 4 now; stage 3 deferred.

**Design author's calls** (open to correction)

- A separate `tle/starshield.json`, not a merged file, so nothing changes for devices until StarNav is updated.
- State kept in this public repo. It is all derived from public posts, including the station coordinates observers publish themselves, and McCants' element sets.
- The Starlink rebuild is part of this project, gated by the contract test. No StarNav code reads the catalogue number from a Starlink line, and this file is StarNav's fallback path, so the switch is made in one step.
- McCants' orbit is the backbone and re-timing is a plain time shift; no statistical filter.
- Error figures taken from the scores record.
- Two-hour schedule; daily re-dating of published elements.
- First run by replaying history.
- The thresholds in sections 6.4, 6.6, 6.7, 6.9 and 6.10.
- Python with `sgp4`, `numpy` and `skyfield`, pinned with hashes.

## 8. Left to the builder

- Module boundaries and exact file formats within the layout above.
- The exact name format, provided names are unique and stable.
- The methods for plane upkeep and for creating tracks from unassociated passes.
- How the replay fixture is frozen and stored, provided it is built from the public sources named here and runs without network access.

## 9. Risks and open points

1. **Which satellites carry the terminal's traffic is unknown.** It may be ordinary Starlinks, in which case the missing 606 matter more than any Starshield file. It may be the low satellites, for which open data cannot give reliable lines. See section 10.
2. **Two stations supply almost all sightings.** If they stop, error figures rise to the over-60-day band and stay there, because the satellites hold their slots. Coverage of new satellites would stop.
3. **Accuracy varies by period.** The later weeks of the test data were about a quarter worse than the earlier ones. The marks carry margin, and the status page shows live figures.
4. **Observers label using McCants' file.** If it stops, posts may arrive unlabelled. Stage 3, now deferred, removes the dependence on labels.
5. **SpaceX could change how the shell is flown.** The scores record would show misses growing.
6. **The Starlink rebuild here fixes only StarNav's fallback path.** Devices with a working backend keep the six-digit gap until StarNav's own fetch is changed.

## 10. Decisions from the project owner

1. **Scope** (2026-12-05): build stages 1, 2 and 4 now; defer stage 3. The corrected test showed this project's accuracy equals McCants' file except for satellites sighted in the last three days, and stage 3 adds only the ability to carry on if his file stops.
2. **Which satellites:** not answered. The build goes ahead without checking a StarNav recording from a Starshield terminal, so risk 1 stands.

## Appendix A: satellites McCants relabelled

Catalogue number under the `USA` name, then the placeholder number it replaced:

62163 / 99005, 62164 / 99037, 62536 / 99069, 63333 / 99064, 63334 / 99074, 63335 / 99079, 63338 / 99090, 63339 / 99128, 63340 / 99132, 63341 / 99141, 63342 / 99144.
