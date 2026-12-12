# Starshield tracks: status

Generated: 2026-12-12T20:49:07.364Z

## Tracks

| Class | Status | Tracks |
| --- | --- | --- |
| low | active | 16 |
| low | retired | 5 |
| low | stale | 30 |
| operational | active | 239 |
| operational | retired | 16 |
| operational | stale | 8 |

Published: 247

## Dropped at validation

Low-class entries left out of the published file because they failed a check:

| Id | Name | Reason |
| --- | --- | --- |
| none | - | - |

## Accuracy (last 120 days)

| Class | Gap band (days) | n | Median (s) | p68 (s) | p95 (s) |
| --- | --- | --- | --- | --- | --- |
| operational | 0-3 | 109 | 0.31 | 0.48 | 1.30 |
| operational | 3-7 | 141 | 0.50 | 0.77 | 2.19 |
| operational | 7-14 | 105 | 0.66 | 0.94 | 2.39 |
| operational | 14-30 | 107 | 0.75 | 1.14 | 2.89 |
| operational | 30-60 | 144 | 0.96 | 1.46 | 3.33 |
| operational | 60+ | 89 | 1.35 | 1.91 | 3.64 |
| low | 0-3 | 1 | fallback | 15.00 | 15.00 |
| low | 3-7 | 3 | fallback | 15.00 | 15.00 |
| low | 7-14 | 0 | fallback | 15.00 | 15.00 |
| low | 14-30 | 0 | fallback | 15.00 | 15.00 |
| low | 30-60 | 1 | fallback | 15.00 | 15.00 |
| low | 60+ | 1 | fallback | 15.00 | 15.00 |

Rows marked fallback have too few scored groups; their p68 and p95 are the spec's fixed fallbacks.

Operational class against McCants' file as published (same groups, median of group errors):

| Gap band (days) | Groups | Ours (s) | McCants (s) | Ours minus McCants (s) |
| --- | --- | --- | --- | --- |
| 0-3 | 109 | 0.31 | 0.61 | -0.30 |
| 3-7 | 141 | 0.50 | 0.59 | -0.10 |
| 7-14 | 105 | 0.66 | 0.71 | -0.05 |
| 14-30 | 107 | 0.75 | 0.85 | -0.10 |
| 30-60 | 144 | 0.96 | 1.04 | -0.08 |
| 60+ | 89 | 1.35 | 1.35 | +0.00 |

## Sources

| Source | Last successful fetch | State |
| --- | --- | --- |
| mccants | 2026-12-12T20:48:41.637Z | ok |
| satcat | 2026-12-12T10:48:34.383Z | ok |
| seesat | 2026-12-12T20:48:41.637Z | ok |
| starlink (CelesTrak) | 2026-12-12T20:21:18.277Z | ok |
| gnss (CelesTrak) | 2026-12-12T20:21:23.040Z | ok |

Newest input from each source (a source can answer and still bring nothing new):

| Input | Newest | Age (days) | State |
| --- | --- | --- | --- |
| McCants set first seen | 2026-12-04T08:59:06Z | 8.5 | **STALE for 8 days** |
| SeeSat-L sighting posted | 2026-12-12T08:54:03Z | 0.5 | ok |

## Sightings

| ISO week | Starts (Monday) | Associated passes | Distinct tracks |
| --- | --- | --- | --- |
| 2026-W43 | 2026-10-19 | 72 | 54 |
| 2026-W44 | 2026-10-26 | 37 | 36 |
| 2026-W45 | 2026-11-02 | 70 | 53 |
| 2026-W46 | 2026-11-09 | 45 | 39 |
| 2026-W47 | 2026-11-16 | 48 | 38 |
| 2026-W48 | 2026-11-23 | 80 | 63 |
| 2026-W49 | 2026-11-30 | 0 | 0 |
| 2026-W50 | 2026-12-07 | 17 | 16 |

## Unmatched passes (last 30 days)

| Reason | Passes |
| --- | --- |
| no-track | 395 |
| reduce-failed | 1 |
| unknown-station | 1 |
