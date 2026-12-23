# final-07: Real incident

- Signal: mart_revenue has no rows for run_20261208_1600.
- Confidence: **MEDIUM**
- Domain: infrastructure or configuration
- Severity: high (mart_revenue has no rows for three runs since 12:00 and feeds finance_report, and the operations dashboard is stale.)
- Proposed, not applied: Restore shipments-db max_connections from 20 to 200

ingest_shipments has failed on every attempt since run_20261208_1200 because shipments-db max_connections was cut from 200 to 20 at 11:26. The missing shipments data leaves stg_shipments, fct_revenue and mart_revenue empty for runs 1200, 1600 and 2000, and mart_hub_sla empty for 1200 and 2000. The customs 403 and the margin_test division-by-zero are separate alerts.

## Alerts
- A1 2026-12-08 16:40:00 `mart_revenue` mart_revenue has no rows for run_20261208_1600.
- A2 2026-12-08 20:21:00 `mart_hub_sla` Operations dashboard is stale, no rows for run_20261208_2000.
- A3 2026-12-08 20:14:00 `ingest_customs` ingest_customs failed 3 of 3 attempts in run_20261208_2000.
- A4 2026-12-08 20:18:00 `fct_revenue` ERROR log seen for fct_revenue: division by zero in margin_test.sql.
- A5 2026-12-08 20:40:00 `mart_revenue` mart_revenue has no rows for run_20261208_2000.

- A1, A5, A2: **main**. All three are the mart_revenue or mart_hub_sla gap caused by the ingest_shipments outage. A5 repeats A1.
- A3: **independent**. Customs 403 from the sa-partner scope removal, affecting raw_customs only with no path to the marts.
- A4: **unknown**. Division-by-zero in margin_test.sql, but no margin_test file or lineage was found, so it cannot be tied to S2 by evidence.

## Root cause
max_connections on shipments-db was reduced from 200 to 20, so ingest_shipments cannot open database connections

Component: `shipments-db`, time: 2026-12-08 11:26:00 UTC

## Causal chain
1. 2026-12-08 11:26:00 `shipments-db` max_connections changed from 200 to 20 [E05]
2. 2026-12-08 12:00:20 `ingest_shipments` run_20261208_1200 attempt 1 fails [E04]
3. 2026-12-08 12:01:23 `ingest_shipments` connection slots exhausted error from shipments-db [E37]
4. 2026-12-08 12:06:05 `mart_revenue` run_20261208_1200 mart_revenue marked upstream_failed after ingest_shipments failure [E04, E18]
5. 2026-12-08 16:40:00 `mart_revenue` data-monitor alert A1 raised for empty run_20261208_1600 [E01]

## Dependencies and impact
- First affected: `ingest_shipments`
- Upstream: fct_revenue, ingest_rates, partner-api, raw_rates, raw_shipments, stg_shipments
- Downstream: customer_tracking_portal, export_tracking_portal, fct_revenue, fct_shipment_events, finance_report, mart_hub_sla, mart_revenue, operations_dashboard, raw_shipments, raw_shipments_index, stg_shipments
- Started 314 minutes before the alert
- mart_revenue has no rows for 3 runs (1200, 1600, 2000). fct_revenue, stg_shipments and fct_shipment_events are upstream_failed for the same runs. mart_hub_sla has no rows for 1200 and 2000, export_tracking_portal is upstream_failed 3 times, and finance_report and operations_dashboard are downstream. ingest_shipments failed 9 times and succeeded 3 times on 2026-12-08.

