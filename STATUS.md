# Starshield tracks: status

Generated: 2026-12-17T06:48:23.824Z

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
| operational | 0-3 | 108 | 0.31 | 0.49 | 1.31 |
| operational | 3-7 | 121 | 0.41 | 0.71 | 2.19 |
| operational | 7-14 | 98 | 0.69 | 0.96 | 2.37 |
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
| 3-7 | 121 | 0.41 | 0.53 | -0.12 |
| 7-14 | 98 | 0.69 | 0.77 | -0.08 |
| 14-30 | 107 | 0.75 | 0.83 | -0.09 |
| 30-60 | 143 | 0.96 | 1.04 | -0.08 |
| 60+ | 92 | 1.33 | 1.33 | +0.00 |

## Sources

| Source | Last successful fetch | State |
| --- | --- | --- |
| mccants | 2026-12-17T06:48:04.858Z | ok |
| satcat | 2026-12-16T20:47:37.904Z | ok |
| seesat | 2026-12-17T06:48:04.858Z | ok |
| starlink (CelesTrak) | 2026-12-17T06:26:01.422Z | ok |
| gnss (CelesTrak) | 2026-12-17T06:26:04.477Z | ok |

Newest input from each source (a source can answer and still bring nothing new):

| Input | Newest | Age (days) | State |
| --- | --- | --- | --- |
| McCants set first seen | 2026-12-14T20:48:48.848Z | 2.4 | ok |
| SeeSat-L sighting posted | 2026-12-13T18:42:23Z | 3.5 | **STALE for 3 days** |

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
| no-track | 339 |
| reduce-failed | 1 |
| unknown-station | 2 |
