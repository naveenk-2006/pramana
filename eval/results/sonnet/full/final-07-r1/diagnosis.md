# final-07: Real incident

- Signal: mart_revenue has no rows for run_20261208_1600.
- Confidence: **HIGH**
- Domain: infrastructure or configuration
- Severity: high (Revenue and hub SLA marts have had no new run since run_20261208_0800. Three scheduled runs are missing, and finance_report and the operations and tracking portals sit downstream.)
- Proposed, not applied: Restore max_connections on shipments-db from 20 to 200

A Cloud SQL patch at 11:26 cut max_connections on shipments-db from 200 to 20. Since then ingest_shipments fails every attempt with 'remaining connection slots are reserved', so stg_shipments, fct_revenue, mart_revenue and mart_hub_sla are skipped as upstream_failed. Separately, ingest_customs has returned 403 since customs.read was removed from sa-partner at 13:01. That does not explain the empty marts.

## Alerts
- A1 2026-12-08 16:40:00 `mart_revenue` mart_revenue has no rows for run_20261208_1600.
- A2 2026-12-08 20:21:00 `mart_hub_sla` Operations dashboard is stale, no rows for run_20261208_2000.
- A3 2026-12-08 20:14:00 `ingest_customs` ingest_customs failed 3 of 3 attempts in run_20261208_2000.
- A4 2026-12-08 20:18:00 `fct_revenue` ERROR log seen for fct_revenue: division by zero in margin_test.sql.
- A5 2026-12-08 20:40:00 `mart_revenue` mart_revenue has no rows for run_20261208_2000.

- A1, A5, A2: **main**. Empty mart_revenue and mart_hub_sla runs are downstream of ingest_shipments, which is blocked by the shipments-db connection limit. A5 repeats A1.
- A3: **independent**. ingest_customs 403 'missing scope customs.read' follows the 13:01 scope removal on sa-partner, which is a different cause from the connection limit.
- A4: **unknown**. The division by zero in margin_test.sql came from a manual notebook run and is not in the repo. No fct_revenue rows exist after run_20261208_0800, so it did not cause the missing data, and its own cause is undetermined.

## Root cause
cloudsql.instances.patch on shipments-db lowered max_connections from 200 to 20, so ingest_shipments cannot get a connection slot

Component: `shipments-db`, time: 2026-12-08 11:26:00 UTC

## Causal chain
1. 2026-12-08 11:26:00 `shipments-db` max_connections patched from 200 to 20 [E04]
2. 2026-12-08 12:01:23 `ingest_shipments` First failure with no free connection slot; every later attempt also failed [E08]
3. 2026-12-08 12:06:05 `fct_revenue` Skipped because the upstream task did not succeed [E08]
4. 2026-12-08 16:40:00 `mart_revenue` Monitor alerts that mart_revenue has no rows for the 16:00 run [E01]

## Dependencies and impact
- First affected: `ingest_shipments`
- Upstream: fct_revenue, ingest_rates, partner-api, raw_rates, raw_shipments, stg_shipments
- Downstream: customer_tracking_portal, export_tracking_portal, fct_revenue, fct_shipment_events, finance_report, mart_hub_sla, mart_revenue, operations_dashboard, raw_shipments, raw_shipments_index, stg_shipments
- Started 314 minutes before the alert
- Three scheduled runs (12:00, 16:00, 20:00) are missing in stg_shipments, fct_revenue, fct_shipment_events, mart_revenue and mart_hub_sla. The newest data is run_20261208_0800. finance_report and the operations and tracking portals are stale.

