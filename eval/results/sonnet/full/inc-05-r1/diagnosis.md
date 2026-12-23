# inc-05: False alarm

- Signal: Freshness check failed: mart_hub_sla is 358 minutes old, limit is 300 minutes.
- Confidence: **HIGH**
- Domain: monitoring
- Severity: low (The data is fresh and complete. Only the freshness alert rule for mart_hub_sla is wrong, so no consumer is affected.)
- Proposed, not applied: Restore timezone UTC for mart_hub_sla in freshness.yaml

The alert is caused by the monitoring rule, not by the data. Commit a052324 changed the mart_hub_sla timezone in freshness.yaml from UTC to Asia/Kolkata at 15:30, which inflates the computed age. The real age was 29 minutes, and ingestion and the mart runs are healthy.

## Causal chain
1. 2026-12-10 15:30:00 `mart_hub_sla` Commit a052324 switched the freshness rule timezone for mart_hub_sla from UTC to Asia/Kolkata [E08]
2. 2026-12-10 16:09:58 `mart_hub_sla` The latest mart_hub_sla run finished successfully, so the data was fresh [E09]
3. 2026-12-10 16:38:00 `mart_hub_sla` The freshness monitor reported the mart as far older than its real age, a false alarm caused by the timezone setting [E01]

## Evidence for each claim
- Commit a052324 by Fatima Sheikh, titled 'monitor: use local timezone', changed the mart_hub_sla timezone from UTC to Asia/Kolkata at 15:30 on the day of the alert. [E07, E08: "monitor: use local timezone"]
- mart_revenue was left on UTC in the same file, so only mart_hub_sla has the changed timezone. [E06: "timezone: UTC"]
- The last successful mart_hub_sla run ended 29 minutes before the alert, so the data was fresh. [E11: "actual value = 29"]
- The newest raw scan was 39 minutes old at alert time, so ingestion has not stalled. [E12: "actual value = 39"]
- No mart_hub_sla run is missing a hub: zero runs have fewer than 5 hubs, and the mart covers 5 hubs. [E13, E09: "actual value = 0"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | At the alert time the mart_hub_sla job finished less than 30 minutes earlier, far under the 300 minute limit, so the data is fresh and only the alert rule is wrong. | between [27, 30] | 29 | passed |
| P02 | S1 | The newest raw scan is only about 40 minutes old at the alert time, so ingestion has not stalled. | between [30, 50] | 39 | passed |
| P03 | S1 | Every mart_hub_sla run covers all 5 hubs, so no run is incomplete. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 3 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: none

## Ruled out
- S2: Stalled ingestion predicts data older than the limit. The mart run ended 29 minutes before the alert and the newest raw scan was 39 minutes old, so the prediction failed.

## Missing evidence
- Monitor implementation showing exactly how the timezone value is applied to the age computation
- Intent behind the change in a052324

## Assumptions, not proven
- The monitor treats UTC timestamps as Asia/Kolkata local time, so the age is overstated by the timezone offset. This is inferred from the gap between the real age and the reported age, and is not seen in monitor code.

## Proposed change (NOT APPLIED)
**Restore timezone UTC for mart_hub_sla in freshness.yaml** (alert_rule_change)

Commit a052324 changed the mart_hub_sla timezone from UTC to Asia/Kolkata. The monitor now computes the age with the wrong offset and reports 358 minutes against a limit of 300. The real age was 29 minutes, and the latest run finished at 16:09:58. Restoring UTC, the value used before the commit and the value mart_revenue still uses, makes the monitor measure the real age again. The data and the pipeline are healthy, so nothing else changes. The threshold stays at 300.

```diff
--- a/repo/monitoring/freshness.yaml
+++ b/repo/monitoring/freshness.yaml
@@ -1,6 +1,6 @@
 mart_hub_sla:
   max_age_minutes: 300
-  timezone: Asia/Kolkata
+  timezone: UTC
 mart_revenue:
   max_age_minutes: 300
   timezone: UTC
```


Stored data: none

### Risks
- If the mart_hub_sla timestamps are stored in UTC, UTC is correct. If someone changed the commit on purpose because the timestamps are local, the age would be off again by the Kolkata offset (5.5 hours). Mitigation: Before approving, compare the latest mart_hub_sla write time with the job_runs finish time (2026-12-10 16:09:58). They should be in the same timezone. The diagnosis shows that the runs and the mart are healthy and that the offset is what inflated the age.
- The alert may keep firing until the monitor reloads the rule. It may also fire once more on its next evaluation if the config is cached. Mitigation: Wait for one monitor cycle after the config is deployed, then check the reported age.
- A real freshness problem on mart_hub_sla would be reported only after 300 minutes. The wrong timezone did not make the rule stricter in any useful way, so this limit is the same as before commit a052324. Mitigation: Keep max_age_minutes at 300, unchanged. Do not touch the threshold in this change.

### Validation
- After deploy, the freshness monitor should report the mart_hub_sla age as about 29 minutes at the 16:38 evaluation, and certainly below 300. It should no longer report 358 minutes.
- SELECT max(finished_at) for mart_hub_sla in job_runs should return 2026-12-10 16:09:58, which shows that the data was fresh.
- The mart_hub_sla freshness alert should clear and not fire again on the next monitor cycle.
- The mart_revenue rule should still show timezone: UTC and should behave as before.

### Rollback
- Revert this edit and put back 'timezone: Asia/Kolkata' only if the monitor still reports an age near 358 minutes after one cycle, or if the check shows mart_hub_sla timestamps are really stored in local time. In that case, escalate to the owner of the commit.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
