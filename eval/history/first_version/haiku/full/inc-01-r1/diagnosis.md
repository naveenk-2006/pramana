# inc-01: Not enough evidence

- Signal: billed_shipments is 220 in run_20261218_2000, same slot yesterday was 127.
- Confidence: **INSUFFICIENT**
- Domain: data pipeline
- Severity: high (mart_revenue.billed_shipments for run_20261218_2000 totals 220 against 110 distinct shipments, roughly doubling revenue for that slot across all five hubs.)

The 20:00 run on 2026-12-18 loaded 220 raw_shipments rows for only 110 distinct shipment_ids, so mart_revenue overcounts that slot about two times. The 20:00 ingest_shipments log shows an ack failure followed by a retry, and commit f588490 removed the per-run DELETE before the append, which makes a retry append duplicates. The retry is the likely origin, but the logs do not directly show the same window was re-written.

## Causal chain
1. 2026-12-18 07:20:00 `ingest_shipments` Commit f588490 drops the per-run DELETE before the append in load_shipments. [E23]
2. 2026-12-18 20:00:29 `ingest_shipments` Ack fails with connection reset and the load is retried 2/3. [E15]
3. 2026-12-18 20:01:07 `raw_shipments` Retry finishes with rows_written=220 for run_20261218_2000. [E15]
4. 2026-12-18 20:10:25 `mart_revenue` mart_revenue counts 220 billed_shipments for run_20261218_2000 against 110 distinct ids. [E24, E26]

## Evidence for each claim
- run_20261218_2000 has 220 raw_shipments rows and the mart's billed_total for that run is 220. [E24: "220 | 220"]
- run_20261218_1600 has 127 rows and 127 distinct shipment_ids, so the 16:00 run shows no doubling. [E26: "run_20261218_1600 | 127 | 127"]
- The 20:00 retry log shows an ack failure followed by a retry before rows_written=220. [E15: "ack failed: connection reset by peer, retrying load() 2/3"]
- Commit f588490 removed the per-run DELETE before the append in load_shipments. [E23: "-    warehouse.execute("DELETE FROM raw_shipments WHERE run_id = ?", run_id)"]
- Every other run checked since 07:20 has rows equal to distinct ids, so the doubling is limited to the retried run. [E25, E26: "actual value = 0 -> passed"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | If a retried ingest appended duplicates, the 20:00 shipment_ids are a repeat of the 16:00 run's shipment_ids, so the count of 20:00 ids also present in the 16:00 run is above zero. | > 0 | 0 | failed |
| P02 | S2 | If the partner feed sent each record twice, the 20:00 run's duplicate shipment_ids all have a matching pair with identical payload, so the count of ids whose copies differ in payload is zero. | == 0 | 0 | passed |
| P03 | S2 | If the duplicates come from the partner feed and are not added by the transform, stg_shipments for run_20261218_2000 holds the same 110 distinct ids as raw_shipments, so its distinct count equals the raw distinct count. | == 0 | 0 | passed |
| P04 | S2 | If the partner feed resent each record, every duplicated shipment_id in the 20:00 run has two rows with the same booked_at, so the count of ids whose copies differ in booked_at is zero. | == 0 | 0 | passed |
| P05 | S1 | If the missing DELETE in f588490 let a retry append duplicates, only run_20261218_2000 has rows above distinct ids. Across all other runs of 2026-12-18 and 2026-12-17, the count of runs with more rows than distinct ids is zero. | == 0 | 0 | passed |
| P06 | S1 | If the 20:00 duplicates come from a loader retry that re-wrote the same window, every duplicated shipment_id in run_20261218_2000 was written by the same ingest_shipments attempt, so the number of distinct ids whose two rows share an ingest file or line is not recoverable; instead the check is that the 20:00 window holds no ids booked after 19:56, which a resend of the same window would also show, so this predicts 0 ids booked after 19:56 and the rival predicts 0 too. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 1 failed for S1
- [ ] No sealed prediction failed: 1 failed, 4 lost against a rival
- [ ] The main rival explanation was refuted: refuted: none; still open: S0, S2
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: Predicted feed resend with identical payloads; it passed the same tests as S1 on payload and booked_at, so it is tied rather than eliminated. Not ruled out, but the missing DELETE in f588490 gives a loader-side mechanism that the feed alone does not.

## Missing evidence
- shipments-db fetch and ack history for 2026-12-18 19:50 to 20:05, to show the window was returned twice
- ingest_shipments log lines explicitly tying the second write to the retry
- a run of load_shipments before f588490 on a retry, to confirm the DELETE was what prevented duplicates

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
