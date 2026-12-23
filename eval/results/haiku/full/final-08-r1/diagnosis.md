# final-08: Real incident

- Signal: Operations dashboard is stale, mart_hub_sla has no rows for run_20261211_1200.
- Confidence: **LOW**
- Domain: infrastructure or configuration
- Severity: high (mart_hub_sla has had no new rows since run_20261210_0000, the operations dashboard is stale, and fct_shipment_events has failed on every run since 2026-12-10 04:06, with downstream exports blocked.)
- Proposed, not applied: Restore reservation etl from 40 to 400 slots

The BigQuery reservation etl was cut from 400 to 40 slots at 2026-12-10 03:08 by a bigquery.reservations.update. fct_shipment_events then waited for slots, failed on every run from 04:06, and mart_hub_sla was upstream_failed from 04:09. The timing points to the slot cut, not a code change, but the onset between 03:08 and 04:00 is not directly visible in the metrics.

## Root cause
bigquery.reservations.update changed slots from 400 to 40 on reservations/etl

Component: `reservations/etl`, time: 2026-12-10 03:08:00 UTC

## Causal chain
1. 2026-12-10 03:08:00 `reservations/etl` Slots reduced from 400 to 40 by a reservation update [E23]
2. 2026-12-10 04:06:26 `fct_shipment_events` First failed run, waiting for free slots in reservation etl [E14]
3. 2026-12-10 04:09:50 `mart_hub_sla` Marked upstream_failed after the slot failures [E26]

## Dependencies and impact
- First affected: `fct_shipment_events`
- Upstream: cloud-storage, ingest_scans_blr, ingest_scans_bom, ingest_scans_del, ingest_scans_hyd, ingest_scans_maa, ingest_shipments, raw_scans, raw_shipments, raw_shipments_index, shipments-db, stg_scans
- Downstream: customer_tracking_portal, export_tracking_portal, mart_hub_sla, operations_dashboard
- Started 2020 minutes before the alert
- mart_hub_sla has had no rows since run_20261210_0000, about 32 hours before the signal. The operations dashboard and export_tracking_portal and customer_tracking_portal depend on it. mart_revenue still has 5 rows per run and is not affected.

## Evidence for each claim
- No fct_shipment_events run failed before the slot cut: the failure count before 2026-12-10 03:08 is 0. [E13: "actual value = 0"]
- The first fct_shipment_events failure at 04:06 on 2026-12-10 came about an hour after the reservation was cut at 03:08. [E23, E14: "2026-12-10 03:08:00"]
- mart_hub_sla has had no rows since run_20261210_0000, and every mart_hub_sla run after 04:09 on 2026-12-10 was upstream_failed. [E25, E26, E28: "run_20261210_0000 | 7"]
- Other sa-transform jobs on the same reservation, fct_revenue and mart_revenue, succeeded on run_20261211_1200. [E29: "actual value = 2"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | No fct_shipment_events run failed before the reservation was cut to 40 slots at 2026-12-10 03:08; every failure happens after it. | == 0 | 0 | passed |
| P02 | S1 | Successful fct_shipment_events runs after the slot cut all have rows_written of at most 200, far below the usual 1000+ per day scale for the same task. | == 0 | 0 | passed |
| P03 | S1 | Every fct_shipment_events run that started after the slot cut to 40 at 2026-12-10 03:08 ended failed, and none succeeded. Only the single run at 2026-12-10 00:06 succeeded, before the cut. | == 0 | 0 | passed |
| P04 | S1 | Before the slot cut on 2026-12-10 03:08, the fct_shipment_events job succeeded on every run in the prior 7 days, with no failed runs since 2026-12-03. | == 0 | 0 | passed |
| P05 | S1 | fct_revenue succeeded on run_20261211_1200 and mart_revenue still has rows for that run, so the reservation cut does not block fct_revenue or mart_revenue, which both read the same etl reservation. | == 2 | 2 | passed |
| P06 | S1 | The reservation cut is the only change before the first failure: fct_shipment_events ran successfully on the same reservation on every run from 2026-11-20 up to 2026-12-10 00:06, and the successful runs' rows_written stayed between 100 and 250 throughout. | == 0 | 13 | failed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 4 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 5 passed, 1 failed for S1
- [ ] No sealed prediction failed: 1 failed, 1 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [ ] A dependency path joins cause and symptom: gaps: reservations/etl -> fct_shipment_events

## Ruled out
- S2: Predictions P01, P02, P03 and P04 passed for S1 and failed S2. Daily fct_shipment_events rows_written on failing days was not above the normal range (E11).

## Missing evidence
- Any BigQuery metric point between 03:08 and 04:00 on 2026-12-10 to confirm onset (E30, E36, E38, E40 all show only the 04:00 row)
- Reason the slot cut was made, and whether it was intended
- Confirmation that the reservation was not restored after 2026-12-11

## Assumptions, not proven
- The audit entry for reservations/etl is the only reservation change, since no other reservation event appears in audit_events (E39).

## Proposed change (NOT APPLIED)
**Restore reservation etl from 40 to 400 slots** (infrastructure_change)

The reservation was cut from 400 to 40 slots at 2026-12-10 03:08. Every fct_shipment_events attempt since 04:06 was cancelled after waiting 900s for free slots, and mart_hub_sla has had no rows since then. The last successful run (00:06 on 2026-12-10) happened before the cut. Restoring the previous slot count removes the cause. Confidence is LOW because the onset between 03:08 and 04:00 is not directly visible in the metrics.

1. Before changing anything, the owner of the 2026-12-10 03:08 reservations.update confirms the cut was not a planned capacity decision. If it was planned, stop here and escalate to the capacity owner.
2. Set reservations/etl back to 400 slots. Do not change any other reservation or project setting.
3. Rerun fct_shipment_events for each failed window from run_20261210_0400 onward, in chronological order, one window at a time.
4. After each fct_shipment_events rerun succeeds, rerun mart_hub_sla for the same window. Do not rerun mart_revenue, which was not affected.

Stored data: Rebuild fct_shipment_events for every failed window from run_20261210_0400 through the latest failed window, in chronological order. Then rebuild mart_hub_sla for the same windows. Rows_written was 0 for all failed attempts, so no partial data is expected. mart_revenue is not affected.

### Risks
- The 40-slot cut may have been a deliberate cost decision, and restoring 400 slots could go against it. Mitigation: Get the owner to confirm before the change, and escalate if the cut was planned.
- Restoring 400 slots raises BigQuery cost for as long as the reservation stays at that size. Mitigation: Tell the owner about the cost increase and set a review date for the reservation size.
- Rerunning many backlogged windows at once could compete with scheduled runs for slots. Mitigation: Rerun the windows one at a time in order, and check that the next scheduled run starts cleanly before starting another rerun.

### Validation
- Check the reservation shows 400 slots for reservations/etl.
- SELECT COUNT(*) FROM job_runs WHERE task = 'fct_shipment_events' AND state = 'failed' AND started_at >= TIMESTAMP '2026-12-10 04:00:00' should return 0 for the windows that were rerun. Each rerun attempt should have state = 'success' and rows_written > 0.
- SELECT COUNT(*) FROM job_runs WHERE task = 'mart_hub_sla' AND started_at >= TIMESTAMP '2026-12-10 04:00:00' AND state = 'success' should equal the number of rerun windows.

### Rollback
- If the 400-slot reservation causes cost or capacity problems, set reservations/etl back to 40 slots. Only do this after the owner confirms the cut was intended.
- Stop any queued fct_shipment_events reruns if another job starts failing on slots.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
