# new-01: Real incident

- Signal: mart_revenue has no rows for run_20261216_2000 and several runs before it.
- Confidence: **MEDIUM**
- Domain: infrastructure or configuration
- Severity: high (mart_revenue is skipped on every run since run_20261216_2000 because fct_revenue fails all three attempts, so revenue reporting has been blocked since 2026-12-15 20:09.)

fct_revenue has failed every run since run_20261215_2000 after commit b8d17cd changed its worker from e2-standard-4 to e2-small. Each attempt is killed with exit code 137 at the 2Gi container memory limit. mart_revenue is skipped each run because its upstream task did not succeed.

## Root cause
commit b8d17cd changed config/jobs.yaml so fct_revenue uses 'worker: e2-small' instead of 'worker: e2-standard-4'

Component: `fct_revenue`, time: 2026-12-15 19:12:00 UTC

## Causal chain
1. 2026-12-15 19:12:00 `fct_revenue` commit b8d17cd changes fct_revenue worker from e2-standard-4 to e2-small [E14]
2. 2026-12-15 20:09:14 `fct_revenue` first failed run run_20261215_2000 with 0 rows written [E15]
3. 2026-12-15 20:09:41 `fct_revenue` attempt 1 killed with exit code 137 at the 2Gi container memory limit [E22]
4. 2026-12-16 20:10:43 `mart_revenue` mart_revenue skipped because upstream task did not succeed [E04]

## Evidence for each claim
- The first failed fct_revenue job run in the history is run_20261215_2000 at 2026-12-15 20:09:14. [E19: "2026-12-15 20:09:14"]
- 21 fct_revenue job_runs rows since the 19:12 commit are failed, and the last one started at 2026-12-16 20:19:48. [E24: "2026-12-16 20:19:48"]
- Successful fct_revenue runs on 2026-12-15 before the commit wrote between 62 and 128 rows. [E25: "run_20261215_0400 | 2026-12-15 04:09:16 | success | 62"]
- The first exit-137 memory kill on fct_revenue is at 2026-12-15 20:09:41, after the worker change. [E22: "2026-12-15 20:09:41 | fct_revenue | Attempt 1 failed"]
- Every fct_revenue run from 2026-12-12 onward has 15 rate rows with 15 distinct service and zone pairs, so the duplicate-rate join fan-out is not visible. [E10: "run_20261216_2000 | 15 | 15"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S2 | Every fct_revenue job_runs row started after the 2026-12-15 19:12 commit is failed, and every row before it is success. | == 0 | 0 | passed |
| P02 | S2 | The fct_revenue runs before the commit that succeeded have no failed state, so the count of failed rows before 2026-12-15 19:12 is zero. | == 0 | 0 | passed |
| P03 | S2 | Every fct_revenue job_runs row started at or after 2026-12-15 19:12 has state failed, and the earliest of them is run_20261215_2000 at 20:09. | == 0 | 0 | passed |
| P04 | S2 | fct_revenue rows_written for successful runs after the commit (run_20261215_1200 and run_20261215_1600) are not lower than the row count of the pre-commit run run_20261215_0800, so the drop in memory headroom is not explained by smaller input volume. | == 1 | 0 | failed |
| P05 | S2 | The only fct_revenue log lines mentioning exit code 137 are on or after 2026-12-15 20:09, so the memory kills start at the first post-commit run and never occur before it. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 4 passed, 1 failed for S2
- [ ] No sealed prediction failed: 1 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S1; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S1: raw_rates has 15 rows and 15 distinct service/zone pairs for each run from 2026-12-12 onward, and shipment rows equal distinct shipments, so no join fan-out is visible. Its predictions failed (P01 for S2 against S1).

## Missing evidence
- The worker type or memory allocation the scheduler actually used for the running fct_revenue container, which would confirm e2-small is in effect.
- Peak memory metrics for fct_revenue before and after the commit.
- Whether the e2-small change has been reverted or is still active in the deployed config.
- Logs or job_runs for fct_revenue after 2026-12-16 20:19:48, to confirm the failure is ongoing today.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
