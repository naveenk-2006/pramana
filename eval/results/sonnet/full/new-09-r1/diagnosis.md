# new-09: Real incident

- Signal: Operations dashboard has not moved for more than a day. Last update is before run_20261209_1600.
- Confidence: **HIGH**
- Domain: auth, permissions or connectivity
- Severity: high (No shipment data has been ingested since 2026-12-08 04:00. The operations dashboard (mart_hub_sla) and the revenue marts have been stale for more than a day, and every ingest_shipments run keeps failing.)
- Proposed, not applied: Secret owner: restore a readable version of shipments-db-password for ingest_shipments, then rebuild runs 20261208_0400 to 20261209_1600

Version 7 of the Secret Manager secret shipments-db-password was disabled on 2026-12-08 02:54, after version 8 had been added. Since then every ingest_shipments attempt fails with 'Permission denied reading secret shipments-db-password/versions/7: state is DISABLED'. Only ingest_shipments logs this secret, and the number of secret errors equals the number of failed attempts. The downstream tasks are skipped as upstream_failed, so the marts stopped at run_20261208_0000. Fix: point the job at version 8 (or re-enable version 7) and re-run. Where the job pins version 7 is not visible in the repo.

## Root cause
Secret version 7 of shipments-db-password was disabled (secretmanager.versions.disable) at 02:54 on 2026-12-08, about 5 hours after version 8 was added. ingest_shipments still reads versions/7.

Component: `shipments-db-password`, time: 2026-12-08 02:54:00 UTC

## Causal chain
1. 2026-12-08 02:54:00 `shipments-db-password` Secret version 7 was disabled. [E04]
2. 2026-12-08 04:01:18 `ingest_shipments` The first run after the disable logged the secret error. All later attempts failed the same way. [E16, E05]
3. 2026-12-08 04:05:45 `stg_shipments` Downstream tasks were skipped because the upstream task did not succeed. [E09, E12]
4. 2026-12-09 16:48:00 `mart_hub_sla` The mart stayed at run_20261208_0000 and support reported the stale dashboard. [E01, E03]

## Dependencies and impact
- First affected: `ingest_shipments`
- Upstream: cloud-storage, fct_shipment_events, ingest_scans_blr, ingest_scans_bom, ingest_scans_del, ingest_scans_hyd, ingest_scans_maa, raw_scans, raw_shipments, raw_shipments_index, shipments-db, stg_scans
- Downstream: customer_tracking_portal, export_tracking_portal, fct_revenue, fct_shipment_events, finance_report, mart_hub_sla, mart_revenue, operations_dashboard, raw_shipments, raw_shipments_index, stg_shipments
- Started 2274 minutes before the alert
- ingest_shipments failed 30 times (10 runs with 3 attempts each) from run_20261208_0400 to run_20261209_1600. Six downstream tasks were upstream_failed in 10 runs. The marts and facts stop at run_20261208_0000, so shipment bookings and revenue are missing for about 40 hours.

