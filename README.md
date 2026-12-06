# starnav-data

Automated data cache for [StarNav](https://github.com/jack7169/Starnav). Updated by GitHub Actions.

## Data

| File | Source | Frequency | Description |
|------|--------|-----------|-------------|
| `tle/starlink.json` | CelesTrak | Every 2h | Starlink constellation TLE data |
| `tle/gnss.json` | CelesTrak | Every 2h | GPS, GLONASS, Galileo and BeiDou TLE data |
| `tle/starshield.json` | McCants, SeeSat-L, catalogue | Every 2h | Predicted tracks of the Starshield satellites, with expected timing error per entry |
| `tle/starshield.meta.json` | Same | Every 2h | Schema version, generation time, counts, rolling accuracy table, last good fetch per source |
| [`STATUS.md`](STATUS.md) | Same | Every 2h | Health page: tracks by class and status, measured accuracy against McCants, source freshness, sightings per week, unmatched passes |
| `state/` | McCants, SeeSat-L, catalogue | Every 2h | Raw Starshield inputs: McCants element sets, SeeSat-L sightings, catalogue rows; maintained by the bot |
| `geoid/egm96_15min.json` | NGA EGM96 | Static | Geoid undulation grid (15' resolution) |

`tle/starlink.json` and `tle/gnss.json` include six-digit catalogue numbers in alpha-5 form. CelesTrak's own TLE feed leaves those satellites out, so both files are written from its CSV (OMM) data.

## GNSS entries

`tle/gnss.json` is an array of the CelesTrak groups `gps-ops`, `glo-ops`, `galileo` and `beidou`, in that order, each sorted by catalogue number. Every entry has the `name`, `line1`, `line2` of `starlink.json`, plus:

| Field | Meaning |
|-------|---------|
| `constellation` | `GPS`, `GLONASS`, `GALILEO` or `BEIDOU`. |
| `norad_id` | The catalogue number as an integer (decoded from alpha-5 above 99,999). |

## Starshield entries

`tle/starshield.json` is an array sorted by track id. Every entry has the `name`, `line1`, `line2` of `starlink.json`, plus:

| Field | Meaning |
|-------|---------|
| `id` | The track's catalogue number, or a number in the 80,000 range while it is unidentified (see below). |
| `class` | `operational` or `low`. |
| `p68_s`, `p95_s` | Expected timing miss, 68th and 95th percentile, in seconds. |
| `last_seen` | Date of the last sighting or element update. |
| `stale` | True after 90 days without evidence. |
| `slot` | Plane and slot index (operational class only). |

Ids and names. Catalogued satellites keep their real catalogue number (alpha-5 form above 99,999); unidentified tracks use numbers in the 80,000 range, which the official catalogue does not assign. Names are unique: `STARSHIELD USA <n>` when McCants gives the USA number, otherwise `STARSHIELD UNID <id>`. When McCants relabels a placeholder with the satellite's catalogue number, the two labels become one track, which continues under the catalogued id and name: its history (sightings, scores, error figures) carries over, and its published `id` and `name` switch once, at identification. If two unidentified labels turn out to be one satellite, the track continues under the label with the newer elements. Apart from such a merge, a track's id and name never change.

Lines. Each entry's lines are the track's orbit (McCants' newest element set) with its timing shift applied. A drag-free set, as McCants' sets almost always are, is re-dated to 00:00 UTC of the publish day. A set with drag terms keeps its own epoch, shifted by the timing correction, rather than being re-dated to 00:00 UTC.

The error figures are measured, not modelled: they are percentiles of the absolute timing miss in the scoring record (earlier predictions compared with later sightings), grouped by time since the track's previous sighting. Where a group is too small, fixed fallback figures are used.

Suggested rule for StarNav: use an entry for picking only when `p95_s` is 4 s or less.

## Operations

- **First run.** Until `state/bootstrap.json` exists, every run of the Update Starshield tracks workflow is a bootstrap instead of an update: `python -m pipeline bootstrap --since 2026-07-01T00:00:00Z` backfills `state/` from public history (the McCants mirror's git history and the SeeSat-L archive, about 700 requests at one a second), then publishes. A successful bootstrap writes `state/bootstrap.json`; `python -m pipeline starshield` refuses to publish without it. The bootstrap can also be started by hand (mode `bootstrap`).
- **Exit code 3** from `python -m pipeline starlink` or `python -m pipeline gnss` means CelesTrak failed or returned something that is not the expected CSV (for `gnss`, any one of its four groups). The TLE workflow then keeps that file as it was and goes on with the other; the skip shows in `STATUS.md`, whose `starlink (CelesTrak)` and `gnss (CelesTrak)` rows turn FAILING once `tle/last_updated.txt` or `tle/gnss_updated.txt` is more than 3 days old.
- **A validation failure** fails the Starshield job and publishes nothing; the raw inputs collected in that run are committed anyway, in their own commit. Read the `validation failed:` line in the job log. If the failure is a legitimate drop of more than 10% of the operational entries (for example McCants retiring many satellites at once), every run keeps failing until the owner accepts it: either publish once by hand and commit the new file (move `tle/starshield.json` aside first, so the drop check has nothing to compare with, and review the result), or raise `MAX_OPERATIONAL_DROP` in `pipeline/config.py` for one run and restore it. The Starlink file's 20% limit (`MAX_STARLINK_DROP`) works the same way, and so does the GNSS file's (`MAX_GNSS_DROP`, 20% of each constellation on its own). In the TLE workflow a list that fails validation or the satellite.js contract check keeps its committed file, the other list still publishes, and the job then fails.
- **A new station.** Passes from a station missing from `state/stations.json` are not used; `STATUS.md` counts them as `unknown-station` under Unmatched passes. To add one, add its code to `state/stations.json` with the observer's published coordinates (`lat_deg`, `lon_deg`, `height_m`); the next run reduces its passes.
- **McCants' file.** Starshield orbits come from McCants' element sets: until stage 3 (tracks that keep going on sightings alone) is built, the Starshield output depends on his file. If it stops updating, `STATUS.md` marks it STALE after 3 days and the published error figures grow with the gap.

## Usage

StarNav fetches data from `raw.githubusercontent.com` URLs:

```
https://raw.githubusercontent.com/jack7169/starnav-data/main/tle/starlink.json
https://raw.githubusercontent.com/jack7169/starnav-data/main/tle/gnss.json
```

This avoids CelesTrak rate limits (2h) and CORS restrictions.

## Sources and credits

- [CelesTrak](https://celestrak.org), by Dr T.S. Kelso: Starlink and GNSS element sets and catalogue data.
- Mike McCants' classified satellite elements. His dated history comes from the mirror [`caelo-works/tle-mirror`](https://github.com/caelo-works/tle-mirror).
- The SeeSat-L observers whose public sightings are used, identified by station code (positions in `state/stations.json`): 0794, 4353, 4355, 9914, 9926.
