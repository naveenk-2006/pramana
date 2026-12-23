# inc-01: Real incident

- Signal: billed_shipments is 220 in run_20261218_2000, same slot yesterday was 127.
- Confidence: **LOW**
- Domain: data pipeline
- Severity: high (billed_shipments in mart_revenue for run_20261218_2000 is double-counted: 220 rows for 110 distinct shipments, so billed counts and revenue_inr for that run are inflated across all five hubs.)

The 2026-12-18 20:00 run loaded every booking in raw_shipments twice (220 rows, 110 distinct IDs, identical booked_at per pair), and the duplicates flowed unchanged through stg_shipments and fct_revenue into mart_revenue. The ingest_shipments log shows an 'ack failed: connection reset by peer, retrying load() 2/3' warning before the single successful finish with rows_written=220. The duplicate mechanism is not confirmed: a source-side resend (S1) passed the same predictions and was not separated.

## Root cause
Ack failure on shipments-db followed by a retry in run_20261218_2000, which left every booking in raw_shipments twice. Not confirmed: the shipments-db fetch row count is not in the logs.

Component: `ingest_shipments`, time: 2026-12-18 20:00:29 UTC

## Causal chain
1. 2026-12-18 20:00:29 `ingest_shipments` ack failed with connection reset, load() retried [E36]
2. 2026-12-18 20:01:07 `raw_shipments` run finished with 220 rows for 110 distinct shipment_ids [E36, E29]
3. 2026-12-18 20:05:53 `stg_shipments` stg_shipments carries the duplicates through: 220 rows, 110 distinct IDs [E46]
4. 2026-12-18 20:09:42 `fct_revenue` fct_revenue finishes with 220 rows, duplicates carried into revenue [E55]

## Evidence for each claim
- run_20261218_2000 has 220 rows in raw_shipments for 110 distinct shipment_ids. [E29: "110 | 220 | 110"]
- All 110 duplicated shipment_ids appear as exactly two rows with identical booked_at pairs in the 20:00 run. [E54: "bad_pairs | pairs_same_booked"]
- The 12-17 12:00 run had the same ack-failure retry warning but wrote 120 rows with zero duplicates. [E39: "run_20261217_1200 | 120 | 120 | 0"]
- The duplicates are present in stg_shipments for the 20:00 run as well, 110 extra rows. [E46: "run_20261218_2000 | 220 | 110"]
- Earlier 2026-12-18 runs (08:00, 12:00, 16:00) have zero extra rows. [E32: "run_20261218_1600 | 127 | 0"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | If the source returned each booking twice in the 20:00 fetch, the 12-17 12:00 run (which had the same ack-retry warning) should show zero duplicates, and the 20:00 run should show exactly 110 duplicated shipment_ids in stg_shipments as well. | == 110 | 110 | passed |
| P02 | S3 | If the ack failed after the first append and the retry re-appended the same fetch, then in the 12-18 20:00 run the 220 rows should contain exactly 110 IDs whose first copy has a booked_at equal to the second copy's booked_at, and the same count should hold for 2026-12-17 12:00 which had the same warning, which E39 contradicts since that run has zero duplicates. | == 0 | 0 | passed |
| P03 | S3 | If the failed ack led to a full re-append of the 20:00 fetch, every booked_at in the 20:00 run must fall inside the same 16:01 to 19:56 window as the first copies, so no row should have booked_at before 16:00. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S3
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [ ] The main rival explanation was refuted: refuted: none; still open: S0, S1, S2
- [x] The event that started it is known: origin: cloud_service
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [ ] A dependency path joins cause and symptom: gaps: ingest_shipments -> raw_shipments

## Ruled out
- S0: Shipments are duplicated, not genuinely doubled. 110 distinct IDs with identical booked_at per pair, and billed count rose from 127 to 220 with no matching change in distinct shipments.
- S2: A repeated write within one attempt was not tested directly; the log shows a single attempt with a retry, which points to the retry path rather than a repeated write.

## Missing evidence
- shipments-db fetch row count for the 20:00 window, to tell a source resend (fetch returned 220) from a loader replay (fetch returned 110)
- ingest_shipments attempt-level log showing whether the first append committed before the failed ack
- explanation of why the 12-17 12:00 retry did not duplicate rows

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
