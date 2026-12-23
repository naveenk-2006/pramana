# new-06: False alarm

- Signal: Freshness check failed: mart_revenue is 83 minutes old, limit is 30 minutes.
- Confidence: **MEDIUM**
- Domain: monitoring
- Severity: low (Data is fresh and complete. Only the alert rule is wrong, and it will keep firing between normal runs.)

The freshness alert comes from commit ddb0569, which cut the mart_revenue limit from 300 to 30 minutes. mart_revenue is rebuilt every 4 hours, so it is normally far older than 30 minutes between runs. All five scheduled runs on 2026-12-08 succeeded, including the 16:10 run with 5 rows, so no data is missing or late.

## Causal chain
1. 2026-12-08 14:10:00 `monitoring/freshness.yaml` Commit ddb0569 lowers the mart_revenue freshness limit from 300 to 30 minutes [E15]
2. 2026-12-08 16:11:01 `mart_revenue` Last scheduled run finishes successfully with 5 rows. The next run is not due until about 20:10. [E16]
3. 2026-12-08 17:35:00 `mart_revenue` Freshness monitor fires because the normal age between runs exceeds the new 30 minute limit [E01]

## Evidence for each claim
- Commit ddb0569 changed the mart_revenue freshness limit from 300 to 30 minutes. [E15: "max_age_minutes: 30"]
- mart_revenue runs on a fixed schedule of 6 runs per day, so gaps between runs are long. [E07: "6 | 00:09:41 | 20:09:40"]
- The latest run run_20261208_1600 succeeded with 5 rows and was 84 minutes old at the signal time. [E16: "run_20261208_1600"]
- The same 30 minute rule would also have failed on Tuesday 2026-12-01 at 17:35, where the latest run was 84 minutes old. [E08: "actual value = 84"]
- The latest run is complete: 5 hubs and 114 shipments were written. [E13: "run_20261208_1600 | 5 | 114"]
- No job had a non-success state on 2026-12-08 before the signal, so nothing upstream stalled. [E17: "actual value = 0"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | On Tuesday 2026-12-01 at 17:35 the latest successful mart_revenue run was already more than 30 minutes old, so the 30-minute rule fails during normal operation. | > 30 | 84 | passed |
| P02 | S1 | The 16:10 mart_revenue run on 2026-12-08 succeeded and wrote the usual 10 rows, so data is complete and nothing was skipped. | == 10 | 5 | failed |
| P03 | S1 | The 16:10 mart_revenue run on 2026-12-08 wrote the normal 5 rows, so it is complete and no run was skipped or partial. | == 5 | 5 | passed (not counted) |
| P04 | S1 | No job in the whole pipeline had a non-success state on 2026-12-08, so nothing upstream of mart_revenue stalled. | == 0 | 0 | passed |
| P05 | S1 | All five scheduled mart_revenue runs (00:10, 04:10, 08:10, 12:10 and 16:10) started on 2026-12-08 before 17:35, so no scheduled run was skipped. | == 5 | 5 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 3 passed, 1 failed for S1
- [ ] No sealed prediction failed: 1 failed, 1 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: none

## Ruled out
- S2: No run was skipped or failed. All 5 scheduled mart_revenue runs on 2026-12-08 started before the signal (P05), and no job in the pipeline had a non-success state (P04).

## Missing evidence
- The intent behind the 30 minute limit, and any plan to raise the run frequency
- The scheduler configuration, since jobs.yaml has no matching schedule entry

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
