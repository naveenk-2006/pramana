# final-06: Real incident

- Signal: Operations dashboard shows old numbers. No failed task in Airflow.
- Confidence: **MEDIUM**
- Domain: infrastructure or configuration
- Severity: high (No pipeline run has started since the DAG was paused on 2026-12-07, and no failed-task alert fired. The operations dashboard and the tracking portal export keep serving old numbers. Nobody noticed until a support ticket on 2026-12-09.)
- Proposed, not applied: Confirm the 2026-12-07 22:47 pause of dags/parcel_pipeline was unintended, then unpause it and backfill the missed runs

The Composer DAG dags/parcel_pipeline was paused (is_paused false to true) on 2026-12-07 22:47 through composer.dags.patch. No job of any task has started since the 20:00 batch, so mart_hub_sla and everything downstream stopped updating. Nothing failed, which is why Airflow showed no failed task. Someone should check whether the pause was intended and unpause the DAG if not.

## Root cause
A composer.dags.patch call set is_paused from false to true on dags/parcel_pipeline, so the scheduler stopped creating runs.

Component: `dags/parcel_pipeline`, time: 2026-12-07 22:47:00 UTC

## Causal chain
1. 2026-12-07 22:47:00 `dags/parcel_pipeline` The DAG was paused through composer.dags.patch [E08]
2. 2026-12-07 22:47:00 `job_runs` No job run started after the pause, so mart_hub_sla was not refreshed [E10]
3. 2026-12-09 16:48:00 `mart_hub_sla` Support reported that the operations dashboard shows old numbers [E01]

## Dependencies and impact
- First affected: `mart_hub_sla`
- Upstream: cloud-storage, fct_shipment_events, ingest_scans_blr, ingest_scans_bom, ingest_scans_del, ingest_scans_hyd, ingest_scans_maa, ingest_shipments, raw_scans, raw_shipments, raw_shipments_index, shipments-db, stg_scans
- Downstream: customer_tracking_portal, export_tracking_portal, operations_dashboard
- Started 2521 minutes before the alert
- mart_hub_sla, operations_dashboard, customer_tracking_portal and export_tracking_portal have had no refresh since run_20261207_2000. All 15 tasks stopped, and none of them failed.

