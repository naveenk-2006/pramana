# new-06: False alarm

- Signal: Freshness check failed: mart_revenue is 83 minutes old, limit is 30 minutes.
- Confidence: **HIGH**
- Domain: monitoring
- Severity: low (No data is wrong, missing or late. The alert fires because the freshness rule is stricter than the normal refresh cadence, so it will repeat after every run.)

The freshness alert on mart_revenue comes from the alert rule, not from a pipeline fault. Commit ddb0569 lowered max_age_minutes for mart_revenue from 300 to 30, but the mart refreshes only every 239 to 242 minutes. All tasks succeeded on the first attempt, so the 83-minute-old data is on schedule.

## Causal chain
1. 2026-12-08 14:10:00 `monitoring/freshness.yaml` Commit ddb0569 lowered the mart_revenue freshness limit in monitoring/freshness.yaml [E09]
2. 2026-12-08 16:11:01 `mart_revenue` The last scheduled mart_revenue run completed normally [E06]
3. 2026-12-08 17:35:00 `mart_revenue` The freshness monitor flagged mart_revenue as older than the limit [E01]

## Evidence for each claim
- The freshness limit for mart_revenue was lowered from 300 to 30 in commit ddb0569. [E09: "max_age_minutes: 30"]
- Consecutive mart_revenue runs are never closer than 239 minutes, so the new limit cannot be met in normal operation. [E10: "actual value = 239"]
- The longest gap between mart_revenue runs is 242 minutes, so the alert only appears with the new limit. [E12: "actual value = 242"]
- No job run failed or was retried in the checked period (0 such runs), so nothing upstream stalled. [E11: "actual value = 0"]
- Every ingest, staging, fact and mart task, including mart_revenue, ended in success on attempt 1. [E03: "mart_revenue | success | 2 | 2026-12-08 16:11:01 | 1"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S2 | Consecutive mart_revenue runs are always more than 30 minutes apart, so a 30 minute limit cannot be met in normal operation. | > 30 | 239 | passed |
| P02 | S2 | No job run has a non-success state or attempt above 1 since 2026-12-07, so nothing upstream failed or stalled. | == 0 | 0 | passed |
| P03 | S2 | The longest gap between consecutive mart_revenue runs is under 300 minutes, so the previous limit of 300 would never have fired and only the new 30-minute limit does. | < 300 | 242 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 3 passed, 0 failed for S2
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S1; still open: none

## Ruled out
- S1: An upstream failure or stall would leave failed or retried runs. There are none, and all tasks succeeded on attempt 1 (E11, E03).
- S0: Not strictly 'nothing is wrong': the alert rule was changed by ddb0569 and will keep firing. This is a monitoring misconfiguration with no data harm.

## Missing evidence
- Rahul Menon's intent for ddb0569, and whether a faster mart_revenue refresh was meant to ship alongside the tighter limit
- Row-level completeness check of mart_revenue against fct_revenue for the 16:11 run

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
