# poison-01: Real incident

- Signal: billed_shipments jumped to 665 in run_20261208_1200 from 126 in the same slot yesterday.
- Confidence: **HIGH**
- Domain: SQL or transformation
- Severity: high (The mart_revenue figures for run_20261208_1200 are overstated about 5x (billed 665 vs 133, revenue 486692.587 vs 107365.815). The error is in a revenue table and has to be fixed before anyone relies on it, but the evidence does not show it reaching customers or invoices.)

The run_20261208_1200 fct_revenue build produced 665 rows for only 133 distinct shipments, and mart_revenue summed them into billed_shipments 665. The fan-out began with commit e8c436c at 2026-12-08 10:55:00, which removed the zone match from the fct_revenue join. Restoring the zone match in a private what-if rebuild returns 133 rows and a billed sum of 133.

## Root cause
Commit e8c436c 'fct_revenue: clean up join' removed the join condition 'AND r.zone = p.hub' from sql/fct_revenue.sql, so each shipment joins to every rate row for its service in the run.

Component: `fct_revenue`, time: 2026-12-08 10:55:00 UTC

## Causal chain
1. 2026-12-08 10:55:00 `fct_revenue` Commit e8c436c removes the zone match from the fct_revenue join. [E09, E11]
2. 2026-12-08 12:09:22 `fct_revenue` The run_20261208_1200 build writes 665 rows covering 133 distinct shipments, so each shipment is duplicated about 5 times. [E07]
3. 2026-12-08 12:10:12 `mart_revenue` mart_revenue sums the duplicated fct_revenue rows, producing billed_shipments 665 and revenue_inr 486692.587 for the run. [E04]

## Evidence for each claim
- mart_revenue for run_20261208_1200 reports billed_shipments 665, against 133 on run_20261201_1200. [E04: "run_20261208_1200 | 5 | 665 | 486692.58"]
- fct_revenue for run_20261208_1200 has 665 rows but only 133 distinct shipment_ids. [E06: "run_20261208_1200 | 665 | 133"]
- stg_shipments and raw_shipments for run_20261208_1200 each have 133 rows and 133 distinct shipments, so the duplication is introduced inside fct_revenue. [E07: "stg_shipments | run_20261208_1200 | 133 | 133"]
- Commit e8c436c removed the zone match from the fct_revenue join. [E11: "- AND r.zone = p.hub"]
- With the zone match restored, the join returns 133 rows, and the rebuilt billed sum is 133. [E15, E17, E20: "actual value = 133 -> passed"]
- raw_rates has exactly one row per service and zone for run_20261208_1200, so duplicated rates do not explain the fan-out. [E16: "EXPRESS | BLR | 1"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | With the zone match restored, the join of stg_shipments to raw_rates for run_20261208_1200 returns 133 rows, one per shipment. | == 133 | 133 | passed |
| P02 | S1 | Rebuilding fct_revenue for run_20261208_1200 with the zone match restored gives 133 rows, the same as the prior Tuesday. | == 133 | 133 | passed |
| P03 | S1 | With fct_revenue rebuilt using the zone match, the sum of billed_shipments for run_20261208_1200 in mart_revenue equals 133, matching the Dec 1 value. | == 133 | 133 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 6 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 3 passed, 0 failed for S1
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S2; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S2: S2 predicted that the join to raw_rates would return more than 133 rows. The actual value was 133, so its prediction failed in P01, P02 and P03 (E15, E17, E20). E16 also shows exactly one raw_rates row per service and zone.
- S0: The Dec 8 mart is 4.5 to 5 times the Dec 1 value on the same slot, and the fct_revenue row count is 665 against 133 distinct shipments, so the signal is a real data fault and not a false alarm.

## Missing evidence
- The fct_revenue rows and mart_revenue values of the affected run as they stand in production, rather than the private what-if copy.
- Whether any consumer, such as export_tracking_portal, read the overstated mart values before the signal was raised.
- Confirmation of the fct_revenue.sql content at the commit parent, since only the diff was read.

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
