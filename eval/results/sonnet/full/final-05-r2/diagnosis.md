# final-05: False alarm

- Signal: ERROR log seen for fct_revenue: division by zero in margin_test.sql.
- Confidence: **HIGH**
- Domain: monitoring
- Severity: low (No data is wrong, missing or late. The ERROR came from an ad-hoc notebook test and the scheduled pipeline ran normally.)
- Proposed, not applied: No repo change for SIG-4872: false alarm from a parcel-dev notebook run; the alert policy owner should scope the ERROR log alert to parcel-prod

The ERROR comes from a manual notebook run by karthik that executed margin_test.sql. That file is not part of the repo pipeline. The scheduled fct_revenue and mart_revenue runs succeeded, the data is complete and has no zero values, and the run counts match earlier Wednesdays. No action is needed on the pipeline, but the alert is noisy because it fires on ad-hoc notebook errors.

## Causal chain
1. 2026-12-09 20:17:00 `fct_revenue` The ad-hoc margin_test.sql check failed with division by zero and logged an ERROR [E04]
2. 2026-12-09 20:19:00 `fct_revenue` The notebook run was finished by karthik, with no pipeline failure or data change [E04]

## Evidence for each claim
- The scheduled fct_revenue run succeeded on its first attempt with 116 rows written, before the ERROR was logged. [E07: "fct_revenue | success | sa-transform"]
- fct_revenue and raw_rates contain no zero or null revenue, no zero weights and no zero rates, so the data could not cause a division by zero in the pipeline. [E08: "0 | 0 | 0 | 1"]
- fct_revenue has the same number of rows as raw_shipments, so the scheduled pipeline lost no data. [E12: "actual value = 0 -> passed"]
- On 2026-12-09 fct_revenue and mart_revenue had no non-success runs, and the run counts match earlier Wednesdays (6 runs each, 0 non-success). [E14: "2026-12-09 | fct_revenue | 6 | 661 | 0"]
- The search for margin_test found only the log line and the signal file, so margin_test.sql is not part of the repo pipeline. [E06: "2 matches"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | No zero or non-positive weights in raw_shipments and no non-positive revenue in mart_revenue, so the data has no zero values that could cause a division by zero in the pipeline. | == 0 | 0 | passed |
| P02 | S1 | fct_revenue has exactly as many rows as raw_shipments, so the scheduled pipeline lost no data. | == 0 | 0 | passed |
| P03 | S1 | On 2026-12-09 no fct_revenue or mart_revenue job run has a state other than success, so the scheduled pipeline did not fail. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 2 chain steps verified
- [x] At least two sealed predictions came true: 3 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: none

## Ruled out
- S2: There are no zero or null revenue values, no zero weights and no zero rates in the data, and the mart has no zero billed_shipments or non-positive revenue (E08, E11). The prediction that expected bad values failed.

## Missing evidence
- The content of margin_test.sql and the notebook that ran it
- Why the alert rule fires on ERROR logs from manual notebook runs in the same task component

## Assumptions, not proven
- The notebook run by karthik is what executed margin_test.sql, based on the log line at 20:19:00 and its absence from the repo
- The ERROR at 20:17:00 belongs to the notebook run and not to a scheduled retry, because job_runs shows only first-attempt successes

## Proposed change (NOT APPLIED)
**No repo change for SIG-4872: false alarm from a parcel-dev notebook run; the alert policy owner should scope the ERROR log alert to parcel-prod** (no_change)

The only ERROR log came from project parcel-dev, from karthik's notebook run of margin_test.sql, which is not part of the repo pipeline. All 96 scheduled fct_revenue runs and all 96 mart_revenue runs succeeded, and the data is complete. Nothing in the pipeline or data needs to change. The log-alert policy that fired is not defined in the repo. freshness.yaml holds only freshness rules for mart_hub_sla and mart_revenue, and jobs.yaml, catalog.yaml and the README contain no log-alert rule. A file edit here would not change the alert, so the fix belongs to the owner of the monitoring policy.

1. Close SIG-4872 as a false alarm with the note: ad-hoc notebook run in parcel-dev, scheduled runs succeeded, no data impact.
2. Ask the data-platform team which monitoring tool owns the policy 'ERROR log seen for fct_revenue'. The rule owner, not this repo, makes the next change.
3. Rule owner: in the policy's log filter, add resource.labels.project_id="parcel-prod" next to the existing severity>=ERROR condition. Leave severity, component and notification settings unchanged.
4. Tell karthik that margin_test.sql fails with division by zero. It is a dev check and needs no pipeline fix. Guarding the divisor with NULLIF is optional and up to karthik.

Stored data: none

### Risks
- Real ERROR logs from a non-prod project that is meant to be monitored would stop alerting once the filter is scoped. Mitigation: In the current logs only parcel-prod and parcel-dev appear. Confirm with the policy owner that no other project needs this alert.
- If the project_id in the filter differs from the real prod value (parcel-prod), the rule would match nothing. Mitigation: Copy the project_id from an existing parcel-prod log entry and test the filter in the log explorer before saving.

### Validation
- Run the scoped filter over 2026-12-09 20:00 to 20:30 UTC. Expect 0 matches, because the only ERROR at 20:17:00 has project_id parcel-dev.
- SELECT COUNT(*) FROM logs WHERE severity='ERROR' AND json_extract_string(raw, '$.resource.labels.project_id')='parcel-prod' returns 0 today. Expect 0 for the scoped filter over the full history.
- After the rule owner's change, a test ERROR log in parcel-prod for a pipeline task still alerts and the same test in parcel-dev does not.

### Rollback
- Nothing changes in the repo. If the rule owner scopes the policy and a real production error is later missed, restore the previous filter from the policy's version history.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
