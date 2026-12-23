# final-08: Real incident

- Signal: Operations dashboard is stale, mart_hub_sla has no rows for run_20261211_1200.
- Confidence: **MEDIUM**
- Domain: cloud service
- Severity: high (Every fct_shipment_events run since run_20261210_0400 has failed, so mart_hub_sla and export_tracking_portal have had no new data for about 32 hours and the operations dashboard is stale.)
- Proposed, not applied: Restore reservations/etl to 400 slots, then rerun the 9 failed runs in order

At 2026-12-10 03:08 the BigQuery reservation reservations/etl was updated and its slots dropped from 400 to 40. From the 04:00 run onward fct_shipment_events waited 900s for free slots in reservation etl and was cancelled on every attempt. mart_hub_sla and export_tracking_portal were skipped as upstream_failed, so the dashboard went stale. Restore the slot count and rerun the failed runs. The repo has no formal config or lineage link between the job and the reservation, so that link rests on the error text and the timing.

## Root cause
bigquery.reservations.update on reservations/etl lowered slots from 400 to 40, so fct_shipment_events could not get free slots

Component: `reservations/etl`, time: 2026-12-10 03:08:00 UTC

## Causal chain
1. 2026-12-10 03:08:00 `reservations/etl` Reservation slots lowered from 400 to 40 [E06]
2. 2026-12-10 04:09:14 `fct_shipment_events` First attempt cancelled after waiting 900s for free slots in reservation etl [E15]
3. 2026-12-10 04:19:14 `fct_shipment_events` All three attempts of run_20261210_0400 failed, and every later run failed the same way [E05]
4. 2026-12-11 12:19:17 `mart_hub_sla` mart_hub_sla and export_tracking_portal are upstream_failed, so run_20261211_1200 has no rows [E08]

## Dependencies and impact
- First affected: `fct_shipment_events`
- Upstream: cloud-storage, ingest_scans_blr, ingest_scans_bom, ingest_scans_del, ingest_scans_hyd, ingest_scans_maa, ingest_shipments, raw_scans, raw_shipments, raw_shipments_index, shipments-db, stg_scans
- Downstream: customer_tracking_portal, export_tracking_portal, mart_hub_sla, operations_dashboard
- Started 2020 minutes before the alert
- fct_shipment_events failed 27 times (9 runs x 3 attempts) from run_20261210_0400 to run_20261211_1200. mart_hub_sla and export_tracking_portal are upstream_failed in all 9 of those runs, so the dashboard has had no new rows since run_20261210_0000.

