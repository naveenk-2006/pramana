# inc-04: Real incident

- Signal: revenue_inr is 23010652 in run_20261209_1600, same slot yesterday was 100830.
- Confidence: **MEDIUM**
- Domain: data quality or source data
- Severity: high (DEL revenue_inr in mart_revenue is about 1,500x the prior Wednesday level in run_20261209_1600 (22,934,422.9 vs 14,538.29 on 2026-12-02), and the heavy weights also appear in the 1200 run and in fct_revenue.)

From the 08:03 booking on 2026-12-09, DEL shipment weights arrive in the thousands of kg (e.g. 4540.0 and 23640.0), with 27 of 28 DEL rows above 1000 kg in run_20261209_1600. These weights pass unchanged through fct_revenue into mart_revenue, pushing DEL revenue_inr to 22,934,422.9 while the other hubs stay normal. The DEL source should be checked for a unit change, and the affected rows corrected before revenue is billed.

## Root cause
DEL shipment weight_kg values above 1000 start appearing, e.g. shipment 7429514 at 4540.0 kg; no code or config change in the repo explains this, so the source feed is the likely origin

Component: `raw_shipments`, time: 2026-12-09 08:03:00 UTC

## Causal chain
1. 2026-12-09 08:03:00 `raw_shipments` First DEL booking with weight_kg above 1000 (4540.0) is loaded; later rows reach 23640.0 [E32]
2. 2026-12-09 12:00:20 `raw_shipments` ingest_shipments run 1200 loads 17 heavy DEL rows into raw_shipments [E23, E14]
3. 2026-12-09 12:09:44 `fct_revenue` fct_revenue multiplies the unchanged heavy weights by the kg rate [E09]
4. 2026-12-09 16:10:39 `mart_revenue` mart_revenue sums DEL to 22,934,422.9 in run_20261209_1600 while other hubs stay near 20k [E03]

## Evidence for each claim
- DEL revenue_inr in run_20261209_1600 is 22,934,422.9 against 14,538.29 in the 2026-12-02 run. [E03: "run_20261209_1600 | DEL | 28 | 22934422.9"]
- 27 of 28 DEL rows in run_20261209_1600 exceed 1000 kg, with an average of 12857.5 kg versus 11.9 kg on 2026-12-02. [E08, E10: "run_20261209_1600 | DEL | 28 | 12857.5 | 23640.0 | 27"]
- No other hub has any shipment weight above 1000 kg in any run, so the fault is confined to DEL. [E34: "DEL | 44 | 2026-12-09 08:03:00"]
- The first DEL row above 1000 kg is booked at 2026-12-09 08:03:00, and no DEL row above 1000 kg exists before 08:00 that day. [E31, E33: "2026-12-09 08:03:00"]
- Dividing by 1000 does not bring all DEL rows into the normal band (only 23 of 28 fit), so this is not a clean gram conversion. [E18: "actual value = 23"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S3 | Heavy DEL shipments in run_20261209_1200 are all from one source feed, so no other hub has any heavy rows. | == 0 | 0 | passed |
| P02 | S5 | If the heavy DEL weights in run_20261209_1600 are grams, dividing them by 1000 puts all 28 DEL rows in the normal 5 to 40 kg band. | == 28 | 23 | failed |
| P03 | S6 | In run_20261209_1600, every DEL row above 1000 has a weight that is a whole multiple of 10 grams, which fits a gram-denominated feed rather than real kg values. | == 27 | 27 | passed |
| P04 | S6 | The DEL heavy-row pattern first appears in run_20261209_1200; no DEL row above 1000 kg exists in any run before that, including the 0800 run on the same day. | == 0 | 0 | passed |
| P05 | S6 | Heavy DEL shipments in run_20261209_1200 were booked in the same window as the non-heavy DEL rows, so the unit change is not tied to a booking time range. | == 0 | 10 | failed |
| P06 | S6 | Among DEL rows booked before 2026-12-09 08:00, none has a weight above 1000 kg, so the heavy values begin with bookings on 2026-12-09 morning. | == 0 | 0 | passed |
| P07 | S6 | Across all runs, the only hub with any shipment weight above 1000 kg is DEL, so the unit problem is confined to the DEL feed and not a global ingest change. | == 1 | 1 | passed |
| P08 | S6 | The DEL shipment with the earliest heavy weight in run_20261209_1200 has weight_kg exactly 4540.0, so the first heavy row is 4540 kg and not a round multiple of 1000. | == 1 | 1 | passed |
| P09 | S6 | Among DEL rows in run_20261209_1600 with weight above 1000 kg, exactly 27 are whole multiples of 10 grams-like values, so the heavy set is internally consistent. | == 27 | 27 | passed (not counted) |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 5 passed, 1 failed for S6
- [ ] No sealed prediction failed: 1 failed, 1 lost against a rival
- [x] The main rival explanation was refuted: refuted: S4, S5; still open: S0, S1, S2, S3
- [x] The event that started it is known: origin: source_data
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S4: Genuine volume rival: P01, P03, P04 and P06 showed the heavy rows are DEL-only, booked from 08:03, and whole multiples of 10, which real shipments would not produce.
- S5: Pure grams hypothesis failed on P02: only 23 of 28 rows land in the 5 to 40 kg band after dividing by 1000.
- S1: Rate table is normal (EXPRESS DEL 97.85 INR/kg in E07), so rates do not explain the inflation.
- S2: raw_shipments weights match fct_revenue exactly (E09), so the problem is upstream of the rate join.

## Missing evidence
- Shipments-db or DEL partner change log for about 08:00 on 2026-12-09
- Confirmation from the DEL source of its weight unit
- Raw source payload for shipment 7429514 to confirm the unit

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
