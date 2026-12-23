# final-07: Real incident

- Signal: mart_revenue has no rows for run_20261208_1600.
- Confidence: **HIGH**
- Domain: infrastructure or configuration
- Severity: high (ingest_shipments has failed for three consecutive runs since 12:00. mart_revenue and mart_hub_sla have had no new data since run_20261208_0800, and finance_report is downstream of mart_revenue. A second, separate failure (ingest_customs) is also active.)
- Proposed, not applied: Restore shipments-db max_connections from 20 to 200

At 11:26 shipments-db max_connections was patched from 200 to 20. From the 12:00 run onward ingest_shipments cannot get a connection and fails every attempt. stg_shipments, fct_revenue, fct_shipment_events, mart_revenue and mart_hub_sla are then skipped as upstream_failed. The ingest_customs 403 has a separate cause (scope removed from sa-partner), and the fct_revenue division-by-zero error is a manual notebook run, not a scheduled task.

## Alerts
- A1 2026-12-08 16:40:00 `mart_revenue` mart_revenue has no rows for run_20261208_1600.
- A2 2026-12-08 20:21:00 `mart_hub_sla` Operations dashboard is stale, no rows for run_20261208_2000.
- A3 2026-12-08 20:14:00 `ingest_customs` ingest_customs failed 3 of 3 attempts in run_20261208_2000.
- A4 2026-12-08 20:18:00 `fct_revenue` ERROR log seen for fct_revenue: division by zero in margin_test.sql.
- A5 2026-12-08 20:40:00 `mart_revenue` mart_revenue has no rows for run_20261208_2000.

- A1, A5: **main**. mart_revenue has no rows for the 16:00 and 20:00 runs because ingest_shipments fails on the reduced connection limit and downstream tasks are skipped
- A2: **main**. mart_hub_sla was skipped as upstream_failed in run_20261208_2000 behind the same ingest_shipments failure
- A3: **independent**. ingest_customs fails with 403 missing scope customs.read after the scope was removed from sa-partner at 13:01. This is a separate cause and not upstream of mart_revenue.
- A4: **false alarm**. The division by zero came from a manual notebook run by karthik and not from a scheduled task. The scheduled fct_revenue tasks were upstream_failed and had no failed attempts.

## Root cause
cloudsql.instances.patch on shipments-db lowered max_connections from 200 to 20, so ingest_shipments gets 'remaining connection slots are reserved' errors

Component: `shipments-db`, time: 2026-12-08 11:26:00 UTC

## Causal chain
1. 2026-12-08 11:26:00 `shipments-db` max_connections patched from 200 to 20 [E07]
2. 2026-12-08 12:01:23 `ingest_shipments` First connection-slot error; attempts fail from the 12:00 run onward [E04]
3. 2026-12-08 12:06:05 `fct_revenue` Downstream task skipped as upstream_failed, and again at 16:05 and 20:05 [E14]
4. 2026-12-08 16:40:00 `mart_revenue` Monitor reports no rows for run_20261208_1600, repeated for run_20261208_2000 at 20:40 [E01]

## Dependencies and impact
- First affected: `ingest_shipments`
- Upstream: fct_revenue, ingest_rates, partner-api, raw_rates, raw_shipments, stg_shipments
- Downstream: customer_tracking_portal, export_tracking_portal, fct_revenue, fct_shipment_events, finance_report, mart_hub_sla, mart_revenue, operations_dashboard, raw_shipments, raw_shipments_index, stg_shipments
- Started 314 minutes before the alert
- Since run_20261208_0800 there is no new data in stg_shipments, fct_revenue, fct_shipment_events, mart_revenue or mart_hub_sla. Three runs are missing (12:00, 16:00, 20:00), and finance_report and the operations dashboard are stale.

