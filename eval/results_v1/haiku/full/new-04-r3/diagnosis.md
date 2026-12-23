# new-04: Real incident

- Signal: Finance reports that revenue looks low since a few days. run_20261208_1200 has revenue_inr 39059, one week earlier 106207.
- Confidence: **HIGH**
- Domain: data quality or source data
- Severity: high (EXPRESS revenue is underbilled by about 99% in every run since 2026-12-07 16:00, which hits the finance revenue figure directly.)

Since run_20261207_1600 the partner rates feed sends EXPRESS inr_per_kg values about 88 times smaller than before, with the same ratio across all five zones. Ingestion ran normally and STANDARD and FREIGHT rates did not change, so the drop comes from the partner data, not from our code. EXPRESS revenue in run_20261208_1200 is about 534.88 INR against about 60477 a week earlier, which explains the low mart_revenue total.

## Root cause
Partner EXPRESS inr_per_kg values from run_20261207_1600 are about 88x smaller (BLR 95.0 -> 1.0795), while ingest_rates ran normally with 15 rows written; the 88x ratio fits an INR-to-USD conversion, but this is not proven.

Component: `raw_rates`, time: 2026-12-07 16:01:50 UTC

## Causal chain
1. 2026-12-07 16:01:50 `raw_rates` ingest_rates (sa-partner) starts for run_20261207_1600 and succeeds with 15 rows written. [E19]
2. 2026-12-07 16:02:53 `raw_rates` Partner rates ingestion finishes with rows_written=15 after GET /v2/rates total_rows=4200. [E29]
3. 2026-12-07 16:02:53 `raw_rates` Stored EXPRESS rates for run_20261207_1600 are about 88x lower than the prior run (BLR 1.0795 vs 95.0). [E16]
4. 2026-12-08 12:10:43 `mart_revenue` mart_revenue run for run_20261208_1200 writes low revenue from the low EXPRESS rates, with 39 EXPRESS shipments totalling 534.8793359999999 INR. [E04, E10]
5. 2026-12-08 12:48:00 `mart_revenue` Finance reports revenue low; run_20261208_1200 revenue_inr is 39059. [E01]

## Evidence for each claim
- From run_20261207_1600 the EXPRESS rate for every zone is about 88 times smaller than the same zone in run_20261207_1200. [E21, E27: "actual value = 5"]
- The EXPRESS rates from run_20261207_1600 onward range only from 1.0795 to 1.2091 INR/kg, while the prior run's EXPRESS rates were about 95 to 106. [E32, E16: "EXPRESS | 30 | 1.0795 | 1.2091"]
- STANDARD rates are unchanged between run_20261207_1200 and run_20261207_1600, with BLR at 48.0 in both. [E25: "run_20261207_1600 | STANDARD | BLR | 48.0"]
- EXPRESS revenue fell from 60477.35150000001 INR in run_20261201_1200 to 534.8793359999999 INR in run_20261208_1200, over 39 shipments in the bad run. [E10: "EXPRESS | run_20261208_1200 | 39 | 534.8793359999999"]
- Ingestion of rates for run_20261207_1600 succeeded normally with 15 rows written and no error in the composer log, so the bad values arrived from the partner feed. [E29: "Finished, rows_written=15"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | If the EXPRESS rate was the only problem, the EXPRESS revenue per kg in run_20261208_1200 should be near 1.16, while STANDARD and FREIGHT stay near 32-51. Revenue for EXPRESS in the bad run should be far below the good run. | between [400, 800] | 534.8793359999999 | passed |
| P02 | S1 | If the partner feed changed at the source, the number of EXPRESS rate rows for run_20261207_1600 should be 5 and all five should be below 2 INR/kg, while the rows for run_20261207_1200 are all above 90 INR/kg. | == 5 | 5 | passed |
| P03 | S3 | If EXPRESS rates were divided by about 88 at the source, every EXPRESS zone in run_20261207_1600 should be exactly 88 times smaller than the same zone in run_20261207_1200, so all 5 zones match the 88x ratio, while a generic 100x scale change would match none. | == 5 | 5 | passed |
| P04 | S3 | If the partner source switched EXPRESS to USD at run_20261207_1600, then every run from 1600 onward has EXPRESS rates below 2 INR/kg and no run before 1600 does, so the count of EXPRESS rows below 2 across runs before 2026-12-07 16:00 should be 0. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 5 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S3
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S1, S2; still open: S0
- [x] The event that started it is known: origin: source_data
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S1: The generic 100x scale hypothesis failed: the ratio is 88 in all five zones, not 100, and the prediction P03 expected 5 matches for the 88x ratio, rival S1 failed.
- S2: The unit-change rival based on the partner-api code failed its source-feed test, and partner_api.py contains no unit conversion.
- S0: Revenue for EXPRESS in the bad run is far below the good run, so the drop is real and not normal variation.

## Missing evidence
- The partner change notice or API payload showing the currency or unit field at run_20261207_1600
- Confirmation that the 88x factor is an INR-to-USD conversion (the ratio is consistent with it but not proven)
- Partner-side confirmation of when the change started and whether it is still active

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
