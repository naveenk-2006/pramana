# new-01: Real incident

- Signal: mart_revenue has no rows for run_20261216_2000 and several runs before it.
- Confidence: **HIGH**
- Domain: infrastructure or configuration
- Severity: high (Revenue data has stopped updating. fct_revenue has failed on every run since 2026-12-15 20:00, and mart_revenue has no rows for any run after run_20261215_1600. This continues until the worker size is reverted.)

Commit b8d17cd ('use cheaper workers where possible') changed the fct_revenue worker in config/jobs.yaml from e2-standard-4 to e2-small on 2026-12-15 19:12. Since then every fct_revenue attempt is killed with exit code 137 (container memory limit 2Gi). mart_revenue is skipped as upstream_failed, so it has no rows for run_20261216_2000 or the runs before it.

## Root cause
Commit b8d17cd changed the fct_revenue worker in config/jobs.yaml from e2-standard-4 to e2-small. Every run since then is OOM-killed (exit code 137, container memory limit 2Gi).

Component: `fct_revenue`, time: 2026-12-15 19:12:00 UTC

## Causal chain
1. 2026-12-15 19:12:00 `fct_revenue` Commit b8d17cd 'use cheaper workers where possible' changes the fct_revenue worker from e2-standard-4 to e2-small. [E07]
2. 2026-12-16 12:09:43 `fct_revenue` fct_revenue attempts are killed with code 137 at the container memory limit, three attempts per scheduled run. [E05]
3. 2026-12-16 20:10:43 `mart_revenue` mart_revenue is skipped because its upstream task did not succeed, so it writes no rows for run_20261216_2000. The same happened on earlier runs. [E05]

## Evidence for each claim
- Before the e2-small commit at 2026-12-15 19:12, no fct_revenue run had failed. [E09: "actual value = 0"]
- After the commit, fct_revenue has 21 failed runs and no successes; the last success started at 2026-12-15 16:08:59. [E04: "fct_revenue | failed | sa-transform | 21"]
- The failures are memory kills: each attempt exits with code 137 at the 2Gi container limit. [E05: "Attempt 3 failed: Worker exited with code 137 (container memory limit 2Gi)"]
- mart_revenue did not run after the failures. It has 7 upstream_failed runs and wrote 0 rows. [E04: "mart_revenue | upstream_failed | sa-transform | 7"]
- Input volume did not grow. The ratio of raw_shipments rows per run after the change to before is about 1.13, so the failures are not caused by data growth. [E10: "actual value = 1.1256784180471"]
- jobs.yaml now sets the fct_revenue worker to e2-small, while fct_shipment_events still uses e2-standard-4. [E12: "worker: e2-small"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | No fct_revenue run failed before the e2-small commit at 2026-12-15 19:12; all failures come after it. | == 0 | 0 | passed |
| P02 | S1 | Input volume did not grow: the average raw_shipments rows per run from run_20261215_2000 onward is about the same as before (ratio 0.7 to 1.3). | between [0.7, 1.3] | 1.1256784180471 | passed |
| P03 | S1 | No fct_revenue run started after the e2-small commit at 2026-12-15 19:12 succeeded, while all runs before it did. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 3 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: Input volume was flat: raw_shipments rows per run after the change were about 1.13 times the earlier average, far below the 1.5 that S2 required (P02 failed for S2). No fct_revenue run failed before the config change either.

## Missing evidence
- The memory size of an e2-small worker. The 2Gi limit comes from the log message and was not checked against the cluster config.
- The deployed Composer/worker configuration, to confirm that the jobs.yaml e2-small setting is what produced the 2Gi container.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
