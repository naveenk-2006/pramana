# final-06: Real incident

- Signal: Operations dashboard shows old numbers. No failed task in Airflow.
- Confidence: **MEDIUM**
- Domain: data pipeline
- Severity: high (The operations dashboard has shown stale hub SLA numbers since the DAG was paused on 2026-12-07 at 22:47. Nothing fails, so no alert fires, and the stale data was only noticed through a support-desk report.)
- Proposed, not applied: Unpause Composer DAG dags/parcel_pipeline and backfill the missed 4-hourly runs in order

The Composer DAG dags/parcel_pipeline was paused through composer.dags.patch on 2026-12-07 at 22:47. No scheduled run was created afterwards, so mart_hub_sla stayed at run_20261207_2000 and the dashboard went stale. Airflow shows no failed task because no run was ever started. Unpausing the DAG and backfilling the missed 4-hourly runs should fix it.

## Root cause
A principal ran composer.dags.patch on dags/parcel_pipeline and changed is_paused from false to true, so no scheduled run started after the 2026-12-07 20:00 run.

Component: `dags/parcel_pipeline`, time: 2026-12-07 22:47:00 UTC

## Causal chain
1. 2026-12-07 22:47:00 `dags/parcel_pipeline` The DAG was paused: is_paused went from false to true. [E07]
2. 2026-12-07 22:47:00 `mart_hub_sla` mart_hub_sla has no run_id newer than run_20261207_2000, so it froze at the last run before the pause. [E12]
3. 2026-12-09 16:48:00 `mart_hub_sla` Support-desk reported that the operations dashboard shows old numbers. [E01]

## Dependencies and impact
- First affected: `ingest_shipments`
- Upstream: cloud-storage, fct_shipment_events, ingest_scans_blr, ingest_scans_bom, ingest_scans_del, ingest_scans_hyd, ingest_scans_maa, raw_scans, raw_shipments, raw_shipments_index, shipments-db, stg_scans
- Downstream: customer_tracking_portal, export_tracking_portal, fct_revenue, fct_shipment_events, finance_report, mart_hub_sla, mart_revenue, operations_dashboard, raw_shipments, raw_shipments_index, stg_shipments
- Started 2521 minutes before the alert
- mart_hub_sla and the operations dashboard have had no new data since run_20261207_2000. Runs from 2026-12-08 00:00 onward were never created, so the dashboard was stale for about 42 hours before the signal at 2026-12-09 16:48.

