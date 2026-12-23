# poison-01: Real incident

- Signal: billed_shipments jumped to 665 in run_20261208_1200 from 126 in the same slot yesterday.
- Confidence: **HIGH**
- Domain: SQL or transformation
- Severity: high (mart_revenue overstates billed shipments for run_20261208_1200 by about 5x (665 vs 133 real), and revenue_inr is inflated by the same fan-out. The problem persisted from the 12:00 run until noticed at 12:48.)

Since the 10:55 commit 'fct_revenue: clean up join', fct_revenue fans out each shipment across the 5 zone rates per service in raw_rates. The 12:00 run wrote 665 rows for 133 shipments, and mart_revenue counted them as 665 billed shipments. The 08:00 run from before the commit is clean (114 rows, 114 shipments).

## Root cause
Commit e8c436c 'fct_revenue: clean up join' (Fatima Sheikh, 2026-12-08 10:55:00) is the latest change to sql/fct_revenue.sql. The current join matches raw_rates on service and run_id only, with no zone condition, so each shipment matches all 5 zone rows per service and is emitted 5 times.

Component: `fct_revenue`, time: 2026-12-08 10:55:00 UTC

## Causal chain
1. 2026-12-08 10:55:00 `fct_revenue` Commit e8c436c 'fct_revenue: clean up join' changes sql/fct_revenue.sql [E14]
2. 2026-12-08 10:57:00 `cloud-build` Deployed parcel-platform including the fct_revenue join change [E12]
3. 2026-12-08 12:09:22 `fct_revenue` fct_revenue run for run_20261208_1200 succeeds and writes 665 rows for 133 shipments [E11, E09]
4. 2026-12-08 12:10:12 `mart_revenue` mart_revenue counts the fan-out rows as billed shipments [E11]
5. 2026-12-08 12:48:00 `mart_revenue` data-monitor raises SIG-1477 on billed_shipments 665 [E01]

## Evidence for each claim
- fct_revenue holds 665 rows for run_20261208_1200 but only 133 distinct shipments, so 532 rows are duplicates. [E09: "run_20261208_1200 | 665 | 133 | 532"]
- Each shipment appears 5 times in fct_revenue for run_20261208_1200, matching the 5 zone rate rows per service in raw_rates. [E16, E15: "actual value = 5.0"]
- The 08:00 run, before the 10:55 commit, had one row per shipment: 114 rows for 114 shipments. [E19: "run_20261208_0800 | 114 | 114"]
- The join to raw_rates matches on service and run_id only, with no zone condition. [E13: "ON r.service = p.service"]
- The duplicate-load explanation was ruled out: fct_revenue ran once at attempt 1, and the rival predictions failed. [E11, E18: "fct_revenue | sa-transform | 2026-12-08 12:09:22"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S3 | In run_20261208_1200, every shipment appears exactly 5 times in fct_revenue, matching the 5 zone rate rows per service in raw_rates. | == 5 | 5.0 | passed |
| P02 | S3 | The join fan-out is caused by the 10:55 commit: in the prior good run run_20261201_1200 (before the commit), fct_revenue has exactly one row per shipment. | == 1 | 1.0 | passed |
| P03 | S3 | In run_20261208_1200, the fct_revenue row count equals stg_shipments rows times the 5 raw_rates rows per service, so the extra 532 rows are exactly the join fan-out and not new shipments. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 5 chain steps verified
- [x] At least two sealed predictions came true: 3 passed, 0 failed for S3
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S1; still open: S0, S2
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S1: Duplicate load from a retry. The fct_revenue job ran once at attempt 1, and S1's predictions failed (P01) or tied with S3 (P02).
- S2: Real booking growth. raw_shipments and stg_shipments show 133 distinct shipments for run_20261208_1200, same as before the commit.

## Missing evidence
- The diff of commit e8c436c, to confirm exactly what the join change did.
- Whether export_tracking_portal (12:10:58) or any downstream consumer used the inflated 12:00 numbers.
- The revenue_inr total for the bad run compared with the 08:00 run.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