## Evidence for each claim
- Version 7 of shipments-db-password was disabled on 2026-12-08 at 02:54, after version 8 was added. [E04: "secretmanager.versions.disable"]
- The ingest errors name the disabled version 7 of the secret. [E09: "state is DISABLED"]
- Only the ingest_shipments component logs the secret name, 30 lines in total. This equals the number of failed ingest_shipments attempts (difference 0), so every failed attempt maps to one secret error. [E16, E18: "logs/composer.jsonl | 30"]
- The 00:00 run on 2026-12-08 succeeded. The 04:00 run and every later run failed, and none failed before the disable. [E05, E13: "run_20261208_0000 | ingest_shipments | sa-ingest | success"]
- ingest_shipments failed 30 times over 10 runs. stg_shipments, fct_revenue, fct_shipment_events, mart_hub_sla, mart_revenue and export_tracking_portal were upstream_failed in all 10 runs. [E12: "stg_shipments | upstream_failed | 10"]
- The scan ingest jobs use the same service account, sa-ingest, and succeeded in all 10 runs. The account is not blocked; only the disabled secret version fails. [E11, E12: "ingest_scans_blr | success | 10"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | ingest_shipments has no successful run after the version 7 disable at 2026-12-08 02:54 and no failed run before it. | == 0 | 0 | passed |
| P02 | S1 | The partner-api ingest jobs (ingest_rates, ingest_customs) have no non-success runs after the partner_api.py commit at 2026-12-08 03:08, so a code change there did not break ingestion. | == 0 | 0 | passed |
| P03 | S1 | Every failed ingest_shipments attempt has exactly one matching secret error in the logs, so the number of log lines naming shipments-db-password equals the number of failed ingest_shipments attempts. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 3 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: ingest_rates and ingest_customs, which use partner_api.py, had zero non-success runs after the 2026-12-08 03:08 commit (E14). The ingest_shipments failures are about the secret, and load_shipments.py does not use partner_api.py.

## Missing evidence
- Where ingest_shipments pins or reads secret version 7 (the repo search found no reference, so the setting may be outside the repo).
- Why version 7 was disabled before the job was moved to version 8, and whether this was a planned rotation.
- Secret Manager access logs showing which principal tried to read version 7.

## Assumptions, not proven
- The job reads versions/7 through a runtime or deployment setting that is not in the repo.
- Version 8 holds a valid password and the job will work once it uses it.

## Proposed change (NOT APPLIED)
**Secret owner: restore a readable version of shipments-db-password for ingest_shipments, then rebuild runs 20261208_0400 to 20261209_1600** (escalate)

Version 7 of shipments-db-password was disabled at 2026-12-08 02:54 (secretmanager.versions.disable), and ingest_shipments still reads versions/7. The next run at 04:01 failed with 'state is DISABLED', and all 30 attempts since then have failed the same way. The pin is not in repo/config/jobs.yaml or repo/ingestion/load_shipments.py, which calls connect('shipments-db'). It must be in the Composer environment or the connection or secret config, which this repo does not show. The principal that added version 8 and disabled version 7 is the same one, [EMAIL-2ba2], so that person owns the secret and the intent behind the disable. Re-enabling version 7 gives back exactly what was removed. Repointing the job to version 8 is only safe if version 8 is the password the database currently accepts, and that cannot be confirmed from here.

1. Owner of the secret (the principal that ran versions.add for version 8 and versions.disable for version 7, [EMAIL-2ba2]): confirm whether the shipments-db (10.20.4.11:5432) password was rotated to the value in version 8, and why version 7 was disabled.
2. If the database still accepts the version 7 password, or the rotation is not finished: re-enable version 7 (Secret Manager > shipments-db-password > version 7 > Enable). Change nothing else on the secret.
3. If the rotation is done and version 8 is the live password: [SECRET] where ingest_shipments pins versions/7, in the Composer environment variable, the Airflow connection or the secret reference used by connect('shipments-db'). Change the pin to version 8 there. The pin is not in this repo, so the data-platform team must locate it. Do not write the secret value into any ticket, chat or file.
4. Do not grant sa-ingest any wider Secret Manager role. It only needs secretmanager.versions.access on this one secret, and it had that right before the disable.
5. After the fix, clear and re-run ingest_shipments for the 10 failed runs, oldest first: run_20261208_0400, 0800, 1200, 1600, 2000, then run_20261209_0000, 0400, 0800, 1200, 1600. Then let the next scheduled run proceed normally.

Stored data: Rebuild the 10 windows run_20261208_0400, run_20261208_0800, run_20261208_1200, run_20261208_1600, run_20261208_2000, run_20261209_0000, run_20261209_0400, run_20261209_0800, run_20261209_1200 and run_20261209_1600, oldest first. For each run, in this order: ingest_shipments (raw_shipments), then stg_shipments, then fct_shipment_events, then fct_revenue, then mart_hub_sla and mart_revenue, then export_tracking_portal. Finish one run completely before starting the next, so that later windows build on earlier ones. raw_shipments has nothing stored for these runs, because every attempt failed before the write. The load deletes by run_id before it appends, so a re-run is safe. Do not re-run run_20261208_0000 or earlier runs.

### Risks
- Version 8 may not be the password the database accepts, so pointing the job at it would swap one auth failure for another. Mitigation: The secret owner confirms the rotation state first. After the change, check the first ingest_shipments attempt for a successful connect before backfilling the rest.
- Re-enabling version 7 undoes a deliberate rotation step and leaves an old password readable. Mitigation: Re-enable it only temporarily if version 8 is the live password, and disable it again once the pin points to version 8.
- The 10-run backfill pulls about 40 hours of bookings at once and may exceed the 600 s timeout of ingest_shipments or load the shipments-db host. Mitigation: Run the windows one at a time, oldest first, and watch the duration of each. Do not start all 10 in parallel.
- export_tracking_portal may push the late rows to customers in bulk. Mitigation: Tell the portal and finance owners before the backfill, and run the export only after the marts for each window match the source.

### Validation
- After the fix, the first new ingest_shipments attempt logs 'Finished, rows_written=N' with N > 0, and there is no 'state is DISABLED' message.
- SELECT count(*) FROM logs WHERE message LIKE '%shipments-db-password%' AND ts > '<time of the fix>' returns 0.
- SELECT max(run_id) FROM mart_hub_sla returns the latest completed run (run_20261209_1600 or later), not run_20261208_0000.
- SELECT count(DISTINCT run_id) FROM raw_shipments WHERE run_id BETWEEN 'run_20261208_0400' AND 'run_20261209_1600' returns 10.
- The next scheduled run of all downstream tasks ends as success, with no upstream_failed.

### Rollback
- If ingest_shipments fails with an authentication error from the database after the change, put the pin back to what it was before and tell the secret owner at once. This means the chosen version does not match the live database password.
- If version 7 was re-enabled and version 8 is later confirmed live, disable version 7 again only after the pin points to version 8 and one run has succeeded.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
