# new-09: Real incident

- Signal: Operations dashboard has not moved for more than a day. Last update is before run_20261209_1600.
- Confidence: **HIGH**
- Domain: auth, permissions or connectivity
- Severity: high (ingest_shipments has failed on every scheduled run since 2026-12-08 04:00 and was still failing at the signal time, so the downstream chain (stg, fct, marts, tracking portal export) has been stale for more than a day.)

Version 7 of the secret shipments-db-password was disabled on 2026-12-08 at 02:54, shortly after version 8 was added. Since then ingest_shipments fails with 'Permission denied ... state is DISABLED' on every run, so downstream tasks are skipped as upstream_failed. mart_hub_sla was last refreshed by run_20261208_0000, which is why the dashboard looks frozen.

## Root cause
Secret Manager version 7 of shipments-db-password was disabled (secretmanager.versions.disable) at 02:54 on 2026-12-08 while ingest_shipments still reads versions/7 rather than the newly added version 8

Component: `ingest_shipments`, time: 2026-12-08 02:54:00 UTC

## Causal chain
1. 2026-12-08 02:54:00 `shipments-db-password` Version 7 of the secret was disabled, after version 8 had been added the evening before [E07]
2. 2026-12-08 04:01:18 `ingest_shipments` The first ingest run after the disable fails reading version 7, and every retry and later run fails the same way [E05]
3. 2026-12-08 04:05:45 `mart_hub_sla` stg_shipments, the fct tables and both marts are skipped because the upstream task did not succeed [E05]
4. 2026-12-09 16:05:39 `mart_hub_sla` The failure is still ongoing at the signal time and the marts remain in upstream_failed [E04]

## Evidence for each claim
- Version 8 of shipments-db-password was added on 2026-12-07 at 21:54, and version 7 was disabled about five hours later, at 02:54 on 2026-12-08. [E07: "secretmanager.versions.add"]
- ingest_shipments last succeeded on a run that started at 2026-12-08 00:00:20, and its first failure started at 2026-12-08 04:00:20, after the disable. [E08: "2026-12-08 04:00:20"]
- Every ERROR from ingest_shipments is the DISABLED secret error, with no other failure cause. [E13: "state is DISABLED"]
- The scan ingests run by the same service account sa-ingest show no failed runs after the disable, which points at this one secret rather than a general account or network fault. [E10: "actual value = 0"]
- The last successful mart_hub_sla run is run_20261208_0000, and the latest runs of mart_hub_sla, mart_revenue and export_tracking_portal ended in upstream_failed. [E03, E04: "run_20261208_0000"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | Every ERROR log from ingest_shipments is the DISABLED secret error, with no other failure cause. | == 0 | 0 | passed |
| P02 | S1 | The secret is specific to the shipments DB, so the scan ingests that run as the same service account (sa-ingest) have no failed runs after the disable time. | == 0 | 0 | passed |
| P03 | S1 | ingest_shipments has no failed run before the secret version 7 was disabled at 02:54 on 2026-12-08 and no successful run after it. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 3 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: Every ingest error is the DISABLED secret error and the repo has no reference to the secret. The recent commits to partner_api.py, freshness.yaml, stg_scans.sql and jobs.yaml do not explain a permission error on a disabled secret version.

## Missing evidence
- Where ingest_shipments pins version 7 (Composer connection or environment config is not in the repo or logs)
- Why version 7 was disabled and whether the move to version 8 was meant to be completed
- Whether version 8 is enabled and whether the DB password was rotated to it

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
