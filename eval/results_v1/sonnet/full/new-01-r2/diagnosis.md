# new-01: Real incident

- Signal: mart_revenue has no rows for run_20261216_2000 and several runs before it.
- Confidence: **HIGH**
- Domain: infrastructure or configuration
- Severity: high (Revenue data is missing for every run since run_20261215_2000. The failure repeats on all 3 attempts each run and will continue until the config is reverted.)

Commit b8d17cd ('use cheaper workers where possible', 2026-12-15 19:12) moved the fct_revenue worker to e2-small. Since the 20:00 run on 12-15, fct_revenue has been OOM-killed (exit 137, 2Gi limit) on every attempt, so it writes 0 rows. mart_revenue is then skipped as upstream_failed, which is what the monitor flagged.

## Root cause
Commit b8d17cd 'use cheaper workers where possible' set the fct_revenue worker in config/jobs.yaml to e2-small. The job now hits the 2Gi container memory limit and is killed with exit code 137.

Component: `fct_revenue`, time: 2026-12-15 19:12:00 UTC

## Causal chain
1. 2026-12-15 19:12:00 `fct_revenue` The jobs.yaml commit 'use cheaper workers where possible' leaves fct_revenue on worker e2-small, while fct_shipment_events keeps e2-standard-4. [E11, E10]
2. 2026-12-15 20:09:41 `fct_revenue` The first run after the change (run_20261215_2000) is OOM-killed on attempt 1. Attempts 2 and 3 fail the same way. [E07]
3. 2026-12-15 20:10:26 `mart_revenue` mart_revenue is skipped because its upstream fct_revenue did not succeed, so it writes no rows. [E07]
4. 2026-12-16 20:48:00 `mart_revenue` The data monitor raises the signal for the missing mart_revenue runs. [E01]

## Evidence for each claim
- fct_revenue failed on every attempt on 2026-12-16 (18 failed attempts) and wrote 0 rows, with the OOM kill reported as exit code 137 against a 2Gi memory limit. [E04, E07: "fct_revenue | failed | sa-transform | 18"]
- mart_revenue was skipped as upstream_failed in all 6 runs on 2026-12-16 and wrote 0 rows. The last mart_revenue data is run_20261215_1600. [E04, E03: "mart_revenue | upstream_failed | sa-transform | 6"]
- No fct_revenue attempt failed before the 19:12 config commit (0 failures) and none succeeded after it (0 successes). The failures line up exactly with the change. [E13, E14: "actual value = 0"]
- The input-volume rival was falsified. The 20:00 run's stg_shipments row count was 9 below the largest earlier run, so more input did not cause the OOM. [E12: "actual value = -9"]
- fct_shipment_events, which runs under the same sa-transform account but keeps worker e2-standard-4, has 0 non-success runs after the commit. The fault is specific to the fct_revenue worker size and not to the account or platform. [E15, E10: "worker: e2-standard-4"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | stg_shipments volume for run_20261215_2000 is not larger than the largest earlier run, so the OOM is not caused by more input | <= 0 | -9 | passed |
| P02 | S1 | No fct_revenue attempt failed before the 2026-12-15 19:12 config commit; all failures come after it | == 0 | 0 | passed |
| P03 | S1 | No fct_revenue attempt succeeded after the 2026-12-15 19:12 config commit | == 0 | 0 | passed |
| P04 | S1 | fct_shipment_events, which keeps the e2-standard-4 worker under the same sa-transform account, has no failed runs after the commit | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 4 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: Input volume did not grow. The run_20261215_2000 stg_shipments row count was 9 below the earlier maximum (P01, S2 failed).
- S0: This is not a false alarm. mart_revenue has no rows for the affected runs and fct_revenue is still failing at signal time.

## Missing evidence
- The diff of commit b8d17cd, to confirm the exact line changed for fct_revenue (only the resulting file state was read).
- The memory spec of e2-small versus the 2Gi container limit, and the pre-change worker value for fct_revenue.
- The cloud or Composer worker-level OOM log, to confirm peak memory use.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
