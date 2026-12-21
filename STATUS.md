# Starshield tracks: status

Generated: 2026-12-21T14:48:12.628Z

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
| operational | 0-3 | 101 | 0.31 | 0.51 | 1.27 |
| operational | 3-7 | 83 | 0.41 | 0.69 | 2.30 |
| operational | 7-14 | 75 | 0.65 | 1.00 | 2.26 |
| operational | 14-30 | 110 | 0.74 | 1.12 | 3.08 |
| operational | 30-60 | 152 | 0.96 | 1.48 | 3.42 |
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
| 0-3 | 101 | 0.31 | 0.61 | -0.30 |
| 3-7 | 83 | 0.41 | 0.55 | -0.14 |
| 7-14 | 75 | 0.65 | 0.65 | +0.00 |
| 14-30 | 110 | 0.75 | 0.81 | -0.07 |
| 30-60 | 152 | 0.96 | 1.04 | -0.09 |
| 60+ | 94 | 1.33 | 1.33 | +0.00 |

## Sources

| Source | Last successful fetch | State |
| --- | --- | --- |
| mccants | 2026-12-21T14:47:49.112Z | ok |
| satcat | 2026-12-21T02:48:23.404Z | ok |
| seesat | 2026-12-21T14:47:49.112Z | ok |
| starlink (CelesTrak) | 2026-12-21T14:19:54.079Z | ok |
| gnss (CelesTrak) | 2026-12-21T14:19:56.896Z | ok |

Newest input from each source (a source can answer and still bring nothing new):

| Input | Newest | Age (days) | State |
| --- | --- | --- | --- |
| McCants set first seen | 2026-12-18T14:47:17.930Z | 3.0 | **STALE for 3 days** |
| SeeSat-L sighting posted | 2026-12-21T09:02:22Z | 0.2 | ok |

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
| no-track | 284 |
| reduce-failed | 1 |
| unknown-station | 2 |
