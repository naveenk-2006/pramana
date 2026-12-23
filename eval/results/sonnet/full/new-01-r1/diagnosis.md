# new-01: Real incident

- Signal: mart_revenue has no rows for run_20261216_2000 and several runs before it.
- Confidence: **HIGH**
- Domain: infrastructure or configuration
- Severity: high (mart_revenue has had no new rows for 7 consecutive runs (about 28 hours), and the failure is ongoing at signal time. Revenue reporting is stale.)

Commit b8d17cd ('use cheaper workers where possible') changed the fct_revenue worker in config/jobs.yaml from e2-standard-4 to e2-small at 2026-12-15 19:12. Since the 20:00 run, every fct_revenue attempt has been OOM-killed (exit 137, 2Gi container limit). mart_revenue is therefore upstream_failed and has no rows for run_20261216_2000 and the runs before it.

## Root cause
Commit b8d17cd 'use cheaper workers where possible' changed the fct_revenue worker from e2-standard-4 to e2-small. The job is now killed for exceeding its container memory limit of 2Gi.

Component: `config/jobs.yaml (fct_revenue worker)`, time: 2026-12-15 19:12:00 UTC

## Causal chain
1. 2026-12-15 19:12:00 `fct_revenue` Commit b8d17cd by Fatima Sheikh switches the fct_revenue worker from e2-standard-4 to e2-small. [E09]
2. 2026-12-15 20:09:41 `fct_revenue` First post-change run, run_20261215_2000, is OOM-killed on attempt 1. Attempts 2 and 3 fail the same way, and every later run fails too. [E07]
3. 2026-12-15 20:10:26 `mart_revenue` mart_revenue is marked upstream_failed because fct_revenue never succeeds, so it writes no rows. [E04]
4. 2026-12-16 20:48:00 `mart_revenue` The monitor raises the alert that mart_revenue has no rows for the latest runs. [E01]

## Evidence for each claim
- fct_revenue had 5 successful runs on 2026-12-15 up to 16:08. Since then it has had 21 failed attempts and no success. [E04: "fct_revenue | failed | 21"]
- Every failure is a worker exit with code 137 and a 2Gi container memory limit, which is an OOM kill. [E07: "Worker exited with code 137 (container memory limit 2Gi)"]
- The config diff in b8d17cd changed only the fct_revenue worker, from e2-standard-4 to e2-small. The next commit, 2810616, only added a comment line. [E10, E11: "+  worker: e2-small"]
- Input volume did not grow. The raw_shipments row count for run_20261215_2000 was 9 below the largest earlier run, so the OOM is not explained by data volume. [E12: "actual value = -9"]
- No fct_revenue run succeeded after the commit (0 successes). fct_shipment_events, which still has the larger worker, had 0 non-success runs after the commit. The failure is specific to the changed task. [E15, E16: "actual value = 0"]
- mart_revenue was upstream_failed in 7 runs, and the other tasks (ingest, staging, mart_hub_sla) kept succeeding. The break is isolated to the fct_revenue to mart_revenue path. [E04: "mart_revenue | upstream_failed | 7"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | The raw_shipments input for run_20261215_2000 is not larger than the largest earlier run, so volume did not push fct_revenue over its memory limit. | <= 0 | -9 | passed |
| P02 | S1 | No fct_revenue attempt started after the 19:12 commit b8d17cd succeeded, while every one before it that ran to completion succeeded. | == 0 | 0 | passed |
| P03 | S1 | fct_shipment_events, which still uses e2-standard-4 and handles more rows, has no failed runs after the commit, so the failure is specific to the e2-small change. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 3 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: Input volume growth would make the 20:00 run larger than earlier runs. Its raw_shipments count was actually 9 rows below the earlier maximum, so prediction P01 failed for S2. fct_shipment_events, which handles more rows on the larger worker, also did not fail.

## Missing evidence
- Documentation or config showing that e2-small maps to the 2Gi container memory limit. The link between the instance type and the limit is inferred from timing and the matching failure pattern.
- Peak memory use of fct_revenue on the old e2-standard-4 worker, to confirm the job needs more than 2Gi.
- Confirmation that fct_revenue and mart_revenue can be backfilled for the 7 missed runs once the worker is restored.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
