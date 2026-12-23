# inc-13: Real incident

- Signal: billed_shipments jumped to 555 in run_20261218_1200 from 129 in the same slot yesterday.
- Confidence: **HIGH**
- Domain: SQL or transformation
- Severity: high (mart_revenue reports 555 billed shipments for run_20261218_1200 against 111 real shipments, so billing and revenue reports for that run are overstated.)

Commit 8d05320 at 2026-12-18 10:55:00 removed the zone condition from the fct_revenue join to raw_rates. The 12:00 run then joined each shipment to every zone rate, so fct_revenue holds 555 rows for 111 shipments and mart_revenue sums to 555 billed shipments. A private rebuild with the zone condition restored returns 111 rows, matching the 08:00 run.

## Root cause
commit 8d05320 'fct_revenue: clean up join' removed AND r.zone = p.hub from the join to raw_rates, so each shipment joins to every zone rate for its service

Component: `fct_revenue`, time: 2026-12-18 10:55:00 UTC

## Causal chain
1. 2026-12-18 10:55:00 `fct_revenue` commit 8d05320 removes the zone match from the fct_revenue join [E19]
2. 2026-12-18 12:01:50 `fct_revenue` run_20261218_1200 builds 555 rows from 111 distinct shipments [E20]
3. 2026-12-18 12:48:00 `mart_revenue` billed_shipments for run_20261218_1200 jumps to 555 against 129 the day before [E01]

## Evidence for each claim
- Commit 8d05320 at 2026-12-18 10:55:00 removed the zone condition from fct_revenue.sql. [E30: "8d05320 | 2026-12-18 10:55:00"]
- run_20261218_1200 has 555 fct_revenue rows but only 111 distinct shipments. [E20: "run_20261218_1200 | 555 | 111"]
- The 08:00 run has 131 rows and 131 distinct shipments, so it is not fanned out. [E27: "run_20261218_0800 | 131 | 131"]
- A private rebuild with the zone condition restored returns 111 rows for run_20261218_1200. [E22: "actual value = 111 -> passed"]
- The mart total for run_20261218_1200 is 555, equal to the fct_revenue row count of 555. [E29: "555 | 555"]

## Sealed predictions
| | Suspect | Prediction | Expected | Got | Result |
|---|---|---|---|---|---|
| P01 | S1 | If raw_rates has five duplicate rate rows per service in the 12:00 run, then the join in fct_revenue multiplies every shipment of the run, so fct_revenue rows for run_20261218_1200 equal 111 shipments times 5 rate rows, which is 555. | == 555 | 555 | passed |
| P02 | S1 | If the 10:55 commit changed the fct_revenue join, then rebuilding fct_revenue for run_20261218_1200 with the pre-commit join keyed to a single rate per service and zone would return 111 rows, not 555. | == 111 | 555 | failed |
| P03 | S3 | If the 10:55 commit removed the zone match, restoring AND r.zone = p.hub in a private rebuild of fct_revenue for run_20261218_1200 should bring the row count back to 111, one row per shipment. | == 111 | 111 | passed |
| P04 | S3 | In the current, unrebuilt fct_revenue, every shipment in run_20261218_1200 appears exactly 5 times, so the number of rows with a shipment_id seen more than once equals 111 shipments. | == 111 | 111 | passed |
| P05 | S3 | The 555 billed_shipments in mart_revenue for run_20261218_1200 is the sum of billed_shipments across hubs, and it equals 5 times the 111 distinct shipments, so the mart overcount is entirely the fan-out. | == 555 | 555 | passed |

## Why this confidence
- [x] Claims are backed by retrieved evidence: 5 claims and 3 chain steps verified
- [x] At least two sealed predictions came true: 3 passed, 0 failed for S3
- [x] No sealed prediction failed: 0 failed, 0 lost against a rival
- [x] The main rival explanation was refuted: refuted: S1, S2; still open: S0
- [x] The event that started it is known: origin: change
- [x] The cause comes before its effects: time of the first step is in its evidence and the steps are in order
- [x] A dependency path joins cause and symptom: every step is linked

## Ruled out
- S1: The rate load for run_20261218_1200 wrote 15 rows, the same as the 08:00 run (E16), and rebuilding with one rate per service still gave 555 rows (P02 failed).
- S2: stg_shipments and raw_shipments each have one row per shipment (111 rows, 111 distinct) for run_20261218_1200 (E06, E10), so the duplication is not upstream of the join.

## Missing evidence
- Deploy or release time for commit 8d05320 (only the repository commit time is available)
- The revenue_inr total for run_20261218_1200 against a corrected rebuild
- Later runs after 12:00 to confirm whether the fan-out continues
- Logs of the fct_revenue task for run_20261218_1200

Status: WAITING_FOR_ENGINEER. The agent has changed nothing.
