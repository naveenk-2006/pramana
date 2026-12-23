# final-08: Real incident

- Signal: Operations dashboard is stale, mart_hub_sla has no rows for run_20261211_1200.
- Confidence: **MEDIUM**
- Domain: cloud service
- Severity: high (mart_hub_sla has had no rows since run_20261210_0400, which is nine runs of stale operations dashboard, and fct_shipment_events has produced no output for those runs.)
- Proposed, not applied: Restore BigQuery reservation etl to 400 slots

fct_shipment_events has failed all three attempts in every run since run_20261210_0400, each cancelled after waiting 900s for free slots in the BigQuery reservation etl. BigQuery p95 latency in asia-south1 has stayed above 2800 ms since 2026-12-10 04:00, and mart_hub_sla has no rows from run_20261210_0400 onward. Nothing was written partially, so the gap is missing output, not wrong output.

## Root cause
BigQuery in asia-south1 slowed from 2026-12-10 04:00 and fct_shipment_events queries waited the full 900s for free slots in reservation etl, then were cancelled on every attempt.

Component: `BigQuery reservation etl (asia-south1)`, time: 2026-12-10 04:00:00 UTC

## Causal chain
1. 2026-12-10 04:00:00 `bigquery` p95 latency in asia-south1 rises to 2836.1 ms and error rate to 0.4448 [E12]
2. 2026-12-10 04:06:26 `fct_shipment_events` first failed attempt of run_20261210_0400 [E08]
3. 2026-12-10 04:19:14 `fct_shipment_events` attempt 3 cancelled after waiting 900s for free slots in reservation etl [E13]
4. 2026-12-10 04:09:50 `mart_hub_sla` downstream mart is marked upstream_failed for run_20261210_0400 and produces no rows [E21]
5. 2026-12-11 12:48:00 `mart_hub_sla` monitor raises SIG-2774: no rows for run_20261211_1200 [E01]

## Dependencies and impact
- First affected: `fct_shipment_events`
- Upstream: cloud-storage, ingest_scans_blr, ingest_scans_bom, ingest_scans_del, ingest_scans_hyd, ingest_scans_maa, ingest_shipments, raw_scans, raw_shipments, raw_shipments_index, shipments-db, stg_scans
- Downstream: customer_tracking_portal, export_tracking_portal, mart_hub_sla, operations_dashboard
- Started 1968 minutes before the alert
- fct_shipment_events has no rows for the failed runs since run_20261210_0400, and mart_hub_sla has no rows for those same runs. The operations dashboard is stale.

