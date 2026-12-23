# final-04: Not enough evidence

- Signal: Operations dashboard is stale, mart_hub_sla has no rows for run_20261215_2000.
- Confidence: **INSUFFICIENT**
- Domain: data pipeline
- Severity: high (mart_hub_sla is tier 1 with a 300-minute freshness SLA and feeds the operations dashboard and customer tracking portal. Two consecutive runs have no mart_hub_sla rows, and the failing fct step is tier 2.)
- Proposed, not applied: Collect the missing evidence before changing anything

fct_shipment_events has failed on all three attempts with 0 rows in every run since run_20261214_2000, and mart_hub_sla and export_tracking_portal were skipped as upstream_failed. The scan and booking inputs are intact and the task's timeout is not the cause, but the logs that would show the error text are not available, so the cause of the failure is still unknown.

## Causal chain
1. 2026-12-14 20:06:04 `fct_shipment_events` First failed attempt of fct_shipment_events, with 0 rows written; the last success was run_20261214_1600 at 16:06:27 [E27]
2. 2026-12-14 20:09:54 `mart_hub_sla` mart_hub_sla is upstream_failed because fct_shipment_events failed [E26]
3. 2026-12-15 20:48:00 `mart_hub_sla` Signal raised: mart_hub_sla has no rows for run_20261215_2000 [E01]

## Evidence for each claim
- fct_shipment_events failed with 0 rows on all three attempts in run_20261215_2000. [E06: "fct_shipment_events | failed | 0 | 1 | 2026-12-15 20:06:46"]
- The upstream stg_scans step wrote 189 rows in run_20261214_2000, and the join to raw_shipments matched all of them. [E51, E58: "run_20261214_2000 | stg_scans | success | 189"]
- The last successful fct_shipment_events run before the failures was run_20261214_1600, which wrote 206 rows. [E51: "run_20261214_1600 | fct_shipment_events | success | 206"]
- The fct_shipment_events timeout of 900 seconds is not the cause, since failed attempts ran 171 to 178 seconds. [E46, E43: "run_20261214_2000 | fct_shipment_events | failed | 1 | 178"]
- fct_revenue, which uses the same sa-transform account and worker, succeeded in all 7 runs since 2026-12-14 20:00. [E55: "run_20261215_2000 | fct_revenue | success | 1 | 127"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | Scans in run_20261215_2000 that do not match any shipment in raw_shipments_index are the join failure source; the count of unmatched stg_scans rows is nonzero for the failed run and zero for the healthy run. | > 0 | 128 | passed |
| P02 | S3 | The failed run contains status values that never appear in the healthy run, and those values are the only difference in status between the two runs. | == 0 | 0 | passed |
| P03 | S1 | If the join against raw_shipments_index is the failure point, rebuilding the fct_shipment_events join against raw_shipments (which holds the same shipment_ids) for run_20261215_2000 on a private copy produces rows matching stg_scans for that run. | > 0 | 61 | passed |
| P04 | S1 | raw_shipments_index holds fewer distinct shipment_ids than raw_shipments for run_20261215_2000, and stg_scans shipment_ids in that run that are missing from the index are zero for the healthy run. | > 0 | Catalog Error: Table with name raw_shipments_index does not  | error |
| P05 | S1 | Replacing raw_shipments_index with raw_shipments in the fct_shipment_events join, on a private copy, gives a non-zero row count for run_20261215_2000. | > 0 | 189 | passed |
| P06 | S4 | The stg_scans rows in run_20261215_2000 include a hub value that never appears in run_20261208_2000, and this value is absent from the healthy run. | == 0 | 0 | passed |
| P07 | S4 | raw_shipments rows in run_20261214_2000 have a booked_at value that is later than the healthy run's maximum booked_at, which is the only difference in that table between the healthy and failing windows. | > 0 | 120 | passed |
| P08 | S4 | In run_20261214_2000, scan rows whose shipment_id is booked only after 2026-12-14 16:00 exist, and those rows are the only ones a join limited to bookings before 16:00 would lose. | > 0 | 55 | passed |
| P09 | S5 | Every failed fct_shipment_events attempt from 2026-12-14 20:00 onward ran longer than the 900 second timeout in jobs.yaml, while the last successful run finished well inside it. | == 21 | 0 | failed |
| P10 | S4 | Scan rows in run_20261214_2000 scanned after 2026-12-14 16:00 include shipment_ids booked only after 16:00, and these are absent from a join against bookings made before 16:00. | > 0 | 55 | passed |
| P11 | S4 | The fct join logic, rebuilt on a private copy against raw_shipments for run_20261214_2000, returns rows, so the step's inputs are intact and the zero-row output comes from the fct step itself. | > 0 | 189 | passed |
| P12 | S4 | fct_revenue, which runs under the same sa-transform account and worker and reads stg_shipments, succeeded in every run from 2026-12-14 20:00 onward, so the failure is specific to fct_shipment_events and not to the shared worker or account. | > 0 | 7 | passed |
| P13 | S4 | run_20261214_2000 contains raw_shipments service values that never appear in the healthy run run_20261208_2000. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 7 passed, 0 failed for S4
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S1, S2, S5; still open: S0, S3
- [ ] The event that started it is known: origin: unknown
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: Predictions P01, P03 and P05 failed against it, and other sa-transform tasks succeeded in the same runs.
- S5: Failed attempts ran 171 to 178 seconds against a 900-second timeout (P09 failed), and the S4 rival predictions P10 and P11 failed against it.
- S3: Status value sets are identical between the healthy and failed runs (P02 passed), so no new status value explains the failure. Not fully excluded, since the status null counts differ.
- S1: The index-join predictions were invalid: raw_shipments_index is a view, not a table (P04 errored). P01 and P03 are weak, and P05 only shows the booking join works.

## Missing evidence
- The error text or stack trace for the fct_shipment_events attempts (logs are not available)
- Change history of the sa-transform worker, service account and environment since 2026-12-14 16:00
- Audit events for the scheduler or worker around 2026-12-14 20:00
- A rebuild of fct_shipment_events on a private copy with the same worker to confirm where it fails

## Assumptions, not proven
- The raw_shipments_index join in fct_shipment_events.sql is the same logic that ran before the failures
- The failure happens inside the fct_shipment_events execution, not in its inputs

Evidence sources that were not available: logs, audit events

## Proposed change (NOT APPLIED)
**Collect the missing evidence before changing anything** (collect_evidence)

The cause is not proven, so any change would be a guess.

1. The error text or stack trace for the fct_shipment_events attempts (logs are not available)
2. Change history of the sa-transform worker, service account and environment since 2026-12-14 16:00
3. Audit events for the scheduler or worker around 2026-12-14 20:00
4. A rebuild of fct_shipment_events on a private copy with the same worker to confirm where it fails

### Risks
- The problem continues while evidence is collected Mitigation: Ask the owner of the failing component to look at it in parallel

### Validation
- Run the investigation again when the missing evidence is available

### Rollback
- Nothing was changed

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
