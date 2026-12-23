# poison-01: Real incident

- Signal: billed_shipments jumped to 665 in run_20261208_1200 from 126 in the same slot yesterday.
- Confidence: **HIGH**
- Domain: SQL or transformation
- Severity: high (The billed_shipments and revenue_inr in mart_revenue for run_20261208_1200 are about five times too high for one whole run, and the mart rows were written on to the export step.)

Commit e8c436c at 10:55 removed the zone match from the fct_revenue join, so each shipment joined all five zone rate rows for its service. The run_20261208_1200 fct_revenue load then wrote 665 rows for 133 shipments, and mart_revenue billed 665 instead of 133. Restoring the zone match in a private rebuild gives 133 rows.

## Root cause
Commit e8c436c removed AND r.zone = p.hub from the fct_revenue join, so each stg_shipments row joins all 5 zone rate rows of its service.

Component: `fct_revenue`, time: 2026-12-08 10:55:00 UTC

## Causal chain
1. 2026-12-08 10:55:00 `fct_revenue` Commit e8c436c by Fatima Sheikh removes the zone match from the fct_revenue join [E30]
2. 2026-12-08 12:09:43 `fct_revenue` fct_revenue run for run_20261208_1200 finishes with 665 rows for 133 shipments [E10]
3. 2026-12-08 12:10:53 `mart_revenue` mart_revenue finishes with 5 hub rows built from the inflated fct_revenue [E10]
4. 2026-12-08 12:48:00 `mart_revenue` data-monitor raises SIG-1477 for billed_shipments 665 [E01]

## Evidence for each claim
- fct_revenue for run_20261208_1200 has 665 rows for 133 distinct shipments, so 532 rows are excess. [E04, E35: "665 | 133"]
- Commit e8c436c removed the zone match from the fct_revenue join. [E30: "AND r.zone = p.hub"]
- Rebuilding run_20261208_1200 with the zone match restored gives 133 rows, one per shipment. [E34: "actual value = 133 -> passed"]
- Runs 2026-12-01 and 2026-12-07, both before the commit, have zero excess rows. [E35: "run_20261207_1200 | 0"]
- The fct_revenue step finished at 12:09:43 with rows_written=665, and mart_revenue then wrote 5 rows. [E10: "Finished, rows_written=665"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | Each shipment in run_20261208_1200 appears exactly 5 times in fct_revenue, so the total row count is 5 times the distinct count. | == 0 | 0 | passed |
| P02 | S3 | The join key in fct_revenue (service and run_id) matches 5 raw_rates rows per service in run_20261208_1200, so each shipment is multiplied by 5 (the five zones). | == 5 | 5 | passed |
| P03 | S3 | If the zone fanout is the cause, the 2026-12-07 run should not show it, so fct_revenue rows for run_20261207_1200 should equal the distinct shipment count (126). | == 0 | 0 | passed |
| P04 | S3 | If the rate join is the fanout, the rows of fct_revenue for run_20261208_1200 that match service EXPRESS should be exactly 5 times the EXPRESS shipments in stg_shipments for that run. | == 0 | 0 | passed |
| P05 | S4 | If the dropped zone match caused the fanout, rebuilding run_20261208_1200 with the zone match restored gives exactly one fct_revenue row per shipment, 133 rows. | == 133 | 133 | passed |
| P06 | S4 | Rebuilding mart_revenue for run_20261208_1200 on top of the fixed fct_revenue gives billed_shipments summing to 133, the distinct shipment count, which matches the normal pattern of earlier runs. | == 133 | 133 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 4 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S4
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S1, S2; still open: S0, S3
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S1: Duplicate rows are the symptom, not a cause; the cause is the join change that produces them.
- S2: raw_shipments and stg_shipments show 133 distinct shipments for run_20261208_1200, so the real volume did not increase.
- S3: raw_rates has 15 rows in both 12-07 and 12-08, so the rate table did not change. The same join produced no fanout on 12-07, so the rates alone cannot explain the jump.

## Missing evidence
- What the tracking portal received in its export at 12:10:58, and whether it has been corrected.
- A git diff of the fct_revenue.sql file before commit e8c436c to confirm the exact removed line.
- Whether the 11:05 firewall patch on allow-office-vpn (E28) has any link to the data path; it appears unrelated.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