## Evidence for each claim
- The reservations/etl slot count was changed from 400 to 40 at 2026-12-10 03:08, about an hour before the first failed run. [E06: "bigquery.reservations.update"]
- The fct_shipment_events errors name reservation etl: the first failure at 2026-12-10 04:09:14 was a 900s wait for free slots, and a check found 0 errors of any other type. [E15, E09: "waited 900s for free slots in reservation etl"]
- fct_shipment_events failed on all 27 attempts since 2026-12-10 04:00 while every other task that ran succeeded, apart from the two downstream tasks, which were upstream_failed. [E08: "fct_shipment_events | failed | 27"]
- BigQuery error rate stayed below 0.01 (maximum 0.0016) until the cut, then jumped to 0.4448 in the 04:00 bucket, so the degradation follows the slot change. [E19, E18: "actual value = 0.0016"]
- No commit before the first failure touched fct_shipment_events, so a code change does not explain it. [E10: "actual value = 0"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | Every ERROR log from fct_shipment_events is a slot-wait cancellation in reservation etl, with no other error type. | == 0 | 0 | passed |
| P02 | S1 | No commit between 2026-12-09 and the first failure at 2026-12-10 04:06 touches the fct_shipment_events SQL, so there is no code change that could explain the failure. | == 0 | 0 | passed |
| P03 | S1 | All errors from fct_shipment_events start after the reservation cut at 2026-12-10 03:08, and none come before it. | == 0 | 0 | passed |
| P04 | S1 | BigQuery error_rate stayed normal (below 0.01) for the whole of 2026-12-09 up to the reservation cut at 2026-12-10 03:08, so the degradation starts only after the slot change. | < 0.01 | 0.0016 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 4 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [ ] A dependency path joins cause and symptom: gaps: reservations/etl -> fct_shipment_events

## Ruled out
- S2: No commit touches fct_shipment_events before the first failure (P02 returned 0), and every error is a slot-wait cancellation rather than a query error (P01 returned 0 other errors).

## Missing evidence
- A config or lineage link showing that fct_shipment_events runs in reservations/etl
- Why fct_revenue, which also runs as sa-transform, kept succeeding
- Who made the reservation change and why
- The current slot count of reservations/etl
- Whether the failed runs can be backfilled once slots are restored

## Assumptions, not proven
- The job uses reservation etl, as the error text says, even though no repo file records it
- The reservation change at 03:08 is the only change to reservations/etl
- The elevated BigQuery error rate and latency come from slot starvation, not a separate provider outage
- service_metrics has only a few points a day, so the exact start of degradation between 00:00 and 04:00 is not resolved

## Proposed change (NOT APPLIED)
**Restore reservations/etl to 400 slots, then rerun the 9 failed runs in order** (infrastructure_change)

The audit event bigquery.reservations.update on reservations/etl (2026-12-10 03:08:00) lowered slots from 400 to 40. From the 04:00 run onward, every attempt of fct_shipment_events was cancelled after waiting 900s for free slots in reservation etl. Restoring the previous slot count removes the cause. mart_hub_sla and export_tracking_portal were only skipped as upstream_failed, so they recover once fct_shipment_events succeeds. The link between the job and the reservation rests on the error text and the timing, not on repo config, so confidence is medium.

1. Ask the author of the 2026-12-10 03:08 reservations.update (see the audit log) whether the cut to 40 slots was intentional, for example a cost reduction. If it was, get the owner to agree on the right size before changing it.
2. The reservation owner restores reservations/etl to slots = 400 (the 'before' value in the audit event) in location asia-south1. Do not set it higher than 400.
3. Check that the reservation shows 400 slots and that the assignment of the project running fct_shipment_events to reservation etl is unchanged.
4. Rerun the failed runs oldest first: run_20261210_0400 through run_20261211_1200 (9 runs). Within each run, run fct_shipment_events first, then mart_hub_sla, then export_tracking_portal. Start with one run and confirm it succeeds before starting the rest.
5. Also check for any run after run_20261211_1200 that failed the same way, and rerun it last.

Stored data: Rebuild the windows of the 9 failed runs, from run_20261210_0400 to run_20261211_1200, oldest first. For each run, rebuild fct_shipment_events, then mart_hub_sla, then export_tracking_portal. Rerunning each run in order keeps the dashboard and tracking portal consistent. The dashboard has had no new rows since run_20261210_0000.

### Risks
- The slot cut may have been deliberate, for example to save cost, and restoring it silently reverses that decision. Mitigation: Confirm with the change author or reservation owner before restoring, and agree the target size.
- Running 9 catch-up runs at once will compete for slots with the normal scheduled runs and may wait again. Mitigation: Rerun one run at a time, oldest first, and avoid the top-of-hour scheduled runs.
- The link between the reservation and the job is inferred from the error text and timing, not from repo config. A second cause could remain. Mitigation: Check the first rerun end to end before starting the rest. If it still waits on slots, escalate to the reservation owner and look at the assignments.
- export_tracking_portal pushes catch-up batches to the tracking portal, which end customers see. Mitigation: Run the exports in chronological order so the portal ends on the latest state.

### Validation
- After the restore, the reservation etl in asia-south1 shows 400 slots.
- The rerun of run_20261210_0400 shows fct_shipment_events as success on attempt 1, with no log line 'waited 900s for free slots in reservation etl'.
- In job_runs, the 9 reruns from run_20261210_0400 to run_20261211_1200 show 0 rows with status failed or upstream_failed for fct_shipment_events, mart_hub_sla and export_tracking_portal.
- mart_hub_sla has rows for the windows after run_20261210_0000, and the dashboard shows fresh data.
- The next scheduled run succeeds without a slot wait.

### Rollback
- If the new slot count causes cost or capacity problems for other workloads, set the reservation back to the agreed value, but only after the owner approves, because 40 slots is known to break fct_shipment_events.
- If a rerun produces wrong or duplicate rows in mart_hub_sla or the tracking portal export, stop the remaining reruns and rebuild that window again.

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
