# inc-13: Real incident

- Signal: billed_shipments jumped to 555 in run_20261218_1200 from 129 in the same slot yesterday.
- Confidence: **HIGH**
- Domain: SQL or transformation
- Severity: high (mart_revenue billed_shipments and revenue_inr for run_20261218_1200 are inflated about 5x by row fan-out, and this affects every hub in that run.)

Commit 8d05320 removed the zone condition from the fct_revenue join at 2026-12-18 10:55. Each of the 111 shipments in run_20261218_1200 is now repeated across the 5 rate zones, so fct_revenue has 555 rows and mart_revenue reports 555 billed shipments. Restoring the condition in a what-if copy gives 111 rows, and the 2026-12-17 run gives 129 rows.

## Root cause
Commit 8d05320 by Fatima Sheikh removed 'AND r.zone = p.hub' from the join in sql/fct_revenue.sql, so the join matches each shipment to all 5 raw_rates zones

Component: `fct_revenue`, time: 2026-12-18 10:55:00 UTC

## Causal chain
1. 2026-12-18 10:55:00 `fct_revenue` Commit 8d05320 'fct_revenue: clean up join' removes the zone = hub condition, so the join fans out across 5 zones per service [E15, E09]
2. 2026-12-18 12:48:00 `mart_revenue` Monitor flags billed_shipments jumping to 555 in run_20261218_1200, because mart_revenue sums the fanned-out fct_revenue rows [E01, E05, E31]

## Evidence for each claim
- fct_revenue has 555 rows for run_20261218_1200 but only 111 distinct shipments. [E05: "run_20261218_1200 | 555 | 111"]
- The 2026-12-17 run has 129 fct_revenue rows for 129 distinct shipments, so the healthy baseline is one row per shipment. [E05: "run_20261217_1200 | 129 | 129"]
- raw_rates has 5 zones for each service in run_20261218_1200, so the service-only join multiplies each shipment by 5. [E09: "run_20261218_1200 | EXPRESS | 5 | 5"]
- With the zone condition restored, fct_revenue for run_20261218_1200 has 111 rows (prediction P01 passed). [E16: "actual value = 111 -> passed"]
- mart_revenue is downstream of fct_revenue, so the fan-out flows into the mart. [E31: "downstream of fct_revenue: mart_revenue"]
- For hub DEL in run_20261218_1200, fct_revenue has 17 distinct shipments against 85 mart rows (prediction P08 passed). [E27: "actual value = 17 -> passed"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S4 | With the zone condition restored, fct_revenue for run_20261218_1200 has one row per shipment (111 rows). | == 111 | 111 | passed |
| P02 | S4 | raw_rates zones for run_20261218_1200 are exactly the five hub codes (BLR, BOM, DEL, HYD, MAA), so the restored zone = hub join matches the hubs in stg_shipments. | == 15 | 15 | passed |
| P03 | S4 | With the zone condition restored, fct_revenue for the healthy run_20261217_1200 also has one row per shipment (129 rows), matching its pre-commit behaviour. | == 129 | 129 | passed |
| P04 | S4 | mart_revenue billed_shipments for hub BLR in run_20261218_1200 equals the fct_revenue row count for BLR in that run (110 fan-out rows vs 22 expected), confirming the mart sums the fanned-out rows. | == 110 | 110 | passed |
| P05 | S4 | Restoring the zone condition in a what-if copy of fct_revenue gives mart_revenue-equivalent billed count of 111 for run_20261218_1200, so the 555 comes entirely from the join fan-out. | == 111 | 111 | passed |
| P06 | S4 | Before commit 8d05320, the join for run_20261218_1200 would have produced 111 rows, so the zone condition alone accounts for the 555 rows. | == 111 | 111 | passed (not counted) |
| P07 | S4 | For run_20261217_1200 the join with the zone condition removed (the current shape) gives 129 * 5 = 645 rows, so the zone-free join would fan out the healthy run too, which means the 12-18 jump alone is not unique to the commit and the current join is wrong in every run. | == 645 | 645 | passed |
| P08 | S4 | For hub DEL in run_20261218_1200, fct_revenue has only 17 distinct shipments (85 rows = 17 x 5), so the mart's DEL count of 85 is fan-out and not 85 real shipments. | == 17 | 17 | passed |
| P09 | S4 | stg_shipments has no shipment_id that appears more than once in run_20261218_1200, so staging does not cause the fan-out and the duplication comes from the fct_revenue join. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 2 chain steps verified
- [x] At least two sealed predictions came true: 8 passed, 0 failed for S4
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S0, S1, S2, S3; still open: none
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S0: Data is wrong: 555 rows for 111 shipments, and restoring the zone condition gives 111 rows (P01 and P05 passed, S0 failed P06 and P08).
- S1: Restoring the zone condition gives 111 distinct shipments, while S1 expected 555 (P05, rival failed, E22).
- S2: raw_rates has 15 rows and 5 zones in both 2026-12-17 and 2026-12-18 (E10, E25), yet the 12-17 run gave 129 rows for 129 shipments; the zone-free join gave 645, not 129 (P07 rival failed, E26).
- S3: stg_shipments has no shipment_id repeated in run_20261218_1200 (P09 passed, E30), so staging does not fan out.

## Missing evidence
- Whether the commit has been reverted or the 12:00 run rebuilt since the signal
- Whether downstream consumers used the inflated 12-18 revenue
- Full composer log for the 12-18 12:00 run to confirm the commit was deployed before it

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