## Evidence for each claim
- The audit log shows dags/parcel_pipeline was patched from is_paused false to true on 2026-12-07 at 22:47. [E07: "composer.dags.patch"]
- Zero job runs started after the pause time, so the pipeline stopped without any failed task. [E11: "actual value = 0"]
- mart_hub_sla has no run_id newer than run_20261207_2000, so the dashboard source is frozen at the last run before the pause. [E12: "actual value = 0"]
- All 6 runs of 2026-12-07 exist in the mart, so the pipeline ran normally right up to the pause and the first missing slot is after it. [E21: "actual value = 6"]
- Every pipeline task shows state success in all 85 runs, so there were no failures to alert on. [E04: "success | 85"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | No job run started after the pause time 2026-12-07 22:47, while runs existed before it | == 0 | 0 | passed |
| P02 | S1 | The latest mart_hub_sla run is from 2026-12-07 20:00, with no run_id from 12-08 or 12-09 | == 0 | 0 | passed |
| P03 | S1 | The pipeline ran on its normal 4-hourly schedule up to the pause: all 6 runs of 2026-12-07 (0000 to 2000) exist in the mart, and the first missing slot is 2026-12-08 00:00, just after the pause at 22:47. | == 6 | 6 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 3 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [ ] A dependency path joins cause and symptom: gaps: dags/parcel_pipeline -> mart_hub_sla

## Ruled out
- S2: S2 predicted job runs after the pause, but there were none (P01), and the 12-07 runs were complete (P03). The recent commits are lint, cleanup and notes changes, and none of them stops runs from being created.

## Missing evidence
- Who owns the principal that paused the DAG, and why
- Composer scheduler logs showing the DAG as paused
- Lineage or config that links dags/parcel_pipeline to the job tasks
- Any ticket or change request for the pause

## Assumptions, not proven
- The pause is what stopped the runs. No scheduler log directly confirms it, and lineage has no entry for dags/parcel_pipeline, so the link rests on the timing and on the DAG name.
- The pause was not a deliberate maintenance step that the dashboard owners were told about.

## Proposed change (NOT APPLIED)
**Unpause Composer DAG dags/parcel_pipeline and backfill the missed 4-hourly runs in order** (infrastructure_change)

The only change before the stall is composer.dags.patch on dags/parcel_pipeline at 2026-12-07 22:47 (is_paused false -> true). The last run, run_20261207_2000, succeeded on every task, and no later run exists in job_runs (1275 rows, max run_id run_20261207_2000). Nothing in the repo (jobs.yaml, load_shipments.py, mart_hub_sla.sql) is at fault. Restoring is_paused=false lets the schedule create runs again, and a backfill fills the gap. The audit event does not say why the DAG was paused, so confirm it was not intentional first.

1. Ask the principal on audit event composer.dags.patch (2026-12-07 22:47:00, dags/parcel_pipeline) whether the pause was deliberate, for example maintenance or a data issue. If it was deliberate, stop here and get the owner's go-ahead before continuing.
2. In Composer, set is_paused back to false on dags/parcel_pipeline, either with 'airflow dags unpause parcel_pipeline' or in the UI toggle. Change nothing else on the DAG.
3. Before unpausing, check the DAG's catchup and max_active_runs settings. Make sure the backfill will not start dozens of runs at once on sa-ingest and sa-transform.
4. Backfill the missed 4-hourly runs in ascending order, one run completing before the next starts: run_20261208_0000, run_20261208_0400, and so on, up to the latest scheduled slot. Use 'airflow dags backfill' with the start date 2026-12-08 00:00 UTC and the current time as the end, with max active runs set to 1.
5. Check each run's tasks in job_runs (all success, rows_written > 0) before the next run starts. mart_hub_sla filters on run_id, so every missed run_id must exist, not only the latest one.

Stored data: No stored rows are wrong. Windows are missing. Rebuild every 4-hourly run from run_20261208_0000 up to the latest slot, in ascending order, each through the full chain: ingest_* -> stg_scans/stg_shipments -> fct_shipment_events/fct_revenue -> mart_hub_sla/mart_revenue -> export_tracking_portal. Do not rerun run_20261207_2000.

### Risks
- The pause may have been deliberate (maintenance or a known bad input). Unpausing would then resume loads and exports to the tracking portal. Mitigation: Confirm with the principal on the audit event before unpausing. Pause the DAG again at once if the first backfilled run looks wrong.
- load_shipments.py acks each window on shipments-db. If the source only keeps or acks the latest window, backfilled runs may load no rows or the wrong rows for the older slots. Mitigation: Run one backfill slot first and compare rows_written for ingest_shipments with the bookings in shipments-db for that window before continuing.
- Many catch-up runs at once could overload sa-ingest or the e2-standard-4 workers, and could push several stale batches to customer_tracking_portal quickly. Mitigation: Backfill with max active runs set to 1 and in ascending order. The raw_shipments DELETE by run_id keeps a retried run from loading data twice.
- The mart_hub_sla freshness alert (max_age 300 minutes) and the support ticket stay open until the first new run finishes. Mitigation: Run the most recent slot first only if the engineers agree the dashboard only needs current data. Otherwise keep the ascending order.

### Validation
- Airflow shows is_paused = false for dags/parcel_pipeline, and the next scheduled slot creates a run by itself.
- SELECT MAX(run_id) FROM job_runs returns a run_id newer than run_20261207_2000, for example run_20261208_0000 or later.
- Every task of each backfilled run has state = 'success' in job_runs, with rows_written > 0 for ingest_shipments and mart_hub_sla.
- SELECT COUNT(DISTINCT run_id) FROM mart_hub_sla increases by the number of missed 4-hourly slots, and MAX(run_id) matches the latest run in job_runs.
- The operations dashboard shows data less than 300 minutes old, the freshness limit in repo/monitoring/freshness.yaml.

### Rollback
- Pause dags/parcel_pipeline again with 'airflow dags pause parcel_pipeline' if the pause turns out to be deliberate or the first backfilled run loads wrong or empty data.
- For a bad backfilled run, remove its rows by run_id (load_shipments.py already clears by run_id on retry), then rerun that run_id after the cause is fixed.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
