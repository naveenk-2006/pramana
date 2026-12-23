# final-05: False alarm

- Signal: ERROR log seen for fct_revenue: division by zero in margin_test.sql.
- Confidence: **HIGH**
- Domain: monitoring
- Severity: low (The ERROR came from an ad-hoc notebook run in the parcel-dev project. The scheduled production run succeeded and no production data is wrong, missing or late.)
- Proposed, not applied: False alarm SIG-4872: no repo change, alert owner to scope log alert A1 to parcel-prod

The ERROR was written from the parcel-dev project during a manual notebook run by karthik, not by the scheduled production pipeline. The production run_20261209_2000 completed every task successfully, including fct_revenue with 116 rows. The fct_revenue table has no zero or null weight or revenue values, so no data is affected and the alert is a false alarm.

## Causal chain
1. 2026-12-09 20:17:00 `fct_revenue` The ERROR was logged from the parcel-dev project during a manual notebook run, not by the production job. [E08]
2. 2026-12-09 20:19:00 `fct_revenue` The notebook session ended with no effect on production tables, and the log alert A1 had already fired on the ERROR line. [E08]

## Evidence for each claim
- The scheduled production fct_revenue task succeeded on attempt 1 with 116 rows before the ERROR appeared. [E05: "fct_revenue | success"]
- The ERROR log line carries the project label parcel-dev, not the production project, and has no run_id. [E08: "parcel-dev"]
- No ERROR line in the logs comes from the parcel-prod project (count 0). [E09: "actual value = 0 -> passed"]
- fct_revenue has 0 rows with zero or null weight_kg or revenue_inr, so a data problem is ruled out. [E10: "actual value = 0 -> passed"]
- margin_test.sql does not exist in the repository, so it is not part of the production pipeline. [E06: "no match for margin_test|margin"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | No ERROR log line in the whole log comes from the parcel-prod project; the only ERROR is from parcel-dev. | == 0 | 0 | passed |
| P02 | S1 | fct_revenue has no rows with zero or null weight_kg or zero or null revenue_inr, so production data is not affected. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 2 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: none

## Ruled out
- S2: It predicted zero or null weights or revenue in fct_revenue and ERROR lines from production. Both counts were 0, so both predictions failed.

## Missing evidence
- The content of the notebook and margin_test.sql, which is not in the repo.
- The alert rule definition, to confirm why it matches the parcel-dev project.

## Assumptions, not proven
- The parcel-dev log line comes from the manual notebook run described in its own message.
- Logs and tables are complete for the period.

## Proposed change (NOT APPLIED)
**False alarm SIG-4872: no repo change, alert owner to scope log alert A1 to parcel-prod** (no_change)

SIG-4872 came from an ERROR line with project_id parcel-dev, written during karthik's manual notebook run of a scratch margin_test.sql. Production run_20261209_2000 finished fct_revenue on attempt 1 in parcel-prod with 116 rows, and every other task succeeded. Data and pipeline are healthy, so nothing in the repo needs to change. The rule that fired is not stored in the repo: monitoring/freshness.yaml only holds freshness limits for mart_hub_sla and mart_revenue. I therefore cannot give an exact edit, and the scope fix has to be done by the owner of A1 outside the repo.

1. Close SIG-4872 as a false alarm. The ERROR at 2026-12-09 20:17:00 is from parcel-dev (manual notebook run by karthik) and has no effect on production tables.
2. The owner of log alert A1 opens its current filter. It is not in the repo, so read the exact text first.
3. Keep the severity=ERROR and fct_revenue conditions unchanged and add one condition: resource.labels.project_id="parcel-prod".
4. Preview the new filter in Logs Explorer on 2026-12-09 20:00 to 20:30 before saving, and have a second person review it.
5. Do not mute the rule or raise a threshold. Only the project scope changes.

Stored data: none. No stored window is wrong: run_20261209_2000 wrote 116 rows to fct_revenue and there are no zero or null weight or revenue values.

### Risks
- If production logs use a project id other than parcel-prod, real production ERRORs would stop alerting after the scope change. Mitigation: Production fct_revenue lines in the logs carry project_id parcel-prod (for example the 20:08:58 and 20:09:31 lines of run_20261209_2000). Preview the filter against them before saving.
- Errors in parcel-dev will no longer alert anyone. Mitigation: This is intended. If dev coverage is wanted, create a separate low-priority policy for parcel-dev.
- I could not see the current A1 filter, so the added condition may need adapting to its syntax. Mitigation: The alert owner edits the real filter text and has it reviewed.

### Validation
- In Logs Explorer, the new A1 filter over 2026-12-09 20:00 to 20:30 must not match the parcel-dev ERROR at 20:17:00: expected 0 matches.
- The same filter must still match a parcel-prod ERROR line for fct_revenue in a controlled test: expected 1 match.
- SELECT count(*) FROM job_runs WHERE run_id='run_20261209_2000' AND state<>'success' should return 0.

### Rollback
- Restore the previous A1 filter without the project condition if the preview shows parcel-prod lines no longer match, or if a real production ERROR is missed.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
