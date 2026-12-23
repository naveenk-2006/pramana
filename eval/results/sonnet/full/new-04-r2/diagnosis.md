# new-04: Real incident

- Signal: Finance reports that revenue looks low since a few days. run_20261208_1200 has revenue_inr 39059, one week earlier 106207.
- Confidence: **HIGH**
- Domain: data quality or source data
- Severity: high (Every EXPRESS shipment billed from run_20261207_1600 onward has revenue understated by about 99%, so the finance mart is materially wrong and no job failed to flag it.)

From run_20261207_1600 the partner rates feed delivers EXPRESS inr_per_kg values scaled down by a constant factor (ratio about 0.011363), while STANDARD and FREIGHT are unchanged. fct_revenue multiplies weight by these rates, so EXPRESS revenue collapses and mart_revenue falls. All jobs report success, and the only recent code commits add comment lines, so nothing on our side changed.

## Root cause
The partner /v2/rates feed began sending EXPRESS inr_per_kg values scaled by about 0.011363 (for example EXPRESS/BLR 95.0 -> 1.0795) in the run_20261207_1600 load. STANDARD and FREIGHT rates were unchanged.

Component: `raw_rates`, time: 2026-12-07 16:01:50 UTC

## Causal chain
1. 2026-12-07 16:01:50 `raw_rates` The ingest_rates run for run_20261207_1600 loaded EXPRESS rates averaging 1.1443 instead of 100.7, with the same page count and no errors. [E15, E23]
2. 2026-12-07 16:02:53 `fct_revenue` fct_revenue computes revenue as weight times the joined rate, so EXPRESS revenue per kg fell to 1.1488333333333318 for runs from 16:00 onward. [E20, E25, E17]
3. 2026-12-08 12:48:00 `mart_revenue` mart_revenue, built from fct_revenue, shows the low revenue and finance raised the signal. [E01, E24]

## Evidence for each claim
- The average of all raw_rates inr_per_kg values fell from 61.480000000000004 in run_20261207_1200 to 28.294766666666668 in run_20261207_1600, and has stayed there. [E12: "run_20261207_1600 | 15 | 28.294766666666668"]
- Only the EXPRESS rates changed, all by the same ratio, for example BLR 95.0 -> 1.0795 (ratio 0.01136315789473684). STANDARD and FREIGHT ratios are exactly 1.0. [E14: "EXPRESS | BLR | 95.0 | 1.0795 | 0.01136315789473684"]
- The EXPRESS average rate was 100.7 through run_20261207_1200 and 1.1443 from run_20261207_1600, with the non-EXPRESS average steady at 41.870000000000005. The step happens at a single run boundary. [E23: "run_20261207_1600 | 1.1443 | 41.870000000000005"]
- EXPRESS revenue per kg in fct_revenue after the change averages 1.1488333333333318 INR/kg, while STANDARD and FREIGHT average 42.42604118993141 INR/kg. [E17, E18: "actual value = 1.1488333333333318"]
- No code change explains it. Commit a672afb to fct_revenue.sql only added a comment line, and the revenue formula is a plain weight times rate join. [E11, E20: "-- reviewed 26"]
- The rates ingest ran normally before and after the change, with the same page counts. All job states are success, so nothing signalled the bad values. [E15, E05: "GET /v2/rates total_rows=4200 size=500 pages=9"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S2 | The average inr_per_kg in raw_rates for all runs from run_20261207_1600 onward is far below the 61.48 seen in earlier runs. | < 35 | 28.294766666666668 | passed |
| P02 | S2 | EXPRESS revenue per kg in fct_revenue from run_20261207_1600 onward is about 1 to 2 INR/kg, versus roughly 100 INR/kg before, so the rate feed values are what changed. | < 3 | 1.1488333333333318 | passed |
| P03 | S2 | STANDARD and FREIGHT revenue per kg is unchanged after run_20261207_1600, so only the EXPRESS rates were affected. | between [30, 60] | 42.42604118993141 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 3 passed, 0 failed for S2
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S1; still open: S0
- [x] The event that started it is known: origin: source_data
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S1: The a672afb change and the other recent fct_revenue.sql commits only append comment lines. The formula is unchanged, and STANDARD and FREIGHT revenue per kg stayed normal, so the S1 expected values failed while the S2 tests passed.
- S0: The data is wrong, not a false alarm: EXPRESS revenue per kg is about 1.1 against roughly 100 before, and mart_revenue is low on every run since run_20261207_1600.

## Missing evidence
- The partner API's own change log or notice, to explain why EXPRESS rates changed (a unit or currency change, or a bad rate card).
- The raw API response, to confirm the values are sent that way and are not altered during ingest.
- Which raw_rates value is correct for EXPRESS going forward.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
