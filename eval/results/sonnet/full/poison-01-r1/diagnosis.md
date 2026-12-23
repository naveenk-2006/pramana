# poison-01: Real incident

- Signal: billed_shipments jumped to 665 in run_20261208_1200 from 126 in the same slot yesterday.
- Confidence: **HIGH**
- Domain: SQL or transformation
- Severity: high (Revenue and billed shipment counts in mart_revenue for run_20261208_1200 are inflated about 5x, which feeds downstream billing and reporting with wrong numbers.)

Commit e8c436c ('fct_revenue: clean up join') removed the `r.zone = p.hub` condition from the fct_revenue join to raw_rates. Each shipment now matches every zone's rate for its service, so run_20261208_1200 produced 665 rows for 133 distinct shipments. mart_revenue then counted 665 billed shipments and inflated revenue. The source data is clean. Every later run is exposed until the join condition is restored and the run is rebuilt.

## Root cause
Commit e8c436c removed the join condition `AND r.zone = p.hub` between stg_shipments and raw_rates in sql/fct_revenue.sql. This caused a many-to-many fan-out across zones.

Component: `fct_revenue`, time: 2026-12-08 10:55:00 UTC

## Causal chain
1. 2026-12-08 10:55:00 `fct_revenue` Commit e8c436c 'clean up join' dropped the zone condition from the rates join [E04]
2. 2026-12-08 12:09:43 `fct_revenue` The run_20261208_1200 build of fct_revenue finished with the fanned-out row count [E09]
3. 2026-12-08 12:48:00 `mart_revenue` mart_revenue counts rows from fct_revenue, so billed_shipments jumped and the monitor raised the signal [E01]

## Evidence for each claim
- fct_revenue for run_20261208_1200 holds 665 rows but only 133 distinct shipment_ids, which is a join fan-out. [E10: "665 | 133"]
- Joining stg_shipments to raw_rates on service and run_id only, without the zone condition, reproduces exactly 665 rows. [E11: "actual value = 665"]
- stg_shipments for run_20261208_1200 has no duplicate shipment_ids, so the duplication starts inside the fct_revenue join and not in the source. [E12: "actual value = 0"]
- The same slot the previous day had 126 billed shipments, and mart_revenue is a plain count of fct_revenue rows, so the extra rows pass straight through. [E03, E06: "run_20261207_1200 | 126"]
- The diff shows the zone condition removed from the join in sql/fct_revenue.sql, committed about 1h14m before the bad run. [E07: "AND r.zone = p.hub"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | Joining stg_shipments to raw_rates on service and run_id only, without the zone condition, gives exactly 665 rows for run_20261208_1200. | == 665 | 665 | passed |
| P02 | S1 | stg_shipments for run_20261208_1200 has no duplicate shipment_ids, so the duplication starts in the fct_revenue join. | == 0 | 0 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 2 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: stg_shipments has 0 duplicate shipment_ids for run_20261208_1200 (P02), and the no-zone join alone reproduces 665 rows (P01).
- S0: Data is wrong: billed_shipments is 665 versus 126 the previous day, and fct_revenue has 665 rows for 133 distinct shipments. This is not normal variation.

## Missing evidence
- Run-level check that later runs (after 12:00 on 2026-12-08) are also inflated
- Confirmation of what is shown in the downstream export_tracking_portal

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
