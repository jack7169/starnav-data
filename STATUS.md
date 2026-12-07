# Starshield tracks: status

Generated: 2026-12-07T14:48:43.869Z

## Tracks

| Class | Status | Tracks |
| --- | --- | --- |
| low | active | 17 |
| low | retired | 5 |
| low | stale | 29 |
| operational | active | 242 |
| operational | retired | 16 |
| operational | stale | 5 |

Published: 247

## Dropped at validation

Low-class entries left out of the published file because they failed a check:

| Id | Name | Reason |
| --- | --- | --- |
| none | - | - |

## Accuracy (last 120 days)

| Class | Gap band (days) | n | Median (s) | p68 (s) | p95 (s) |
| --- | --- | --- | --- | --- | --- |
| operational | 0-3 | 114 | 0.32 | 0.51 | 1.34 |
| operational | 3-7 | 179 | 0.41 | 0.72 | 1.98 |
| operational | 7-14 | 119 | 0.65 | 0.93 | 2.36 |
| operational | 14-30 | 121 | 0.83 | 1.09 | 2.54 |
| operational | 30-60 | 141 | 0.96 | 1.46 | 3.33 |
| operational | 60+ | 87 | 1.31 | 1.78 | 3.64 |
| low | 0-3 | 1 | fallback | 15.00 | 15.00 |
| low | 3-7 | 4 | fallback | 15.00 | 15.00 |
| low | 7-14 | 0 | fallback | 15.00 | 15.00 |
| low | 14-30 | 0 | fallback | 15.00 | 15.00 |
| low | 30-60 | 1 | fallback | 15.00 | 15.00 |
| low | 60+ | 1 | fallback | 15.00 | 15.00 |

Rows marked fallback have too few scored groups; their p68 and p95 are the spec's fixed fallbacks.

Operational class against McCants' file as published (same groups, median of group errors):

| Gap band (days) | Groups | Ours (s) | McCants (s) | Ours minus McCants (s) |
| --- | --- | --- | --- | --- |
| 0-3 | 114 | 0.31 | 0.60 | -0.28 |
| 3-7 | 179 | 0.41 | 0.50 | -0.09 |
| 7-14 | 119 | 0.65 | 0.61 | +0.04 |
| 14-30 | 121 | 0.83 | 0.89 | -0.05 |
| 30-60 | 141 | 0.96 | 1.04 | -0.08 |
| 60+ | 87 | 1.31 | 1.31 | +0.00 |

## Sources

| Source | Last successful fetch | State |
| --- | --- | --- |
| mccants | 2026-12-07T14:48:11.672Z | ok |
| satcat | 2026-12-07T04:47:40.353Z | ok |
| seesat | 2026-12-07T14:48:11.672Z | ok |
| starlink (CelesTrak) | 2026-12-07T14:21:16.665Z | ok |
| gnss (CelesTrak) | 2026-12-07T14:21:18.766Z | ok |

Newest input from each source (a source can answer and still bring nothing new):

| Input | Newest | Age (days) | State |
| --- | --- | --- | --- |
| McCants set first seen | 2026-12-04T08:59:06Z | 3.2 | **STALE for 3 days** |
| SeeSat-L sighting posted | 2026-12-01T18:04:55Z | 5.9 | **STALE for 5 days** |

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
| 2026-W50 | 2026-12-07 | 0 | 0 |

## Unmatched passes (last 30 days)

| Reason | Passes |
| --- | --- |
| no-track | 392 |
| reduce-failed | 1 |
| unknown-station | 1 |
