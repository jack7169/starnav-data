# Starshield tracks: status

Generated: 2026-12-11T22:48:45.390Z

## Tracks

| Class | Status | Tracks |
| --- | --- | --- |
| low | active | 16 |
| low | retired | 5 |
| low | stale | 30 |
| operational | active | 241 |
| operational | retired | 16 |
| operational | stale | 6 |

Published: 247

## Dropped at validation

Low-class entries left out of the published file because they failed a check:

| Id | Name | Reason |
| --- | --- | --- |
| none | - | - |

## Accuracy (last 120 days)

| Class | Gap band (days) | n | Median (s) | p68 (s) | p95 (s) |
| --- | --- | --- | --- | --- | --- |
| operational | 0-3 | 109 | 0.31 | 0.45 | 1.30 |
| operational | 3-7 | 150 | 0.49 | 0.77 | 2.08 |
| operational | 7-14 | 108 | 0.65 | 0.94 | 2.38 |
| operational | 14-30 | 106 | 0.77 | 1.13 | 2.92 |
| operational | 30-60 | 144 | 0.96 | 1.46 | 3.33 |
| operational | 60+ | 87 | 1.31 | 1.78 | 3.64 |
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
| 0-3 | 109 | 0.31 | 0.59 | -0.28 |
| 3-7 | 150 | 0.49 | 0.56 | -0.06 |
| 7-14 | 108 | 0.65 | 0.68 | -0.02 |
| 14-30 | 106 | 0.77 | 0.86 | -0.09 |
| 30-60 | 144 | 0.96 | 1.03 | -0.07 |
| 60+ | 87 | 1.31 | 1.31 | +0.00 |

## Sources

| Source | Last successful fetch | State |
| --- | --- | --- |
| mccants | 2026-12-11T22:48:26.928Z | ok |
| satcat | 2026-12-11T12:52:43.207Z | ok |
| seesat | 2026-12-11T22:48:26.928Z | ok |
| starlink (CelesTrak) | 2026-12-11T22:21:57.165Z | ok |
| gnss (CelesTrak) | 2026-12-11T22:21:58.942Z | ok |

Newest input from each source (a source can answer and still bring nothing new):

| Input | Newest | Age (days) | State |
| --- | --- | --- | --- |
| McCants set first seen | 2026-12-04T08:59:06Z | 7.6 | **STALE for 7 days** |
| SeeSat-L sighting posted | 2026-12-11T09:06:24Z | 0.6 | ok |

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
| 2026-W50 | 2026-12-07 | 9 | 9 |

## Unmatched passes (last 30 days)

| Reason | Passes |
| --- | --- |
| no-track | 390 |
| reduce-failed | 1 |
| unknown-station | 1 |
