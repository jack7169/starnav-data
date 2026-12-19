# Starshield tracks: status

Generated: 2026-12-19T08:48:01.244Z

## Tracks

| Class | Status | Tracks |
| --- | --- | --- |
| low | active | 16 |
| low | retired | 5 |
| low | stale | 30 |
| operational | active | 240 |
| operational | retired | 16 |
| operational | stale | 8 |

Published: 249

## Dropped at validation

Low-class entries left out of the published file because they failed a check:

| Id | Name | Reason |
| --- | --- | --- |
| none | - | - |

## Accuracy (last 120 days)

| Class | Gap band (days) | n | Median (s) | p68 (s) | p95 (s) |
| --- | --- | --- | --- | --- | --- |
| operational | 0-3 | 107 | 0.31 | 0.51 | 1.31 |
| operational | 3-7 | 92 | 0.41 | 0.68 | 2.24 |
| operational | 7-14 | 90 | 0.66 | 1.02 | 2.27 |
| operational | 14-30 | 106 | 0.74 | 1.12 | 2.92 |
| operational | 30-60 | 143 | 0.96 | 1.50 | 3.33 |
| operational | 60+ | 92 | 1.33 | 1.82 | 3.63 |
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
| 0-3 | 107 | 0.31 | 0.61 | -0.30 |
| 3-7 | 92 | 0.41 | 0.51 | -0.11 |
| 7-14 | 90 | 0.66 | 0.75 | -0.09 |
| 14-30 | 106 | 0.74 | 0.78 | -0.04 |
| 30-60 | 143 | 0.96 | 1.05 | -0.09 |
| 60+ | 92 | 1.33 | 1.33 | +0.00 |

## Sources

| Source | Last successful fetch | State |
| --- | --- | --- |
| mccants | 2026-12-19T08:47:38.407Z | ok |
| satcat | 2026-12-18T14:47:17.930Z | ok |
| seesat | 2026-12-19T08:47:38.407Z | ok |
| starlink (CelesTrak) | 2026-12-19T08:19:09.697Z | ok |
| gnss (CelesTrak) | 2026-12-19T08:19:44.730Z | ok |

Newest input from each source (a source can answer and still bring nothing new):

| Input | Newest | Age (days) | State |
| --- | --- | --- | --- |
| McCants set first seen | 2026-12-18T14:47:17.930Z | 0.8 | ok |
| SeeSat-L sighting posted | 2026-12-18T08:25:52Z | 1.0 | ok |

## Sightings

| ISO week | Starts (Monday) | Associated passes | Distinct tracks |
| --- | --- | --- | --- |
| 2026-W44 | 2026-10-26 | 37 | 36 |
| 2026-W45 | 2026-11-02 | 70 | 53 |
| 2026-W46 | 2026-11-09 | 45 | 39 |
| 2026-W47 | 2026-11-16 | 48 | 38 |
| 2026-W48 | 2026-11-23 | 80 | 63 |
| 2026-W49 | 2026-11-30 | 0 | 0 |
| 2026-W50 | 2026-12-07 | 28 | 26 |
| 2026-W51 | 2026-12-14 | 4 | 4 |

## Unmatched passes (last 30 days)

| Reason | Passes |
| --- | --- |
| no-track | 329 |
| reduce-failed | 1 |
| unknown-station | 2 |
