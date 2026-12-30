# Starshield tracks: status

Generated: 2026-12-30T16:47:48.376Z

## Tracks

| Class | Status | Tracks |
| --- | --- | --- |
| low | active | 15 |
| low | retired | 5 |
| low | stale | 31 |
| operational | active | 239 |
| operational | retired | 17 |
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
| operational | 0-3 | 67 | 0.32 | 0.51 | 1.25 |
| operational | 3-7 | 59 | 0.55 | 0.74 | 2.31 |
| operational | 7-14 | 49 | 0.53 | 0.85 | 2.02 |
| operational | 14-30 | 103 | 0.74 | 1.12 | 3.00 |
| operational | 30-60 | 157 | 0.96 | 1.43 | 3.38 |
| operational | 60+ | 98 | 1.38 | 1.92 | 3.62 |
| low | 0-3 | 1 | fallback | 15.00 | 15.00 |
| low | 3-7 | 1 | fallback | 15.00 | 15.00 |
| low | 7-14 | 0 | fallback | 15.00 | 15.00 |
| low | 14-30 | 0 | fallback | 15.00 | 15.00 |
| low | 30-60 | 1 | fallback | 15.00 | 15.00 |
| low | 60+ | 1 | fallback | 15.00 | 15.00 |

Rows marked fallback have too few scored groups; their p68 and p95 are the spec's fixed fallbacks.

Operational class against McCants' file as published (same groups, median of group errors):

| Gap band (days) | Groups | Ours (s) | McCants (s) | Ours minus McCants (s) |
| --- | --- | --- | --- | --- |
| 0-3 | 67 | 0.32 | 0.61 | -0.30 |
| 3-7 | 59 | 0.55 | 0.56 | -0.01 |
| 7-14 | 49 | 0.53 | 0.53 | +0.01 |
| 14-30 | 103 | 0.74 | 0.79 | -0.05 |
| 30-60 | 157 | 0.96 | 1.04 | -0.08 |
| 60+ | 98 | 1.38 | 1.37 | +0.01 |

## Sources

| Source | Last successful fetch | State |
| --- | --- | --- |
| mccants | 2026-12-30T16:47:29.179Z | ok |
| satcat | 2026-12-29T20:47:46.739Z | ok |
| seesat | 2026-12-30T16:47:29.179Z | ok |
| starlink (CelesTrak) | 2026-12-30T16:19:12.984Z | ok |
| gnss (CelesTrak) | 2026-12-30T16:19:15.106Z | ok |

Newest input from each source (a source can answer and still bring nothing new):

| Input | Newest | Age (days) | State |
| --- | --- | --- | --- |
| McCants set first seen | 2026-12-28T20:47:51.700Z | 1.8 | ok |
| SeeSat-L sighting posted | 2026-12-30T09:34:22Z | 0.3 | ok |

## Sightings

| ISO week | Starts (Monday) | Associated passes | Distinct tracks |
| --- | --- | --- | --- |
| 2026-W46 | 2026-11-09 | 45 | 39 |
| 2026-W47 | 2026-11-16 | 48 | 38 |
| 2026-W48 | 2026-11-23 | 80 | 63 |
| 2026-W49 | 2026-11-30 | 0 | 0 |
| 2026-W50 | 2026-12-07 | 28 | 26 |
| 2026-W51 | 2026-12-14 | 18 | 18 |
| 2026-W52 | 2026-12-21 | 4 | 4 |
| 2026-W53 | 2026-12-28 | 9 | 8 |

## Unmatched passes (last 30 days)

| Reason | Passes |
| --- | --- |
| no-track | 102 |
| unknown-station | 2 |
