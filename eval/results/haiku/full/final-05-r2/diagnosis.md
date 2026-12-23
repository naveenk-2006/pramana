# final-05: False alarm

- Signal: ERROR log seen for fct_revenue: division by zero in margin_test.sql.
- Confidence: **HIGH**
- Domain: other
- Severity: low (The scheduled fct_revenue run is complete and reconciles with mart_revenue. The ERROR came from a manual notebook run, not from a scheduled job, and no downstream data is wrong or late.)
- Proposed, not applied: Close SIG-4872 as a false alarm: manual notebook ERROR, scheduled fct_revenue healthy

The scheduled fct_revenue run run_20261209_2000 succeeded at 20:08:58 with 116 rows, and its totals match mart_revenue. The 20:17 division-by-zero ERROR came from a manual notebook run by karthik that finished at 20:19, not from the scheduled job. No data was lost, wrong or late at the time of the signal.

## Causal chain
1. 2026-12-09 20:17:00 `fct_revenue` A division-by-zero error was logged under the fct_revenue task, while the only nearby activity was karthik's manual notebook run. [E13]
2. 2026-12-09 20:18:00 `fct_revenue` The log-alert A1 fired on the ERROR for fct_revenue. [E01]

## Evidence for each claim
- The scheduled run run_20261209_2000 for fct_revenue succeeded with 116 rows. [E19: "run_20261209_2000 | fct_revenue | success | 116"]
- None of the 116 fct_revenue rows in run_20261209_2000 has weight_kg <= 0, so the zero denominator did not come from the data. [E07: "run_20261209_2000 | 116 | 0 | 0"]
- The fct_revenue totals for run_20261209_2000 equal the mart_revenue totals for the same run. [E12: "actual value = 1 -> passed"]
- No scheduled fct_revenue attempt ran between 20:15 and 20:20. The only activity in that window was karthik's notebook run, which finished at 20:19. [E13: "Notebook run finished by karthik"]
- The 20:17 ERROR is the only ERROR logged for fct_revenue since 2026-11-18. [E18: "2026-12-09 20:17:00 | ERROR | fct_revenue"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | The fct_revenue rows of run_20261209_2000 include at least one row with weight_kg <= 0, which would make a margin denominator zero. | >= 1 | 0 | failed |
| P02 | S2 | No job_runs row shows a fct_revenue attempt that started or ended between 20:15 and 20:20, so the 20:17 ERROR was not produced by a scheduled attempt. | == 0 | 0 | passed |
| P03 | S2 | The fct_revenue rows of run_20261209_2000 are consistent with the earlier scheduled runs and the mart_revenue total matches the fct_revenue sum, so the scheduled output is complete. | == 1 | 1 | passed |
| P04 | S2 | The fct_revenue table has no rows whose run_id is not a scheduled run_id from job_runs, so the notebook did not write rows into fct_revenue. | == 0 | 0 | passed |
| P05 | S2 | The number of fct_revenue rows in run_20261209_2000 equals the rows_written recorded in job_runs for that run, so the scheduled table is complete. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 2 chain steps verified
- [x] At least two sealed predictions came true: 4 passed, 0 failed for S2
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S1; still open: none

## Ruled out
- S1: Prediction P01 failed: no zero or negative weight rows exist in run_20261209_2000 or earlier runs (E07), so the data did not trigger a zero denominator.

## Missing evidence
- The source of margin_test.sql and the notebook cell karthik ran. The repo search found no margin_test.sql file (E06, E08), so the test code was not reviewed.
- The notebook's execution log or karthik's confirmation that the error came from his run.

## Assumptions, not proven
- The 20:17 error was caused by karthik's notebook run. The timing supports this, but the notebook content was not seen.
- The notebook run did not write to mart_revenue or other tables. Only fct_revenue and the mart totals were checked.

## Proposed change (NOT APPLIED)
**Close SIG-4872 as a false alarm: manual notebook ERROR, scheduled fct_revenue healthy** (no_change)

The only ERROR for fct_revenue in the window (2026-12-09 20:17:00, 'Attempt 1 failed: division by zero in margin_test.sql') came from karthik's manual notebook run. The scheduled run_20261209_2000 succeeded with 116 rows, which I confirmed in job_runs (task = fct_revenue, state = success, rows_written = 116). No stored data is wrong or missing, so no code or config change is needed to fix the data.

1. Close SIG-4872 as a false alarm, linked to run_20261209_2000 and the manual notebook run by karthik finishing at 20:19.
2. Ask karthik to confirm the notebook run was a manual test of margin_test.sql and that it did not write to fct_revenue.
3. Owner of log-alert A1 (data-platform) to check whether A1 can be scoped to scheduled Composer task runs only. If it cannot, propose a separate alert_rule_change after reading the rule file; I have not seen that file, so I cannot give an exact edit.

Stored data: none

### Risks
- Leaving A1 unscoped means manual notebook errors on fct_revenue will keep raising pages like this one. Mitigation: Keep the alert open as a follow-up for the data-platform owner to scope it to scheduled runs.
- A real scheduled fct_revenue failure could be dismissed as another false alarm. Mitigation: Before closing, check that the next scheduled run_ for fct_revenue succeeds in job_runs.

### Validation
- SELECT COUNT(*) AS n FROM job_runs WHERE run_id = 'run_20261209_2000' AND task = 'fct_revenue' AND state = 'success' AND rows_written = 116 -> expect 1 (already observed as 1).
- After the next scheduled run, SELECT COUNT(*) FROM job_runs WHERE task = 'fct_revenue' AND state <> 'success' AND started_at >= '2026-12-09 20:00:00' -> expect 0.

### Rollback
- Nothing was changed, so no rollback is needed. If the A1 rule is later scoped, revert that rule change in its own file if the scoped alert misses real scheduled failures.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
