# new-04: Not enough evidence

- Signal: Finance reports that revenue looks low since a few days. run_20261208_1200 has revenue_inr 39059, one week earlier 106207.
- Confidence: **INSUFFICIENT**
- Domain: data quality or source data
- Severity: high (Revenue for run_20261208_1200 is 39059 against 106207 one week earlier, and billed shipments were low for every run from 2026-12-06 04:00 onward.)

Shipment bookings and scans for 2026-12-06 arrived at a much lower volume than usual, starting with run_20261206_0400. The ingest tasks logged success with row counts that match what was stored, and nothing on our side changed to explain the drop. Revenue for the affected runs is understated until the source volume is confirmed or the missing rows are re-pulled.

## Lead, not proven
Shipments and scans for 2026-12-06 arrived thin from the source; run_20261206_0400 wrote 25 shipment rows against 122 in run_20261206_0000

## Causal chain
1. 2026-12-06 04:01:05 `load_shipments` ingest_shipments for run_20261206_0400 finished with 25 rows, down from 122 in the previous run [E55, E54]
2. 2026-12-06 04:01:05 `raw_scans` Scans for run_20261206_0400 dropped to 36 against about 200 in the previous run, in the same run [E29]
3. 2026-12-08 12:48:00 `mart_revenue` Finance sees revenue_inr 39059 for run_20261208_1200 against 106207 a week earlier [E01]

## Evidence for each claim
- The ingest tasks for the affected runs reported success, and their rows_written matched the stored rows [E54: "ingest_shipments | 1 | success | 25"]
- Commits 6917c6c and 108c87b only added comment lines, so they cannot change row counts [E20, E21: "+# todo 10: add metrics"]
- Revenue for run_20261208_1200 is 39059, against 106207 for the run a week earlier [E01: "revenue_inr 39059"]
- Shipment rows for run_20261206_0400 were 25, against 122 for run_20261206_0000 [E23: "run_20261206_0400 | 25 | 25"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | If the shipment pull is truncated from run_20261206_0400 on, raw_shipments rows for run_20261206_0400 hold only a fraction of the bookings that run_20261206_0000 held for the same booking window | < 50 | 25 | passed |
| P02 | S4 | If the shipment pull from shipments-db was capped at a fixed batch size starting run_20261206_0400, every run from that point to run_20261207_0400 has the same row count, close to 25 to 43, and no run in that span exceeds 50 rows | == 0 | 0 | passed |
| P03 | S5 | If the shipment cut comes from the source side at run_20261206_0400, raw_scans for the same run also drop below 100 rows total, because both pulls share the same partner window | < 100 | 36 | passed |
| P04 | S5 | If the shared cut is a source-side window problem, the shipments loader and the scan loader have the same per-run row count ratio: run_20261206_0400 holds under 25 percent of run_20261206_0000 for both raw_shipments and raw_scans | < 25 | 20.5 | passed |
| P05 | S6 | If the source window cut is shared, the last booked_at in raw_shipments for run_20261206_0400 is about 03:53 and the window ends before the 04:00 run start, so no booking after 2026-12-06 04:00 UTC reaches run_20261206_0400 or later runs in that day | == 0 | 0 | passed |
| P06 | S7 | If bookings are lost only because the window ends at a fixed clock time, the number of raw_shipments rows with booked_at between 2026-12-06 04:00 and 2026-12-07 00:00 is zero in every run except the late ones, while the rows for the same booking span in the 2026-12-06 04:00 to 2026-12-07 00:00 range are more than 100 in total | > 100 | 210 | passed |
| P07 | S8 | If the shipment cut is a fixed-window loss confined to 2026-12-06 04:00 to 2026-12-07 04:00, then the number of raw_shipments rows with booked_at on 2026-12-06 that appear in run_20261207_0400 or later is zero, and bookings for 2026-12-06 are lost rather than shifted | == 0 | 0 | passed |
| P08 | S8 | If the 2026-12-06 04:00 to 2026-12-07 00:00 bookings were lost at the source window rather than the loader, then the total number of raw_shipments rows with booked_at between 2026-12-06 04:00 and 2026-12-07 00:00 is below 250, since the normal daily count is about 600 and the hole covers only part of that day | < 250 | 210 | passed (not counted) |
| P09 | S8 | If the shipment cut comes from the source window and not from our loader, raw_scans rows with scanned_at between 2026-12-06 04:00 and 2026-12-07 00:00 are also below 150 in total, while the same span on 2026-12-05 holds more than 300 rows | < 150 | 335 | failed |
| P10 | S10 | If the drop is a source-side volume drop for the whole day of 2026-12-06 rather than a window cut, the raw_scans row count for scanned_at on 2026-12-06 is below 40 percent of the count for 2026-12-05 across the full day | < 40 | 33.1 | passed |
| P11 | S10 | If the source sent fewer scans on 2026-12-06, the scan_id values for that day form a contiguous block with no missing ids, so the id range minus the row count is zero | == 0 | 8981163152 | failed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 4 claims and 3 chain steps verified
- [ ] At least two sealed predictions came true: 1 passed, 1 failed for S10
- [ ] No sealed prediction failed: 1 failed, 1 lost against a rival
- [x] The main rival explanation was refuted: refuted: S1, S2, S4, S5, S6, S7, S8; still open: S0, S3, S9, S11, S12
- [x] The event that started it is known: origin: source_data
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [ ] A dependency path joins cause and symptom: gaps: load_shipments -> raw_scans, raw_scans -> mart_revenue

## Ruled out
- S2: load_shipments does one fetch per run with no paging, so a partner pagination change does not explain the drop.
- S4: Scan count for run_20261206_0400 was 36, which contradicts the cap prediction. P03 for S5 actual value = 36, rival S4 failed.
- S7: Its booked_at test was contradicted by a later prediction: P07 rival S7 failed.
- S8: Its scan-count prediction failed: P09 for S8 actual value = 335, failed.

## Missing evidence
- The source's own booking and scan counts for 2026-12-06 (shipments-db and landing bucket), to confirm the source sent fewer rows
- Shipments-db and landing-bucket logs for the 2026-12-06 04:00 window
- Per-hub revenue-per-shipment check, which failed to run because of a format error, to confirm pricing is normal
- Whether the 2026-12-06 bookings were ever re-sent by the source
- Cause of the partial recovery from run_20261207_0800 onward
- check not met: At least two sealed predictions came true
- check not met: No sealed prediction failed
- check not met: A dependency path joins cause and symptom

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
