# new-03: Not enough evidence

- Signal: billed_shipments is 38 in run_20261213_2000, same slot yesterday was 135.
- Confidence: **INSUFFICIENT**
- Domain: data pipeline
- Severity: medium (billed_shipments for run_20261213_2000 is 38 against 43 on 2026-12-06, but the run loaded and carried every row it received and the signal's baseline of 135 does not match the data. Whether shipments-db bookings after about 16:00 were lost before the run is not shown.)

The 2026-12-13 20:00 run wrote 38 rows from shipments-db, which matches raw_shipments, stg_shipments, fct_revenue and mart_revenue. Bookings in the 16:00 to 20:00 window are low on both Sundays 2026-12-06 and 2026-12-13 but normal on 2026-11-29, so the pattern looks like a late-window effect. No change, config bound or log line explains it, so the cause is undetermined and the signal's 135 baseline does not match the data (43 on 2026-12-06).

## Causal chain
1. 2026-12-06 16:09:00 `raw_shipments` First booking loaded by run_20261206_2000; the run wrote 43 rows that day. [E26]
2. 2026-12-13 16:18:00 `raw_shipments` First booking loaded by run_20261213_2000; all 38 rows sit between 16:18 and 19:56. [E12]
3. 2026-12-13 20:01:20 `ingest_shipments` The ingest task finished with rows_written=38, the same count as raw_shipments for the run. [E08]
4. 2026-12-13 20:10:11 `mart_revenue` mart_revenue ran after fct_revenue and carried the 38 billed shipments the run had received. [E04]

## Evidence for each claim
- mart_revenue billed_shipments totals 38 for run_20261213_2000 and 43 for run_20261206_2000. [E06: "run_20261213_2000 | 38"]
- ingest_shipments wrote 38 rows on 2026-12-13, and raw_shipments holds the same 38 rows for that run. [E08, E12: "Finished, rows_written=38"]
- The 16:00 to 20:00 bookings on 2026-12-13 total 38, the full count of run_20261213_2000. [E15: "actual value = 38"]
- Whole-day bookings before 15:00 on 2026-12-13 total 137, so the source was not low across the whole day. [E18: "actual value = 137"]
- The 2026-12-06 run also wrote 43 rows through stg_shipments, so nothing downstream dropped rows that day. [E24: "Finished, rows_written=43"]
- The shipments ingest config has no window bound, only source, host, port and timeout. [E19: "source: shipments-db"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | Bookings for 2026-12-13 on the whole day are far below the Dec 1 to 12 daily average, while the 16:00 to 20:00 window of 2026-12-13 has about the same count as the same window on 2026-12-06. | == 38 | 38 | passed |
| P02 | S1 | On 2026-12-13, the bookings before 15:00 are a small fraction of a normal day, i.e. the source's daily count is low across the whole day and not only in the 16:00 to 20:00 window. | == 0 | 137 | failed |
| P03 | S5 | On 2026-12-13, rows in raw_shipments with booked_at at or after 16:00 are the only ones missing from the window, so the count from 16:00 onward on 2026-12-06 should match a normal Sunday's afternoon count of 40 or more in 2026-11-29's equivalent window. | >= 40 | 40 | passed |
| P04 | S5 | On 2026-12-06 and 2026-12-13, no raw_shipments rows have booked_at at or after 20:00:00, and the same count is zero on 2026-11-29 as well, so a fixed late cut-off would drop only bookings that come after the window end. | == 0 | 0 | passed |
| P05 | S5 | Across the Sunday window 2026-12-13 00:00 to 20:00, the bookings after 19:56 on 13 Dec should be missing, so the count of booked_at in 2026-12-13 from 19:00 to 20:00 should be the one hour the run loaded least, and 2026-11-29 for the same hour should be above 10. | > 10 | 13 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 3 passed, 0 failed for S5
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S1, S2, S4; still open: S0, S3
- [ ] The event that started it is known: origin: unknown
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [ ] A dependency path joins cause and symptom: gaps: raw_shipments -> ingest_shipments

## Ruled out
- S1: Failed P02: 137 bookings arrived before 15:00 on 2026-12-13, so the source was not low across the whole day.
- S2: Failed P01: the 16:00 to 20:00 window count equalled the loaded count, so the window did not drop rows on our side.
- S4: Failed P04 and P05 and only tied P03, so it does not separate from S5.

## Missing evidence
- shipments-db booking records for 2026-12-13 16:00 to 20:00 to test whether bookings were lost before the run
- ack logs and window bounds for the ingest_shipments task
- the run that loaded the 137 bookings before 15:00 on 2026-12-13
- the definition of the alert baseline (135) in the data monitor

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
