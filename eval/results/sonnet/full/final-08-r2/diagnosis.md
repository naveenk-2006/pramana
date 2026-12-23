# final-08: Real incident

- Signal: Operations dashboard is stale, mart_hub_sla has no rows for run_20261211_1200.
- Confidence: **LOW**
- Domain: cloud service
- Severity: high (fct_shipment_events has failed on every run since 2026-12-10 04:00. mart_hub_sla, the operations dashboard and the tracking portal export have had no new data since run_20261210_0000.)
- Proposed, not applied: Restore BigQuery reservation etl from 40 back to 400 slots, then rebuild stale windows

At 2026-12-10 03:08 the BigQuery reservation etl was cut from 400 to 40 slots. Since then every fct_shipment_events attempt waits 900s for free slots in reservation etl and is cancelled. mart_hub_sla and export_tracking_portal then end up upstream_failed, so the dashboard is stale.

## Root cause
bigquery.reservations.update on reservations/etl lowered the slots from 400 to 40

Component: `reservations/etl`, time: 2026-12-10 03:08:00 UTC

## Causal chain
1. 2026-12-10 03:08:00 `reservations/etl` Reservation etl reduced from 400 to 40 slots [E06]
2. 2026-12-10 04:09:14 `fct_shipment_events` First attempt cancelled after waiting 900s for free slots in reservation etl; all later attempts failed the same way [E11, E27]
3. 2026-12-10 04:09:50 `mart_hub_sla` mart_hub_sla runs become upstream_failed because fct_shipment_events produces no output [E08, E22]

## Dependencies and impact
- First affected: `fct_shipment_events`
- Upstream: cloud-storage, ingest_scans_blr, ingest_scans_bom, ingest_scans_del, ingest_scans_hyd, ingest_scans_maa, ingest_shipments, raw_scans, raw_shipments, raw_shipments_index, shipments-db, stg_scans
- Downstream: customer_tracking_portal, export_tracking_portal, mart_hub_sla, operations_dashboard
- Started 2020 minutes before the alert
- fct_shipment_events has been failing since run_20261210_0400 with 27 failed attempts. mart_hub_sla and export_tracking_portal have 9 upstream_failed runs each. The operations dashboard and the customer tracking portal are stale since run_20261210_0000.

