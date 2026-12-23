# new-01: Real incident

- Signal: mart_revenue has no rows for run_20261216_2000 and several runs before it.
- Confidence: **HIGH**
- Domain: infrastructure or configuration
- Severity: high (mart_revenue has been missing for 7 consecutive runs, starting with run_20261215_2000, and fct_revenue fails on every retry.)

Commit b8d17cd on 2026-12-15 19:12 changed the fct_revenue worker from e2-standard-4 to e2-small. Every fct_revenue run since then has been killed for exceeding its 2Gi memory limit (exit 137), so mart_revenue is upstream_failed and has no rows for 7 runs from run_20261215_2000 onward. Input volume and rates input were normal, so the smaller worker is the most likely cause.

## Root cause
Commit b8d17cd changed fct_revenue worker in config/jobs.yaml from e2-standard-4 to e2-small. The container then exceeded its 2Gi memory limit on every attempt.

Component: `fct_revenue`, time: 2026-12-15 19:12:00 UTC

## Causal chain
1. 2026-12-15 19:12:00 `fct_revenue` Commit b8d17cd changes the fct_revenue worker from e2-standard-4 to e2-small in config/jobs.yaml [E12]
2. 2026-12-15 20:09:14 `fct_revenue` First fct_revenue attempt after the change fails, starting with run_20261215_2000 [E06]
3. 2026-12-16 20:10:19 `fct_revenue` fct_revenue attempt 1 for run_20261216_2000 is killed for exceeding the 2Gi memory limit [E05]
4. 2026-12-16 20:10:43 `mart_revenue` mart_revenue is marked upstream_failed because fct_revenue never succeeded [E04]
5. 2026-12-16 20:48:00 `mart_revenue` Data monitor raises SIG-4221: mart_revenue has no rows for run_20261216_2000 [E01]

## Evidence for each claim
- fct_revenue has failed on every attempt for 7 runs since the commit, and none of them succeeded. [E16: "after_commit | failed | 7"]
- Before the commit, fct_revenue succeeded in 47 runs. [E16: "before_commit | success | 47"]
- The input to fct_revenue for run_20261216_2000 was 117 shipments, within the 114 to 128 range of earlier Wednesdays, so input growth did not cause the memory failure. [E14: "run_20261216_2000 | 117"]
- raw_rates had 15 rows for run_20261216_2000, the same as earlier runs, so the rates input did not grow. [E18: "run_20261216_2000 | 15"]
- mart_revenue is upstream_failed for run_20261216_2000 and has no rows for the 7 affected runs. [E04, E03: "mart_revenue | upstream_failed | 0 | 0 | 2026-12-16 20:10:43"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | The input to fct_revenue for run_20261216_2000 (stg_shipments rows) is no larger than the normal range, so the memory failure comes from the smaller worker and not from more data. | between [100, 150] | 117 | passed |
| P02 | S1 | Every fct_revenue run started at or after the config commit (2026-12-15 19:12:00) failed, so no run after the switch to e2-small succeeded. | == 0 | 0 | passed |
| P03 | S2 | The raw_rates row count for run_20261216_2000 is larger than in earlier runs, which would show that the rates input grew and drove the memory use. | >= 1200 | 15 | failed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 5 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: Rates input stayed at 15 rows per run and shipment input stayed at 117, so input growth does not explain the memory failure. The P03 threshold of 1200 rates rows was set too high for a run that has 15 rows, but the flat count still rules out growth.

## Missing evidence
- Deployment or scheduler log showing that the e2-small worker was actually applied to fct_revenue
- Worker spec showing that e2-small provides a 2Gi memory limit, since the link between the worker type and the 2Gi limit is inferred
- Memory usage profile for fct_revenue before and after the change
- Lineage for fct_revenue and mart_revenue

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
