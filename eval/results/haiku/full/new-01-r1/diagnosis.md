# new-01: Real incident

- Signal: mart_revenue has no rows for run_20261216_2000 and several runs before it.
- Confidence: **MEDIUM**
- Domain: infrastructure or configuration
- Severity: high (mart_revenue has had no new rows for seven scheduled runs, so revenue reporting is stale. No data was corrupted, and the cause is a reversible worker-size setting.)

Commit b8d17cd changed the fct_revenue worker from e2-standard-4 to e2-small at 2026-12-15 19:12. Every fct_revenue attempt since then has been killed at the 2Gi container memory limit (exit 137), so fct_revenue wrote 0 rows and mart_revenue was skipped as upstream_failed. mart_revenue has produced no new rows since run_20261215_1600.

## Root cause
Commit b8d17cd changed fct_revenue worker from e2-standard-4 to e2-small in config/jobs.yaml. The smaller worker exceeds the 2Gi container memory limit on every attempt.

Component: `fct_revenue`, time: 2026-12-15 19:12:00 UTC

## Causal chain
1. 2026-12-15 19:12:00 `config/jobs.yaml` Commit b8d17cd changes fct_revenue worker to e2-small, replacing e2-standard-4 [E10]
2. 2026-12-15 20:09:14 `fct_revenue` First fct_revenue attempt for run_20261215_2000 starts after the change [E06]
3. 2026-12-15 20:09:41 `fct_revenue` Attempt 1 is killed at the 2Gi memory limit with exit 137 [E06]
4. 2026-12-15 20:10:26 `mart_revenue` mart_revenue is skipped because fct_revenue did not succeed [E06]
5. 2026-12-16 20:48:00 `mart_revenue` Monitor raises the signal that mart_revenue has no rows for run_20261216_2000 [E01]

## Evidence for each claim
- fct_revenue has 21 failed attempts after the 2026-12-15 19:12 commit and no successful attempt. [E23: "fct_revenue | 21"]
- mart_revenue has 7 upstream_failed runs after the commit. [E25: "mart_revenue | sa-transform | upstream_failed | 7"]
- The last successful fct_revenue run started at 2026-12-15 16:08:59, before the commit. [E27: "2026-12-15 16:08:59"]
- Other sa-transform tasks, including mart_hub_sla and fct_shipment_events, succeeded for all seven runs after the commit. [E25: "mart_hub_sla | sa-transform | success | 7"]
- Every fct_revenue attempt after the commit wrote zero rows, while stg_shipments attempts in the same window wrote rows. [E31: "fct_revenue | failed | 0 | 1 | 2026-12-15 20:09:14"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | Every fct_revenue attempt that started after the 19:12 commit on 2026-12-15 failed, and none of the attempts before it failed. | == 0 | 0 | passed |
| P02 | S1 | fct_revenue attempts that started before the 19:12 commit on 2026-12-15 and ran on the e2-standard-4 worker all succeeded. | == 0 | 0 | passed |
| P03 | S1 | The fct_revenue input row count for run_20261215_1600 (last successful run) is within 10% of the count for run_20261215_2000, so data volume did not grow enough to explain the memory failure. | between [0.9, 1.1] | 0.0 | failed |
| P04 | S1 | The stg_shipments row count for run_20261215_2000 is within 10% of run_20261215_1600, so input volume did not grow enough to explain exit 137. | between [0.9, 1.1] | 1.05 | passed |
| P05 | S1 | No fct_revenue attempt that started after the 19:12 commit on 2026-12-15 succeeded, and every such attempt failed with exit 137 in the logs. | == 0 | Binder Error: Referenced column "task_id_dummy" not found in | error |
| P06 | S1 | Every log line with exit code 137 after 2026-12-15 19:12 belongs to the fct_revenue task, so the memory failure is confined to the task whose worker was changed. | == 0 | 0 | passed |
| P07 | S1 | Every fct_revenue attempt that ran after the 19:12 commit on 2026-12-15 failed, and the 21 failed attempts all show exit 137 or worker failure in the composer log. | == 0 | 0 | passed (not counted) |
| P08 | S1 | The last successful fct_revenue run started before the 19:12 commit on 2026-12-15, and the first failed run started after it. | == 1 | 1 | passed |
| P09 | S1 | Every fct_revenue run from 2026-12-14 00:00 through 2026-12-15 16:10 succeeded with rows_written above zero, so the only change before the failures is the worker size in commit b8d17cd. | == 0 | 0 | passed |
| P10 | S1 | Every fct_revenue attempt after the 19:12 commit on 2026-12-15 wrote zero rows, while the upstream stg_shipments attempts in the same window wrote rows. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 5 chain steps verified
- [x] At least two sealed predictions came true: 7 passed, 1 failed for S1
- [ ] No sealed prediction failed: 1 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S0; still open: none
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S0: S0 (nothing is broken) failed the rival checks in P01, P06, P08, P09 and P10. The fct_revenue failures are real and started right after the worker change.

## Missing evidence
- Per-run memory usage metrics for fct_revenue, which would show how far e2-small is below what the job needs
- Direct confirmation that e2-small has a 2Gi memory limit, which is only inferred from the log text
- Full log lines for runs after 2026-12-16 08:00, since the log search output was cut

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