## Evidence for each claim
- shipments-db max_connections was reduced from 200 to 20 at 11:26, before the first failure at 12:00. [E07: ""after": {"max_connections": 20}"]
- No ingest_shipments attempt has succeeded since the change; the count of successful attempts after 11:26 is 0. [E10: "actual value = 0"]
- mart_revenue has 0 rows for the 12:00 run even though ingest_customs succeeded in that run, so the customs failure cannot explain the missing revenue data. The shipments DB failure is enough on its own. [E17, E05: "actual value = 0 -> passed"]
- The scheduled tasks downstream of ingest_shipments in run_20261208_2000 were upstream_failed and wrote 0 rows. [E19: "actual value = 0"]
- The fct_revenue division-by-zero error came from a manual notebook run by karthik. No scheduled fct_revenue attempt is in state failed. [E15, E18: "Notebook run finished by karthik"]
- ingest_customs fails separately because the customs.read scope was removed from sa-partner at 13:01. The failures start with the 16:02 run, and the 12:02 run before the change succeeded. [E07, E04, E05: ""scope": "customs.read""]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | After the max_connections cut to 20 at 11:26, no ingest_shipments attempt succeeds | == 0 | 0 | passed |
| P02 | S2 | After the scope was removed at 13:01, no ingest_customs attempt succeeds, while attempts before it did | == 0 | 0 | passed |
| P03 | S1 | mart_revenue has no rows for run_20261208_1200, although ingest_customs succeeded in that run, so the shipments DB failure alone empties it | == 0 | 0 | passed |
| P04 | S3 | No scheduled fct_revenue attempt is in state failed, so the 20:17 error did not come from a pipeline task | == 0 | 0 | passed |
| P05 | S1 | Every upstream_failed task in run_20261208_2000 has start time after ingest_shipments attempt 3 ended or at about 20:05, and none of them wrote rows | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 3 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0, S3
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: The scope removal explains the ingest_customs 403 (A3), but customs succeeded in run_20261208_1200 while mart_revenue was still empty. It is not upstream of mart_revenue in the lineage, so it is not the cause of A1, A2 or A5.
- S3: Not a cause of the missing data. The division by zero in margin_test.sql came from an ad-hoc notebook run, and no scheduled fct_revenue task failed.

## Missing evidence
- Content of margin_test.sql and the notebook run, which are not in the repo
- Current shipments-db connection usage, to confirm that 20 connections is too few for the workload

## Assumptions, not proven
- The connection-slot error is a direct result of max_connections dropping to 20, shown by timing and by the error text, not by a connection count measurement
- The three missing runs can be backfilled once the limit is restored

## Proposed change (NOT APPLIED)
**Restore shipments-db max_connections from 20 to 200** (infrastructure_change)

The cloudsql.instances.patch at 11:26 lowered max_connections from 200 to 20 (audit event: before 200, after 20). From the 12:00 run, ingest_shipments gets 'remaining connection slots are reserved' errors, and stg_shipments, fct_revenue, fct_shipment_events, mart_revenue and mart_hub_sla are skipped as upstream_failed. The setting is not in the repo (config/jobs.yaml only holds host and port), so the fix is on the Cloud SQL instance. Restoring only this flag to its previous value removes the cause and changes nothing else.

1. Ask the owner of the 11:26 change who made it and why. If 20 was intended, for example to cut memory use, agree on a different value with the data-platform team before changing it back.
2. Check the current value: run SHOW max_connections on shipments-db. Expected: 20.
3. Set the database flag max_connections on shipments-db back to 200 (the value before the change). Change only this flag and no other flag or instance setting.
4. Check whether Cloud SQL needs a restart to apply the flag. If it does, schedule it right after the 08:00 and 12:00 loads are known to be safe. Between loads is best, because every other client of shipments-db will be disconnected briefly.
5. Run SHOW max_connections again. Expected: 200.
6. After the value is back, rebuild the missed windows as described in data_repair.

Stored data: Rebuild the three missed windows in time order: run_20261208_1200, then run_20261208_1600, then run_20261208_2000. For each window run in dependency order: ingest_shipments, then stg_shipments, then fct_shipment_events and fct_revenue, then mart_hub_sla and mart_revenue. Finish one window before starting the next. Runs up to run_20261208_0800 are fine and need no rebuild. ingest_customs (403, scope removed from sa-partner) has a separate cause and is not covered by this change.

### Risks
- If Cloud SQL needs a restart to apply the flag, all clients of shipments-db lose their connections for a short time, and a restart during a scheduled load could fail that run. Mitigation: Apply the change between scheduled runs and rerun ingest_shipments if it overlaps a load.
- Someone lowered the value on purpose, for example because of memory pressure on the instance. Going back to 200 could bring that problem back. Mitigation: Ask the change owner first. After the change, watch connection count and memory on shipments-db during the next load.
- Rebuilding three windows at once could open many connections and hit the limit again, or leave mart tables partly rebuilt if the order is wrong. Mitigation: Rebuild one window at a time, in time order and dependency order, and check each window before starting the next.

### Validation
- SHOW max_connections on shipments-db returns 200.
- The next ingest_shipments attempt succeeds and logs no 'remaining connection slots are reserved' error (expected count 0 after the change).
- SELECT COUNT(*) FROM mart_revenue WHERE run_id = 'run_20261208_1200' returns more than 0. Repeat for run_20261208_1600 and run_20261208_2000.
- stg_shipments, fct_revenue, fct_shipment_events and mart_hub_sla show new rows for the three rebuilt windows. finance_report and operations_dashboard are fresh again, within the 300 minute SLA.

### Rollback
- If the instance becomes unstable (memory pressure, connection errors from other clients) after raising the value, set max_connections to the highest value the owner agrees is safe. Do not go back to 20, because ingest_shipments cannot run at that value.
- If a rebuilt window gives wrong numbers, stop rebuilding and check that window before running the next one.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
