# final-04: Not enough evidence

- Signal: Operations dashboard is stale, mart_hub_sla has no rows for run_20261215_2000.
- Confidence: **INSUFFICIENT**
- Domain: data pipeline
- Severity: high (The operations dashboard has had no mart_hub_sla row since run_20261214_2000, and fct_shipment_events has written 0 rows on every attempt since 2026-12-14 20:06. The exact error is unknown because logs are unavailable.)
- Proposed, not applied: Collect the missing evidence before changing anything

fct_shipment_events has failed on all three attempts in every run since 2026-12-14 20:00, writing 0 rows, so mart_hub_sla and export_tracking_portal were skipped as upstream_failed. Source scans and keys look normal in the failing windows, and no code or config change is visible just before the first failure. The cause of the failure itself cannot be determined without logs.

## Causal chain
1. 2026-12-14 20:06:04 `fct_shipment_events` First attempt of run_20261214_2000 fails with 0 rows written. [E44]
2. 2026-12-15 20:10:08 `mart_hub_sla` mart_hub_sla is marked upstream_failed for run_20261215_2000, so no row is written. [E06]

## Evidence for each claim
- fct_shipment_events failed on all three attempts for run_20261215_2000, with 0 rows written on the third attempt. [E12: "run_20261215_2000 | fct_shipment_events | failed | 3 | 0"]
- Source scan volumes and key values in the failing windows are close to the healthy 2026-12-14 16:00 run. [E50: "run_20261214_2000 | 192 | 1057509298"]
- The join match count does not explain the failure: run_20261214_1600 has 71 of 206 stg_scans rows matched in the same run, yet fct wrote 206 rows. [E40: "run_20261214_1600 | 206 | 71"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | Every fct_shipment_events run from 2026-12-14 20:00 onward failed with 0 rows written, so the count of failed runs since 2026-12-14 20:00 equals the count of all runs in that window. | == 0 | 0 | passed |
| P02 | S1 | The first failed fct_shipment_events attempt is run_20261214_2000 attempt 1, and the last successful one before it is run_20261214_1600, so no successful fct_shipment_events run exists between them. | == 0 | 0 | passed |
| P03 | S1 | The distinct status values in stg_scans for run_20261214_2000 are the same set as in run_20261214_1600, so no new status value appears at the first failure. | == 0 | 0 | passed |
| P04 | S1 | Every fct_shipment_events attempt that failed after run_20261214_2000 wrote 0 rows, and no successful fct_shipment_events run has a started_at later than 2026-12-14 16:06:27 in the job_runs table. | == 0 | 0 | passed |
| P05 | S3 | The raw_scans rows for run_20261213_0400 are the only ones from 2026-12-13 04:00 to 08:00 whose feed count is below 10 for every feed, so the low count is confined to that window and the run_20261214_2000 feeds are all above 30. | == 0 | 0 | passed |
| P06 | S1 | Every stg_shipments run from run_20261214_2000 onward has the same row count as run_20261214_1600 or fewer, so the shipment input to fct_shipment_events did not grow at the first failure. | == 0 | 0 | passed |
| P07 | S1 | Every stg_scans shipment_id in run_20261214_2000 has a matching booking in raw_shipments for that run, so the join key is not missing for the first failed window. | == 0 | 134 | failed |
| P08 | S1 | For run_20261214_2000, every stg_scans shipment_id that is absent from raw_shipments for that run is also absent from raw_shipments_index, so the index holds no extra keys for that window. | == 0 | Catalog Error: Table with name raw_shipments_index does not  | error |
| P09 | S1 | For run_20261214_1600, every stg_scans shipment_id has a matching raw_shipments row in the same run, while for run_20261214_2000 the matched count is well below its row count. | == 0 | 135 | failed |
| P10 | S4 | For run_20261214_2000, the number of stg_scans rows whose shipment_id is present in raw_shipments for the same run is between 40 and 60, while run_20261214_1600 has 71 such rows, so the matched count drops at the first failure. | between [40, 60] | 55 | passed |
| P11 | S4 | For run_20261214_1600, the number of stg_scans rows matched to raw_shipments in the same run equals the number of fct_shipment_events rows written for that run, so the join count is what fct writes. | == 0 | 135 | failed |
| P12 | S4 | For run_20261214_2000, every stg_scans row has a scan_id that also appears in raw_scans for the same run, so no scan rows were invented between the raw and staging layers. | == 0 | 0 | passed |
| P13 | S4 | For run_20261215_0000, the number of stg_scans rows whose shipment_id is present in raw_shipments for the same run is between 40 and 60, the same band as run_20261214_2000. | between [40, 60] | 51 | passed |
| P14 | S4 | mart_hub_sla has no row for any run_id from run_20261214_2000 onward, so the dashboard gap starts at the first fct failure. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 3 claims and 2 chain steps verified
- [x] At least two sealed predictions came true: 4 passed, 1 failed for S4
- [ ] No sealed prediction failed: 1 failed, 1 lost against a rival
- [x] The main rival explanation was refuted: refuted: S1; still open: S0, S2, S3
- [ ] The event that started it is known: origin: unknown
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S1: S1 only restated that fct failed. Its join-key mechanism failed P07 and P09, and it lost the rival test on P11, P13 and P10 to S4 on the join mechanism.
- S2: No git commit touches fct_shipment_events or its config between 2026-12-14 16:00 and 20:06; the nearby commits touch partner_api.py and stg_scans.sql notes only.

## Missing evidence
- Application logs or the error message from fct_shipment_events attempts starting 2026-12-14 20:06:04.
- Audit events showing any change to the warehouse, credentials or schema on 2026-12-14 between 16:00 and 20:06.
- A retry of the failed fct_shipment_events run, or its error text, to confirm the failure mode.

## Assumptions, not proven
- The failure is inside fct_shipment_events and not in the scheduler, since its job_runs rows show failed with no error text.

Evidence sources that were not available: logs, audit events

## Proposed change (NOT APPLIED)
**Collect the missing evidence before changing anything** (collect_evidence)

The cause is not proven, so any change would be a guess.

1. Application logs or the error message from fct_shipment_events attempts starting 2026-12-14 20:06:04.
2. Audit events showing any change to the warehouse, credentials or schema on 2026-12-14 between 16:00 and 20:06.
3. A retry of the failed fct_shipment_events run, or its error text, to confirm the failure mode.

### Risks
- The problem continues while evidence is collected Mitigation: Ask the owner of the failing component to look at it in parallel

### Validation
- Run the investigation again when the missing evidence is available

### Rollback
- Nothing was changed

An engineer can approve, reject, or ask for more investigation.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
