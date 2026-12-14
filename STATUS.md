# Starshield tracks: status

Generated: 2026-12-14T08:51:38.164Z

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
| operational | 0-3 | 108 | 0.31 | 0.49 | 1.31 |
| operational | 3-7 | 126 | 0.46 | 0.72 | 2.19 |
| operational | 7-14 | 99 | 0.72 | 1.03 | 2.40 |
| operational | 14-30 | 107 | 0.75 | 1.14 | 2.89 |
| operational | 30-60 | 143 | 0.96 | 1.47 | 3.33 |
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
| 0-3 | 108 | 0.31 | 0.61 | -0.30 |
| 3-7 | 126 | 0.46 | 0.54 | -0.08 |
| 7-14 | 99 | 0.72 | 0.78 | -0.06 |
| 14-30 | 107 | 0.75 | 0.83 | -0.09 |
| 30-60 | 143 | 0.96 | 1.04 | -0.08 |
| 60+ | 92 | 1.33 | 1.33 | +0.00 |

## Sources

| Source | Last successful fetch | State |
| --- | --- | --- |
| mccants | 2026-12-14T08:51:11.836Z | ok |
| satcat | 2026-12-14T04:53:10.678Z | ok |
| seesat | 2026-12-14T08:51:11.836Z | ok |
| starlink (CelesTrak) | 2026-12-14T08:29:07.550Z | ok |
| gnss (CelesTrak) | 2026-12-14T08:29:11.867Z | ok |

Newest input from each source (a source can answer and still bring nothing new):

| Input | Newest | Age (days) | State |
| --- | --- | --- | --- |
| McCants set first seen | 2026-12-13T18:48:32.070Z | 0.6 | ok |
| SeeSat-L sighting posted | 2026-12-13T18:42:23Z | 0.6 | ok |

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
| 2026-W51 | 2026-12-14 | 0 | 0 |

## Unmatched passes (last 30 days)

| Reason | Passes |
| --- | --- |
| no-track | 397 |
| reduce-failed | 1 |
| unknown-station | 2 |