## Evidence for each claim
- The audit log shows dags/parcel_pipeline changed from is_paused false to is_paused true on 2026-12-07 22:47. [E08: ""is_paused": true"]
- Zero job runs started after the pause. [E10: "actual value = 0"]
- mart_hub_sla ran 6 times in the day before the pause, so the schedule worked until then. [E11: "actual value = 6"]
- The latest run_id in mart_hub_sla is run_20261207_2000, and the last run began at 2026-12-07 20:09:34. [E05, E04: "run_20261207_2000"]
- All 15 pipeline tasks last started in the 2026-12-07 20:00 batch, which shows the whole pipeline stopped and not one job. [E22: "2026-12-07 20:00:20 | 15"]
- mart_hub_sla feeds operations_dashboard, which is where the old numbers were seen. [E06: "downstream of mart_hub_sla: customer_tracking_portal, export_tracking_portal, operations_dashboard"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | No job run started after the DAG was paused at 2026-12-07 22:47. | == 0 | 0 | passed |
| P02 | S1 | In the 24h before the pause, mart_hub_sla ran on its normal 4-hourly schedule (6 runs), so nothing stopped the schedule before the pause. | == 6 | 6 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [ ] A dependency path joins cause and symptom: gaps: dags/parcel_pipeline -> job_runs

## Ruled out
- S2: A schedule or jobs.yaml change would have stopped runs before the pause. mart_hub_sla instead ran 6 times in the day before 22:47, and no commit touched the schedule after that run.

## Missing evidence
- Direct proof that dags/parcel_pipeline contains mart_hub_sla and the other tasks. The DAG name appears only in the audit event, and the link rests on timing and on all 15 tasks stopping together.
- Who the principal [EMAIL-2ba2] is and whether the pause was intended, for example planned maintenance
- Any unpause event after 2026-12-07 22:47 (none found in audit_events)
- Why no alert was raised on missing runs or stale data

## Assumptions, not proven
- dags/parcel_pipeline is the DAG that schedules all the pipeline tasks, as the README describes one pipeline running every 4 hours.
- The scheduler honours is_paused for all tasks of the DAG.

## Proposed change (NOT APPLIED)
**Confirm the 2026-12-07 22:47 pause of dags/parcel_pipeline was unintended, then unpause it and backfill the missed runs** (infrastructure_change)

The only change in the audit trail is composer.dags.patch setting is_paused from false to true on dags/parcel_pipeline at 2026-12-07 22:47. While the DAG is paused the scheduler creates no runs, so no task failed and mart_hub_sla and everything downstream stopped refreshing. Setting is_paused back to false removes the cause. The repo config (jobs.yaml, freshness.yaml) shows no timeout, worker or path change, so there is nothing to edit in code. The audit record does not say who paused the DAG or why. The pause must be confirmed as unintended before it is reversed.

1. In Cloud Logging or the Composer audit log, find the principal of the composer.dags.patch call at 2026-12-07 22:47:00 on dags/parcel_pipeline. Ask that person or team (owner: data-platform team) whether the pause was intentional, for example for maintenance or a source migration.
2. If the pause was intentional and is still needed, do not unpause. Escalate to the owner to agree an end date, and tell support the dashboard will stay stale until then.
3. If the pause was not intended or is no longer needed, unpause the DAG. Use the Composer UI toggle or an equivalent composer.dags.patch call that sets is_paused to false on dags/parcel_pipeline. Change nothing else on the DAG.
4. Check the DAG's catchup setting and max_active_runs before unpausing. The pipeline runs every 4 hours, so about 4 days of scheduled runs have been missed since run_20261207_2000. If catchup is on, many runs will start at once. If it is off, trigger the missed windows manually, oldest first.
5. After unpausing, watch the first run complete for all 15 tasks, then confirm that the mart_hub_sla refresh finishes and the export to tracking-portal runs.

Stored data: No wrong rows are stored. Windows from run_20261207_2000 onward were never built. Rebuild them oldest to newest, and within each window in dependency order: ingest_scans_* and ingest_shipments, then raw_scans and raw_shipments, then stg_scans and stg_shipments, then fct_shipment_events, then mart_hub_sla, then export_tracking_portal. Because mart_hub_sla is downstream of the facts, one run of the latest window may be enough if its SQL recomputes from full history. Confirm this in repo/sql/mart_hub_sla.sql before skipping the older windows. Also check that the source landing files and the partner API still hold the data for the missed days.

### Risks
- Unpausing with catchup enabled starts many runs at once. They could overload shipments-db or the partner API and hit the 600s or 300s job timeouts. Mitigation: Check catchup and max_active_runs first. Backfill in small batches, oldest first, and watch the timeouts in jobs.yaml.
- The pause may have been deliberate, for example to stop a bad load. Unpausing would then reload bad data into the portals. Mitigation: Get written confirmation from the actor of the composer.dags.patch call before unpausing.
- Customer-facing customer_tracking_portal and operations_dashboard will jump from old values to current ones as soon as the backlog finishes. Mitigation: Tell support and operations before the backfill completes.

### Validation
- Composer shows is_paused = false for dags/parcel_pipeline, and a new run is created within one 4-hour schedule interval.
- SELECT max(start_time) FROM job_runs returns a value later than 2026-12-07 20:00 and close to now, and the new run shows 15 of 15 tasks successful.
- The freshness age of mart_hub_sla is below the max_age_minutes limit of 300 from monitoring/freshness.yaml.
- The operations_dashboard and customer_tracking_portal show the latest hub SLA numbers, as confirmed by support.

### Rollback
- If the unpaused DAG loads bad data or overloads a source, pause it again with composer.dags.patch setting is_paused to true. Do this immediately, then escalate to the data-platform team.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
