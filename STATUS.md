# Starshield tracks: status

Generated: 2026-12-13T16:48:52.685Z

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
| operational | 3-7 | 134 | 0.48 | 0.73 | 2.19 |
| operational | 7-14 | 105 | 0.66 | 0.94 | 2.39 |
| operational | 14-30 | 104 | 0.77 | 1.14 | 2.96 |
| operational | 30-60 | 139 | 0.96 | 1.48 | 3.36 |
| operational | 60+ | 91 | 1.35 | 1.85 | 3.63 |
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
| 0-3 | 108 | 0.31 | 0.61 | -0.30 |
| 3-7 | 134 | 0.48 | 0.56 | -0.08 |
| 7-14 | 105 | 0.66 | 0.71 | -0.05 |
| 14-30 | 104 | 0.77 | 0.86 | -0.09 |
| 30-60 | 139 | 0.96 | 1.04 | -0.08 |
| 60+ | 91 | 1.35 | 1.35 | +0.00 |

## Sources

| Source | Last successful fetch | State |
| --- | --- | --- |
| mccants | 2026-12-13T16:48:32.099Z | ok |
| satcat | 2026-12-13T06:54:38.149Z | ok |
| seesat | 2026-12-13T16:48:32.099Z | ok |
| starlink (CelesTrak) | 2026-12-13T16:22:24.469Z | ok |
| gnss (CelesTrak) | 2026-12-13T16:22:27.280Z | ok |

Newest input from each source (a source can answer and still bring nothing new):

| Input | Newest | Age (days) | State |
| --- | --- | --- | --- |
| McCants set first seen | 2026-12-04T08:59:06Z | 9.3 | **STALE for 9 days** |
| SeeSat-L sighting posted | 2026-12-13T16:31:23Z | 0.0 | ok |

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
| 2026-W50 | 2026-12-07 | 19 | 18 |

## Unmatched passes (last 30 days)

| Reason | Passes |
| --- | --- |
| no-track | 391 |
| reduce-failed | 1 |
| unknown-station | 2 |
