# new-06: False alarm

- Signal: Freshness check failed: mart_revenue is 83 minutes old, limit is 30 minutes.
- Confidence: **HIGH**
- Domain: monitoring
- Severity: low (Data is complete and on its normal 4-hour schedule. Only the alert rule is wrong, so it will produce noise between runs.)
- Proposed, not applied: Restore mart_revenue freshness limit to 300 minutes

The mart_revenue job runs every 4 hours and its last run at 16:11 succeeded with all 5 hubs. Commit 908de99 (2026-12-08 14:10) lowered the freshness limit from 300 to 30 minutes, which is shorter than the job cadence, so the alert fires after every run. No data is late, missing or wrong.

## Causal chain
1. 2026-12-08 14:10:00 `monitoring/freshness.yaml` Commit 908de99 lowered the mart_revenue freshness limit from 300 to 30 minutes [E15]
2. 2026-12-08 16:11:01 `mart_revenue` Last scheduled run finished successfully; the next one is due about 4 hours later [E07]
3. 2026-12-08 17:35:00 `mart_revenue` Freshness monitor raised A1 because the table was older than the new 30-minute limit [E01]

## Evidence for each claim
- Consecutive mart_revenue runs are at least 238 minutes apart, so a 30-minute limit is breached between every pair of normal runs. [E09: "actual value = 238"]
- At 17:35 on the previous Tuesday (2026-12-01) the latest mart_revenue run was already 84 minutes old, so the same alert would have fired in a healthy week. [E10: "actual value = 84"]
- Commit 908de99 changed the mart_revenue limit from 300 to 30 minutes on 2026-12-08 at 14:10, about 3.5 hours before the alert. [E15: "max_age_minutes: 30"]
- The mart_revenue data is complete: 96 runs, each with 5 hubs. [E12: "96 | 5 | 5"]
- The last mart_revenue run before the alert started at 16:10:16, ended at 16:11:01 with state success and wrote 5 rows. [E07: "2026-12-08 16:10:16 | 2026-12-08 16:11:01 | success | 5"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | Consecutive mart_revenue runs are always at least 200 minutes apart, so the 30-minute limit is breached between every pair of normal runs. | >= 200 | 238 | passed |
| P02 | S1 | At 17:35 on the previous Tuesday (2026-12-01), the latest completed mart_revenue run was also more than 30 minutes old, about 80 to 90 minutes, so the same alert would have fired in a healthy week. | between [70, 100] | 84 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: none

## Ruled out
- S2: The scheduler did not stop. mart_revenue ran on a steady cadence of about 240 minutes (minimum gap 238, E09), and the 16:11 run was normal. The next run was not due before the alert.

## Missing evidence
- The reason behind the 'stricter revenue freshness' change, such as a ticket or review discussion, which would show whether a faster refresh cadence was intended

## Assumptions, not proven
- The 4-hour cadence of mart_revenue is intended and no consumer needs data fresher than that
- The freshness monitor measures age from the last successful run end time

## Proposed change (NOT APPLIED)
**Restore mart_revenue freshness limit to 300 minutes** (alert_rule_change)

Commit 908de99 lowered max_age_minutes for mart_revenue from 300 to 30, but the job runs about every 240 minutes. The table is therefore older than 30 minutes for most of each cycle and A1 fires after every successful run. The last run at 16:11 succeeded with all 5 hubs, so no data is late, missing or wrong. Restoring 300 removes the cause and leaves a margin above the 4-hour cadence. Only the one harmful line is changed.

```diff
--- a/repo/monitoring/freshness.yaml
+++ b/repo/monitoring/freshness.yaml
@@ -2,7 +2,7 @@
   max_age_minutes: 300
   timezone: UTC
 mart_revenue:
-  max_age_minutes: 30
+  max_age_minutes: 300
   timezone: UTC
 # checked 23
 # checked 11
```


Stored data: none

### Risks
- A real stall of mart_revenue is only caught after 300 minutes, which is about one missed 4-hour run plus 60 minutes of margin. Mitigation: This is the value used before 908de99. If the team wants a tighter rule, set it above the job cadence (for example 270) or alert on a missed run in job_runs instead of table age.
- The edit's find text spans two lines. If the file has CRLF line endings the match could fail. Mitigation: Before applying, check that the edit matches exactly once. Otherwise change only the number on the line directly under mart_revenue:.

### Validation
- After the change, the mart_revenue block in monitoring/freshness.yaml reads max_age_minutes: 300 and mart_hub_sla is unchanged at 300.
- At any point in the 4-hour cycle, for example about 83 minutes after the last run, the freshness check for mart_revenue should pass.
- Over the next full cycle (about 4 hours) no new A1 alert should open for mart_revenue.
- SELECT status, COUNT(*) FROM job_runs WHERE job = 'mart_revenue' ORDER BY start DESC should still show the latest runs as success.

### Rollback
- Revert the edit by setting max_age_minutes back to 30 only if the team decides on a stricter rule. Expect A1 to fire again each cycle unless the job cadence changes too.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
