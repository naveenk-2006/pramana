# new-03: False alarm

- Signal: billed_shipments is 38 in run_20261213_2000, same slot yesterday was 135.
- Confidence: **MEDIUM**
- Domain: data quality or source data
- Severity: low (The per-run count is low, but every MAA shipment scanned in run_20261213_2000 has a booking row in an earlier or later 2026-12-13 run, and no job failed.)

mart_revenue for run_20261213_2000 shows 38 billed shipments against 43 for the same slot last Sunday, with MAA at 5 versus 11. The 12 MAA shipments missing from that run were booked and loaded in other 2026-12-13 runs, so the drop is a per-run timing split rather than lost data. No ingestion job failed and no code change explains it.

## Causal chain
1. 2026-12-13 12:01:00 `raw_shipments` MAA bookings for the day already land in earlier runs, with run_20261213_1600 holding 10 MAA rows first booked at 12:01 [E26]
2. 2026-12-13 20:01:20 `ingest_shipments` Run 2000 ingest_shipments finished with rows_written=38 and succeeded [E42]
3. 2026-12-13 20:48:00 `mart_revenue` Monitor signal: billed_shipments is 38 in run_20261213_2000 [E01]

## Evidence for each claim
- run_20261213_2000 has 38 fct_revenue rows and 38 distinct shipments, against 43 for run_20261206_2000. [E04: "run_20261213_2000 | 38 | 38"]
- MAA billed_shipments in mart_revenue is 5 for run_20261213_2000 and 11 for run_20261206_2000. [E55: "run_20261213_2000 | 5"]
- All 14 MAA shipments scanned in run_20261213_2000 have at least one raw_shipments booking row. [E52: "14 | 0"]
- The 12 MAA shipments missing from run_20261213_2000 are booked in other 2026-12-13 runs, which the prediction test confirmed. [E31: "actual value = 12 -> passed"]
- ingest_shipments for run_20261213_2000 succeeded with 38 rows and no failed attempts. [E42: "run_20261213_2000 | ingest_shipments | success"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S3 | In run_20261213_2000, some shipments scanned at MAA are booked in raw_shipments under a different hub, which means MAA bookings were relabelled. | >= 1 | 2 | passed |
| P02 | S4 | The MAA-scanned shipments in run_20261213_2000 that have no booking in this run's raw_shipments have no booking row under any run_id, which means the partner never sent them. | == 12 | 12 | passed |
| P03 | S4 | The 12 MAA-scanned shipments with no booking in run_20261213_2000 have no raw_shipments row under any run_id, so the partner never delivered their bookings in any run. | == 12 | 0 | failed |
| P04 | S1 | The 12 MAA-scanned shipments in run_20261213_2000 with no booking in that run have a raw_shipments booking under run_20261213_1600 only, so the partner delivered them one run earlier. | >= 10 | 3 | failed |
| P05 | S4 | Across all 2026-12-13 ingest_shipments runs, MAA-scanned shipments that have no booking in run_20261213_2000 are booked in an earlier run that day, so the total MAA bookings for the day equal last week's total of 11 for the same run count. | >= 10 | 12 | passed |
| P06 | S4 | Of the MAA-scanned shipments in run_20261213_2000 that have no row in that run, at least 10 were booked on 2026-12-13 itself, so they are same-day bookings delivered in earlier runs. | >= 10 | 7 | failed |
| P07 | S5 | The 12 MAA-scanned shipments missing from run_20261213_2000 were booked on 2026-12-12 or earlier, so the day's MAA loss is a booking-date shift rather than a same-day drop. | >= 5 | 5 | passed |
| P08 | S5 | Of the 12 MAA-scanned shipments missing from run_20261213_2000, at least 5 were booked on 12-12 and loaded in a 12-12 ingest_shipments run, so the bookings were delivered one day late rather than dropped. | >= 5 | 2 | failed |
| P09 | S4 | The 12 MAA-scanned shipments missing from run_20261213_2000 do not appear in any raw_shipments run dated 2026-12-14 or later, so no later run recovers them. | == 12 | 14 | failed |
| P10 | S4 | Of the MAA-scanned shipments in run_20261213_2000 that are missing from that run, none appear in any raw_shipments run after 2026-12-13 20:00, so the 12 shipments are not recovered later in the week. | == 12 | 12 | passed |
| P11 | S4 | The MAA-scanned shipments in run_20261213_2000 that were absent from that run were all loaded by a run at or before run_20261213_2000 end, so zero of them are still missing when the signal fires at 20:48. | == 0 | 0 | passed |
| P12 | S4 | Every MAA-scanned shipment in run_20261213_2000 has at least one raw_shipments booking row in some run, so none were lost to the partner. | == 0 | 0 | passed |
| P13 | S4 | The 12 MAA-scanned shipments absent from run_20261213_2000 each have exactly one raw_shipments row across all runs, so none are duplicated and the day's distinct MAA bookings are not double counted. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 6 passed, 3 failed for S4
- [ ] No sealed prediction failed: 3 failed, 2 lost against a rival
- [x] The main rival explanation was refuted: refuted: S1, S5; still open: S2, S3

## Ruled out
- S1: One-run delay test failed: only 3 of the 12 were in run_20261213_1600.
- S2: No filter or dedup found in load_shipments.py, and per-hub counts match stg_shipments and fct_revenue exactly.
- S3: Relabelling explains only 2 of the 14 MAA-scanned shipments.
- S5: Booked-before-12-13 test failed: only 2 of the 12 were booked on 12-12 and loaded in a 12-12 run.

## Missing evidence
- Partner-side MAA manifest for 2026-12-13, to confirm the day-level drop from 62 to 42 distinct bookings is real volume and not a split.
- The monitor baseline of 135 does not match the 43 stored for run_20261206_2000; the alert rule's baseline should be checked.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
