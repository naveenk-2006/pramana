# inc-04: Not enough evidence

- Signal: revenue_inr is 23010652 in run_20261209_1600, same slot yesterday was 100830.
- Confidence: **INSUFFICIENT**
- Domain: data quality or source data
- Severity: high (DEL revenue for run_20261209_1600 is overstated by roughly 230x, and the inflated figure reached mart_revenue, but the cause is confined to one hub and the origin is not confirmed.)

DEL weight_kg values above 100 kg appear in raw_shipments from bookings at 08:03 on 2026-12-09 onward, and all 46 such rows are DEL. Dividing those values by 1000 in a private rebuild brings DEL revenue for run_20261209_1600 to about 58,989 INR, which points to a grams-for-kg value change at the shipments-db source. No change in code, config, audit log, or ingest logs explains it, so the origin remains unconfirmed.

## Causal chain
1. 2026-12-09 08:03:00 `raw_shipments` First DEL booking with weight_kg above 100 in the affected window [E48]
2. 2026-12-09 16:00:20 `fct_revenue` run_20261209_1600 DEL revenue computed from inflated weights, flowing from stg_shipments into fct_revenue and mart_revenue [E23, E29, E33]
3. 2026-12-09 16:48:00 `mart_revenue` Monitor raises SIG-1087 on revenue_inr of 23010652 for run_20261209_1600 [E01, E04]

## Evidence for each claim
- DEL weights above 100 kg start with the booking at 2026-12-09 08:03:00, and no DEL row over 100 kg appears before that time on 2026-12-09. [E48, E50: "2026-12-09 08:03:00"]
- The affected rows are all in DEL: 46 rows over 100 kg since 08:00, and no other hub has any. [E49: "DEL | 46"]
- In a private rebuild that divides DEL weights booked from 08:00 by 1000, DEL revenue for run_20261209_1600 falls to 58989.53170000001 INR. [E41: "58989.53170000001"]
- Current DEL revenue for run_20261209_1600 in mart_revenue is 22934422.9 INR, and the total is 23010652.215299997. [E03, E04: "22934422.9"]
- The last ingestion-related commit is 2026-11-03, and the audit log has no shipments-db change, so no recorded change explains the 08:03 onset. [E36, E37: "2026-11-03 16:00:00"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | Excluding DEL rows with weight_kg > 1000 from stg_shipments for run_20261209_1600 brings DEL's revenue in mart_revenue back to the normal range (under 200000 INR). | < 200000 | None | failed |
| P02 | S3 | DEL rows booked before 2026-12-09 08:00 in raw_shipments include no weight above 100, so the grams-style values start with bookings from 08:00 onward. | == 0 | 0 | passed |
| P03 | S4 | In a private rebuild where DEL weights booked from 08:00 are divided by 1000, DEL revenue for run_20261209_1600 in mart_revenue falls below 200000 INR. | < 200000 | 58989.53170000001 | passed |
| P04 | S4 | Every DEL row booked from 08:00 to 15:59 with weight_kg above 100 has weight_kg / 1000 between 0.4 and 24, the normal hub weight range, so the over-100 count in that window equals the in-range count after dividing by 1000. | == 0 | 0 | passed |
| P05 | S4 | The first DEL row with weight_kg above 100 in raw_shipments on 2026-12-09 is booked at or after 08:00:00, not before. | == 0 | 0 | passed |
| P06 | S4 | DEL rows booked from 08:00 to 15:59 with weight_kg at or below 100 have a median near the normal hub median of about 10 kg, so the change affects only the large values and not every DEL row. | between [5, 20] | None | failed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 3 passed, 1 failed for S4
- [ ] No sealed prediction failed: 1 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S1; still open: S0, S2, S3
- [ ] The event that started it is known: origin: unknown
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S1: Excluding DEL rows from mart_revenue failed P01 (no rows returned) and lost to S4 on P03, P04 and P05, where S1 failed the revenue range and the value check.

## Missing evidence
- The shipments-db (10.20.4.11) change log or schema history around 2026-12-09 08:00, to confirm whether the DEL feed switched units.
- Raw shipments-db payload or a unit field for the affected DEL bookings, to confirm grams.
- Confirmation from the DEL booking source that these weights are grams and not valid heavy freight.
- Logs from the ingest_shipments task at 08:00 that show the source response or any warnings.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
