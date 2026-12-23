# final-07: Real incident

- Signal: mart_revenue has no rows for run_20261208_1600.
- Confidence: **HIGH**
- Domain: infrastructure or configuration
- Severity: high (Revenue and hub SLA marts have had no new rows for three consecutive runs. finance_report, operations_dashboard and the tracking portal consume them, and nothing has been reverted.)
- Proposed, not applied: Restore max_connections on shipments-db from 20 to 200 and rerun the failed ingest_shipments windows

The shipments-db Cloud SQL instance was patched at 11:26 and max_connections went from 200 to 20. From the next run on, ingest_shipments fails every attempt with 'remaining connection slots are reserved', so stg_shipments, fct_revenue, fct_shipment_events, mart_revenue, mart_hub_sla and export_tracking_portal are skipped. A separate failure, the removal of customs.read from sa-partner, breaks ingest_customs but does not reach these marts.

## Alerts
- A1 2026-12-08 16:40:00 `mart_revenue` mart_revenue has no rows for run_20261208_1600.
- A2 2026-12-08 20:21:00 `mart_hub_sla` Operations dashboard is stale, no rows for run_20261208_2000.
- A3 2026-12-08 20:14:00 `ingest_customs` ingest_customs failed 3 of 3 attempts in run_20261208_2000.
- A4 2026-12-08 20:18:00 `fct_revenue` ERROR log seen for fct_revenue: division by zero in margin_test.sql.
- A5 2026-12-08 20:40:00 `mart_revenue` mart_revenue has no rows for run_20261208_2000.

- A1, A5, A2: **main**. mart_revenue and mart_hub_sla are both downstream of ingest_shipments and shipments-db, and A5 repeats A1.
- A3: **independent**. ingest_customs fails because customs.read was removed from sa-partner, a different cause that does not reach the marts.
- A4: **false alarm**. The division by zero in margin_test.sql came from a manual notebook run, not from a scheduled fct_revenue task, which is only upstream_failed in job_runs.

## Root cause
cloudsql.instances.patch on shipments-db lowered max_connections from 200 to 20, so ingest_shipments can no longer get a DB connection

Component: `shipments-db`, time: 2026-12-08 11:26:00 UTC

## Causal chain
1. 2026-12-08 11:26:00 `shipments-db` Instance patched, max_connections reduced from 200 to 20 [E06]
2. 2026-12-08 12:01:23 `ingest_shipments` First attempt after the change fails because no connection slot is available [E05]
3. 2026-12-08 12:06:05 `stg_shipments` Downstream tasks are skipped, and the marts get no new rows [E05]
4. 2026-12-08 16:40:00 `mart_revenue` Monitor alerts that the 16:00 run has no rows [E01]

## Dependencies and impact
- First affected: `ingest_shipments`
- Upstream: fct_revenue, ingest_rates, partner-api, raw_rates, raw_shipments, stg_shipments
- Downstream: customer_tracking_portal, export_tracking_portal, fct_revenue, fct_shipment_events, finance_report, mart_hub_sla, mart_revenue, operations_dashboard, raw_shipments, raw_shipments_index, stg_shipments
- Started 314 minutes before the alert
- ingest_shipments failed 9 attempts across three runs. stg_shipments, fct_revenue, fct_shipment_events, mart_revenue, mart_hub_sla and export_tracking_portal were skipped for those runs, and the newest data is run_20261208_0800. finance_report, operations_dashboard and customer_tracking_portal are stale. Separately, ingest_customs failed 6 attempts.

