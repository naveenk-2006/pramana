# inc-07: Real incident

- Signal: mart_hub_sla was not updated in run_20261216_0800 and run_20261216_1200.
- Confidence: **HIGH**
- Domain: infrastructure or configuration
- Severity: high (Two consecutive scheduled runs of fct_shipment_events wrote 0 rows. mart_hub_sla is stale at run_20261216_0400 and export_tracking_portal was also skipped. Every later run will fail the same way until the limit is fixed.)
- Proposed, not applied: Restore fct_shipment_events timeout_seconds from 90 to 900 and rerun the missed windows

Commit 7e57bbf (tune job limits) lowered timeout_seconds for fct_shipment_events from 900 to 90 at 06:25 on 2026-12-16. Since run_20261216_0800 every attempt is killed at the 90s deadline and writes 0 rows. mart_hub_sla and export_tracking_portal are then skipped as upstream_failed. Restoring a realistic timeout (it was 900) and rerunning the missed runs should fix it.

## Root cause
Commit 7e57bbf 'tune job limits' changed fct_shipment_events timeout_seconds from 900 to 90. The task needs longer than 90s, so every attempt is terminated at the deadline.

Component: `config/jobs.yaml (fct_shipment_events)`, time: 2026-12-16 06:25:00 UTC

## Causal chain
1. 2026-12-16 06:25:00 `fct_shipment_events` Commit 7e57bbf 'tune job limits' lowers the task timeout from 900 to 90 seconds. [E07]
2. 2026-12-16 08:07:49 `fct_shipment_events` First attempt of the 08:00 run is killed at the 90s deadline. Attempts 2 and 3 fail the same way and 0 rows are written. [E04]
3. 2026-12-16 12:18:00 `fct_shipment_events` The 12:00 run also fails all 3 attempts. mart_hub_sla and export_tracking_portal are skipped as upstream_failed. [E03]

## Dependencies and impact
- First affected: `fct_shipment_events`
- Upstream: cloud-storage, ingest_scans_blr, ingest_scans_bom, ingest_scans_del, ingest_scans_hyd, ingest_scans_maa, ingest_shipments, raw_scans, raw_shipments, raw_shipments_index, shipments-db, stg_scans
- Downstream: customer_tracking_portal, export_tracking_portal, mart_hub_sla, operations_dashboard
- Started 383 minutes before the alert
- fct_shipment_events wrote 0 rows in run_20261216_0800 and run_20261216_1200 (6 failed attempts). mart_hub_sla is stale at run_20261216_0400 and export_tracking_portal was upstream_failed in both runs.

## Evidence for each claim
- Commit 7e57bbf reduced timeout_seconds for fct_shipment_events from 900 to 90 on 2026-12-16 at 06:25. [E07: "timeout_seconds: 90"]
- All six failed attempts of fct_shipment_events on 2026-12-16 were terminated at the 90s deadline. [E04: "Task exceeded its deadline and was terminated after 90s"]
- No earlier successful fct_shipment_events attempt finished within the new deadline, so the new limit would have killed all of them. [E09: "actual value = 0 -> passed"]
- The input is not unusually large: run_20261216_0800 had 187 stg_scans rows, in line with earlier runs, so data growth does not explain the failures. [E11: "run_20261216_0800 | 187"]
- Only fct_shipment_events failed, while all upstream tasks succeeded. mart_hub_sla and export_tracking_portal were skipped as upstream_failed. [E12: "mart_hub_sla | upstream_failed | 2"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | Before the 90s limit, every successful fct_shipment_events attempt ran longer than 90 seconds, so a 90s deadline would have killed them all. | == 0 | 0 | passed |
| P02 | S1 | Input volume for the failed runs is not unusually large: stg_scans rows in run_20261216_0800 are within the range of earlier runs, so growth does not explain the failure. | <= 450 | 187 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: Input volume was normal (187 rows in run_20261216_0800, comparable to earlier runs) and every earlier successful run took longer than the new deadline, so the only change is the deadline, not data growth or a slower query.

## Missing evidence
- The actual runtime of fct_shipment_events under a larger limit, to choose a safe new value
- The scheduler's own record that the deployed config carries timeout_seconds 90

## Assumptions, not proven
- The updated config/jobs.yaml was deployed to the scheduler at or soon after the commit time.
- The runs before the change took longer than 90s, based on start and end times in job_runs.

## Proposed change (NOT APPLIED)
**Restore fct_shipment_events timeout_seconds from 90 to 900 and rerun the missed windows** (config_change)

Commit 7e57bbf cut the timeout from 900 to 90. Before it, every successful fct_shipment_events attempt took 140-189s (E16), so every attempt since run_20261216_0800 is killed at exactly 90s and writes 0 rows. Restoring the previous value removes the cause. fct_revenue (900) and the other jobs are unchanged and unaffected. The commit changed only this one line, so nothing harmless needs to be kept.

```diff
--- a/repo/config/jobs.yaml
+++ b/repo/config/jobs.yaml
@@ -21,7 +21,7 @@
   timeout_seconds: 300
 fct_shipment_events:
   service_account: sa-transform
-  timeout_seconds: 90
+  timeout_seconds: 900
   worker: e2-standard-4
 fct_revenue:
   service_account: sa-transform
```


Stored data: Rebuild fct_shipment_events for the failed windows in time order: run_20261216_0800, then run_20261216_1200, then any later run that also failed before the fix is deployed (check job_runs for state='failed'). After each window succeeds, rebuild mart_hub_sla for the same windows in the same order, then rerun export_tracking_portal, which was skipped as upstream_failed. Do not rerun before the config is deployed, or the attempts will be killed at 90s again.

### Risks
- The rerun of several windows at once may load the e2-standard-4 worker more than a normal 4-hourly run, so a window could take longer than usual. Mitigation: Rerun windows one at a time, oldest first. Normal runs take at most about 190s, far below the 900s limit.
- Rerunning export_tracking_portal may resend rows to customer_tracking_portal if part of a window was already exported. Mitigation: export_tracking_portal was skipped as upstream_failed in both runs, so nothing should have been exported for these windows. Check this before rerunning.
- The 900s limit is generous, so a real hang in the job would be noticed later than with a tighter limit. Mitigation: 900s is the value that worked before. If a tighter limit is wanted, set it separately from measured durations, for example at least 2x the 189s maximum.

### Validation
- After the rerun: SELECT state, rows_written FROM job_runs WHERE task='fct_shipment_events' AND run_id='run_20261216_0800' ORDER BY attempt DESC LIMIT 1 -> state='success' and rows_written > 0 (normally about 60-210)
- Same query for run_20261216_1200 -> state='success' and rows_written > 0
- Duration of the new successful attempts is about 140-190s, which is above 90s and below 900s
- mart_hub_sla has rows for the rebuilt windows (no longer stale at run_20261216_0400), and export_tracking_portal shows success instead of upstream_failed

### Rollback
- If fct_shipment_events still fails after the change with an error other than the 90s deadline, revert this edit and investigate that new error. If attempts now fail after more than 900s, escalate instead of raising the timeout further.
- Reverting to 90 is not a valid rollback, because it brings the incident back.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
