# final-08: Real incident

- Signal: Operations dashboard is stale, mart_hub_sla has no rows for run_20261211_1200.
- Confidence: **MEDIUM**
- Domain: infrastructure or configuration
- Severity: high (fct_shipment_events has failed on every attempt since 2026-12-10 04:06, so mart_hub_sla has had no successful run for about 33 hours and the operations dashboard is stale.)
- Proposed, not applied: Restore BigQuery reservation etl from 40 to 400 slots, then rerun the failed windows

A reservation update cut the etl BigQuery reservation from 400 to 40 slots at 2026-12-10 03:08. Every fct_shipment_events attempt since 04:06 was cancelled after waiting 900s for free slots in reservation etl, so mart_hub_sla is skipped as upstream_failed on every run.

## Root cause
bigquery.reservations.update changed slots from 400 to 40 on reservations/etl

Component: `reservations/etl`, time: 2026-12-10 03:08:00 UTC

## Causal chain
1. 2026-12-10 03:08:00 `reservations/etl` Slots reduced from 400 to 40 [E09]
2. 2026-12-10 04:06:26 `fct_shipment_events` Attempt 1 starts [E15]
3. 2026-12-10 04:09:14 `fct_shipment_events` Attempt 1 cancelled after waiting 900s for free slots in reservation etl [E15, E37]
4. 2026-12-10 04:09:50 `mart_hub_sla` Skipped because upstream task did not succeed [E15]
5. 2026-12-11 12:19:17 `fct_shipment_events` Last attempt of run_20261211_1200 cancelled on reservation etl [E07]

## Dependencies and impact
- First affected: `fct_shipment_events`
- Upstream: cloud-storage, ingest_scans_blr, ingest_scans_bom, ingest_scans_del, ingest_scans_hyd, ingest_scans_maa, ingest_shipments, raw_scans, raw_shipments, raw_shipments_index, shipments-db, stg_scans
- Downstream: customer_tracking_portal, export_tracking_portal, mart_hub_sla, operations_dashboard
- Started 2020 minutes before the alert
- fct_shipment_events has failed on all 27 attempts since 2026-12-10 04:06. mart_hub_sla has zero successful runs since 2026-12-10 04:00 and no rows for run_20261210_1200 or run_20261211_1200. export_tracking_portal was upstream_failed on every run since 2026-12-10 04:10.