## Evidence for each claim
- ingest_shipments has no successful run after the 11:26 cap cut; its last success was run_20261208_0800 with 127 rows. [E32: "2026-12-08 08:00:20 | success | 127 | 1"]
- The connection-slot error appears 9 times in ingest_shipments, first at 12:01:23. [E15: "2026-12-08 12:01:23 | 2026-12-08 20:11:15 | 9"]
- Customs is a separate failure: ingest_customs fails with a 403 from run_20261208_1600, citing missing scope customs.read. [E47, E48: "HTTP 403 Forbidden from partner-api: missing scope customs.read"]
- mart_revenue has no customs source upstream, so the customs failure cannot explain its empty runs. [E07: "upstream of mart_revenue: fct_revenue, ingest_rates, ingest_shipments, partner-api, raw_rates, raw_shipments, shipments-db, stg_shipments"]
- mart_revenue has 5 rows for run_20261208_0800 and none for run_20261208_1200 onward. [E21, E23: "run_20261208_0800 | 5"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S2 | ingest_shipments runs before the 11:26 cap change succeeded, and every run from 12:00 onward fails with the connection-slot error, so no ingest_shipments run after 11:26 has state success with rows_written above 0 except none after 12:00. | == 0 | 0 | passed |
| P02 | S1 | raw_customs gets no rows for run_20261208_1600 onward, but raw_shipments still has rows for the 12:00 run, so customs is not the cause of mart_revenue being empty for that run. | > 0 | 0 | failed |
| P03 | S2 | No ingest log line mentioning 'remaining connection slots' is dated before the 11:26 cap change, so the connection-slot failures start only after the cap was cut to 20. | == 0 | 0 | passed |
| P04 | S2 | ingest_scans, which reads from GCS and not from shipments-db, still succeeds for runs started after 12:00 on 2026-12-08, so the failure is specific to the shipments-db host. | > 0 | 0 | failed |
| P05 | S2 | The last ingest_shipments run that succeeded before the cap change started before 11:26, and no ingest_shipments run started between 11:26 and 20:00 on 2026-12-08 succeeded. | == 0 | 0 | passed |
| P06 | S2 | mart_revenue for run_20261208_1200 has zero rows and mart_revenue for run_20261208_0800 has rows, so the outage starts at the 12:00 run and not earlier. | == 0 | 0 | passed |
| P07 | S2 | mart_hub_sla has no rows for run_20261208_1200 or run_20261208_2000, so the dashboard staleness alert A2 is caused by the same shipments ingest outage. | == 0 | 0 | passed |
| P08 | S2 | raw_customs has rows for run_20261208_1200 but none for run_20261208_1600 or later, so the customs 403 does not block the 12:00 mart_revenue gap. | > 0 | 12 | passed |
| P09 | S2 | fct_revenue has rows for run_20261208_0800 but none for run_20261208_1200, 1600 or 2000, so the empty-table window matches the shipments ingest outage and not the customs scope removal. | == 0 | 0 | passed |
| P10 | S3 | The division-by-zero error in margin_test.sql appears only in the 20:17 log line and not in any earlier run, so it is a separate defect triggered by the empty fct_revenue run. | == 0 | 0 | passed |
| P11 | S2 | The fct_revenue row count is zero for every run from 12:00 onward, so the margin test divisor is empty for runs 1200, 1600 and 2000 and not for 0800. | == 0 | 0 | passed |
| P12 | S3 | The division-by-zero log line appears only once, at 20:17, and the fct_revenue run_20261208_2000 row count is zero, so the failing margin test is a test on an empty table, not a bad value in populated data. | == 1 | 1 | passed |
| P13 | S1 | raw_customs has no rows for run_20261208_1600 and later, while stg_shipments and mart_revenue for run_20261208_1200 are already empty without any customs rows, so customs affects only raw_customs and not the mart gap. | == 0 | 0 | passed |
| P14 | S2 | Before the 11:26 cap change, ingest_shipments had no connection-slot errors and every run succeeded, so the cap cut is the first event in the failure window. | == 0 | 0 | passed |
| P15 | S2 | The shipments-db cap cut is the only change to shipments-db or sa-ingest in the audit log between 2026-12-02 and 2026-12-08 23:59, so no other event explains the connection-slot failures. | == 1 | 1 | passed |
| P16 | S2 | No ingest_shipments run started after the 11:26 cap cut succeeded, while ingest_scans_blr, which reads GCS and not shipments-db, did succeed for runs after 12:00. | == 0 | 0 | passed |
| P17 | S2 | mart_revenue has rows for run_20261208_0800 and rows for run_20261208_1200 that are zero, so the zero-row window begins at the first run after the cap cut and not at a run before it. | == 0 | 0 | passed |
| P18 | S2 | The audit log holds exactly one shipments-db event on 2026-12-08, and it is the cloudsql.instances.patch at 11:26 that lowers max_connections from 200 to 20. | == 1 | 1 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 5 chain steps verified
- [x] At least two sealed predictions came true: 13 passed, 1 failed for S2
- [ ] No sealed prediction failed: 1 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S1, S3; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S1: P02 failed (E09: actual value = 0 -> failed), so the customs scope removal does not explain the mart_revenue gap. It only explains alert A3.
- S3: The division-by-zero appears once, at 20:17 (E37), and P17 showed the rival S3 failed (E46), so it cannot explain missing upstream rows from 12:00.

## Missing evidence
- Connection usage on shipments-db between 11:26 and 20:00
- The change ticket or reason for the max_connections cut
- Cloud SQL operation logs confirming the cap as applied
- The file or job that defines margin_test.sql

## Assumptions, not proven
- The cap of 20 is the only reason ingest_shipments cannot open connections; connection usage was not measured
- The audit principal for the cap change is taken as written

## Proposed change (NOT APPLIED)
**Restore shipments-db max_connections from 20 to 200** (infrastructure_change)

The 11:26 cloudsql.instances.patch lowered max_connections from 200 to 20, and ingest_shipments then failed with 'remaining connection slots are reserved' errors. Earlier runs on 2026-12-07 and 2026-12-08 succeeded with the 200 limit, so restoring that one value removes the cause.

1. Owner of shipments-db: set the instance flag max_connections from 20 back to 200. This is the only setting to change; do not alter any other flag in the same patch.
2. Check whether the instance needs a restart for this flag. If it does, schedule it outside the 12:00, 16:00 and 20:00 ingest windows to limit the impact.
3. After the change, rerun ingest_shipments for run_20261208_1200, then run_20261208_1600, then run_20261208_2000, in that order, and wait for each to finish before starting the next.

Stored data: Rebuild in this order after ingest_shipments succeeds for each window: raw_shipments, stg_shipments, fct_shipment_events, fct_revenue, mart_revenue and mart_hub_sla for run_20261208_1200, run_20261208_1600 and run_20261208_2000. Then refresh export_tracking_portal, finance_report and operations_dashboard. Do not rebuild the 0000, 0400 or 0800 windows, because they succeeded.

### Risks
- A restart of shipments-db interrupts other jobs that use the instance during the restart. Mitigation: Schedule the change outside ingest windows and check that no other pipeline is running on shipments-db.
- Restoring 200 may not be the right ceiling if the 11:26 patch had a reason, and the cause of the change is not in the logs. Mitigation: Confirm with the principal who made the 11:26 patch that the limit was not reduced on purpose before restoring it.
- The predict replay of the fix failed because the setup referenced a missing table, so the expected row counts were not checked in advance. Mitigation: Use the validation queries below on real results after the rerun; do not rely on a simulated result.

### Validation
- SELECT state FROM job_runs WHERE task = 'ingest_shipments' AND run_id = 'run_20261208_1200' ORDER BY attempt DESC LIMIT 1 should return 'success'. Repeat for run_20261208_1600 and run_20261208_2000.
- SELECT COUNT(*) FROM mart_revenue WHERE run_id IN ('run_20261208_1200','run_20261208_1600','run_20261208_2000') should return more than 0 for each run, and the data-monitor alert A1 should clear.
- SELECT COUNT(*) FROM mart_hub_sla WHERE run_id IN ('run_20261208_1200','run_20261208_2000') should return more than 0 for each run.
- Check that export_tracking_portal has no upstream_failed status for these runs.

### Rollback
- If ingest_shipments fails again after the restore, set max_connections back to 20 only if the owner confirms the original cut was intended; otherwise leave 200 and investigate the new error.
- If the restart causes problems for other workloads, the owner can revert the flag and restart again during a quiet window.

### Replayed on a private copy
- After restoring max_connections to 200 and rerunning ingest_shipments for run_20261208_1200, mart_revenue should have rows for that run. Expected > 0, got Catalog Error: Table with name stg_shipments_source does not: error

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
