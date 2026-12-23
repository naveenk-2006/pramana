# final-04: Not enough evidence

- Signal: Operations dashboard is stale, mart_hub_sla has no rows for run_20261215_2000.
- Confidence: **INSUFFICIENT**
- Domain: data pipeline
- Severity: high (mart_hub_sla and export_tracking_portal have not run since 2026-12-14 16:00, so the operations dashboard and tracking portal are stale for several runs.)
- Proposed, not applied: Collect the missing evidence before changing anything

fct_shipment_events has failed on every attempt since run_20261214_2000, so mart_hub_sla and export_tracking_portal were skipped as upstream_failed. Ingestion and staging still produce full data, and mart_revenue and fct_revenue run normally, so the fault is inside the fct_shipment_events job. The job logs do not contain the error text, so the cause of the failure is not known.

## Causal chain
1. 2026-12-14 20:06:04 `fct_shipment_events` First failed attempt of the job after the last good run; writes 0 rows [E43, E24]
2. 2026-12-15 20:48:00 `mart_hub_sla` Signal raised: mart_hub_sla has no rows for run_20261215_2000 because it was upstream_failed [E01, E45]

## Evidence for each claim
- fct_shipment_events has zero rows for run_20261215_2000 while the scan inputs for that run are present. [E09, E10: "run_20261215_2000 | 189 | 154 | 0"]
- fct_revenue writes 127 rows for run_20261215_2000 from the same staging inputs, so staging is not the cause. [E29: "run_20261215_2000 | fct_revenue | success | 127"]
- No successful fct_shipment_events run has occurred since 2026-12-14 16:06:27. [E43: "run_20261214_1600 | fct_shipment_events | success | 2026-12-14 16:06:27"]
- mart_revenue still writes 5 rows for run_20261215_2000, so only the fct_shipment_events branch is affected. [E47: "run_20261215_2000 | mart_revenue | success | 5"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | If fct_shipment_events failed in run_20261215_2000 and blocked mart_hub_sla, then fct_shipment_events has zero rows for run_20261215_2000 while the other run_20261215_2000 tables from ingestion have rows. | == 0 | 0 | passed |
| P02 | S1 | If fct_shipment_events broke at the 2026-12-15 00:00 run and has stayed broken, then every fct_shipment_events job since then has state failed and none has state success. | == 0 | 0 | passed |
| P03 | S1 | If the fct_shipment_events break started at run_20261214_2000, then the 2026-12-14 20:00 run has zero rows in fct_shipment_events and no earlier successful run appears after 2026-12-14 16:00. | == 0 | 0 | passed |
| P04 | S1 | If the join on raw_shipments_index is what fails, then stg_scans rows for run_20261215_2000 have zero matches in raw_shipments_index, while run_20261214_1600 matches all its scans. | == 0 | Catalog Error: Table with name raw_shipments_index does not  | error |
| P05 | S1 | If fct_shipment_events fails because scans cannot join to shipments, then stg_scans rows for run_20261215_2000 with a matching raw_shipments row are zero, while run_20261214_1600 matches every scan. | == 0 | 189 | failed |
| P06 | S1 | If fct_shipment_events on run_20261215_2000 fails because of its own job (not its inputs), then the stg_scans and raw_shipments row counts for run_20261215_2000 still match the last good run's pattern, so the number of fct-eligible rows is between 150 and 250. | between [150, 250] | 189 | passed (not counted) |
| P07 | S1 | If the stg_scans change at ca4bb57 broke the fct_shipment_events input, then stg_scans rows for run_20261215_2000 have a null or blank hub value, while run_20261214_1600 has none. | > 0 | 0 | failed |
| P08 | S1 | If fct_shipment_events fails on its own while its inputs are fine, then fct_revenue, which reads the same stg_shipments and stg_scans for run_20261215_2000, still writes rows in that run. | > 0 | 127 | passed |
| P09 | S1 | If the fct_shipment_events job fails on its own config and not on data, then the jobs.yaml entry for fct_shipment_events names a dependency or input that fct_revenue does not use, and that input has zero rows for run_20261215_2000. | == 0 | Catalog Error: Table with name raw_shipments_index does not  | error |
| P10 | S1 | If fct_shipment_events fails on its own join with raw_shipments (the join its SQL actually reads, via the index), then the join of stg_scans to raw_shipments on shipment_id returns more rows than stg_scans for run_20261215_2000, meaning duplicate shipment_ids in raw_shipments. | > 0 | 0 | failed |
| P11 | S3 | If the fct_shipment_events write for run_20261215_2000 collides on scan_id, then staged scans of run_20261215_2000 include scan_ids already stored in fct_shipment_events from earlier runs. | > 0 | 0 | failed |
| P12 | S1 | If fct_shipment_events fails on a status value that only appears in the failing run, then stg_scans for run_20261215_2000 contains at least one status value that does not appear in run_20261214_1600. | > 0 | 0 | failed |
| P13 | S1 | If fct_shipment_events fails on its own job, then the only successful fct_shipment_events run is run_20261214_1600, so no successful fct_shipment_events run has a started_at later than 2026-12-14 16:06:27. | == 0 | 0 | passed |
| P14 | S1 | If fct_shipment_events is the only broken task and its failure blocks mart_hub_sla, then mart_hub_sla has no row for run_20261215_1600 and export_tracking_portal has no successful run after 2026-12-14 16:10:25. | == 0 | 0 | passed |
| P15 | S1 | If fct_shipment_events alone is the broken step and mart_revenue does not depend on it, then mart_revenue writes 5 rows for run_20261215_2000. | == 5 | 5 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 4 claims and 2 chain steps verified
- [x] At least two sealed predictions came true: 7 passed, 4 failed for S1
- [ ] No sealed prediction failed: 4 failed, 4 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2, S3; still open: S0
- [ ] The event that started it is known: origin: unknown
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: raw_scans and stg_scans for run_20261215_2000 have fresh data with no null timestamps, and the join to shipments matches all rows (P01, P05 failed for scan feed explanation).
- None: S3 scan_id collision failed (P11): no scan_id from run_20261215_2000 exists already in fct_shipment_events.

## Missing evidence
- The error text from the failed fct_shipment_events attempts (logs are not available).
- Logs or audit events showing the exception raised by the job.

## Assumptions, not proven
- The job failure is inside fct_shipment_events and not in the scheduler, since the job reports failed with 0 rows.

Evidence sources that were not available: logs, audit events

## Proposed change (NOT APPLIED)
**Collect the missing evidence before changing anything** (collect_evidence)

The cause is not proven, so any change would be a guess.

1. The error text from the failed fct_shipment_events attempts (logs are not available).
2. Logs or audit events showing the exception raised by the job.

### Risks
- The problem continues while evidence is collected Mitigation: Ask the owner of the failing component to look at it in parallel

### Validation
- Run the investigation again when the missing evidence is available

### Rollback
- Nothing was changed

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
