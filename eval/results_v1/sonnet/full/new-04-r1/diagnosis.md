# new-04: Real incident

- Signal: Finance reports that revenue looks low since a few days. run_20261208_1200 has revenue_inr 39059, one week earlier 106207.
- Confidence: **HIGH**
- Domain: data quality or source data
- Severity: high (Finance-facing revenue has been understated in every run since run_20261207_1600, and no error or alert was raised. EXPRESS revenue per kg is about 1 INR against a normal 95-106 INR.)

The partner rates API started returning EXPRESS inr_per_kg values of 1.08-1.21 instead of 95.0-106.4 from run_20261207_1600. fct_revenue multiplies weight_kg by this rate, so mart_revenue is understated while shipment counts stay normal. FREIGHT and STANDARD rates, the SQL logic, and the ingestion code and config did not change.

## Root cause
The partner API /v2/rates feed, loaded by ingest_rates, delivered EXPRESS inr_per_kg values of 1.08-1.21 instead of 95.0-106.4 from run_20261207_1600. FREIGHT and STANDARD were unchanged. No commit touched ingestion code or config in the window.

Component: `raw_rates`, time: 2026-12-07 16:01:50 UTC

## Causal chain
1. 2026-12-07 16:01:50 `ingest_rates` The ingest_rates run for run_20261207_1600 pulled /v2/rates from the partner API and logged no errors, while the feed carried abnormally low EXPRESS rates. [E16]
2. 2026-12-07 16:02:53 `raw_rates` raw_rates EXPRESS rates dropped from the 95.0-106.4 range to 1.08-1.21 starting with run_20261207_1600. [E22]
3. 2026-12-07 16:09:00 `fct_revenue` The join and multiplication in fct_revenue propagated the bad rate, and revenue per kg fell from 61.69 to 30.84 in run_20261207_1600. [E13]
4. 2026-12-08 12:10:43 `mart_revenue` mart_revenue for run_20261208_1200 shows revenue of 39059, which is the low figure Finance reported. [E07]

## Evidence for each claim
- EXPRESS rates in raw_rates fell from a range of 95.0-106.4 to 1.08-1.21 exactly at run_20261207_1600 and stayed low in every later run. [E22: "run_20261207_1600 | 1.08 | 1.21"]
- Only EXPRESS rates changed. FREIGHT and STANDARD rates are identical before and after, so the problem is not a general rates outage. [E15: "FREIGHT | BLR | 31.0 | 31.0 | 1.0"]
- In run_20261208_1200, EXPRESS revenue per kg in fct_revenue is about 1.1595 INR, while non-EXPRESS revenue per kg is about 42.0795, which is normal. The revenue formula and join therefore work correctly on good rates. [E17, E18: "1.1595545785639956"]
- The only fct_revenue.sql commit on 2026-12-07 (a672afb) added a comment line and did not change logic. [E11: "+-- reviewed 26"]
- No commit touched ingestion code or config/jobs.yaml in the window just before the rate drop, so the change did not come from our side. [E24: "actual value = 0"]
- Shipment volume is normal for run_20261208_1200: 120 rows in raw, staging and fct, so the revenue drop is caused by the rate and not by lost shipments. [E09: "fct | run_20261208_1200 | 120"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | In run_20261208_1200, EXPRESS revenue per kg in fct_revenue is below 2 INR/kg, because the rates feed delivered near-zero EXPRESS rates | < 2 | 1.1595545785639956 | passed |
| P02 | S1 | In run_20261208_1200, non-EXPRESS revenue per kg is unchanged and stays within the normal 30 to 55 INR/kg band, so the revenue SQL and join are not at fault | between [30, 55] | 42.0795121844655 | passed |
| P03 | S1 | No commit between 2026-12-07 12:00 and 2026-12-07 16:00 touched ingestion code or config/jobs.yaml, so the EXPRESS rate drop came from the partner feed and not from our ingestion | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 3 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: source_data
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: The a672afb diff only adds a '-- reviewed 26' comment. Non-EXPRESS revenue per kg is normal and only EXPRESS is affected, so the failure sits in the input rates and not in the SQL.
- S0: Revenue per kg has been far lower since run_20261207_1600 and the rates are wrong at the raw layer, so this is not normal behaviour.

## Missing evidence
- The raw partner API response or any partner change notice, to confirm whether the EXPRESS rate change was a unit or scale error on their side
- Validation or alert rules on raw_rates that would have caught a sudden drop in EXPRESS rates
- Cause of the separate volume dips on 11-29 and 12-06, which are not explained here

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
