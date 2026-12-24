# final-05: False alarm

- Signal: ERROR log seen for fct_revenue: division by zero in margin_test.sql.
- Confidence: **HIGH**
- Domain: monitoring
- Severity: low (No data is wrong, missing or late. The scheduled runs succeeded, and the ERROR line comes from a one-off notebook test.)
- Proposed, not applied: No change to data or pipeline: SIG-4872 came from a parcel-dev notebook run, close it as a false alarm

The division by zero came from an ad-hoc notebook run of margin_test.sql, which ended with 'Notebook run finished by karthik'. It is not part of the scheduled pipeline. All scheduled fct_revenue and mart_revenue runs succeeded, no zero or null weights or rates exist, and no revenue rows are missing. The alert is noise and needs no action beyond tuning the alert rule.

## Causal chain
1. 2026-12-09 20:17:00 `fct_revenue` The ad-hoc margin_test.sql run logged an ERROR for division by zero. [E13]
2. 2026-12-09 20:19:00 `fct_revenue` The log shows the notebook run was finished by karthik. This marks the error as a manual test run. [E13]

## Evidence for each claim
- All scheduled fct_revenue and mart_revenue runs on 2026-12-09 succeeded. The 20:08:58 fct_revenue run wrote 116 rows. [E09: "116 | 2026-12-09 20:08:58"]
- No fct_revenue or mart_revenue run is in a state other than success, so the failed attempt did not come from the scheduled pipeline. [E12: "actual value = 0 -> passed"]
- raw_shipments has 0 zero or null weight_kg values, so the zero-values suspect did not hold. [E11: "actual value = 0"]
- There are no zero revenue or weight rows in fct_revenue, no zero rates in raw_rates, and no null revenue. [E10: "0 | 0 | 0"]
- Every raw_shipments shipment has a matching fct_revenue row, so 0 rows are missing. [E14: "actual value = 0 -> passed"]
- mart_revenue total revenue matches fct_revenue. The relative difference is about 2.5e-16, which is floating-point noise. [E15: "2.499371403477423e-16"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | raw_shipments has no zero or null weight_kg values, so the division by zero did not come from the production data | == 0 | 0 | passed |
| P02 | S1 | No scheduled fct_revenue or mart_revenue run is in a state other than success, so the failed attempt came from outside the scheduled pipeline | == 0 | 0 | passed |
| P03 | S1 | Every raw_shipments shipment has a matching row in fct_revenue, so no revenue data is missing | == 0 | 0 | passed |
| P04 | S1 | Total mart_revenue revenue_inr equals the total in fct_revenue, so the downstream table is consistent | < 0.01 | 2.499371403477423e-16 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 2 chain steps verified
- [x] At least two sealed predictions came true: 4 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: none

## Ruled out
- S2: There are no zero or null weights or rates anywhere (E10, E11). Its prediction of more than 0 such rows failed. The only error is a single ad-hoc line, and every scheduled run succeeded.

## Missing evidence
- The source of margin_test.sql, which is not in the repo (E07 found it only in the logs).
- The notebook session or user activity record that would confirm karthik ran the test manually.
- The alert rule definition, to see why a notebook ERROR tagged task_id fct_revenue triggers production alerts.

## Assumptions, not proven
- The 'Notebook run finished by karthik' line two minutes later means the error came from a manual notebook run, not a scheduled task.
- The ERROR log came from a notebook test of margin_test.sql. No scheduled job reads or runs that file.

## Proposed change (NOT APPLIED)
**No change to data or pipeline: SIG-4872 came from a parcel-dev notebook run, close it as a false alarm** (no_change)

SIG-4872 was raised by a single ERROR line at 2026-12-09 20:17:00 with project_id parcel-dev. It came from an ad-hoc notebook run of margin_test.sql, which is not in the repo. The log at 20:19:00 says 'Notebook run finished by karthik'. parcel-prod has no ERROR lines, only INFO and WARNING. All scheduled fct_revenue and mart_revenue runs succeeded and no rows are missing, so there is nothing to fix in code, config or data. The alert rule that matched the dev log is not defined in the repo: freshness.yaml only has freshness limits, and jobs.yaml, catalog.yaml and lineage.json have no alert definitions. I cannot give an exact text edit for it, so I do not propose an alert_rule_change with invented edits.

1. Close SIG-4872 as a false alarm caused by an ad-hoc notebook run in project parcel-dev. No pipeline or data action is needed.
2. Follow-up for the owner of the monitoring system, not part of this proposal: open the log-based alert policy that raised SIG-4872 and check whether its filter has a project condition. If it has none, add resource.labels.project_id="parcel-prod" to the filter and change nothing else. If the rule is defined as code in another repository, make that change there so it is not overwritten.
3. Optional: tell karthik that margin_test.sql divides by zero and should be fixed in the notebook. It is not part of the scheduled pipeline.

Stored data: none

### Risks
- The same dev notebook run, or any other run tagged task_id fct_revenue in parcel-dev, can raise the alert again until the rule is scoped. Mitigation: The owner of the monitoring system adds the parcel-prod project condition to the rule filter, as in step 2. Until then, close such alerts after checking the project_id label in the log.
- If the follow-up filter is written wrongly, a real production ERROR could be missed. Mitigation: Test the new filter in the log explorer. It must match prod ERROR lines and must not match the 20:17:00 parcel-dev line.

### Validation
- SELECT count(*) FROM logs WHERE severity='ERROR' AND json_extract_string(raw, '$.resource.labels.project_id')='parcel-prod' returns 0, so there is no production error.
- SELECT count(*) FROM logs WHERE severity='ERROR' AND json_extract_string(raw, '$.resource.labels.project_id')='parcel-dev' returns 1, which is the notebook line at 20:17:00.
- SELECT count(*) FROM fct_revenue returns 9943, with one row for every raw_shipments shipment, so the data is complete.

### Rollback
- Nothing is changed by this proposal, so there is nothing to undo. If the follow-up filter change is made and a real prod ERROR fails to trigger the alert in a test, remove the added project condition.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