## Evidence for each claim
- All 27 fct_shipment_events ERROR lines after 03:08 on 2026-12-10 name reservation etl, and they match the 27 failed attempts one to one. [E40, E41: "27 | 27"]
- mart_hub_sla has zero successful runs since 2026-12-10 04:00. [E42: "runs_after_cut"]
- sa-transform job stg_scans kept succeeding in the same window, so the fault is specific to the etl reservation. [E18: "2026-12-10 04:05 | stg_scans | success | 1 | sa-transform"]
- The reservation cut to 40 slots is the only account-level change in the audit log that touches BigQuery slots. [E09: "bigquery.reservations.update"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | If the etl reservation is starved, every fct_shipment_events attempt after 2026-12-10 04:00 fails, and no attempt on the sa-export account fails in the same window. | == 0 | 0 | passed |
| P02 | S3 | If the reservation cut to 40 slots caused the failures, fct_shipment_events attempts on the etl reservation fail in every run from 2026-12-10 04:00, while the sa-export job export_tracking_portal still succeeds in some runs from the same window. | > 0 | 0 | failed |
| P03 | S2 | If the failures come from a shared provider or identity problem, the export_tracking_portal job also has zero successful runs since 2026-12-10 04:00 and no error logs of its own, with failures appearing only as upstream_failed. | == 0 | 0 | passed |
| P04 | S1 | If the etl reservation cut caused the failures, every fct_shipment_events attempt in the window fails, while the sa-transform job stg_scans (not on the etl reservation) still succeeds in the same window. | > 0 | 9 | passed |
| P05 | S1 | If the etl reservation cut to 40 slots is the cause, every fct_shipment_events run that started after the cut at 2026-12-10 03:08 failed, and the last successful fct_shipment_events run before the cut is the one at 2026-12-10 00:06. | == 0 | 0 | passed |
| P06 | S1 | If the etl reservation cut is the only cause, every fct_shipment_events ERROR line after 03:08 on 12-10 names the reservation etl slot wait, so no other error message appears. | == 0 | 0 | passed |
| P07 | S1 | If the reservation cut caused the stale dashboard, mart_hub_sla has zero rows for run_20261211_1200 and zero rows for run_20261210_1200, while run_20261210_0000 still has rows. | == 0 | 0 | passed |
| P08 | S1 | If the etl reservation cut is the cause, mart_hub_sla has no rows for any run after run_20261210_0000, so the count of distinct later run_ids is zero. | == 0 | 0 | passed |
| P09 | S1 | If fct_shipment_events is bound to reservation etl, every fct_shipment_events ERROR line after 03:08 on 12-10 names reservation etl, and the count of distinct reservation names in those lines is exactly one. | == 1 | 1 | passed |
| P10 | S1 | If the etl reservation cut is the cause, the number of failed fct_shipment_events job attempts after 03:08 on 12-10 equals the number of etl reservation cancel lines, so the two counts match at 27. | == 27 | 27 | passed |
| P11 | S1 | If the etl reservation cut is the cause, mart_hub_sla has zero successful runs since 2026-12-10 04:00, so the count of successful mart runs in that window is zero. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 4 claims and 5 chain steps verified
- [x] At least two sealed predictions came true: 9 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S3, S4; still open: S0, S2
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [ ] A dependency path joins cause and symptom: gaps: reservations/etl -> fct_shipment_events

## Ruled out
- S2: export_tracking_portal has no failed runs since 04:00 on 12-10, only upstream_failed, and the 04:00 logs show normal ingestion.
- S3: The first prediction assumed export would still succeed, which was not a valid test because export is blocked by upstream_failed. The later reservation predictions P05, P06, P09 and P10 passed.
- S4: Shared identity or account problem predicted stg_scans or fct failing outside the etl reservation. P04, P05, P06, P07, P09, P10 and P11 failed for S4.

## Missing evidence
- No direct record linking the etl reservation to the fct_shipment_events job config; the link rests on the cancel messages and the one-to-one count.
- The reason for the 03:08 reservation change (ticket or author) is not in the data.
- No reservation slot usage or queue depth data to confirm 40 slots is below demand.

## Assumptions, not proven
- The 40-slot allocation is still in effect; no later reservation change appears in the audit log.

## Proposed change (NOT APPLIED)
**Restore BigQuery reservation etl from 40 to 400 slots, then rerun the failed windows** (infrastructure_change)

fct_shipment_events waits 900s for free slots in reservation etl and is cancelled. The reservation was cut from 400 to 40 at 2026-12-10 03:08, so every run since 04:06 starves and mart_hub_sla is skipped. Restoring the previous slot count removes the starvation. Confidence is MEDIUM: the playbook test (normal pre-change runs needed more than 40 slots) has not been checked with a query.

1. Ask the owner of reservations/etl to confirm the 03:08 change was not intentional, using the audit entry bigquery.reservations.update (E09), and to confirm who made it.
2. If it was not intentional, set the reservation reservations/etl back to slots = 400. Do not change any other reservation or assignment.
3. Once slots show 400, rerun fct_shipment_events for each failed window from run_20261210_1200 onward, in time order.
4. After fct_shipment_events succeeds on each window, rerun mart_hub_sla for the same windows.
5. Then rerun export_tracking_portal for the same windows, since it was upstream_failed on every run since 2026-12-10 04:10.

Stored data: Rebuild in this order: (1) fct_shipment_events for all windows since 2026-12-10 04:00, including run_20261210_1200 and run_20261211_1200; (2) mart_hub_sla for the same windows, which currently has no rows for run_20261210_1200 or run_20261211_1200; (3) export_tracking_portal for the same windows. customer_tracking_portal and operations_dashboard refresh after that.

### Risks
- Restoring 400 slots raises the BigQuery cost of the etl reservation, and the 03:08 cut may have been a deliberate cost decision. Mitigation: Get the owner's confirmation before the change. If the cut was deliberate, choose a different fix with them.
- Other workloads assigned to reservation etl may now compete with the backfill for slots, and rerunning 27+ attempts could slow current runs. Mitigation: Rerun the windows one at a time, oldest first, and watch job_runs for queueing before starting the next window.
- mart_hub_sla and export_tracking_portal may publish partial data if rerun out of order. Mitigation: Follow the order in data_repair: fct_shipment_events, then mart_hub_sla, then export_tracking_portal.

### Validation
- Reservation etl reports slots = 400 after the change (expected: 400).
- The next scheduled fct_shipment_events run succeeds on attempt 1 with no 'waited 900s for free slots' error (expected: success on attempt 1).
- mart_hub_sla has rows for run_20261210_1200 and run_20261211_1200 (expected: at least one row per run).
- export_tracking_portal shows a success status for the same windows (expected: success, not upstream_failed).

### Rollback
- If the cost or other-workload impact is unacceptable, set reservation etl back to 40 slots, and only after the owner has agreed the alternative fix.
- Stop any backfill that is still running before changing the slot count again.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
