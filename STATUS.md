# Starshield tracks: status

Generated: 2026-12-29T20:48:12.562Z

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
| operational | 3-7 | 65 | 0.53 | 0.74 | 2.29 |
| operational | 7-14 | 50 | 0.53 | 0.89 | 2.01 |
| operational | 14-30 | 105 | 0.75 | 1.14 | 3.09 |
| operational | 30-60 | 157 | 0.96 | 1.43 | 3.38 |
| operational | 60+ | 97 | 1.40 | 1.93 | 3.62 |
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
| 3-7 | 65 | 0.53 | 0.55 | -0.02 |
| 7-14 | 50 | 0.53 | 0.53 | +0.00 |
| 14-30 | 105 | 0.75 | 0.83 | -0.09 |
| 30-60 | 157 | 0.96 | 1.04 | -0.08 |
| 60+ | 97 | 1.40 | 1.39 | +0.02 |

## Sources

| Source | Last successful fetch | State |
| --- | --- | --- |
| mccants | 2026-12-29T20:47:46.739Z | ok |
| satcat | 2026-12-29T20:47:46.739Z | ok |
| seesat | 2026-12-29T20:47:46.739Z | ok |
| starlink (CelesTrak) | 2026-12-29T20:19:31.727Z | ok |
| gnss (CelesTrak) | 2026-12-29T20:19:35.224Z | ok |

Newest input from each source (a source can answer and still bring nothing new):

| Input | Newest | Age (days) | State |
| --- | --- | --- | --- |
| McCants set first seen | 2026-12-28T20:47:51.700Z | 1.0 | ok |
| SeeSat-L sighting posted | 2026-12-29T20:35:50Z | 0.0 | ok |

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
| 2026-W53 | 2026-12-28 | 8 | 7 |

## Unmatched passes (last 30 days)

| Reason | Passes |
| --- | --- |
| no-track | 98 |
| unknown-station | 2 |
