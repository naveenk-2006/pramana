# final-07: Real incident

- Signal: mart_revenue has no rows for run_20261208_1600.
- Confidence: **HIGH**
- Domain: infrastructure or configuration
- Severity: high (mart_revenue has had no rows since run_20261208_1200 and finance_report reads it, so downstream finance output is stale.)
- Proposed, not applied: Restore shipments-db max_connections from 20 to 200, then rebuild failed ingest windows

A Cloud SQL max_connections change on shipments-db cut the limit from 200 to 20 at 11:26. ingest_shipments then failed on every run from 12:00 with connection-slot errors, so shipment data stopped reaching stg_shipments and mart_revenue. The customs scope removal at 13:01 is a separate failure that does not reach mart_revenue.

## Alerts
- A1 2026-12-08 16:40:00 `mart_revenue` mart_revenue has no rows for run_20261208_1600.
- A2 2026-12-08 20:21:00 `mart_hub_sla` Operations dashboard is stale, no rows for run_20261208_2000.
- A3 2026-12-08 20:14:00 `ingest_customs` ingest_customs failed 3 of 3 attempts in run_20261208_2000.
- A4 2026-12-08 20:18:00 `fct_revenue` ERROR log seen for fct_revenue: division by zero in margin_test.sql.
- A5 2026-12-08 20:40:00 `mart_revenue` mart_revenue has no rows for run_20261208_2000.

- A1, A5: **main**. Same mart_revenue empty-run problem; A5 repeats A1 and both follow the shipment connection failure.
- A2: **main**. mart_hub_sla is upstream_failed in run_20261208_2000, and its lineage includes ingest_shipments and raw_shipments.
- A3: **independent**. ingest_customs returns 403 for missing scope customs.read after the 13:01 scope removal. It is not in mart_revenue's lineage, so the shipment cause cannot explain it.
- A4: **unknown**. A single division-by-zero error in margin_test.sql at 20:17 could not be checked, because the file is not in the repo.

## Root cause
max_connections patched from 200 to 20 by a principal in audit_events at 2026-12-08 11:26:00

Component: `shipments-db`, time: 2026-12-08 11:26:00 UTC

## Causal chain
1. 2026-12-08 11:26:00 `shipments-db` max_connections changed from 200 to 20 [E05]
2. 2026-12-08 12:00:20 `ingest_shipments` first failed run, 9 failures in total [E08]
3. 2026-12-08 12:01:23 `ingest_shipments` error FATAL: remaining connection slots are reserved [E03]
4. 2026-12-08 16:40:00 `mart_revenue` data-monitor alert: no rows for run_20261208_1600 [E01]

## Dependencies and impact
- First affected: `ingest_shipments`
- Upstream: fct_revenue, ingest_rates, partner-api, raw_rates, raw_shipments, stg_shipments
- Downstream: customer_tracking_portal, export_tracking_portal, fct_revenue, fct_shipment_events, finance_report, mart_hub_sla, mart_revenue, operations_dashboard, raw_shipments, raw_shipments_index, stg_shipments
- Started 314 minutes before the alert
- mart_revenue has no rows from run_20261208_1200 onward (the last populated run is run_20261208_0800, 5 rows in earlier runs). raw_shipments has no rows for run_20261208_2000 (E20 P07). mart_hub_sla has no rows from run_20261208_2000 (upstream_failed), and finance_report is downstream of mart_revenue.

