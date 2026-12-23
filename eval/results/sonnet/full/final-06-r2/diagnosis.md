# final-06: Real incident

- Signal: Operations dashboard shows old numbers. No failed task in Airflow.
- Confidence: **MEDIUM**
- Domain: data pipeline
- Severity: medium (The operations dashboard and both tracking portals read stale SLA data because the DAG was paused. Nothing is corrupted, and unpausing the DAG should restore refreshes.)
- Proposed, not applied: Unpause dags/parcel_pipeline in Composer and backfill the windows missed since run_20261207_2000

The DAG dags/parcel_pipeline was paused through composer.dags.patch at 2026-12-07 22:47, after run_20261207_2000. Since then every one of the 15 tasks has stopped at the same point, so mart_hub_sla and its consumers stopped refreshing. No task failed because none was scheduled, so no failure alert fired.

## Root cause
A principal patched dags/parcel_pipeline with composer.dags.patch and set is_paused from false to true. All scheduled runs stopped after run_20261207_2000.

Component: `dags/parcel_pipeline`, time: 2026-12-07 22:47:00 UTC

## Causal chain
1. 2026-12-07 22:47:00 `dags/parcel_pipeline` The DAG was paused via composer.dags.patch [E07]
2. 2026-12-07 22:47:00 `mart_hub_sla` No new run was written, so the newest mart_hub_sla run stayed at run_20261207_2000 [E06]
3. 2026-12-09 16:48:00 `operations_dashboard` Support reported that the dashboard shows old numbers [E01]

## Dependencies and impact
- First affected: `mart_hub_sla`
- Upstream: cloud-storage, fct_shipment_events, ingest_scans_blr, ingest_scans_bom, ingest_scans_del, ingest_scans_hyd, ingest_scans_maa, ingest_shipments, raw_scans, raw_shipments, raw_shipments_index, shipments-db, stg_scans
- Downstream: customer_tracking_portal, export_tracking_portal, operations_dashboard
- Started 2521 minutes before the alert
- mart_hub_sla has had no refresh since run_20261207_2000, so operations_dashboard, customer_tracking_portal and export_tracking_portal show old data. All 15 tasks stopped, including the revenue marts.

