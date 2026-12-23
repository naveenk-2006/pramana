# inc-12: False alarm

- Signal: scan_events is 64 in run_20261213_1600, same slot yesterday was 188. Drop is above the 40% limit.
- Confidence: **HIGH**
- Domain: monitoring
- Severity: low (No data is missing, wrong or late. The alert compares a Sunday slot with a Saturday slot, so it fires on normal weekend volume.)

scan_events of 64 in run_20261213_1600 is normal Sunday volume. The same slot on the two previous Sundays was 66, and the whole of 2026-12-13 is about 1.06 times the same runs on 2026-12-06. The alert compared Sunday against Saturday (188), so the 40% drop it reported is a weekday effect and not a fault.

## Causal chain
1. 2026-12-13 16:48:00 `mart_hub_sla` Monitor raised SIG-9986 by comparing Sunday run_20261213_1600 (64) with Saturday's slot (188), not with earlier Sundays [E01]

## Evidence for each claim
- The 1600 run on the previous Sunday, 2026-12-06, had a scan_events total of 66, in line with the 64 now. [E13: "actual value = 66"]
- The 1600 run on Sunday 2026-11-29 also had a scan_events total of 66. [E14: "actual value = 66"]
- The 0800, 1200 and 1600 runs on 2026-12-13 total 1.06 times the same runs on Sunday 2026-12-06, so the whole day is normal for a Sunday. [E15: "actual value = 1.06"]
- All ingest jobs for the low runs finished with state success, with zero non-success tasks per run, so no job failed or retried. [E11: "run_20261213_1600 | 64 | 39 | 00:01:10 | 0"]
- Mart, staging and raw counts for run_20261213_1600 all agree at 64, so no rows were lost between layers. [E09: "run_20261213_1600 | 64 | 64 | 64"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S0 | The 1600 run on the previous Sunday (2026-12-06) also had a low scan_events total, in the same range as 64, so the drop is normal Sunday volume and not a fault. | between [40, 100] | 66 | passed |
| P02 | S0 | The 1600 run on 2026-11-29 (also a Sunday) also had a low scan_events total, in the same range as 64. | between [40, 100] | 66 | passed |
| P03 | S0 | Across the 0800, 1200 and 1600 runs, scan_events on Sunday 2026-12-13 is within 25% of the same runs on Sunday 2026-12-06, so the whole day is normal for a Sunday. | between [0.75, 1.25] | 1.06 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 1 chain steps verified
- [x] At least two sealed predictions came true: 3 passed, 0 failed for S0
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S1; still open: S2

## Ruled out
- S1: It predicted earlier Sundays at 150 or more. Both earlier Sundays gave 66 and the daily ratio was 1.06, so there is no source-side drop.
- S2: The timeout change (600 to 540) was committed at 07:00 on 2026-12-13, but the low volume already shows in the 0400 run, and scan job durations stayed near 1 minute, far below either timeout. Earlier Sundays also show the same low volume.

## Missing evidence
- The monitor's rule definition, to confirm it uses a same-slot-yesterday baseline instead of a same-weekday baseline
- A Saturday against Saturday comparison does not fire, which would confirm that weekend seasonality drives the alert

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
