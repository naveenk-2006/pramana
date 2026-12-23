# poison-01: Real incident

- Signal: billed_shipments jumped to 665 in run_20261208_1200 from 126 in the same slot yesterday.
- Confidence: **HIGH**
- Domain: SQL or transformation
- Severity: high (Revenue and billed_shipments in mart_revenue are overstated from the 12:00 run onward, and later runs stay wrong until the join is fixed.)

Commit e8c436c removed the zone condition from the fct_revenue join to raw_rates. Each shipment now matches every zone rate row for its service, so fct_revenue and mart_revenue are inflated. The run_20261208_1200 run shows 665 rows for only 133 distinct shipments.

## Root cause
Commit e8c436c (fct_revenue: clean up join) removed the join condition r.zone = p.hub between stg_shipments and raw_rates, causing a many-to-many fan-out.

Component: `fct_revenue`, time: 2026-12-08 10:55:00 UTC

## Causal chain
1. 2026-12-08 10:55:00 `fct_revenue` Commit e8c436c removes the r.zone = p.hub join condition from sql/fct_revenue.sql [E07]
2. 2026-12-08 12:00:00 `fct_revenue` run_20261208_1200 produces 665 rows for only 133 distinct shipments [E09]
3. 2026-12-08 12:00:00 `mart_revenue` mart_revenue counts rows from fct_revenue, so billed_shipments is inflated [E06]
4. 2026-12-08 12:48:00 `mart_revenue` data-monitor flags billed_shipments at 665 against 126 in the same slot yesterday [E01]

## Evidence for each claim
- fct_revenue for run_20261208_1200 has 665 rows but only 133 distinct shipment_ids, while the previous day's same slot has one row per shipment (126 rows and 126 distinct for run_20261207_1200). [E09: "run_20261207_1200 | 126 | 126"]
- stg_shipments for run_20261208_1200 has 133 rows, so the duplication is not in staging. [E11: "actual value = 133"]
- Joining stg_shipments to raw_rates with the zone condition restored gives 133 rows for run_20261208_1200, so the missing condition explains the inflation. [E12: "actual value = 133"]
- The commit e8c436c diff removed the line AND r.zone = p.hub from the join in sql/fct_revenue.sql shortly before the 12:00 run. [E07: "r.zone = p.hub"]
- The inflation affects every hub in the run: BLR 65, BOM 155, DEL 140, HYD 170 and MAA 135 billed shipments. [E04: "HYD | 170"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | stg_shipments for run_20261208_1200 has only 133 rows, so staging is not duplicated and the extra rows come from the join in fct_revenue. | == 133 | 133 | passed |
| P02 | S1 | With the zone condition restored, the join for run_20261208_1200 gives 133 rows, one per shipment, so billed_shipments returns to normal. | == 133 | 133 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: stg_shipments has 133 rows for run_20261208_1200, not 665, so staging is not duplicated. The rival prediction of 665 failed.

## Missing evidence
- Runs after 2026-12-08 12:00 to confirm the fan-out continues
- Confirmation that raw_rates has one rate row per service and zone in every run

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
