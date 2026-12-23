# final-08: Real incident

- Signal: Operations dashboard is stale, mart_hub_sla has no rows for run_20261211_1200.
- Confidence: **MEDIUM**
- Domain: infrastructure or configuration
- Severity: high (Every fct_shipment_events run since 2026-12-10 04:06 has failed, so mart_hub_sla and export_tracking_portal have had no new data for about 1.5 days and the operations dashboard is stale.)
- Proposed, not applied: Restore reservations/etl to 400 slots and rerun the 9 failed runs

On 2026-12-10 at 03:08 the reservation reservations/etl was cut from 400 to 40 slots. Since then every fct_shipment_events attempt has been cancelled after waiting 900s for free slots in reservation etl. mart_hub_sla and export_tracking_portal are therefore upstream_failed, and the operations dashboard has had no new data since run_20261210_0000.

## Root cause
bigquery.reservations.update on reservations/etl lowered slots from 400 to 40 (principal redacted as [EMAIL-0adc])

Component: `reservations/etl`, time: 2026-12-10 03:08:00 UTC

## Causal chain
1. 2026-12-10 03:08:00 `reservations/etl` Reservation slots reduced from 400 to 40 [E05]
2. 2026-12-10 04:09:14 `fct_shipment_events` First failure: query cancelled while waiting for free slots in reservation etl; the same happens on all 3 attempts of every later run [E03]
3. 2026-12-10 04:09:50 `mart_hub_sla` mart_hub_sla marked upstream_failed because fct_shipment_events produced no data; mart_hub_sla is downstream of fct_shipment_events [E07, E12]
4. 2026-12-11 12:48:00 `mart_hub_sla` Monitor alerts that mart_hub_sla has no rows for run_20261211_1200 [E01]

## Dependencies and impact
- First affected: `fct_shipment_events`
- Upstream: cloud-storage, ingest_scans_blr, ingest_scans_bom, ingest_scans_del, ingest_scans_hyd, ingest_scans_maa, ingest_shipments, raw_scans, raw_shipments, raw_shipments_index, shipments-db, stg_scans
- Downstream: customer_tracking_portal, export_tracking_portal, mart_hub_sla, operations_dashboard
- Started 2020 minutes before the alert
- fct_shipment_events failed 27 attempts across 9 runs from run_20261210_0400 to run_20261211_1200. mart_hub_sla and export_tracking_portal were upstream_failed in 9 runs each, and the operations dashboard has been stale since run_20261210_0000.