## Evidence for each claim
- The etl reservation was cut from 400 to 40 slots at 2026-12-10 03:08. [E06: ""after": {"slots": 40}"]
- All 27 fct_shipment_events attempts since 2026-12-10 04:06 failed, and none succeeded after the cut. [E08: "fct_shipment_events | failed | 27"]
- Every error log of fct_shipment_events is a slot-wait cancellation naming reservation etl, and none is dated before the cut. [E09, E11: "waited 900s for free slots in reservation etl"]
- BigQuery error rate jumped from 0.0011 at 00:00 to 0.4448 at 04:00 on 2026-12-10, after the cut. [E14: "0.4448"]
- fct_shipment_events outcomes split exactly at the cut: no earlier attempt failed and no later attempt succeeded. [E17: "actual value = 0 -> passed"]
- 9 mart_hub_sla runs and 9 export_tracking_portal runs ended upstream_failed. [E08: "mart_hub_sla | upstream_failed | 9"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | Every failed fct_shipment_events attempt logged a slot-wait cancellation, and none of those errors is dated before the 2026-12-10 03:08 reservation cut. | == 0 | 0 | passed |
| P02 | S1 | BigQuery error_rate in service_metrics was zero before the reservation cut and rose above zero only after it. | == 0 | 87 | failed |
| P03 | S1 | BigQuery error_rate never exceeded 0.01 before the 2026-12-10 03:08 reservation cut, and exceeded it in every metric row after the cut. | == 0 | 0 | passed |
| P04 | S1 | fct_shipment_events outcomes split exactly at the cut: no attempt started before 03:08 on 2026-12-10 failed, and no attempt started after it succeeded. | == 0 | 0 | passed |
| P05 | S1 | No fct_shipment_events log line before the 2026-12-10 03:08 reservation cut mentions waiting for slots, and every error after it does. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 4 passed, 1 failed for S1
- [ ] No sealed prediction failed: 1 failed, 1 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [ ] A dependency path joins cause and symptom: gaps: reservations/etl -> fct_shipment_events

## Ruled out
- S2: No commit touched sql/fct_shipment_events.sql or its job config. Every failure is a slot-wait cancellation (P01 and P05 passed, rival S2 failed), and the query is a plain join that ran fine before the cut.

## Missing evidence
- Who made the reservation change and why (only a masked principal is in audit_events)
- A formal lineage or config link between reservations/etl and fct_shipment_events. The repo has no reservation setting, and the link rests on the error text naming reservation etl
- Whether fct_revenue uses the etl reservation, which would explain why it still succeeds
- Slot usage metrics for reservation etl

## Assumptions, not proven
- fct_revenue is lighter than fct_shipment_events and fits in 40 slots, or runs on another reservation. This was not verified.
- The reduced reservation applied to jobs from the 04:00 run onward, as the first failure at 04:09 and the error text suggest.

## Proposed change (NOT APPLIED)
**Restore BigQuery reservation etl from 40 back to 400 slots, then rebuild stale windows** (infrastructure_change)

The audit event bigquery.reservations.update at 2026-12-10 03:08:00 lowered reservations/etl from 400 to 40 slots. Since then fct_shipment_events has waited its full 900s timeout for free slots and been cancelled. mart_hub_sla and export_tracking_portal then end up upstream_failed. BigQuery error rate is about 0.35 to 0.59 in every window from 04:00 on, while cloud-storage, partner-api and shipments-db stay near 0.001 to 0.006. Restoring the previous slot count removes the cause. No code or job config is at fault, so there is nothing to edit in the repo.

1. Before changing anything, ask the owner of reservations/etl or the person who made the 03:08 change whether the cut to 40 slots was deliberate (for example a cost cut or a re-allocation to another reservation). The audit event lists a principal. If it was deliberate, agree on the right size first.
2. As the reservation owner, set the slots of reservations/etl back to 400, the 'before' value in the audit event. Make no other reservation, assignment or quota change.
3. Confirm the etl assignment still points at the project that runs the fct_shipment_events job. Only the slot count was changed in the audit event, so this should be unchanged.
4. Rerun fct_shipment_events for the oldest failed window, run_20261210_0400, and check that it finishes inside the 900s timeout. Then do the data_repair rebuild below.
5. Tell the data platform team that the reservation is restored and that the dashboard and tracking portal will catch up once the rebuild finishes.

Stored data: fct_shipment_events has produced no output since run_20261210_0400 (27 failed attempts), and the dashboard has been stale since run_20261210_0000. After the reservation is restored, rebuild in this order: (1) fct_shipment_events for every window from run_20261210_0400 up to the latest run, oldest first. (2) mart_hub_sla for the same windows, oldest first, after the matching fct_shipment_events window succeeds. (3) export_tracking_portal for the same windows, after mart_hub_sla, so the customer portal gets the corrected data. Clear the 9 upstream_failed runs of mart_hub_sla and export_tracking_portal rather than rerunning them before their upstream is fixed. Run the backlog in small batches, because many windows at once will compete for the restored slots.

### Risks
- The cut to 40 slots may have been intentional (cost saving or moving capacity to another reservation). Restoring 400 could then raise cost or starve other workloads. Mitigation: Confirm with the principal in the audit event and the reservation owner before the change. If they want less than 400, agree on a size that lets fct_shipment_events finish within its 900s timeout.
- The backlog rebuild runs many windows against the restored slots and may slow the normal scheduled runs or hit the 900s timeout again. Mitigation: Rebuild oldest first in small batches and watch the first run duration before starting more.
- If mart_hub_sla or export_tracking_portal run before fct_shipment_events is rebuilt, they will again process missing or partial data or end as upstream_failed. Mitigation: Follow the rebuild order strictly and start each downstream window only after its upstream window has succeeded.
- The diagnosis confidence is LOW, so the slot cut may not be the only contributor. BigQuery error rate stays high, so the slot restore may not fully clear it. Mitigation: Check the first rerun of fct_shipment_events and the BigQuery error_rate in service_metrics. If it still fails with a different message, send the case back for re-diagnosis.

### Validation
- Audit check: SELECT detail FROM audit_events WHERE resource = 'reservations/etl' ORDER BY event_time DESC LIMIT 1 should show after.slots = 400.
- The first rerun of fct_shipment_events (run_20261210_0400) should end with state success in job_runs and take less than 900s, with no 'waited 900s for free slots in reservation etl' message.
- After the rebuild, SELECT count(*) FROM job_runs WHERE job = 'fct_shipment_events' AND state = 'failed' for new runs after the fix should be 0, and no new upstream_failed runs should appear for mart_hub_sla or export_tracking_portal.
- service_metrics for service = 'bigquery' in the windows after the change should show error_rate close to the 0.001 to 0.006 level of the other services, not 0.35 to 0.59.
- Check that mart_hub_sla and the operations dashboard now contain data for the latest run and that the customer tracking portal is no longer stale since run_20261210_0000.

### Rollback
- If the 400-slot setting causes unacceptable cost or starves other reservations, set reservations/etl to the size agreed with the owner. Do not go back to 40, because fct_shipment_events cannot finish at that size.
- If the first rerun of fct_shipment_events still fails after the change, stop the backlog rebuild and send the case back for re-diagnosis.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