## Evidence for each claim
- The audit log records dags/parcel_pipeline changing from is_paused false to true on 2026-12-07 at 22:47. [E07: "dags/parcel_pipeline"]
- No job run started after the last run chain, which ended at 2026-12-07 20:11:21. [E11: "0 | NULL"]
- All 15 tasks have their latest start in the 2026-12-07 20:00 window, so they stopped together, which fits a DAG-level stop and not a change in one task. The rival S2 failed this test. [E24: "actual value = 15 -> passed"]
- The last mart_hub_sla run succeeded on 2026-12-07 at 20:09 before the pause, so a task failure did not stop the refreshes. [E23: "2026-12-07 20:09:34"]
- operations_dashboard is downstream of mart_hub_sla, so the stale mart explains the old numbers. [E04: "operations_dashboard"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | No job run started after the DAG pause at 2026-12-07 22:47, although runs happened every 4 hours before that, so the stale data comes from scheduling stopping rather than from a code change. | == 0 | 0 | passed |
| P02 | S1 | The last run before the pause is run_20261207_2000 and the commits after it (12-08 to 12-09) touched no job runs, because the pipeline never ran to use them. mart_hub_sla has no run_id newer than run_20261207_2000. | == 0 | 0 | passed |
| P03 | S1 | Every one of the 15 tasks has its latest start inside the 2026-12-07 20:00 run window, so all tasks stopped together after the pause, including ingest tasks with different sources and accounts. That points to a DAG-level stop, not a change in one task. | == 15 | 15 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 3 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [ ] A dependency path joins cause and symptom: gaps: dags/parcel_pipeline -> mart_hub_sla

## Ruled out
- S2: S2 predicted runs or mart rows newer than run_20261207_2000, and that all tasks would not stop together. All three predictions failed (E13, E14, E24). The later commits only touched comments, lint and notes, and cannot produce new data without a run.
- S0: The data is not fresh. mart_hub_sla has had no new run since 2026-12-07 and its consumers show old numbers.

## Missing evidence
- Lineage or config linking dags/parcel_pipeline to mart_hub_sla, because the lineage tool has no entry for the DAG
- Who paused the DAG and why, because the principal is masked and there is no ticket
- Composer scheduler logs around 2026-12-07 22:47
- Confirmation that the DAG is still paused at signal time

## Assumptions, not proven
- dags/parcel_pipeline is the DAG that schedules all 15 tasks, inferred from the fact that they stopped together right before the pause
- The DAG is still paused at signal time, because no later audit event unpauses it

## Proposed change (NOT APPLIED)
**Unpause dags/parcel_pipeline in Composer and backfill the windows missed since run_20261207_2000** (infrastructure_change)

The audit event composer.dags.patch at 2026-12-07 22:47:00 changed is_paused from false to true on dags/parcel_pipeline. No run was scheduled after run_20261207_2000, so mart_hub_sla and its consumers stopped refreshing, and no task failed so no alert fired. Nothing in repo/config/jobs.yaml or repo/monitoring/freshness.yaml sets the pause, so there is nothing to revert in git. Restoring is_paused to false removes the cause.

1. The audit event (E26) does not show who made the patch. Ask the platform on-call and the DAG owner whether the pause on 2026-12-07 22:47 was intentional, for example for maintenance or a source freeze. If it was, get their agreement before continuing.
2. In Composer, check that dags/parcel_pipeline shows is_paused = true and that the last run is run_20261207_2000.
3. Unpause the DAG, for example with `airflow dags unpause parcel_pipeline` or the Composer UI toggle. This sets is_paused back to false and changes nothing else.
4. Check the DAG's catchup setting and max_active_runs. If catchup is off, trigger the missed windows by hand, oldest first, one at a time. If catchup is on, let the scheduler create them and watch that the runs execute in order.
5. Confirm that all 15 tasks complete for each backfilled window, including the revenue marts.

Stored data: No rows are wrong, but every scheduled window after run_20261207_2000 is missing. Rebuild these windows from the first missed one up to the current time, oldest first. Within each window, use the pipeline dependency order: ingest_* -> raw_* -> stg_scans/stg_shipments -> fct_shipment_events and fct_revenue -> mart_hub_sla and mart_revenue -> export_tracking_portal. Do not run a later window before the earlier one has finished, so that the marts and the portal export end on the newest data.

### Risks
- The pause may have been deliberate, for example to stop a bad source or a maintenance job. Unpausing could start ingestion against a source that is not ready. Mitigation: Confirm with the owner before unpausing. If unsure, unpause only after checking that the sources (shipments-db, gs://parcel-landing/scans, partner-api) are healthy.
- Running many missed windows at once could overload shipments-db or the partner API, or write windows out of order so the marts end on older data. Mitigation: Run the backfill one window at a time in date order and keep max_active_runs at 1 during the backfill.
- export_tracking_portal pushes to the customer portal on every run, so the portal will briefly show intermediate states while old windows replay. Mitigation: Let the portal catch up quickly and tell support. The final state will match the latest window.

### Validation
- In Composer, is_paused for dags/parcel_pipeline is false, and a new run appears after the unpause.
- SELECT max(run_id) FROM mart_hub_sla returns a run newer than run_20261207_2000, and its timestamp is within the 300 minute max_age_minutes set in freshness.yaml.
- The job_runs rows for the backfilled windows show state = success for all 15 tasks, with rows written greater than 0.
- The operations_dashboard and customer_tracking_portal show hub SLA numbers for the current day.

### Rollback
- If the pause was intentional or the sources turn out not to be ready, pause the DAG again (`airflow dags pause parcel_pipeline`) and stop any backfill runs in progress.
- Do the rollback straight away if the first run after unpausing fails or writes 0 rows, and report it to the DAG owner.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