## Evidence for each claim
- fct_shipment_events failed in every run from run_20261210_0400 onward, 27 failed attempts in total. [E08: "27 | 87"]
- The failures are slot-wait cancellations in reservation etl, not code or config errors. [E13: "Query cancelled: waited 900s for free slots in reservation etl"]
- BigQuery p95 latency in asia-south1 jumped to 2836.1 ms at 2026-12-10 04:00:00. [E12: "0.4448 | 2836.1"]
- No mart_hub_sla rows exist for run_20261210_0400 onward, while run_20261210_0000 still has 5 rows. [E21, E22: "run_20261210_0000 | 5"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | Every BigQuery p95 latency sample from 2026-12-10 04:00 until 2026-12-11 12:00 is above 1000 ms, while normal samples before that are not. Under S1 the slowdown is in BigQuery itself, so the latency alone should not be normal. | == 0 | 0 | passed |
| P02 | S1 | Only fct_shipment_events fails in run_20261211_1200 with a slot-wait cancellation. The other BigQuery-backed jobs in that run (stg_scans, stg_shipments, fct_revenue, mart_revenue) still succeed, so the cause is local to that one query and not a general BigQuery outage. | == 4 | 4 | passed |
| P03 | S1 | Among BigQuery-backed jobs started between 2026-12-10 04:00 and 2026-12-11 12:20, only fct_shipment_events has failed attempts, and every other task has only success rows. | == 0 | 0 | passed |
| P04 | S1 | Every mart_hub_sla run from 2026-12-10 12:00 onward that follows a failed fct_shipment_events run has zero rows, so the gap starts exactly at the first failed run. | == 0 | 0 | passed |
| P05 | S1 | fct_shipment_events has zero rows for every run from run_20261210_1200 onward, so no partial output from the failed attempts reached the table. | == 0 | 0 | passed |
| P06 | S1 | mart_hub_sla has zero rows for run_20261210_0400, the first run whose fct_shipment_events attempts failed, so the gap also covers that run. | == 0 | 0 | passed |
| P07 | S1 | The last mart_hub_sla run with rows before the outage is run_20261210_0000, so the gap begins at run_20261210_0400 and no run before it is missing. | > 0 | 5 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 4 claims and 5 chain steps verified
- [x] At least two sealed predictions came true: 7 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: cloud_service
- [ ] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: Its predictions failed against S1 in P01 to P07, and no recent change to fct_shipment_events or its timeout matches the 2026-12-10 04:00 onset.

## Missing evidence
- GCP status or incident data for BigQuery asia-south1 on 2026-12-10
- Reservation etl slot usage or capacity history for the same window

## Assumptions, not proven
- The slot starvation is caused by BigQuery or other load on the reservation. The evidence does not show why slots became unavailable.
- The 900s cancellations are the only cause of the missing fct rows.

## Proposed change (NOT APPLIED)
**Restore BigQuery reservation etl to 400 slots** (infrastructure_change)

Audit event E24 shows reservations/etl was reduced from 400 to 40 slots at 2026-12-10 03:08, and E27 shows asia-south1 p95 latency and error rate rising at 04:00. E31 shows fct_shipment_events queuing for slots while fct_revenue and mart_revenue still succeeded. The diagnosis attributed this to the cloud service, but the timing points to our own reduction. Restoring the previous 400-slot setting removes the slot starvation.

1. Confirm with whoever made the 03:08 change on 2026-12-10 that the 400 to 40 reduction was not intentional, for example a cost decision. If it was intentional, stop here and send the diagnosis back for a different fix.
2. In the asia-south1 BigQuery console or with the reservation admin role, set reservations/etl slots from 40 back to 400. Change only the slot count and nothing else on the reservation.
3. Check in audit_events that the update is recorded with before 40 and after 400.
4. Rerun fct_shipment_events for run_20261210_0400, then the later failed runs, one at a time, and check each one before the next.

Stored data: Rebuild in this order, once the slot change is confirmed: fct_shipment_events for every run since run_20261210_0400 (including 0800 and the later runs I could not see in the returned rows), then mart_hub_sla for the same runs, then export_tracking_portal for the same runs, then refresh operations_dashboard and customer_tracking_portal. mart_hub_sla and export_tracking_portal are currently upstream_failed for run_20261210_0400 and run_20261210_0800.

### Risks
- The 40-slot cut may have been a deliberate cost decision, and restoring 400 slots raises spend. Mitigation: Confirm the intent with the person who made the 03:08 change before restoring, and agree on the slot level with them.
- Restoring 400 slots for all etl work could slow other etl jobs if their load has grown. Mitigation: Watch the next scheduled run and the service_metrics for asia-south1 bigquery for one cycle after the change.
- Rebuilding fct_shipment_events for several runs could create duplicate rows if the rebuild is not idempotent. Mitigation: Confirm the rebuild overwrites each run's partition before rerunning, and check the row count for each run afterwards.

### Validation
- In audit_events, a bigquery.reservations.update on reservations/etl shows after slots = 400.
- The next fct_shipment_events run after the change has state = success and rows_written > 0 (run_20261210_0400 previously had 0).
- After the rebuild, mart_hub_sla has rows for run_20261210_0400 and run_20261210_0800 and state = success.
- service_metrics for bigquery asia-south1 at 2026-12-10 08:00 or later shows p95_latency_ms back near the pre-incident level of about 100 ms.

### Rollback
- If the cost impact is unacceptable or the change causes problems for other etl jobs, set reservations/etl back to 40 slots. Do this only with the owner's agreement, and expect the same fct_shipment_events starvation to return.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