## Evidence for each claim
- reservations/etl was reduced from 400 to 40 slots at 2026-12-10 03:08, about an hour before the first failure. [E05: ""before": {"slots": 400}"]
- The latest fct_shipment_events error is a 900s wait for free slots in reservation etl, the reservation that was cut. [E03: "waited 900s for free slots in reservation etl"]
- fct_shipment_events failed 27 times from 2026-12-10 04:06 on, and mart_hub_sla was upstream_failed in 9 runs, while ingest, staging and fct_revenue tasks kept succeeding. [E07: "mart_hub_sla | upstream_failed | 9"]
- No fct_shipment_events run failed before the cut and none succeeded after it (0 violating rows). [E09: "actual value = 0"]
- mart_hub_sla, export_tracking_portal and operations_dashboard are downstream of fct_shipment_events. [E12: "downstream of fct_shipment_events: customer_tracking_portal, export_tracking_portal, mart_hub_sla, operations_dashboard"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | No fct_shipment_events run failed before the 2026-12-10 03:08 reservation cut, and none succeeded after it. | == 0 | 0 | passed |
| P02 | S1 | Every ERROR log from fct_shipment_events is a slot-wait cancellation in reservation etl, with no other error type. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [ ] A dependency path joins cause and symptom: gaps: reservations/etl -> fct_shipment_events

## Ruled out
- S2: Its prediction failed: every fct_shipment_events error is a slot wait in reservation etl, with no other error type. The failures start right after our own reservation change, and fct_revenue and the ingest and staging tasks kept succeeding.
- S0: A table is missing runs and 27 job attempts failed, so this is not normal behaviour.

## Missing evidence
- Why the reservation was reduced to 40 slots, for example a ticket or change request
- Any config or lineage that links fct_shipment_events to reservations/etl: the repo never names BigQuery or the reservation, and lineage for bigquery is empty
- Whether other jobs also use reservations/etl; fct_revenue succeeds, which suggests it runs elsewhere
- Resolved identity of the redacted principal

## Assumptions, not proven
- fct_shipment_events runs on reservations/etl; this rests only on the error message that names reservation etl, not on repo config
- The BigQuery error-rate and latency rise in service_metrics (0.0011 to 0.4448 between 00:00 and 04:00) comes from the same slot starvation and not from a separate provider issue

## Proposed change (NOT APPLIED)
**Restore reservations/etl to 400 slots and rerun the 9 failed runs** (infrastructure_change)

At 03:08 on 2026-12-10 bigquery.reservations.update lowered reservations/etl from 400 to 40 slots (audit event E22). Since then every fct_shipment_events attempt has been cancelled after waiting 900s for free slots in reservation etl. Restoring the one setting that changed removes the cause. Repo files (jobs.yaml timeout 900s, worker e2-standard-4) are unchanged and not at fault, so there is no code edit.

1. Ask the principal who made the 2026-12-10 03:08 change (visible in the audit log) whether the cut to 40 slots was intentional, for example a cost reduction or a move of slots to another reservation. If it was intentional, agree on the slot count with them before changing it.
2. Check that the capacity commitment or the parent pool has 360 free slots to give back. If the slots were moved to another reservation, that owner must release them.
3. Owner of reservations/etl: set the slots of reservations/etl back to 400, the value before the change. Do not go above 400.
4. Run the data_repair in order once the reservation shows 400 slots.
5. Confirm the run for the current window succeeds without further manual action.

Stored data: Rebuild in this order, oldest first: (1) fct_shipment_events for the 9 failed runs run_20261210_0400 through run_20261211_1200, plus any later run that failed in the same way since then. (2) mart_hub_sla for the same runs, only after the matching fct_shipment_events run has succeeded. (3) export_tracking_portal for the same runs, only after mart_hub_sla. Clearing the upstream_failed tasks for these runs is enough. Do not rebuild the earlier runs up to run_20261210_0000, which were fine. Start with the oldest run and let each finish before the next.

### Risks
- The cut to 40 slots may have been deliberate (cost control or reallocation), so restoring 400 could conflict with the owner's intent or take slots from another reservation. Mitigation: Confirm with the principal in the audit event before changing anything, and agree the slot count with the owner.
- Rerunning 9 runs of fct_shipment_events at once could compete for slots with the regular scheduled runs and make them slow or time out at 900s. Mitigation: Rerun the backlog one run at a time, oldest first, and check that the regular scheduled run still finishes in its usual time.
- The slot count may not be the only limit. If runs still wait for slots after restoring 400, the cause is different, for example another reservation or assignment change. Mitigation: Check the first rerun of fct_shipment_events and look at the reservation assignment and its current slot usage before continuing with the other runs.
- mart_hub_sla and export_tracking_portal rebuilt out of order would publish stale or partial data to the operations dashboard and customer tracking portal. Mitigation: Rebuild strictly in the order fct_shipment_events, mart_hub_sla, export_tracking_portal, and check row counts per run before moving on.

### Validation
- Audit and console check: reservations/etl shows slots = 400 (expected 400, not 40).
- job_runs: the next fct_shipment_events attempt after the change has status success on attempt 1, with no 'waited 900s for free slots in reservation etl' error.
- job_runs: for each of the 9 rebuilt runs, fct_shipment_events, mart_hub_sla and export_tracking_portal have status success (expected 9 of 9 for each task, 0 upstream_failed).
- mart_hub_sla: row count greater than 0 for run_20261211_1200 (the run the monitor alerted on), and the operations dashboard shows data newer than run_20261210_0000.
- The freshness monitor for mart_hub_sla (SLA: fresh within 300 minutes) clears at the next check.

### Rollback
- If the slot restore is rejected by the owner or takes slots from another reservation that then fails, set reservations/etl back to the agreed value and escalate to the owner of the slot pool.
- If the rerun of the backlog slows the regular scheduled runs, pause the remaining reruns and continue after the next scheduled run has succeeded.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
