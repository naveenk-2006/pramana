# new-06: False alarm

- Signal: Freshness check failed: mart_revenue is 83 minutes old, limit is 30 minutes.
- Confidence: **HIGH**
- Domain: monitoring
- Severity: low (No data was stale, missing or wrong at 17:35. The alert fires on normal behaviour because the mart_revenue limit was tightened, so it will keep firing on each cycle until the rule is fixed.)

The freshness alert on mart_revenue at 17:35 UTC comes from the freshness rule, not from stale data. Commit ddb0569 changed the mart_revenue limit to 30 minutes, but the job runs on a 4-hour schedule, so the table is older than 30 minutes for most of each cycle. The 16:00 run finished on time with complete data.

## Causal chain
1. 2026-12-08 14:12:00 `freshness-monitor` Deployed commit ddb0569 changing the mart_revenue limit in freshness.yaml [E09, E13]
2. 2026-12-08 16:11:01 `mart_revenue` Scheduled run run_20261208_1600 finished successfully [E07]
3. 2026-12-08 17:35:00 `freshness-monitor` Alert SIG-3428 raised because mart_revenue was 83 minutes old against the limit [E01]

## Evidence for each claim
- Commit ddb0569 changed the mart_revenue freshness limit from 300 to 30 minutes. [E13: "max_age_minutes: 30"]
- The freshness alert reports an age of 83 minutes against a limit of 30 minutes. [E01: "is 83 minutes old, limit is 30 minutes"]
- No mart_revenue run was skipped: the gap check returned zero. [E10, E12, E15: "actual value = 0 -> passed"]
- The 16:00 run started at 16:10:16 and finished at 16:11:01. [E06: "run_20261208_1600 | 2026-12-08 16:10:16"]
- The 16:00 run has 114 shipments, matching raw_shipments for that run, against 124 for 2026-12-01. [E16, E18: "run_20261208_1600 | 114 | 114"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | No gap of more than 300 minutes between consecutive mart_revenue job starts exists in job_runs, because the schedule is regular and no runs were skipped. | == 0 | 0 | passed |
| P02 | S1 | Every gap between consecutive mart_revenue job starts in job_runs lies within 230 to 250 minutes, so the table is built on a regular 4-hour cadence and the 83-minute age is normal. | == 0 | 0 | passed |
| P03 | S1 | Every mart_revenue run since 2026-12-01 started within 5 minutes of the 4-hour slot, so the 83-minute age at 17:35 is just the normal gap before the 20:00 run, and no run was late or missing. | == 0 | 0 | passed |
| P04 | S3 | The 16:00 run of raw_shipments holds 114 distinct shipments, the same count as fct_revenue, so the drop from 124 comes from the source feed and not from the revenue step. | == 114 | 114 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 3 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S3

## Ruled out
- S2: Predictions P01, P02 and P03 each showed that the rival S2 failed, so no runs were skipped and the table is not stale.
- S3: Upstream fct_revenue for the 16:00 run has 114 rows, matching raw_shipments. The drop from 124 is a source volume difference. It does not make mart_revenue stale and does not explain the freshness alert.

## Missing evidence
- Alert history before 2026-12-08 14:12 to confirm the limit change was the only cause of this alert pattern
- Explanation from the partner feed for the drop from 124 to 114 shipments between 2026-12-01 and 2026-12-08
- Intended freshness limit for mart_revenue from the owner of commit ddb0569

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
