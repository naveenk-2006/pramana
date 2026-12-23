# new-04: Real incident

- Signal: Finance reports that revenue looks low since a few days. run_20261208_1200 has revenue_inr 39059, one week earlier 106207.
- Confidence: **HIGH**
- Domain: data quality or source data
- Severity: high (Revenue for every run from run_20261207_1600 onward is about half or less of the prior level, and EXPRESS shipments are billed at about 1/88 of their correct value. Finance is reporting it.)

Starting with run_20261207_1600, the partner rate feed delivered EXPRESS rates about 88 times lower than before (around 1.1 INR/kg instead of around 100), while FREIGHT and STANDARD stayed unchanged. Revenue for run_20261208_1200 is 39059 INR against 106207 a week earlier. Nothing on our side changed the rate values, so the source is the most likely origin, and the partner's payload should be checked.

## Root cause
EXPRESS inr_per_kg values from the partner rates feed (ingest_rates, source partner-api) dropped from about 100.7 to about 1.14 INR/kg starting at run_20261207_1600, while FREIGHT and STANDARD stayed the same.

Component: `raw_rates`, time: 2026-12-07 16:01:53 UTC

## Causal chain
1. 2026-12-07 16:01:53 `raw_rates` ingest_rates fetched the partner rates feed (4200 rows) and wrote EXPRESS rows at about 1/88 of the prior level for run_20261207_1600 [E14, E11]
2. 2026-12-08 12:10:43 `mart_revenue` mart_revenue ran on run_20261208_1200 and billed EXPRESS shipments at the low rate, producing 39059 INR in total revenue [E04, E03]

## Evidence for each claim
- EXPRESS inr_per_kg in raw_rates fell from about 100.7 to about 1.14 starting at run_20261207_1600, and every later EXPRESS row stays below 2. [E21, E18: "EXPRESS | BOM | 1.1443 | 1.1443 | 6"]
- The ratio of EXPRESS average rate in run_20261207_1200 to run_20261207_1600 is about 88. [E09: "actual value = 88.00139823472865"]
- FREIGHT and STANDARD rates in raw_rates did not change in the same runs. [E18, E21: "run_20261207_1600 | FREIGHT | 5 | 32.86"]
- Total revenue fell from 89988.6437 in run_20261207_1200 to 44213.12967000001 in run_20261207_1600, and to 39059.09353599999 in run_20261208_1200. [E03: "run_20261207_1200 | 89988.6437"]
- The fct_revenue.sql deploy at 14:03 on 2026-12-07 came about two hours before the rate drop, and the EXPRESS rate changed only in raw_rates. [E10: "Deployed parcel-platform: fct_revenue.sql: follow-up from standup"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | The average EXPRESS rate in run_20261207_1200 divided by the average EXPRESS rate in run_20261207_1600 is about 88, so the source values were scaled down by a fixed factor. | between [87, 89] | 88.00139823472865 | passed |
| P02 | S1 | Every EXPRESS raw_rates row from run_20261207_1600 through run_20261208_1200 is below 2, while no FREIGHT or STANDARD row in the same runs is below 20. | == 0 | 0 | passed |
| P03 | S1 | EXPRESS rows in raw_rates before run_20261207_1600 all have inr_per_kg above 50, so the drop begins at exactly run_20261207_1600 and not earlier. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 2 chain steps verified
- [x] At least two sealed predictions came true: 3 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: source_data
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: S2 predicted that the EXPRESS ratio is about 1 (0.99 to 1.01). The actual ratio was 88.00139823472865, so S2 failed. The fct_revenue SQL change cannot explain a drop in the rate source itself.

## Missing evidence
- The raw partner-api payload for run_20261207_1600 (units, currency, or field names), to confirm whether the partner changed its unit or currency
- A partner-side change record or notice for the EXPRESS rate table around 2026-12-07 16:00
- The ingest_rates log details, including any warnings or schema-change messages for that run

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
