# inc-12: False alarm

- Signal: scan_events is 64 in run_20261213_1600, same slot yesterday was 188. Drop is above the 40% limit.
- Confidence: **HIGH**
- Domain: monitoring
- Severity: low (No data is wrong, missing or late. The alert compares Sunday with Saturday, and Sunday volume is normally about a third of a weekday.)
- Proposed, not applied: Compare mart_hub_sla scan_events with the same slot 7 days earlier, not yesterday

Sunday volume is normally about a third of weekday volume, and the alert compares Sunday against Saturday. The two earlier Sundays (2026-11-29 and 2026-12-06) were each 66 in total at this slot, so 64 is normal. Raw shipments drop on Sundays too, every job succeeded, and raw scan intake matched the previous Sunday. Nothing was lost or delayed.

## Causal chain
1. 2026-12-13 16:48:00 `mart_hub_sla` Sunday 2026-12-13 total of 64 scan events is in line with earlier Sundays (66 and 66) and far below Saturday's 188 [E08]
2. 2026-12-13 16:48:00 `mart_hub_sla` The monitor compared Sunday with Saturday and raised A1 as a drop above 40%, although nothing was lost [E01]

## Evidence for each claim
- At the 1600 slot, the Sundays of 2026-11-29 and 2026-12-06 each totalled 66 scan events, and 2026-12-13 totalled 64. Saturday 2026-12-12 totalled 188, so the Sunday low is a weekly pattern. [E08: "Sun | 20261206 | 66 | 66"]
- The source also drops on Sundays. Raw shipments were 39 on Sunday 2026-12-13 against 119 on Saturday 2026-12-12, so the low volume comes from the source and not from our processing. [E14: "Sun | 20261213 | 39 | 5"]
- Raw scan intake for run_20261213_1600 was about 0.955 of the previous Sunday's 1600 run, so no ingest was cut off. [E12: "actual value = 0.9552238805970149"]
- Every job run on 2026-12-13 succeeded on attempt 1, with 75 runs and no failures or retries. [E07: "success | 1 | 75 | 2408"]
- The BOM revenue median drop in the first scan is the same Sunday effect. BOM billed 3 shipments on 2026-12-13 against 29 on Saturday 2026-12-12, a small sample. [E15: "20261213 | BOM | 3 | 1444.1228"]
- The repo has no day-over-day drop rule. freshness.yaml only sets max_age_minutes: 300, so the 40% rule lives outside the repo and cannot be inspected here. [E13, E16: "(no match for 40|drop|day_over_day|same slot)"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | The two earlier Sundays at the 1600 slot (11-29 and 12-06) already show about 66 total scan events, far below weekday levels, so the Sunday low is a recurring pattern. | between [55, 80] | 66.0 | passed |
| P02 | S1 | Raw scan rows landed in the 12-13 1600 run are about the same as in the 12-06 Sunday 1600 run, so the timeout change did not cut off any ingest. | between [0.7, 1.4] | 0.9552238805970149 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 2 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: none

## Ruled out
- S2: The timeout change from 600 to 540 seconds did not cut off any ingest. Raw scans for 2026-12-13 were about 0.955 of the previous Sunday's, all ingest_scans tasks succeeded, and the prediction expecting a drop below 0.6 failed.

## Missing evidence
- The definition of the monitor rule that compares against the same slot yesterday. It is not in the repo, and that is where the fix belongs.
- Raw scan counts for Sundays older than 2026-11-29, to confirm the weekly pattern over a longer period.

## Assumptions, not proven
- The low Sunday volume reflects real business activity and not a partial upstream feed. This is supported by raw_shipments dropping in step, but the landing bucket was not inspected.
- Sunday volume on 2026-11-29 and 2026-12-06 was complete.

## Proposed change (NOT APPLIED)
**Compare mart_hub_sla scan_events with the same slot 7 days earlier, not yesterday** (alert_rule_change)

Sunday volume at the 1600 slot is always about 64-66, against about 190-215 on other days, so a day-over-day comparison fires every Sunday. Against the same slot a week earlier, 2026-12-13 is 64 vs 66, a drop of about 3%, far below the 40% limit. Data and pipeline are fine, so only the monitoring rule changes.

```diff
--- a/repo/monitoring/freshness.yaml
+++ b/repo/monitoring/freshness.yaml
@@ -1,4 +1,9 @@
 mart_hub_sla:
+  volume_drop_check:
+    metric: scan_events
+    baseline: same_slot_7_days_earlier
+    max_drop_pct: 40
+    skip_if_baseline_missing: true
   max_age_minutes: 300
   timezone: UTC
 mart_revenue:
```

1. The signal came from data-monitor, and the old day-over-day rule (drop above 40% against the same slot yesterday) is not defined in any file in this repo. Before approving, the data-platform owner of data-monitor must confirm that it reads repo/monitoring/freshness.yaml.
2. If it does, disable or remove the old day-over-day drop rule for mart_hub_sla.scan_events in data-monitor, so that only the new 7-day baseline check remains.
3. If it does not read this file, apply the same settings in the data-monitor rule store: baseline same slot 7 days earlier, threshold 40%, skip when the baseline is missing.
4. Do not change jobs.yaml, mart_hub_sla.sql or any pipeline job. They are not the cause.
5. Close SIG-9986 as a false alarm.

Stored data: none. No stored window is wrong or missing. All 75 job runs on 2026-12-13 succeeded and the 64 scan events are complete for what the source sent.

### Risks
- The data-monitor may not read freshness.yaml. In that case the edit does nothing and the old rule keeps firing on Sundays. Mitigation: The engineer confirms before approval how the monitor loads its rules. The next Sunday, 2026-12-20, is the first live test.
- A week-over-week baseline is wrong if the slot a week earlier was itself broken or very low. Mitigation: skip_if_baseline_missing is set. The freshness limits (max_age_minutes 300) and the job failure alerts stay unchanged.
- Public holidays shift volume against the same weekday of the previous week, so they can still cause a false alarm or a missed drop. Mitigation: Review the first holiday week after the change. Add a holiday exclusion if needed rather than raising the threshold.

### Validation
- Run SELECT run_id, sum(scan_events) FROM mart_hub_sla WHERE run_id LIKE '%_1600' GROUP BY run_id and compare each run with the run 7 days earlier. Expect 20261213 = 64 against 20261206 = 66, a drop of about 3%, so no alert.
- Expect 20261206 = 66 against 20261129 = 66 (0% drop), and every weekday slot from 20261130 to 20261212 within 10% of the week before (for example 215 vs 198, 193 vs 194, 188 vs 193). No alert for any of them.
- A Sunday 1600 total below about 40 (more than 40% under 66) must still raise an alert.

### Rollback
- Revert the added volume_drop_check block in freshness.yaml and restore the old day-over-day rule in data-monitor if the new check misses a real drop or creates new false alarms in the first two weeks.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
