# new-04: Real incident

- Signal: Finance reports that revenue looks low since a few days. run_20261208_1200 has revenue_inr 39059, one week earlier 106207.
- Confidence: **HIGH**
- Domain: data quality or source data
- Severity: high (Reported revenue is understated by more than half in every run since run_20261207_1600, and finance is reading it. Shipment counts are correct, so the error is silent.)

Since run_20261207_1600 the partner /v2/rates feed delivers EXPRESS inr_per_kg values about 88 times lower than before (BLR went from 95.0 to 1.0795). STANDARD and FREIGHT rates are unchanged. Our loader and SQL are unchanged and error-free, so fct_revenue and mart_revenue multiply weights by the wrong rates and revenue is understated.

## Root cause
The partner /v2/rates feed started sending EXPRESS inr_per_kg values at about 1/88 of the previous level, in every zone, from run_20261207_1600. For example BLR changed from 95.0 to 1.0795. STANDARD and FREIGHT were unchanged.

Component: `raw_rates`, time: 2026-12-07 16:01:50 UTC

## Causal chain
1. 2026-12-07 16:01:50 `ingest_rates` The 16:00 run pulled /v2/rates and finished normally with 15 rows. Nothing on our side changed, and the values it loaded were different. [E15]
2. 2026-12-07 16:02:53 `raw_rates` From run_20261207_1600 the average rate across the 15 rows fell from 61.48 to 28.29. This comes from the EXPRESS rows only. [E09, E11]
3. 2026-12-08 12:48:00 `mart_revenue` Revenue is understated because fct_revenue multiplies weight_kg by the low rates. Finance noticed run_20261208_1200 at 39059 against 106207 a week earlier. [E01]

## Evidence for each claim
- EXPRESS rates in raw_rates dropped by a large constant factor. In zone BLR the rate went from 95.0 to 1.0795. STANDARD and FREIGHT rates are identical before and after. [E11: "EXPRESS | BLR | True | 1.0795"]
- The average rate per run fell from 61.48 to 28.29 starting exactly at run_20261207_1600. [E09: "28.294766666666668"]
- The drop is one scaling factor. The old/new EXPRESS ratio differs across zones by only about 0.004, which fits a unit or currency change at the source and not a partial or noisy fault. [E21: "0.004367068336080138"]
- Shipment volumes are intact. For run_20261208_1200, raw_shipments, stg_shipments and fct_revenue all hold 120 rows, so the loss is in rate values and not in row counts. [E08: "run_20261208_1200 | 120 | 120 | 120"]
- The ingest_rates loader behaved normally after the change. There were no warnings or errors and no unexpected messages since 2026-12-07 16:00, so only the values from the source changed. [E22: "actual value = 0 -> passed"]
- mart_revenue for run_20261208_1200 is 39059.09 on 120 shipments, against 106207.12 on 135 shipments for run_20261201_1200. [E07, E03: "run_20261208_1200 | 39059.09353599999 | 120"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | In fct_revenue, from run_20261207_1600 onward, no EXPRESS row has an effective rate above 10 INR/kg, because the low EXPRESS rates came in from raw_rates. | == 0 | 0 | passed |
| P02 | S1 | STANDARD and FREIGHT rows in fct_revenue keep the same average effective rate before and after run_20261207_1600, so only EXPRESS is affected. | < 1 | 0.3346219049908896 | passed |
| P03 | S3 | From run_20261122_0000 onward, every EXPRESS row in raw_rates is a clean step: under 2 INR/kg from run_20261207_1600 and over 90 before it, with no mixed or partial runs. | == 0 | 0 | passed |
| P04 | S3 | The drop is one constant scaling factor, a unit or currency change: the old/new EXPRESS rate ratio is the same (about 88) in every zone. | < 0.1 | 0.004367068336080138 | passed |
| P05 | S3 | Since run_20261207_1600 every ingest_rates run still wrote 15 rows with no errors, so the loader behaved normally and only the values from the source changed. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 3 passed, 0 failed for S3
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0, S1
- [x] The event that started it is known: origin: source_data
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: Commit a672afb only appends a comment line to fct_revenue.sql. The low effective EXPRESS rates are already present in raw_rates, and fct_revenue has no EXPRESS rows above 10 INR/kg after the change (P01 passed, S2 failed).
- S0: Revenue is wrong for every run since run_20261207_1600. Rates for one service fell by a large constant factor, which is not normal variation.
- S1: S1 only says the lower rates came from raw_rates. S3 explains why: the source feed itself changed the EXPRESS values. Our loader, config and SQL show no change.

## Missing evidence
- Partner API release notes or a response sample showing why EXPRESS rates changed (unit, currency or scale)
- Raw HTTP payloads for /v2/rates before and after 2026-12-07 16:00
- Confirmation from the partner of the intended EXPRESS rate values

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
