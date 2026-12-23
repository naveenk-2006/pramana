# final-05: False alarm

- Signal: ERROR log seen for fct_revenue: division by zero in margin_test.sql.
- Confidence: **HIGH**
- Domain: monitoring
- Severity: low (One ERROR line from an ad-hoc notebook run. Scheduled outputs and exports are complete and no revenue rows are bad.)
- Proposed, not applied: Locate and scope the fct_revenue log-alert (SIG-4872) to the production project

The error came from a manual notebook run by karthik at 20:17:00, after the scheduled fct_revenue task had already finished cleanly with 116 rows. No scheduled job, export or revenue row was affected, and the error has not appeared on earlier days. The alert fired because it matches any ERROR line under fct_revenue, whatever its source.

## Causal chain
1. 2026-12-09 20:17:00 `margin_test.sql` Manual notebook run hit division by zero, logged under fct_revenue [E04]
2. 2026-12-09 20:18:00 `fct_revenue` Log alert SIG-4872 raised on the ERROR line [E01]

## Evidence for each claim
- The scheduled fct_revenue run for run_20261209_2000 wrote 116 rows, and none of them has a null or non-positive revenue value. [E13: "run_20261209_2000 | 116 | 0"]
- The division-by-zero error appears only once in the logs, on 2026-12-09. [E19: "2026-12-09 | 1"]
- The repository contains no margin_test file and no division-by-zero code, so the error did not come from a scheduled job. [E10: "no match for margin_test"]
- The error was logged after the scheduled fct_revenue run had finished, and it was labelled as a notebook run by karthik. [E04: "Notebook run finished by karthik"]
- The 2026-12-02 20:00 fct_revenue run wrote 134 rows, close to today's 116, so the weekly slot pattern is normal. [E14: "actual value = 134"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | The 2026-12-02 20:00 scheduled fct_revenue run wrote a row count close to today's 116, showing the normal weekly slot pattern | between [100, 135] | 134 | passed |
| P02 | S1 | Division-by-zero errors logged under fct_revenue on earlier Wednesdays are absent, so the error is not a recurring rule problem | == 0 | 0 | passed |
| P03 | S1 | Every fct_revenue row written in the 2026-12-09 20:00 run has a non-null, positive revenue value, so the scheduled output is clean | == 0 | 0 | passed |
| P04 | S1 | No job_runs row exists for a margin_test task at 2026-12-09 20:17, so the division-by-zero error did not come from a scheduled job | == 0 | 0 | passed |
| P05 | S1 | The 2026-12-09 scheduled fct_revenue run wrote the same row count as the 2026-12-08 20:00 run within 15 percent, so no scheduled output shifted | <= 15 | 10.8 | passed |
| P06 | S1 | No fct_revenue or mart_revenue rows were written after 2026-12-09 20:17:00, so the notebook error did not alter any shared output | == 0 | 0 | passed |
| P07 | S1 | The export_tracking_portal run that followed the scheduled fct_revenue output wrote 5 rows, matching the 2026-12-08 20:00 export, so no downstream data was affected | == 5 | 5 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 2 chain steps verified
- [x] At least two sealed predictions came true: 7 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: none

## Ruled out
- S2: S2 predicted a scheduled margin_test task at 20:17 would appear in job_runs. The count was 0, so the prediction failed and the error was not from a scheduled job.

## Missing evidence
- The contents of the karthik notebook and of margin_test.sql, to confirm the zero denominator.
- The alert rule in monitoring/freshness.yaml or the log-alert configuration, to confirm its scope.

## Assumptions, not proven
- The notebook run was a manual run by karthik outside the scheduler.
- The log-alert rule matches any ERROR line for fct_revenue regardless of source.

## Proposed change (NOT APPLIED)
**Locate and scope the fct_revenue log-alert (SIG-4872) to the production project** (escalate)

SIG-4872 fires on any ERROR line whose component is fct_revenue. The only ERROR in the 20:00-20:30 window (logs/composer.jsonl line 3615) came from a manual notebook run in project parcel-dev, not from the scheduled run. The scheduled run run_20261209_2000 wrote 116 rows with 0 bad revenue values, and export_tracking_portal wrote 5 rows. Narrowing the rule removes the false trigger without touching data or pipeline code. The rule definition is not in repo/monitoring/freshness.yaml (which only has mart_hub_sla and mart_revenue freshness rules) or repo/config/jobs.yaml, so the owner must find it.

1. Find the log-alert rule for component fct_revenue, severity ERROR. It is outside the repo files I could read, so search the alerting configuration or the alert console.
2. Add a condition so the rule only matches entries whose resource.labels.project_id is the production Composer project (the project that ran run_20261209_2000). Keep the component and severity conditions unchanged.
3. Do not delete the rule or change its threshold or notification channel.
4. Note on SIG-4872 that the trigger was a parcel-dev notebook run (logs/composer.jsonl line 3615).

Stored data: none

### Risks
- If the production log entries carry a different project_id label, the narrowed rule matches nothing and real fct_revenue failures go unreported. Mitigation: Before saving, confirm the 20:00 run_20261209_2000 log lines carry the production project_id and that the new filter matches them.
- The exact rule text is unknown to me, so no safe find/replace edit can be given; a wrong edit could break the rule. Mitigation: The owner locates the rule and edits it by hand. Nothing is applied from this proposal.

### Validation
- Re-run the alert query with the production project filter over 2026-12-09 20:00:00 to 20:30:00. Expect 0 rows, since the only ERROR line is from project parcel-dev.
- Confirm the scheduled 20:00 run still logs under the production project_id. Expect at least 1 row, so the rule still sees production activity.

### Rollback
- Restore the previous rule filter if a real production fct_revenue ERROR is missed in the next scheduled run, or if the new filter matches no production logs. Do this as soon as a miss is seen.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