## Evidence for each claim
- shipments-db max_connections was lowered from 200 to 20 before the first ingest_shipments failure. [E06: ""after": {"max_connections": 20}"]
- ingest_shipments succeeded once and then failed 9 times, every failure with the same connection-slot error. No run before the change failed and no run after it succeeded. [E04, E08: "ingest_shipments | failed | sa-ingest | 9"]
- The scan ingest jobs on the same account sa-ingest, which do not use shipments-db, kept succeeding after the change, so the fault is the DB limit and not the account. [E14: "actual value = 0"]
- mart_revenue has no rows for the failed runs and depends on shipments-db, so the missing data is a real outage and not normal behaviour. [E23, E12: "shipments-db"]
- The customs failure is separate: customs.read was removed from sa-partner, and ingest_customs then failed 6 times with a 403 from partner-api. It feeds only customs_worklist and raw_customs, not the stale marts. [E05, E06, E04, E20: "HTTP 403 Forbidden from partner-api: missing scope customs.read"]
- The fct_revenue division-by-zero came from a manual notebook run, not from the scheduler. job_runs shows fct_revenue only as success or upstream_failed. [E10, E17: "Notebook run finished by karthik"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | ingest_shipments succeeded in every run before the 11:26 max_connections change and failed in every run after it. | == 0 | 0 | passed |
| P02 | S2 | ingest_customs succeeded in every run started before the 13:01 scope removal and failed in every run started after it, while ingest_rates with the same account sa-partner kept succeeding. | == 0 | 0 | passed |
| P03 | S1 | The scan ingest jobs on the same account sa-ingest, which do not use shipments-db, all succeeded after the 11:26 max_connections change, so the failure is specific to the shipments-db connection limit and not to the account. | == 0 | 0 | passed |
| P04 | S2 | Every ingest_customs error log line is the 403 missing scope customs.read message, and none is a connection-slot error. | == 0 | 0 | passed |
| P05 | S3 | No scheduled fct_revenue job ran between 20:10 and 20:20 on 2026-12-08, and fct_revenue never has state 'failed' in job_runs. The 20:17 error therefore did not come from the scheduler. | == 0 | 0 | passed |
| P06 | S1 | ingest_shipments already failed in the 12:00 run, which started before the 13:01 sa-partner scope removal, so the customs scope change cannot explain the shipments failures. | > 0 | 3 | passed |
| P07 | S1 | mart_revenue has no rows at all for the 12:00, 16:00 and 20:00 runs of 2026-12-08, so the data is really missing and this is not normal behaviour. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 4 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S0, S2; still open: S3
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: The sa-partner scope removal explains the ingest_customs 403s, but ingest_shipments was already failing before it (P06 passed, rival failed), and customs is not upstream of mart_revenue or mart_hub_sla. It is an independent failure.
- S3: The fct_revenue division-by-zero is an ad hoc notebook run, and no scheduled fct_revenue job failed or ran at that time (P05 passed). It is unrelated to the pipeline outage.
- S0: The marts have no rows for the failed runs (P07 passed, rival failed), so data is really missing.

## Missing evidence
- Who ran the shipments-db patch and whether lowering max_connections was intended
- The current max_connections value and DB connection counts, to confirm the 20 slots are exhausted
- Whether the sa-partner customs.read removal was intentional

## Assumptions, not proven
- The later runs would have succeeded with the earlier max_connections value, as the 08:00 run did
- The margin_test.sql notebook run in parcel-dev did not write to production tables

## Proposed change (NOT APPLIED)
**Restore max_connections on shipments-db from 20 to 200 and rerun the failed ingest_shipments windows** (infrastructure_change)

The audit log shows cloudsql.instances.patch on shipments-db at 2026-12-08 11:26:00 changing max_connections from 200 to 20. The first ingest_shipments attempt after that (12:01:23) failed with 'remaining connection slots are reserved'. The job code (load_shipments.py) and jobs.yaml (ingest_shipments) show no change, so the only difference is the connection limit. Restoring the one flag to its previous value removes the cause.

1. Owner of shipments-db: set the database flag max_connections back to 200 (the 'before' value in the 11:26:00 audit event). Change only this flag and leave the other settings of that patch as they are.
2. Check whether the flag change restarts the instance. If it does, do it in a window agreed with the booking teams, because the restart briefly drops all connections.
3. Find who ran the 11:26 patch and why. If the reduction was intended (cost or sizing), agree on a value above what ingest_shipments needs instead of 20.
4. After the flag is back, run SHOW max_connections on shipments-db and confirm it returns 200.
5. Rerun the failed runs after run_20261208_0800, oldest first. Confirm the exact run ids in job_runs, where ingest_shipments failed 9 attempts over three runs. For each run, go in this order: ingest_shipments, stg_shipments, fct_revenue and fct_shipment_events, mart_revenue and mart_hub_sla, then export_tracking_portal. Start the next run only when the previous one has finished successfully. ingest_shipments deletes the rows of its run_id before it appends, so a rerun does not duplicate rows.
6. Do not mix in the ingest_customs failure (customs.read removed from sa-partner). It is a separate cause and needs its own proposal. It does not affect these marts.

Stored data: No wrong rows are stored, but the runs after run_20261208_0800 have no rows in raw_shipments, stg_shipments, fct_revenue, fct_shipment_events, mart_revenue and mart_hub_sla (including run_20261208_1600). Rebuild those runs oldest first, in this order per run: ingest_shipments -> stg_shipments -> fct_revenue and fct_shipment_events -> mart_revenue and mart_hub_sla -> export_tracking_portal. Then check that finance_report, operations_dashboard and customer_tracking_portal show the new data.

### Risks
- Changing max_connections on Cloud SQL may need an instance restart, which briefly cuts every client of shipments-db. Mitigation: Check whether the flag needs a restart and schedule it with the booking teams, outside a running ingest.
- The reduction to 20 may have been deliberate, for example to save memory, and returning to 200 could clash with that decision. Mitigation: Ask the author of the 11:26 patch before changing it, and if a lower value is wanted, agree on one above what ingest_shipments needs.
- Running several backlog runs at once could open many connections and hit the limit again. Mitigation: Rerun the windows one at a time, oldest first, and check the connection count on shipments-db during the first rerun.

### Validation
- SHOW max_connections on shipments-db returns 200.
- The rerun of ingest_shipments for the first failed run succeeds on attempt 1, with no 'remaining connection slots are reserved' in the logs.
- SELECT COUNT(*) FROM mart_revenue WHERE run_id = 'run_20261208_1600' returns a value greater than 0.
- SELECT MAX(run_id) FROM mart_revenue returns the latest rerun id instead of run_20261208_0800, and the freshness alert on mart_revenue clears.

### Rollback
- If connection errors reappear at 200 or another service on shipments-db is starved, set max_connections to the value agreed with the instance owner and rerun the affected windows.
- If the restart causes problems for other clients, stop the rerun, and reschedule the change to a quieter window.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