## Evidence for each claim
- The Cloud SQL patch on shipments-db lowered max_connections from 200 to 20 at 11:26. [E04: "cloudsql.instances.patch"]
- ingest_shipments failed on every attempt with a connection slot error. It had no failures before the cut, and its first failure was at 12:01. [E07, E08, E12: "ingest_shipments | failed | sa-ingest"]
- mart_revenue and mart_hub_sla had zero rows for the 12:00 run, when ingest_customs still succeeded and customs.read was still granted. The shipments connection failure explains the empty marts, not the customs 403. [E09, E16, E08: "actual value = 0"]
- Downstream tasks such as fct_revenue were skipped because ingest_shipments did not succeed, so fct_revenue has no data after run_20261208_0800. [E08, E17: "Skipped: upstream task did not succeed"]
- The ingest_customs 403 is a separate failure. customs.read was removed from sa-partner at 13:01, and ingest_customs had no failures before that. [E04, E13: "partner.clients.update"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | mart_revenue has no rows for run_20261208_1200, which ran before the customs.read scope was removed and while ingest_customs still succeeded, so the missing data comes from the ingest_shipments connection failure. | == 0 | 0 | passed |
| P02 | S1 | No ingest_shipments run failed before the 11:26 max_connections cut on shipments-db, so the failures start with the config change. | == 0 | 0 | passed |
| P03 | S2 | No ingest_customs run failed before the 13:01 removal of customs.read from sa-partner, so the 403 failures start with the scope change. | == 0 | 0 | passed |
| P04 | S1 | mart_hub_sla has no rows for run_20261208_1200, which ran before the customs scope removal, so A2 comes from the shipments connection failure and not from customs. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 3 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: The customs.read removal at 13:01 explains the ingest_customs 403s from 16:02. The marts were already empty for the 12:00 run, when ingest_customs still wrote rows (E08 'Finished, rows_written=12'), so S2 cannot be the cause of the missing revenue and SLA data.
- S0: Data is missing for three consecutive runs, and the jobs are failing, not merely late.

## Missing evidence
- Whether the max_connections change was intended, and the Cloud SQL connection metrics
- Origin of the margin_test.sql notebook run, which is not in the repo
- Whether other consumers of shipments-db are also hitting the connection limit

## Assumptions, not proven
- The 11:26 max_connections patch is the only change affecting shipments-db connections.
- The partner-api customs scope removal is independent of the database change.

## Proposed change (NOT APPLIED)
**Restore max_connections on shipments-db from 20 to 200** (infrastructure_change)

The cloudsql.instances.patch at 11:26 lowered max_connections from 200 to 20 (audit_events: before 200, after 20). From 12:01:23 every ingest_shipments attempt failed with 'remaining connection slots are reserved for non-replication superuser connections' (logs/composer.jsonl lines 3512, 3533, 3535, 3545, 3566). stg_shipments, fct_revenue, mart_revenue and mart_hub_sla were then skipped as upstream_failed. Restoring the one flag to its previous value removes the cause. ingest_shipments is the only job in jobs.yaml that uses shipments-db, and its config is unchanged, so no repo edit is needed.

1. Before changing anything, ask the author of the 11:26 patch (see the audit_events actor) why the limit was lowered. If it was a deliberate memory or cost decision, agree a new value with them instead of silently reverting.
2. Set the database flag max_connections on shipments-db back to 200 (previous value from audit_events). Change only this flag and leave all other flags as they are. Example: gcloud sql instances patch shipments-db --database-flags=<existing flags>,max_connections=200. Pass the full existing flag list, because patch replaces all flags.
3. Choose a quiet window if possible. A max_connections change on Cloud SQL for PostgreSQL restarts the instance, so warn the owners of the other shipments-db consumers (customer_tracking_portal, export_tracking_portal, operations_dashboard) before the restart.
4. After the instance is back, run SHOW max_connections; on shipments-db and confirm it returns 200.
5. Do not touch the sa-partner customs.read removal (13:01) in this change. It is a separate matter and does not explain the empty marts. The owner of sa-partner must confirm whether the removal was intentional. If it was not, the owner should give back only customs.read to sa-partner and nothing wider. Until then ingest_customs will keep returning 403.
6. Rebuild the missed windows as described in data_repair.

Stored data: Rebuild the three missed runs in time order, oldest first: run_20261208_1200, then run_20261208_1600, then run_20261208_2000. For each run, use this order: ingest_shipments, then stg_shipments, then fct_shipment_events and fct_revenue, then mart_revenue and mart_hub_sla. Then refresh finance_report and re-run export_tracking_portal so the operations and tracking portals catch up. Start the next run only after the previous one finished for the whole chain. The newest good data is run_20261208_0800, which should not need a rebuild. Do not rebuild ingest_customs windows as part of this repair.

### Risks
- The flag change restarts shipments-db, which briefly interrupts ingest_shipments and the portals or dashboards that read from it. Mitigation: Do the change in a quiet window between scheduled runs (the runs start at 12:00, 16:00 and 20:00), and notify the consumers first.
- The limit may have been lowered on purpose, for example for memory pressure, and 200 connections could bring that problem back. Mitigation: Confirm the reason with the patch author first, and watch connection count and memory on shipments-db in service_metrics after the change.
- Rebuilding three runs at once could open many connections and exhaust the slots again. Mitigation: Rebuild one run at a time in the order above, rather than triggering all three in parallel.

### Validation
- SHOW max_connections; on shipments-db returns 200.
- The next ingest_shipments attempt for run_20261208_1200 succeeds, and there are no new 'remaining connection slots are reserved' errors in logs/composer.jsonl.
- After the rebuild, SELECT count(*) FROM mart_revenue WHERE run_id = 'run_20261208_1600'; returns more than 0, and the same holds for run_20261208_1200 and run_20261208_2000. Adjust the column name to the table's actual run key.
- The newest run in stg_shipments, fct_revenue, fct_shipment_events, mart_revenue and mart_hub_sla is run_20261208_2000, and finance_report shows the same freshness.

### Rollback
- If shipments-db is unstable after the restart (memory pressure or the restart does not complete), set max_connections to the value agreed with the patch author and open an incident with the Cloud SQL owner.
- If rebuilt marts show wrong or duplicated rows, stop the rebuild and remove the rows for the affected run_id before re-running that run once.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