## Evidence for each claim
- ingest_shipments failed 9 times, starting at 2026-12-08 12:00:20, after the max_connections cut at 11:26 [E08, E05: "ingest_shipments | failed | 9"]
- The ingest_shipments error is connection-slot exhaustion [E03: "FATAL: remaining connection slots are reserved"]
- No ingest_shipments run failed before the 11:26 cut [E11: "actual value = 0 -> passed"]
- mart_revenue has no rows after run_20261208_0800 [E03: "newest run_id is run_20261208_0800"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S2 | mart_revenue has no rows for run_20261208_1200, the first run after the connection cut, and S1 expects rows because customs does not feed mart_revenue. | == 0 | 0 | passed |
| P02 | S2 | raw_shipments has no rows for run_20261208_1200, so the shipment load failed in that run, while S1 expects the shipment load to be unaffected by the customs scope. | == 0 | 0 | passed |
| P03 | S2 | No ingest_shipments run failed before the max_connections cut at 2026-12-08 11:26:00, so the failures start after the change. | == 0 | 0 | passed |
| P04 | S2 | fct_shipment_events and stg_shipments have no rows for run_20261208_1200, so the empty load propagates down the shipment path, while S1 expects these to be populated because customs is not on that path. | == 0 | 0 | passed |
| P05 | S2 | raw_shipments has rows for run_20261208_0800, the last healthy shipment run, so the shipment failure starts at run_20261208_1200 and not earlier. | > 0 | 127 | passed |
| P06 | S2 | fct_revenue has rows for run_20261208_0800 but none for run_20261208_1200, so the revenue fact stopped with the shipment load and the 20:17 division-by-zero error runs on empty input. | == 0 | 0 | passed |
| P07 | S2 | raw_shipments has no rows for run_20261208_2000, so the shipment failure persists through the 20:00 run that mart_revenue alert A5 covers. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 4 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 7 passed, 0 failed for S2
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S1; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S1: The customs scope removal cannot explain the empty mart_revenue, because ingest_customs is not in mart_revenue's lineage (E07), and S1 failed the mart_revenue and raw_shipments predictions (E09, E10). raw_customs still loads in run_20261208_1200 (E19), and S1 failed the fct_revenue check (E18).

## Missing evidence
- Cloud SQL connection-count metrics for shipments-db between 11:26 and 12:00
- Full ingest_shipments log lines between 11:26 and 12:01
- The margin_test.sql file, which is not in the repo, so the A4 division-by-zero cannot be traced to its cause

## Assumptions, not proven
- Connection-slot exhaustion comes from the lowered max_connections, not from a load change
- The fct_revenue division-by-zero error is unrelated to the shipment failure, since the SQL file could not be read

## Proposed change (NOT APPLIED)
**Restore shipments-db max_connections from 20 to 200, then rebuild failed ingest windows** (infrastructure_change)

The 11:26 change cut the connection limit to 20, and ingest_shipments then hit 'remaining connection slots are reserved' on every run from 12:00. Restoring the previous value removes the cause. The customs scope removal at 13:01 is a separate failure and is not part of this change.

1. Confirm with the owner of the 11:26 change (principal in audit_events) that the reduction to 20 was not intentional. If it was intentional, stop here and escalate.
2. Set the database flag max_connections on shipments-db back to 200. Change only this flag. Do not alter other flags or instance size.
3. Note that max_connections is a static flag, so Cloud SQL may restart the instance. Expect a short interruption for any jobs connected at that moment.
4. After the instance is back, rerun ingest_shipments for run_20261208_1200 onward, in order, until the current run succeeds.
5. Rerun downstream jobs in dependency order for the same windows: stg_shipments, then mart_revenue, fct_revenue, fct_shipment_events, raw_shipments_index, mart_hub_sla, and finally finance_report, customer_tracking_portal and operations_dashboard.
6. Rerun raw_shipments for run_20261208_2000 (E20 P07), which has no rows.

Stored data: Rebuild stored windows in this order: raw_shipments from run_20261208_1200 onward (including run_20261208_2000); stg_shipments for the same windows; mart_revenue from run_20261208_1200 onward (the last populated run is run_20261208_0800); fct_revenue and fct_shipment_events for the same windows; mart_hub_sla from run_20261208_2000 onward (currently upstream_failed); then finance_report and the two end-consumer surfaces. Do not change windows before run_20261208_1200 except the 2000 gap.

### Risks
- Restarting the instance to apply the flag interrupts jobs that are running or connected at that moment. Mitigation: Apply it between scheduled runs, confirm no ingest run is active, and watch for reconnect errors.
- Restoring 200 connections may raise memory use on the instance. Mitigation: Check instance memory and connection count after the change, and reduce it again if memory pressure appears.
- The 20-connection limit may have been a deliberate cost or capacity decision that this proposal overrides. Mitigation: Get the change owner's confirmation before applying it, as described in the first step.
- Rerunning windows out of order gives mart_revenue or finance_report stale inputs. Mitigation: Follow the dependency order given in data_repair and check row counts at each stage.

### Validation
- In Cloud SQL, SHOW max_connections (or the instance flag) on shipments-db returns 200.
- The next ingest_shipments run succeeds with no 'remaining connection slots' errors in logs.
- SELECT COUNT(*) FROM mart_revenue WHERE run_id = 'run_20261208_1200' returns more than 0 (the expected value is the same row count as a comparable earlier run, not zero).
- SELECT COUNT(*) FROM raw_shipments WHERE run_id = 'run_20261208_2000' returns more than 0.
- mart_hub_sla has rows for run_20261208_2000 and no upstream_failed status for that run.

### Rollback
- If the restored value causes instance memory or connection problems, set max_connections back to 20 and rerun the affected windows. Do this only if the problem is confirmed to come from the higher limit.
- Record the flag change and the windows rebuilt in the incident log either way.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
