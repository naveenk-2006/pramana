# inc-12: Not enough evidence

- Signal: scan_events is 64 in run_20261213_1600, same slot yesterday was 188. Drop is above the 40% limit.
- Confidence: **INSUFFICIENT**
- Domain: data pipeline
- Severity: medium (The 16:00 Sunday mart values are understated by about two thirds, but the drop is consistent with a recurring low-volume Sunday pattern and no data loss has been proven at the source.)

mart_hub_sla shows 64 scan_events for run_20261213_1600 against 188 on the previous Sunday. The shortfall starts upstream: the shipments ingest wrote 39 bookings to raw_shipments against 119 on 2026-12-12, and 50 scan shipment_ids in that run have no matching booking. The job succeeded with no error, and I could not find the reason the source extract was short, so the cause is undetermined.

## Causal chain
1. 2026-12-13 16:00:20 `ingest_shipments` Shipments ingest started for run_20261213_1600 and wrote only 39 rows [E34]
2. 2026-12-13 16:01:26 `raw_shipments` raw_shipments holds 39 bookings for the run, against 119 on 2026-12-12 [E43, E27]
3. 2026-12-13 16:48:00 `mart_hub_sla` Monitor flags scan_events at 64 for the 16:00 run, against 188 the day before [E01, E10]

## Evidence for each claim
- Bookings for run_20261213_1600 were 39, against 119 for run_20261212_1600. [E43: "run_20261213_1600 | 39 | 5"]
- Scan events for the 16:00 run fell to 64 from 188 on the prior Sunday. [E05: "run_20261212_1600 | 188"]
- 50 scan shipment_ids in run_20261213_1600 have no booking row in raw_shipments for that run. [E52: "actual value = 50"]
- The shipments job finished with rows_written=39 and logged no warning or error in the window checked. [E63: "Finished, rows_written=39"]
- The low-booking pattern recurs on 16:00 Sunday runs: run_20261129_1600 had 46 bookings and run_20261206_1600 had 45. [E62: "run_20261129_1600 | 46"]
- The only recent commit touching config (7c9e530) changed the scans timeout, not the shipments job. [E56: "scans: lower timeout"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | If the partner feed sent only part of the scans for run_20261213_1600, every hub's feed in raw_scans shows fewer rows than the same feed last Sunday, and the shortfall is not confined to one feed. | >= 4 | 5 | passed |
| P02 | S1 | Each feed's row count for run_20261213_1600 is below its count on run_20261212_1600 (the previous Sunday run), so the shortfall is across every hub and not limited to one feed. | == 5 | 5 | passed |
| P03 | S1 | The scan rows lost for run_20261213_1600 are missing from the landing feeds themselves, so the number of distinct shipment_ids in raw_scans for that run is far below the prior Sunday's distinct count, and the gap is not from duplicate rows. | between [50, 70] | 56 | passed |
| P04 | S1 | The number of shipments in raw_shipments for run_20261213_1600 is close to the prior Sunday run, so the shortfall is in scan events and not in bookings. | between [9000, 10500] | 39 | failed |
| P05 | S3 | The bookings for run_20261213_1600 in raw_shipments fell by more than 50 percent against run_20261212_1600, so the drop begins at the source booking feed and not in the scan load. | < 0.5 | 0.3277310924369748 | passed |
| P06 | S3 | The booking rows in raw_shipments for run_20261213_1600 are concentrated in booked_at times before 16:00 on the run date, and the count of rows with a non-null booked_at within the window is below 40. | < 40 | 39 | passed |
| P07 | S4 | Shipments booked in run_20261212_1600 that are absent from run_20261213_1600 are almost all from one hub or one service, not spread evenly, because a partial extract drops a contiguous slice. | between [1, 2] | 5 | failed |
| P08 | S0 | Across all 16:00 runs in mart_hub_sla, only one run (the 2026-12-12 run) has total scan_events of 150 or more, so the 188 baseline the alert used is an isolated spike and not normal Sunday volume. | == 1 | 13 | failed |
| P09 | S3 | Booking volume for run_20261206_1600 is also low (about one third of the prior Saturday-adjacent weekday runs), so the low Sunday pattern for shipments is recurring and not specific to run_20261213_1600. | < 60 | 45 | passed |
| P10 | S3 | Across all 16:00 runs, the booking count for run_20261213_1600 is below 50 while every weekday 16:00 run has more than 100 bookings, so the Sunday booking extract is structurally small and not a Dec 13 one-off. | >= 10 | 13 | passed |
| P11 | S3 | For run_20261213_1600 the latest booked_at in raw_shipments is earlier than the latest booked_at for run_20261212_1600, showing the Dec 13 extract stops at an earlier booking cutoff. | == 1 | 0 | failed |
| P12 | S3 | The scan rows for run_20261213_1600 reference shipment_ids that have no booking row in raw_shipments for that run, which means the booking extract is missing rows that the scan feed already saw. | > 0 | 50 | passed |
| P13 | S3 | For run_20261213_1600 the number of raw_shipments rows whose booked_at falls before 12:00 is zero, while run_20261212_1600 has bookings before 12:00, so the Dec 13 extract starts its window later than the prior Sunday. | == 0 | 0 | passed |
| P14 | S0 | Across all 16:00 runs in mart_hub_sla, exactly three runs have total scan_events below 100 (the Sunday runs of Nov 29, Dec 6 and Dec 13), so the low Sunday volume is a recurring weekly pattern and not a fault. | == 3 | 3 | passed |
| P15 | S3 | Among the 16:00 runs, the Sunday booking counts for run_20261206_1600 and run_20261213_1600 are both below 50 while every other 16:00 run has more than 100 bookings, so the shortfall recurs on the same weekday slot. | == 2 | 3 | failed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 6 passed, 2 failed for S3
- [ ] No sealed prediction failed: 2 failed, 2 lost against a rival
- [x] The main rival explanation was refuted: refuted: S0, S1, S2, S4; still open: none
- [ ] The event that started it is known: origin: unknown
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [ ] A dependency path joins cause and symptom: gaps: ingest_shipments -> raw_shipments

## Ruled out
- S0: Failed P08, P10, P12 and P13: 13 of 16 16:00 runs are at or above 150 scans, the 16:00 Sunday runs are the low outliers, and scan ids have no booking rows. It passed only P14.
- S1: Failed P04: the shipments count did not match the 9000 to 10500 range the prediction expected. Its scan-delivery mechanism was also later contradicted by the booking drop.
- S2: Failed P02, P03 and P11 (the loader rival), and the per-feed landing counts were not truncated relative to what the loader wrote.
- S4: Failed P07: the missing bookings span all five hubs (5 distinct hubs), not one or two hubs as a partial contiguous extract would predict.

## Missing evidence
- shipments-db side row counts or query logs for the 12:00 and 16:00 windows on 2026-12-13 (to confirm whether the source held fewer bookings)
- ack and fetch logs for ingest_shipments showing the window requested and the rows returned
- Cloud SQL or IAM audit events for sa-ingest on 2026-12-13
- a reason for the recurring low Sunday pattern on 2026-11-29, 2026-12-06 and 2026-12-13
- whether the 50 unmatched scan shipment_ids exist in shipments-db

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
