# Starshield tracks: status

Generated: 2026-12-26T12:48:11.466Z

## Tracks

| Class | Status | Tracks |
| --- | --- | --- |
| low | active | 15 |
| low | retired | 5 |
| low | stale | 31 |
| operational | active | 238 |
| operational | retired | 16 |
| operational | stale | 10 |

Published: 248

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
| operational | 14-30 | 104 | 0.76 | 1.14 | 3.09 |
| operational | 30-60 | 151 | 0.96 | 1.45 | 3.43 |
| operational | 60+ | 94 | 1.33 | 1.85 | 3.63 |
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
| 14-30 | 104 | 0.76 | 0.84 | -0.08 |
| 30-60 | 151 | 0.96 | 1.04 | -0.08 |
| 60+ | 94 | 1.33 | 1.33 | +0.00 |

## Sources

| Source | Last successful fetch | State |
| --- | --- | --- |
| mccants | 2026-12-26T12:47:47.844Z | ok |
| satcat | 2026-12-26T08:47:30.589Z | ok |
| seesat | 2026-12-26T12:47:47.844Z | ok |
| starlink (CelesTrak) | 2026-12-26T12:21:36.549Z | ok |
| gnss (CelesTrak) | 2026-12-26T12:21:39.496Z | ok |

Newest input from each source (a source can answer and still bring nothing new):

| Input | Newest | Age (days) | State |
| --- | --- | --- | --- |
| McCants set first seen | 2026-12-18T14:47:17.930Z | 7.9 | **STALE for 7 days** |
| SeeSat-L sighting posted | 2026-12-21T09:02:22Z | 5.2 | **STALE for 5 days** |

## Sightings

| ISO week | Starts (Monday) | Associated passes | Distinct tracks |
| --- | --- | --- | --- |
| 2026-W45 | 2026-11-02 | 70 | 53 |
| 2026-W46 | 2026-11-09 | 45 | 39 |
| 2026-W47 | 2026-11-16 | 48 | 38 |
| 2026-W48 | 2026-11-23 | 80 | 63 |
| 2026-W49 | 2026-11-30 | 0 | 0 |
| 2026-W50 | 2026-12-07 | 28 | 26 |
| 2026-W51 | 2026-12-14 | 18 | 18 |
| 2026-W52 | 2026-12-21 | 1 | 1 |

## Unmatched passes (last 30 days)

| Reason | Passes |
| --- | --- |
| no-track | 130 |
| unknown-station | 2 |
